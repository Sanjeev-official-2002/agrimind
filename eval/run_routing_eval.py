import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from src.router.router import route


def run_tfidf_baseline(all_qs):
    qs = [q for q in all_qs if q["split"] == "dev" and len(q["tools"]) == 1]
    X, y = [q["question"] for q in qs], [q["tools"][0] for q in qs]
    clf = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
        LogisticRegression(max_iter=1000, C=5),
    )
    pred = cross_val_predict(clf, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=0))
    acc = float(np.mean(np.array(pred) == np.array(y)))
    print(f"TF-IDF + logistic regression (single-tool dev, n={len(qs)}), 5-fold CV: {acc:.3f} ({acc:.1%})")


def main():
    if "--external" in sys.argv:
        qs = json.load(open("eval/routing_external.json", encoding="utf-8-sig"))
        split = "external_blind"
    else:
        all_qs = json.load(open("eval/routing_questions.json", encoding="utf-8-sig"))
    if "--baseline" in sys.argv:
        run_tfidf_baseline(all_qs)
        return

    if "--external" not in sys.argv:
        split = "heldout" if "--final" in sys.argv else "dev"
        qs = [q for q in all_qs if q["split"] == split]
    conf, ok = collections.Counter(), 0
    for q in qs:
        pred = route(q["question"])
        pred = frozenset(pred if isinstance(pred, (list, set, tuple)) else [pred])
        gold = frozenset(q["tools"])
        ok += pred == gold
        conf[(" + ".join(sorted(gold)), " + ".join(sorted(pred)))] += 1
        if pred != gold:
            print(f"MISS [{q['id']}]: {q['question']} | gold: {sorted(gold)} | got: {sorted(pred)}")
    print(f"\n{split}: exact-match routing accuracy {ok}/{len(qs)} = {ok/len(qs):.1%}")
    print("\nConfusion Matrix (gold -> pred):")
    for (g, p), n in sorted(conf.items(), key=lambda x: -x[1]):
        print(f"{n:3d}  gold={g:22s} pred={p}")


if __name__ == "__main__":
    main()
