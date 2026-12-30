#!/usr/bin/env python3
"""TOTP (RFC 6238) for the Nanquim vault. Secrets stay in the encrypted vault."""
import base64
import hashlib
import hmac
import json
import struct
import sys
import time
import urllib.parse


def clean_secret(raw):
    text = str(raw or "").strip().replace(" ", "")
    if text.lower().startswith("otpauth://"):
        parsed = urllib.parse.urlparse(text)
        query = urllib.parse.parse_qs(parsed.query)
        text = (query.get("secret") or [""])[0]
    return text.upper()


def calculate_totp(secret, interval=30, digits=6, moment=None):
    cleaned = clean_secret(secret)
    if not cleaned:
        return ""
    pad = "=" * ((8 - len(cleaned) % 8) % 8)
    try:
        key = base64.b32decode(cleaned + pad, casefold=True)
    except Exception:
        return ""
    counter = int((moment if moment is not None else time.time()) // interval)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(code % (10 ** digits)).zfill(digits)


def main():
    raw = sys.stdin.read() if len(sys.argv) < 2 or sys.argv[1] == "-" else sys.argv[1]
    try:
        payload = json.loads(raw) if raw.strip().startswith(("[", "{")) else {"secret": raw}
    except Exception:
        print(json.dumps({"ok": False, "error": "invalid"}))
        return 1
    if isinstance(payload, list):
        codes = {}
        for item in payload:
            if not isinstance(item, dict):
                continue
            entry_id = str(item.get("id") or "")
            code = calculate_totp(item.get("totp") or item.get("secret") or "")
            if entry_id and code:
                codes[entry_id] = code
        print(json.dumps({"ok": True, "codes": codes, "period": 30, "left": 30 - int(time.time()) % 30}))
        return 0
    code = calculate_totp(payload.get("secret") or payload.get("totp") or "")
    if not code:
        print(json.dumps({"ok": False, "error": "invalid secret"}))
        return 1
    print(json.dumps({"ok": True, "code": code, "left": 30 - int(time.time()) % 30}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
