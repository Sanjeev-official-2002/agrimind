import os
import requests

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
DEFAULT_MODEL = "qwen2.5-coder:7b"

def ask_llm(prompt: str, system: str = "", model: str = DEFAULT_MODEL, temperature: float = 0.0, timeout: int = 600) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_ctx": int(os.getenv("OLLAMA_NUM_CTX", 4096)),
            "num_predict": int(os.getenv("OLLAMA_NUM_PREDICT", 160)),
        },
    }
    resp = requests.post(OLLAMA_URL, json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json().get("response", "").strip()



