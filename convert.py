#!/usr/bin/env python3
"""
Usage (CMD):
    python stream.py "https://vzy-sso.dish.watcho.com/v1/stream?userId=...&pid=...&...entitlementId=..."
"""

import sys
import gzip
import requests

# ---------------- Fixed Headers ----------------
HEADERS = {
    "host": "vzy-sso.dish.watcho.com",
    "x-api-key": "OtQoJFYdAy8H8fOARcvXS39GtcvjCfEF8ZGJujRw",
    "authorization": (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
        "eyJwaG9uZU51bWJlciI6Ijk0MTc0MDQ1MzAiLCJPVFRTTVNJRCI6IjY2NzU1MjIyIiwi"
        "Y291bnRyeUNvZGUiOjkxLCJpYXQiOjE3OTI4OTI3NjksImV4cCI6MTgyNDQyODc2OX0."
        "gz-ldf4InhfQ-Kos3RfW-T-I_3Bu4abrqY5zRq4QqfU"
    ),
    "accept-encoding": "gzip",
    "user-agent": "okhttp/4.12.0",
}


def fetch(url: str):
    print(f"\n[→] GET {url}\n")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30, stream=True)
    except requests.exceptions.RequestException as e:
        print(f"[✗] Request failed: {e}")
        sys.exit(1)

    print(f"[i] Status : {resp.status_code} {resp.reason}")
    print(f"[i] Content-Type : {resp.headers.get('content-type', 'N/A')}")
    print(f"[i] Content-Length: {resp.headers.get('content-length', 'N/A')}")
    print("-" * 60)

    # gzip manually decode (kuch servers requests ke auto-decompress ko bypass karte hain)
    raw = resp.content
    if resp.headers.get("content-encoding", "").lower() == "gzip":
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass  # already decompressed

    # Agar JSON lage to pretty print
    ctype = resp.headers.get("content-type", "")
    if "json" in ctype:
        try:
            import json
            print(json.dumps(json.loads(raw), indent=2, ensure_ascii=False))
        except Exception:
            print(raw.decode("utf-8", errors="replace"))
    else:
        text = raw.decode("utf-8", errors="replace")
        # Very long lines ko truncate mat karo — poora output dikhao
        print(text)


def main():
    if len(sys.argv) < 2:
        # Argument na ho to interactive input
        print("Usage: python stream.py \"<URL>\"")
        url = input("\nYa abhi URL paste karein: ").strip()
        if not url:
            print("[✗] URL empty hai.")
            sys.exit(1)
    else:
        url = sys.argv[1].strip()

    # Quotes strip (agar user double quotes ke saath paste kare)
    if url.startswith(('"', "'")) and url.endswith(('"', "'")):
        url = url[1:-1]

    fetch(url)


if __name__ == "__main__":
    main()
