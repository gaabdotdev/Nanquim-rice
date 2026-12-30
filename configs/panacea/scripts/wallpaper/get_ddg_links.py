#!/usr/bin/env python3
"""Busca imagens do DuckDuckGo para o gerenciador de wallpapers.

Adaptado de GAAB-sRICE: imprime uma linha `miniatura|imagem` para cada
resultado com pelo menos 1920x1080. O script ddg_search.sh consome essas
linhas e baixa as miniaturas.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import http.cookiejar

CACHE = os.environ.get(
    "WP_CACHE",
    os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")),
                 "panacea", "wallpaper_picker"))
RUN = os.environ.get(
    "WP_RUN",
    os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "panacea", "wallpaper_picker"))

LOG_FILE = os.path.join(CACHE, "ddg_python_scraper.log")
CONTROL_FILE = os.path.join(RUN, "ddg_search_control")


def log(msg):
    try:
        os.makedirs(CACHE, exist_ok=True)
        with open(LOG_FILE, "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} - {msg}\n")
    except OSError:
        pass


def get_state():
    try:
        with open(CONTROL_FILE, "r") as f:
            return f.read().strip()
    except OSError:
        return "run"


def wait_if_paused():
    state = get_state()
    if state == "stop":
        return False
    while state == "pause":
        time.sleep(1)
        state = get_state()
        if state == "stop":
            return False
    return True


def main():
    if len(sys.argv) < 2:
        log("ERROR: No query provided.")
        return

    query = sys.argv[1].strip() + " wallpaper"
    log("=== NEW SEARCH STARTING (Safe Search: OFF) ===")
    log(f"Query: '{query}'")

    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    urllib.request.install_opener(opener)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Referer": "https://duckduckgo.com/",
    }

    search_url = (
        "https://duckduckgo.com/?q=" + urllib.parse.quote(query)
        + "&iar=images&iax=images&ia=images&kp=-1"
    )
    vqd = None
    log(f"Fetching VQD token from: {search_url}")
    for i in range(3):
        try:
            req = urllib.request.Request(search_url, headers=headers)
            html = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "replace")
            match = re.search(r"vqd=([0-9a-zA-Z_-]+)", html) or re.search(
                r"vqd['\"]?\s*:\s*['\"]?([0-9a-zA-Z_-]+)", html)
            if match:
                vqd = match.group(1)
                log(f"Success! Found VQD token: {vqd}")
                break
            log(f"Attempt {i + 1}: No VQD found in HTML.")
        except Exception as e:
            log(f"Attempt {i + 1} Network Error: {e}")
            time.sleep(1)

    if not vqd:
        log("CRITICAL ERROR: Failed to get VQD token. Exiting.")
        return

    headers["Referer"] = search_url
    headers["Accept"] = "application/json, text/javascript, */*; q=0.01"

    next_url = None
    links_found = 0

    for page in range(5):
        if not wait_if_paused():
            log("Stop signal detected. Exiting cleanly.")
            break

        log(f"Fetching JSON page {page + 1}...")
        params = {
            "l": "us-en",
            "o": "json",
            "q": query,
            "vqd": vqd,
            "f": ",,,",
            "p": "-1",
            "ex": "-1",
        }
        if next_url:
            url = "https://duckduckgo.com" + next_url
            if "p=-1" not in url:
                url += "&p=-1"
            if "vqd=" not in url:
                url += f"&vqd={vqd}"
        else:
            url = "https://duckduckgo.com/i.js?" + urllib.parse.urlencode(params)

        try:
            req = urllib.request.Request(url, headers=headers)
            response = urllib.request.urlopen(req, timeout=10)
            data = json.loads(response.read().decode("utf-8"))
            results = data.get("results", [])
            log(f"Successfully parsed JSON. Found {len(results)} raw image results.")

            for res in results:
                try:
                    width = int(res.get("width", 0))
                    height = int(res.get("height", 0))
                except (TypeError, ValueError):
                    continue
                if width >= 1920 and height >= 1080:
                    thumb, image = res.get("thumbnail"), res.get("image")
                    if thumb and image:
                        try:
                            sys.stdout.write(f"{thumb}|{image}\n")
                            sys.stdout.flush()
                            links_found += 1
                        except BrokenPipeError:
                            log("Broken pipe detected. Exiting.")
                            os._exit(0)

            next_url = data.get("next")
            if not next_url:
                log("No 'next' URL provided by DDG.")
                break
        except BrokenPipeError:
            os._exit(0)
        except Exception as e:
            log(f"Error fetching page {page + 1}: {e}.")
            break

    log(f"=== SEARCH COMPLETE. Total FHD links: {links_found} ===")


if __name__ == "__main__":
    try:
        os.remove(LOG_FILE)
    except OSError:
        pass
    try:
        main()
        sys.stdout.flush()
    except BrokenPipeError:
        os._exit(0)
    except KeyboardInterrupt:
        os._exit(1)
    except Exception as e:
        log(f"FATAL: {e}")
        os._exit(1)
