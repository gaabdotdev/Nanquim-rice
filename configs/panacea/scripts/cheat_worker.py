#!/usr/bin/env python3
"""Cheat sheet lookup: local tldr when present, otherwise cht.sh."""
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request


def parse_examples(text):
    description = []
    examples = []
    pending = ""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("<http"):
            continue
        if stripped.startswith("-") or stripped.lower().startswith("more info"):
            pending = stripped.lstrip("- ").strip()
            if not description and pending:
                description.append(pending)
                pending = ""
            continue
        if line.startswith(" ") or line.startswith("\t"):
            examples.append({"desc": pending, "cmd": stripped})
            pending = ""
        elif not description:
            description.append(stripped)
    return " ".join(description[:3]), examples[:12]


def lookup(query):
    query = re.sub(r"[^a-zA-Z0-9._+-]+", " ", query).strip()
    if not query:
        return {"ok": False, "error": "empty query"}
    if shutil.which("tldr"):
        try:
            out = subprocess.check_output(["tldr", query], text=True, stderr=subprocess.DEVNULL, timeout=6)
            desc, examples = parse_examples(out)
            if examples:
                return {"ok": True, "query": query, "description": desc, "source": "tldr", "examples": examples}
        except Exception:
            pass
    url = "https://cht.sh/" + urllib.parse.quote(query.replace(" ", "+")) + "?T"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
        with urllib.request.urlopen(request, timeout=8) as response:
            text = response.read().decode("utf-8", "replace")
    except Exception as exc:
        return {"ok": False, "error": "lookup failed: " + str(exc)}
    if "Unknown topic" in text or not text.strip():
        return {"ok": False, "error": "no examples"}
    desc, examples = parse_examples(text)
    if not examples:
        examples = [{"desc": "", "cmd": line.strip()} for line in text.splitlines() if line.strip() and not line.startswith("#")][:8]
    return {"ok": True, "query": query, "description": desc, "source": "cht.sh", "examples": examples}


def main():
    query = " ".join(sys.argv[1:]).strip()
    print(json.dumps(lookup(query), ensure_ascii=False))


if __name__ == "__main__":
    main()
