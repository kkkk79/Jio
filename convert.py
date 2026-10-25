#!/usr/bin/env python3
"""
SonyLIV Stream URL Fetcher
- contentPartner: sonyliv
- scheme: fairplay / widevine (user choice)
- refrenceId: sonyliv05
- isDrm: false

Sirf login tokens + Match ID (pid) se stream URL nikalta hai.
"""

import json
import requests

# ─── AAPKE LOGIN TOKENS (yahan paste karein) ───────────────────────────────
HZ      = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJwaG9uZU51bWJlciI6Ijk3Mjg2MzM4NzYiLCJPVFRTTVNJRCI6IjE0NDcxMjEwOSIsImNvdW50cnlDb2RlIjo5MSwiaWF0IjoxNzkwODQ0NDkyLCJleHAiOjE4MjIzODA0OTJ9.RbQ_4heMHl9ASo4ukGjMd1erwoK7ORtXgX_orimyAlY"
UDID    = "Android_c4121762026e4fa4a11f1291ae49898f_144712109"
USER_ID = "15230732"

# ─── CONFIG ─────────────────────────────────────────────────────────────────
STREAM_API = "https://vzy-sso.dish.watcho.com/v1/stream"
API_KEY    = "xHQ3Gdzbqp57D6Smu1a1fnJwEfo190H5oHTUHy43"

# Static params — scheme, pid, userId, deviceId baad me inject hote hain
STREAM_PARAMS_BASE = {
    "contentPartner": "sonyliv",     # ← changed
    "deviceType":     "android",
    "isDrm":          "false",       # ← changed
    "isLinear":       "false",
    "refrenceId":     "sonyliv05",   # ← changed
    "entitlementId":  "",
    # "scheme" yahan nahi — user se poochh ke inject hoga
}


def ask_scheme() -> str:
    """User se DRM scheme choose karwata hai."""
    while True:
        print("\nDRM Scheme chuno:")
        print("  [1] fairplay")
        print("  [2] widevine")
        choice = input("Choice (default 1): ").strip() or "1"

        if choice == "1":
            return "fairplay"
        elif choice == "2":
            return "widevine"
        else:
            print("[!] Galat input — 1 ya 2 daalo.")


def fetch_stream_url(pid: str, scheme: str) -> str | None:
    """Match ID (pid) + scheme se master m3u8 stream URL nikalta hai."""
    params = {
        **STREAM_PARAMS_BASE,
        "scheme":   scheme,
        "pid":      str(pid),
        "userId":   USER_ID,
        "deviceId": UDID,
    }
    headers = {
        "x-api-key":     API_KEY,
        "authorization": HZ,
    }

    try:
        resp = requests.get(STREAM_API, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as e:
        print(f"[❌] Network/HTTP error: {e}")
        return None
    except ValueError:
        print("[❌] Response JSON parse nahi hua.")
        return None

    try:
        return data["streams"]["streamData"]["stream_url"]
    except (KeyError, TypeError):
        print("[❌] Response mein stream_url nahi mila. Raw response:")
        print(json.dumps(data, indent=2))
        return None


def main():
    print("=" * 60)
    print("  SonyLIV Stream URL Fetcher")
    print("  contentPartner=sonyliv | refrenceId=sonyliv05 | isDrm=false")
    print("=" * 60)

    pid = input("\nMatch ID (pid) daalo: ").strip()
    if not pid:
        print("[!] PID khali hai — exit.")
        return

    scheme = ask_scheme()

    print(f"\n[⏳] Fetching (pid={pid}, scheme={scheme})...")
    url = fetch_stream_url(pid, scheme)

    if url:
        print(f"\n[✅] Stream URL:\n{url}\n")
    else:
        print("\n[!] Stream URL nahi mila.")


if __name__ == "__main__":
    main()
