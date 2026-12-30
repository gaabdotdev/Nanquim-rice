#!/usr/bin/env python3
"""Public GitHub profile for the Nanquim pill. No tokens."""
import json
import os
import sys
import urllib.error
import urllib.request

CONFIG = os.path.expanduser("~/.config/panacea")
USER_FILE = os.path.join(CONFIG, "github_user.txt")
CACHE = os.path.join(CONFIG, "github_profile.json")


def save_user(name):
    name = "".join(ch for ch in name.strip() if ch.isalnum() or ch in "-")
    os.makedirs(CONFIG, exist_ok=True)
    with open(USER_FILE, "w", encoding="utf-8") as handle:
        handle.write(name)
    return name


def current_user():
    if os.path.exists(USER_FILE):
        return open(USER_FILE, encoding="utf-8").read().strip()
    return ""


def fetch(login):
    headers = {"User-Agent": "nanquim-rice", "Accept": "application/vnd.github+json"}
    def get(url):
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    user = get("https://api.github.com/users/" + login)
    repos = get("https://api.github.com/users/" + login + "/repos?sort=updated&per_page=5")
    events = get("https://api.github.com/users/" + login + "/events/public?per_page=8")
    data = {
        "ok": True,
        "login": user.get("login"),
        "name": user.get("name") or user.get("login"),
        "bio": user.get("bio") or "",
        "followers": user.get("followers") or 0,
        "following": user.get("following") or 0,
        "public_repos": user.get("public_repos") or 0,
        "html_url": user.get("html_url") or "",
        "repos": [{"name": r.get("name"), "desc": r.get("description") or "", "stars": r.get("stargazers_count") or 0} for r in repos if isinstance(r, dict)],
        "events": [{"type": e.get("type"), "repo": ((e.get("repo") or {}).get("name") or ""), "at": e.get("created_at") or ""} for e in events if isinstance(e, dict)],
    }
    with open(CACHE, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    return data


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--save":
        print(json.dumps({"ok": True, "login": save_user(sys.argv[2])}))
        return
    login = sys.argv[1].strip() if len(sys.argv) > 1 else current_user()
    if not login:
        if os.path.exists(CACHE):
            print(open(CACHE, encoding="utf-8").read())
            return
        print(json.dumps({"ok": False, "error": "no github user"}))
        return
    try:
        print(json.dumps(fetch(login), ensure_ascii=False))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"ok": False, "error": "github http " + str(exc.code)}))
    except Exception as exc:
        if os.path.exists(CACHE):
            cached = json.load(open(CACHE, encoding="utf-8"))
            cached["stale"] = True
            cached["warning"] = str(exc)
            print(json.dumps(cached, ensure_ascii=False))
            return
        print(json.dumps({"ok": False, "error": str(exc)}))


if __name__ == "__main__":
    main()
