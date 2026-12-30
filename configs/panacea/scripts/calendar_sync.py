#!/usr/bin/env python3
"""Import events from iCal links into the Nanquim calendar store."""
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

CONFIG = os.path.expanduser("~/.config/panacea")
LINKS = os.path.join(CONFIG, "calendar_links.json")
STORE = os.path.join(CONFIG, "calendar_events.json")


def load_json(path, fallback):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return fallback


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(tmp, path)


def unfold(text):
    return re.sub(r"\r?\n[ \t]", "", text.replace("\r\n", "\n"))


def parse_stamp(value):
    value = value.strip()
    if value.endswith("Z"):
        value = value[:-1]
        fmt = "%Y%m%dT%H%M%S" if "T" in value else "%Y%m%d"
        moment = datetime.strptime(value[:15] if "T" in value else value[:8], fmt).replace(tzinfo=timezone.utc).astimezone()
    elif "T" in value:
        moment = datetime.strptime(value[:15], "%Y%m%dT%H%M%S").astimezone()
    else:
        moment = datetime.strptime(value[:8], "%Y%m%d")
    return moment


def parse_ics(text, source):
    events = []
    block = None
    for line in unfold(text).split("\n"):
        if line == "BEGIN:VEVENT":
            block = {}
            continue
        if line == "END:VEVENT" and block is not None:
            start = block.get("DTSTART")
            if start and block.get("SUMMARY"):
                begin = parse_stamp(start)
                end_raw = block.get("DTEND")
                end = parse_stamp(end_raw) if end_raw else begin
                uid = block.get("UID") or (source + ":" + begin.isoformat())
                events.append({
                    "id": "ical-" + re.sub(r"[^a-zA-Z0-9_-]+", "", uid)[:80],
                    "title": block.get("SUMMARY", "").replace("\\,", ",").replace("\\n", " "),
                    "date": begin.strftime("%Y-%m-%d"),
                    "start_time": begin.strftime("%H:%M"),
                    "end_time": end.strftime("%H:%M"),
                    "description": block.get("DESCRIPTION", "").replace("\\n", "\n").replace("\\,", ","),
                    "type": "EVENT",
                    "project": source,
                    "reminder": "10",
                    "recurrence": "never",
                    "source": "ical",
                })
            block = None
            continue
        if block is None or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.split(";", 1)[0]
        if key in ("DTSTART", "DTEND", "SUMMARY", "DESCRIPTION", "UID"):
            block[key] = value
    return events


def cmd_list():
    print(json.dumps(load_json(LINKS, [])))


def cmd_add(name, url):
    if not url.startswith(("http://", "https://", "webcal://")):
        print(json.dumps({"ok": False, "error": "url must be http(s) or webcal"}))
        return
    url = "https://" + url[len("webcal://"):] if url.startswith("webcal://") else url
    links = load_json(LINKS, [])
    if not isinstance(links, list):
        links = []
    links.append({"id": str(int(datetime.now().timestamp())), "name": name or "Calendar", "url": url, "enabled": True})
    save_json(LINKS, links)
    print(json.dumps({"ok": True, "links": links}))


def cmd_remove(link_id):
    links = [item for item in load_json(LINKS, []) if str(item.get("id")) != str(link_id)]
    save_json(LINKS, links)
    print(json.dumps({"ok": True, "links": links}))


def cmd_sync():
    links = [item for item in load_json(LINKS, []) if item.get("enabled", True) and item.get("url")]
    store = load_json(STORE, {"events": []})
    events = [ev for ev in store.get("events", []) if ev.get("source") != "ical"]
    imported = 0
    errors = []
    for link in links:
        try:
            request = urllib.request.Request(link["url"], headers={"User-Agent": "nanquim-rice"})
            with urllib.request.urlopen(request, timeout=15) as response:
                text = response.read().decode("utf-8", "replace")
            parsed = parse_ics(text, link.get("name") or "ical")
            events.extend(parsed)
            imported += len(parsed)
        except Exception as exc:
            errors.append(str(link.get("name") or "calendar") + ": " + str(exc))
    store["events"] = events
    save_json(STORE, store)
    print(json.dumps({"ok": not errors, "imported": imported, "errors": errors}))


def main():
    op = sys.argv[1] if len(sys.argv) > 1 else "list"
    if op == "list":
        cmd_list()
    elif op == "add" and len(sys.argv) >= 4:
        cmd_add(sys.argv[2], sys.argv[3])
    elif op == "remove" and len(sys.argv) >= 3:
        cmd_remove(sys.argv[2])
    elif op == "sync":
        cmd_sync()
    else:
        print(json.dumps({"ok": False, "error": "usage"}))


if __name__ == "__main__":
    main()
