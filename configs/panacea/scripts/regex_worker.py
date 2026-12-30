#!/usr/bin/env python3
"""Generate a regex with a local Ollama model. Never pulls models."""
import json
import re
import sys
import urllib.error
import urllib.request

OLLAMA = "http://127.0.0.1:11434"


def fail(message):
    print(json.dumps({"ok": False, "error": message}))
    raise SystemExit(0)


def installed_models():
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:
        return []
    names = []
    for item in payload.get("models") or []:
        name = str(item.get("name") or "")
        if name:
            names.append(name)
    return names


def pick_model(names):
    preferred = [n for n in names if "coder" in n.lower()]
    return (preferred or names or [""])[0]


def main():
    prompt = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    sample = sys.argv[2] if len(sys.argv) > 2 else ""
    if not prompt:
        fail("empty prompt")
    models = installed_models()
    model = pick_model(models)
    if not model:
        fail("no local Ollama model installed")
    instruction = (
        "Return only one regular expression, no markdown, no explanation.\n"
        "Specification: " + prompt + "\n"
    )
    if sample.strip():
        instruction += "Sample text: " + sample.strip() + "\n"
    body = json.dumps({"model": model, "prompt": instruction, "stream": False}).encode("utf-8")
    request = urllib.request.Request(OLLAMA + "/api/generate", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError:
        fail("Ollama is not reachable")
    except Exception as exc:
        fail(str(exc))
    text = str(payload.get("response") or "").strip().strip("`")
    text = text.splitlines()[0].strip() if text else ""
    if not text or len(text) > 300:
        fail("model returned no regex")
    matched = None
    if sample:
        try:
            matched = re.search(text, sample) is not None
        except re.error as exc:
            print(json.dumps({"ok": False, "error": "invalid regex: " + str(exc), "regex": text, "model": model}))
            return
    print(json.dumps({"ok": True, "regex": text, "matched": matched, "model": model}))


if __name__ == "__main__":
    main()
