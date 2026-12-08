import difflib
import re
import duckdb

INDEPENDENT_INDIAN_VARIANTS = {
    "bengaluru": "Bangalore",
    "bangalore": "Bangalore",
    "banglore": "Bangalore",
    "mysuru": "Mysore",
    "mysore": "Mysore",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "belagavi": "Belgaum",
    "belgaum": "Belgaum",
    "kalaburagi": "Gulbarga",
    "gulbarga": "Gulbarga",
    "shivamogga": "Shimoga",
    "shimoga": "Shimoga",
    "tumakuru": "Tumkur",
    "tumkur": "Tumkur",
    "hubballi": "Hubli",
    "vijayapura": "Bijapur",
    "bijapur": "Bijapur",
    "mangaluru": "Mangalore",
    "mangalore": "Mangalore",
    "poona": "Pune",
    "pune": "Pune",
    "chhatrapati sambhajinagar": "Aurangabad",
    "aurangabad": "Aurangabad",
    "tiruchirappalli": "Trichy",
    "chennai": "Chennai",
    "madras": "Chennai",
    "coimbatore": "Coimbatore",
    "kovai": "Coimbatore",
    "madurai": "Madurai",
}

STOPWORDS = {
    "what", "which", "where", "when", "show", "list", "find", "give", "tell",
    "average", "modal", "price", "prices", "total", "highest", "lowest",
    "records", "entries", "reports", "markets", "districts", "states",
    "during", "across", "between", "from", "with", "that", "have", "each",
    "year", "month", "monthly", "annual", "rainfall", "share", "change",
}

class Grounder:
    def __init__(self, db_path: str = "agri.duckdb"):
        con = duckdb.connect(db_path, read_only=True)
        cols = [
            ("commodity_name", "dim_commodity"),
            ("state", "dim_location"),
            ("district", "dim_location"),
            ("market", "dim_location"),
        ]
        self.vals = {
            c: [r[0] for r in con.execute(f"SELECT DISTINCT {c} FROM {t}").fetchall() if r[0]]
            for c, t in cols
        }
        self.low = {c: {v.lower(): v for v in vs} for c, vs in self.vals.items()}
        self.all_exact = {k for low in self.low.values() for k in low}

        self.aliases = {}
        dist_low = self.low["district"]
        for variant, target in INDEPENDENT_INDIAN_VARIANTS.items():
            if target.lower() in dist_low:
                self.aliases[variant] = ("district", dist_low[target.lower()])
            elif variant in dist_low:
                self.aliases[variant] = ("district", dist_low[variant])

    def hints(self, question: str) -> str:
        words = re.findall(r"[A-Za-z0-9]+", question)
        grams = {" ".join(words[i:i + n]) for n in (1, 2, 3) for i in range(len(words) - n + 1)}
        out = []
        seen = set()
        for g in sorted(grams, key=len, reverse=True):
            gl = g.lower()
            if len(gl) < 4 or gl in STOPWORDS or gl in seen or gl in self.all_exact:
                continue
            toks = gl.split()
            if len(toks) > 1 and any(t in self.all_exact for t in toks):
                continue
            if gl in self.aliases:
                col, val = self.aliases[gl]
                if gl != val.lower():
                    out.append(f"'{g}' is stored as {col} = '{val}'")
                seen.add(gl)
                continue
            for col, low in self.low.items():
                m = difflib.get_close_matches(gl, low.keys(), n=1, cutoff=0.84)
                if m:
                    out.append(f"'{g}' is probably {col} = '{low[m[0]]}'")
                    seen.add(gl)
                    break
        return ("Value hints: " + "; ".join(out[:5]) + "\n") if out else ""

    def check_empty_literals(self, sql: str) -> str:
        literals = re.findall(r"'([^']+)'", sql or "")
        notes = []
        for lit in literals:
            ll = lit.lower()
            if ll in self.aliases:
                col, val = self.aliases[ll]
                if lit != val:
                    notes.append(f"'{lit}' is not a {col} value; stored spelling is '{val}'")
                continue
            exists = any(ll in low for low in self.low.values())
            if not exists and not re.match(r"^\d{4}-\d{2}-\d{2}$", lit):
                best = None
                for col, low in self.low.items():
                    m = difflib.get_close_matches(ll, low.keys(), n=1, cutoff=0.75)
                    if m:
                        best = f"'{lit}' is not a {col} value; closest: '{low[m[0]]}'"
                        break
                if best:
                    notes.append(best)
        return "; ".join(notes)
