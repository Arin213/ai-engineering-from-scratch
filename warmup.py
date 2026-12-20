"""Warm-up: read a key from .env, parse args, call an LLM over raw HTTP."""

import argparse
import json
import os
import urllib.error
import urllib.request

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
OLLAMA_BASE = "http://localhost:11434"


def load_env(path=".env"):
    values = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                name, _, value = line.partition("=")
                values[name.strip()] = value.strip()
    except FileNotFoundError:
        pass
    return values


def get_key():
    key = os.environ.get("GEMINI_API_KEY") or load_env().get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY not set")
    return key


def http_json(url, headers=None, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", **(headers or {})},
        method="GET" if payload is None else "POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", "replace")
        print(f"HTTP {err.code}: {body[:400]}")
        raise SystemExit(1)
    except urllib.error.URLError as err:
        raise SystemExit(f"cannot reach {url}: {err.reason}")


def gemini_models(key):
    data = http_json(f"{GEMINI_BASE}/models", headers={"x-goog-api-key": key})
    return [
        model["name"].removeprefix("models/")
        for model in data.get("models", [])
        if "generateContent" in model.get("supportedGenerationMethods", [])
    ]


def gemini_chat(key, model, prompt):
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    data = http_json(
        f"{GEMINI_BASE}/models/{model}:generateContent",
        headers={"x-goog-api-key": key},
        payload=payload,
    )
    return "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"])


def ollama_models():
    return [model["name"] for model in http_json(f"{OLLAMA_BASE}/api/tags").get("models", [])]


def ollama_chat(model, prompt):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": False,
    }
    data = http_json(f"{OLLAMA_BASE}/api/chat", payload=payload)
    return data["message"]["content"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", default="What is 2+2?")
    parser.add_argument("--provider", choices=["ollama", "gemini"], default="ollama")
    parser.add_argument("--model", default=None)
    parser.add_argument("--list-models", action="store_true")
    args = parser.parse_args()

    if args.provider == "gemini":
        key = get_key()
        print(f"key: {key[:4]}... ({len(key)} chars)")
        models = gemini_models(key)
        if args.list_models:
            print("\n".join(models))
            return
        model = args.model or models[0]
        reply = gemini_chat(key, model, args.prompt)
    else:
        models = ollama_models()
        if args.list_models:
            print("\n".join(models))
            return
        model = args.model or ("qwen3.5:9b" if "qwen3.5:9b" in models else models[0])
        reply = ollama_chat(model, args.prompt)

    print(f"provider: {args.provider}  model: {model}")
    print(f"prompt: {args.prompt}")
    print(f"reply: {reply}")


if __name__ == "__main__":
    main()
