#!/usr/bin/env python3
"""
FanCode Stream URL Fetcher
Sirf login tokens aur Match ID (pid) se stream URL nikalta hai.
"""

import json
import requests

# ─── AAPKE LOGIN TOKENS (yahan paste karein) ───────────────────────────────
HZ      = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJwaG9uZU51bWJlciI6Ijk3Mjg2MzM4NzYiLCJPVFRTTVNJRCI6IjE0NDcxMjEwOSIsImNvdW50cnlDb2RlIjo5MSwiaWF0IjoxNzkwODQ0NDkyLCJleHAiOjE4MjIzODA0OTJ9.RbQ_4heMHl9ASo4ukGjMd1erwoK7ORtXgX_orimyAlY"
UDID    = "Android_c4121762026e4fa4a11f1291ae49898f_144712109"
USER_ID = "15230732"

# ─── CONFIG (purane script se) ──────────────────────────────────────────────
STREAM_API = "https://vzy-sso.dish.watcho.com/v1/stream"
API_KEY    = "xHQ3Gdzbqp57D6Smu1a1fnJwEfo190H5oHTUHy43"

STREAM_PARAMS_BASE = {
    "contentPartner": "fancode",
    "scheme":         "fairplay",
    "deviceType":     "android",
    "isDrm":          "true",
    "isLinear":       "false",
    "refrenceId":     "fancode04",
    "entitlementId":  "",
}

def fetch_stream_url(pid: str) -> str | None:
    """Match ID (pid) se master m3u8 stream URL nikalta hai."""
    params = {
        **STREAM_PARAMS_BASE,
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
        stream_url = data["streams"]["streamData"]["stream_url"]
        return stream_url
    except (KeyError, TypeError):
        print("[❌] Response mein stream_url nahi mila. Raw response:")
        print(json.dumps(data, indent=2))
        return None


def main():
    pid = input("Match ID (pid) daalo: ").strip()
    if not pid:
        print("[!] PID khali hai — exit.")
        return

    print(f"[⏳] Stream URL fetch ho raha hai (pid={pid})...")
    url = fetch_stream_url(pid)

    if url:
        print(f"\n[✅] Stream URL:\n{url}\n")
    else:
        print("\n[!] Stream URL nahi mila.")


if __name__ == "__main__":
    main()
