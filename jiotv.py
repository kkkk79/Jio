#!/usr/bin/env python3
"""
ZEE5 Premium Playback Fetcher (CTV DD Token)
- Loads session.json (premium tokens from OTP login)
- Uses CTV Android DD token (L1, UHD, Dolby Vision)
- Input: content ID → full JSON response print

Prerequisites:
    session.json must exist (run original script with --login first)
    if expired: run original script with --refresh

⚠️ Educational only — no DRM key extraction, no CDM
"""

import sys
import json
import time
from pathlib import Path
import requests
import urllib3

urllib3.disable_warnings()

PLAYBACK_URL = "https://spapi.zee5.com/singlePlayback/v2/getDetails/secure"
SESSION_FILE = Path(__file__).resolve().parent / "session.json"

# ═══ CTV Android DD token (L1, UHD, Dolby Vision, Android TV) ═══
CTV_DD_TOKEN = (
    "eyJvc19uYW1lIjoiQW5kcm9pZCIsIm9zX3ZlcnNpb24iOiIxNyIsInBsYXRmb3JtX25hbWUiOiJHb29nbGUiLCJwbGF0"
    "Zm9ybV92ZXJzaW9uIjoiMzciLCJkZXZpY2VfbmFtZSI6InNka19ncGhvbmUxNmtfeDg2XzY0IiwiZGV2aWNlX3R5cGUi"
    "OiJ0diIsImFwcF9uYW1lIjoiY3R2X2FuZHJvaWQiLCJhcHBfdmVyc2lvbiI6IjUuNzguOCIsInBsYXllcl9jYXBhYmls"
    "aXRpZXMiOnsiYXVkaW9fY2hhbm5lbCI6WyJET0xCWV9BVE1PUyIsIkRPSkJZX0RJR0lUQUxfUExVUyIsIkFBQyIsIlNU"
    "RVJFTyJdLCJ2aWRlb19jb2RlYyI6WyJIRVZDIiwiQVZDIiwiSDI2NCIsIlZQOSJdLCJyZXNvbHV0aW9uIjpbIkhEIiwi"
    "RkhEIiwiVUhEIl0sImR5bmFtaWNfcmFuZ2UiOlsiU0RSIiwiSERSMTAiLCJEb2xieVZpc2lvbiJdfSwic2VjdXJpdHlf"
    "Y2FwYWJpbGl0aWVzIjp7ImVuY3J5cHRpb24iOlsid0lERVZJTkVfQUVTX0NUUiIsIndJREVWSU5FX0FFU19DQkNTIl0s"
    "IndpZGV2aW5lX3NlY3VyaXR5X2xldmVsIjpbIkwxIl0sImhkY3BfdmVyc2lvbiI6WyJIREpQX1YyXzIiXX19"
)

WEB_UA        = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/104.0.0.0 Safari/537.36"
WEB_DEVICE_ID = "8d94eb97-73be-441d-a77b-76d72cc4ee75"
WEB_UID       = "8a3ed4e0-d40e-4ef9-913e-34cf58ac52a4"


def load_session():
    """Load session.json — return dict or None."""
    if not SESSION_FILE.exists():
        print(f"[!] {SESSION_FILE.name} not found in {SESSION_FILE.parent}")
        print("    → Run original script with --login to create it")
        return None
    try:
        data = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[!] session.json parse error: {e}")
        return None

    if not (data.get("x-access-token") and data.get("Authorization")):
        print("[!] session.json missing x-access-token or Authorization")
        return None

    expires_at = data.get("expires_at", 0)
    if expires_at and time.time() >= expires_at:
        remaining = int(time.time() - expires_at)
        print(f"[!] session.json expired {remaining // 60}m ago")
        print("    → Run original script with --refresh to renew")
        return None
    return data


def load_premium_tokens():
    """Convert session.json to tokens dict."""
    session = load_session()
    if not session:
        return None
    return {
        "x_access":      session["x-access-token"],
        "authorization": session["Authorization"],
        "device_id":     session.get("device_id") or WEB_DEVICE_ID,
        "uid":           session.get("uid") or WEB_UID,
        "expires_at":    session.get("expires_at", 0),
    }


def fetch_playback_premium(content_id: str, tokens: dict):
    """Premium playback call — CTV DD token, desktop_web platform."""
    params = {
        "content_id":              content_id,
        "device_id":               WEB_DEVICE_ID,
        "ppid":                    WEB_DEVICE_ID,
        "platform_name":           "desktop_web",
        "translation":             "en",
        "user_language":           "hi",
        "country":                 "IN",
        "state":                   "PB",
        "app_version":             "5.1.4",
        "user_type":               "premium",
        "check_parental_control":  "false",
        "gender":                  "Male",
        "age_group":               "33-44",
        "uid":                     tokens.get("uid") or WEB_UID,
        "version":                 "15",
    }
    headers = {
        "User-Agent":     WEB_UA,
        "Accept":         "application/json",
        "Content-Type":   "application/json",
        "authority":      "spapi.zee5.com",
        "origin":         "https://www.zee5.com",
        "referer":        "https://www.zee5.com/",
        "x-access-token": tokens["x_access"],
        "Authorization":  tokens["authorization"],
        "x-dd-token":     CTV_DD_TOKEN,
    }
    body = {
        "x-access-token": tokens["x_access"],
        "Authorization":  tokens["authorization"],
        "x-dd-token":     CTV_DD_TOKEN,
    }
    return requests.post(
        PLAYBACK_URL, params=params, headers=headers, json=body,
        cookies={"variant": "v2"}, timeout=20, verify=False,
    )


def main():
    print("=" * 58)
    print("  ZEE5 Premium Playback Fetcher".center(58))
    print("=" * 58)
    print("  Auth   : session.json (premium tokens)".center(58))
    print("  DD Tok : CTV Android (L1, UHD, Dolby Vision)".center(58))
    print("  Note   : MPD/movies path only (not live channels)".center(58))
    print("=" * 58 + "\n")

    tokens = load_premium_tokens()
    if not tokens:
        sys.exit(1)

    remaining = int(tokens["expires_at"] - time.time()) if tokens["expires_at"] else -1
    if remaining > 0:
        print(f"[Auth] premium tokens loaded (expires in {remaining // 60}m)\n")
    else:
        print("[Auth] premium tokens loaded\n")

    content_id = input("Content ID (e.g. 0-0-1234567): ").strip()
    if not content_id:
        print("[!] Content ID required.")
        sys.exit(1)

    print(f"\n[*] Playback request: content_id={content_id}")
    r = fetch_playback_premium(content_id, tokens)
    print(f"[←] HTTP {r.status_code}\n")

    if r.status_code != 200:
        print(f"[!] Server error body (first 500 chars):\n{r.text[:500]}\n")

    try:
        print(json.dumps(r.json(), indent=2, ensure_ascii=False))
    except Exception:
        print(r.text[:5000])


if __name__ == "__main__":
    main()
