#!/usr/bin/env python3
"""Check every poem link in index.html and fail if any of them 404s.

Poetry Foundation rate-limits hard, so requests are spaced out (a few seconds
apart, jittered) and 429/5xx responses are retried with a long backoff before
the link is reported as broken. A link only counts as broken when the page
really is gone: a 404 status, or a 200 that serves the "Page not found" page.
"""

import gzip
import random
import re
import sys
import time
import urllib.error
import urllib.request

INDEX = "index.html"
UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
GAP = (5, 9)  # seconds to wait between two requests
RETRIES = 4
BACKOFF = 45  # seconds, multiplied by the attempt number


def poem_urls():
    """Return the (title, url) pairs of the advent calendar's poems, in order."""
    with open(INDEX, encoding="utf-8") as fh:
        src = fh.read()
    pattern = r'title:"([^"]*)",author:"[^"]*",line:"[^"]*",url:"(https?://[^"]+)"'
    return re.findall(pattern, src)


def fetch(url):
    """Return (status, body). Raises the last error if every attempt fails."""
    last = None
    for attempt in range(RETRIES):
        if attempt:
            wait = BACKOFF * attempt
            print(f"    retrying in {wait}s ...", flush=True)
            time.sleep(wait)
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": UA,
                    "Accept": "text/html,application/xhtml+xml",
                    "Accept-Language": "en-US,en;q=0.9",
                },
            )
            with urllib.request.urlopen(req, timeout=45) as res:
                body = res.read()
                if res.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return res.status, body.decode("utf-8", "ignore")
        except urllib.error.HTTPError as err:
            last = err
            if err.code == 429 or 500 <= err.code < 600:
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as err:
            last = err
    raise last


def main():
    pairs = poem_urls()
    if not pairs:
        print("No poem links found in index.html - did the data shape change?")
        return 2

    print(f"Checking {len(pairs)} poem links, {GAP[0]}-{GAP[1]}s apart.\n")
    broken = []
    for i, (title, url) in enumerate(pairs):
        if i:
            time.sleep(random.uniform(*GAP))
        try:
            status, body = fetch(url)
            gone = "Page not found" in body or "404 error" in body
        except urllib.error.HTTPError as err:
            status, gone, body = err.code, err.code == 404, ""
        except Exception as err:  # network trouble: report it, keep going
            print(f"  ??  {title}: {err}")
            broken.append((title, url, "unreachable"))
            continue

        if gone or status >= 400:
            print(f"  404 {title}: {url}")
            broken.append((title, url, f"HTTP {status}"))
        else:
            print(f"  ok  {title}")

    print()
    if broken:
        print(f"{len(broken)} broken link(s):")
        for title, url, why in broken:
            print(f"  - {title} ({why}): {url}")
        print("\nRe-resolve these through the Poetry Foundation search index.")
        return 1
    print("All poem links resolve.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
