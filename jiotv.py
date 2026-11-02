#!/usr/bin/env python3
"""
ZEE5 Guest Playback Fetcher
- Input: content ID
- Flow: 3-step guest auth → playback API call with macOS DD token
- Output: full JSON response printed

⚠️ EDUCATIONAL USE:
- Free content ke liye kaam karega (MPD URL milega)
- Premium content pe entitlement error aayega (normal — guest hai)
- Ye script koi DRM key extract nahi karti
- Ye script DRM bypass nahi karti
"""

import sys
import json
import base64
import requests
import urllib3

urllib3.disable_warnings()

APPCONFIG_URL  = "https://launchapi.zee5.com/appconfig"
USERACTION_URL = "https://useraction.zee5.com/user/"
GUEST_REG_URL  = "https://auth.zee5.com/v1/user/guestUserRegistration"
PLAYBACK_URL   = "https://spapi.zee5.com/singlePlayback/v2/getDetails/secure"

# ═══ Device constants ═══
DEVICE_ID     = "5d4ea872-7d2b-40b4-9835-cc2d5cfd37c3"
APP_DEVICE_ID = "6a113481-f524-4f58-a5e4-50ea5749b435"

# Android DD token (needed for guest token generation step)
_dd_payload = {
    "schema_version": "1", "os_name": "Android OS", "os_version": "13",
    "platform_name": "android", "platform_version": "33",
    "device_name": "OPPOCH2223", "app_device_id": APP_DEVICE_ID,
    "app_name": "android_app", "app_version": "39.61.0",
    "player_capabilities": {
        "audio_channel": ["STEREO"], "video_codec": ["H264"],
        "container": ["FMP4", "MATROSKA", "TS", "WEBM"],
        "package": ["DASH", "HLS", "MSS"],
        "resolution": ["SD", "HD", "FHD"], "dynamic_range": ["SDR"],
    },
    "security_capabilities": {
        "encryption": ["WIDEVINE_AES_CBCS", "WIDEVINE_AES_CTR"],
        "widevine_security_level": ["L1"], "hdcp_version": ["HDCP-2.3"],
    },
}
ANDROID_DD_TOKEN = base64.b64encode(
    json.dumps(_dd_payload, separators=(",", ":")).encode()
).decode()

ANDROID_DEVICE_HEADERS = {
    "app-name": "ZEE5", "app-version": "39.61.0",
    "app-version-code": "204312616", "app-build-type": "release",
    "app-signature-sha1": "22:3C:73:66:3F:2C:8C:78:E9:49:BD:47:3B:B2:52:C0:5D:9A:29:17",
    "app-identifier": "com.graymatrix.did",
    "device-name": "OP4F11L1", "device-model": "CPH2223",
    "device-manufacturer": "OPPO", "device-brand": "OPPO",
    "device-os-version": "13", "device-platform": "android_mobile",
    "device-rooted": "false", "device-identifier": DEVICE_ID,
    "x-z5-appplatform": "mobile_android", "x-z5-appversion": "39.61.0",
    "g_id": "754f0e8e-b476-456f-99dc-255afcfd5ade",
    "accept-encoding": "gzip",
}

# macOS DD token (for playback — as requested)
MACOS_DD_TOKEN = (
    "eyJzY2hlbWFfdmVyc2lvbiI6IjEiLCJvc19uYW1lIjoiTWFjT1NZIiwib3NfdmVyc2lvbiI6IjEwLjE1LjciLCJwbGF0"
    "Zm9ybV9uYW1lIjoiQ2hyb21lIiwicGxhdGZvcm1fdmVyc2lvbiI6IjEwNCIsImRldmljZV9uYW1lIjoiIiwiYXBwX25h"
    "bWUiOiJ3ZWJfYXBwIiwiYXBwX3ZlcnNpb24iOiIyLjUyLjMxIiwicGxheWVyX2NhcGFiaWxpdGllcyI6eyJhdWRpb19j"
    "aGFubmVsIjpbIlNURVJFTyJdLCJ2aWRlb19jb2RlYyI6WyJIMjY0Il0sImNvbnRhaW5lciI6WyJNUDQiLCJUUyJdLCJw"
    "YWNrYWdlIjpbIkRBU0giLCJITFMiXSwicmVzb2x1dGlvbiI6WyIyNDBwIiwiU0QiLCJIRCIsIkZIRCJdLCJkeW5hbWlj"
    "X3JhbmdlIjpbIlNEUiJdfSwic2VjdXJpdHlfY2FwYWJpbGl0aWVzIjp7ImVuY3J5cHRpb24iOlsiV0lERVZJTkVfQUVT"
    "X0NUUiJdLCJ3aWRldmluZV9zZWN1cml0eV9sZXZlbCI6WyJMMyJdLCJoZGNwX3ZlcnNpb24iOlsiSERDUF9WMSIsIkhE"
    "Q1BfVjIiLCJIRENQX1YyXzEiLCJIRENQX1YyXzIiXX19"
)

WEB_UA        = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/104.0.0.0 Safari/537.36"
WEB_DEVICE_ID = "8d94eb97-73be-441d-a77b-76d72cc4ee75"
WEB_UID       = "8a3ed4e0-d40e-4ef9-913e-34cf58ac52a4"


def generate_guest_tokens():
    """3-step guest auth flow (same as browser)."""
    print("[1/3] appconfig → platform_token")
    r1 = requests.get(
        APPCONFIG_URL,
        params={"country": "IN", "state": "PB", "platform_name": "android_app",
                "lang": "en", "version": "1"},
        headers={**ANDROID_DEVICE_HEADERS, "host": "launchapi.zee5.com",
                 "user-agent": "okhttp/5.3.2"},
        timeout=30, verify=False,
    )
    r1.raise_for_status()
    platform_token = r1.json()["platform_token"]["token"]

    print("[2/3] useraction → guest_token")
    h2 = {**ANDROID_DEVICE_HEADERS, "host": "useraction.zee5.com",
          "content-type": "application/json; charset=UTF-8",
          "authorization": f"Bearer {platform_token}",
          "user-agent": "okhttp/5.3.2"}
    body2 = {"user": {"apikey": "6BAE650FFC9A3CAA61CE54D", "aid": DEVICE_ID}}
    r2 = requests.post(USERACTION_URL, headers=h2, json=body2,
                       timeout=30, verify=False)
    r2.raise_for_status()
    guest_token = r2.json()["guest_user"]

    print("[3/3] guestUserRegistration")
    esk = base64.b64encode(
        f"{DEVICE_ID}__HOBNPuy7H3T5meJJAfyLkJlHaX2dXeEB__1790933073".encode()
    ).decode()
    h3 = {**ANDROID_DEVICE_HEADERS, "host": "auth.zee5.com",
          "x-access-token": platform_token, "x-dd-token": ANDROID_DD_TOKEN,
          "x-z5-guest-token": guest_token, "device_id": DEVICE_ID,
          "esk": esk, "content-type": "application/json; charset=utf-8",
          "user-agent": "okhttp/5.3.2"}
    r3 = requests.post(GUEST_REG_URL, headers=h3,
                       json={"guestToken": guest_token},
                       timeout=30, verify=False)
    r3.raise_for_status()
    print("      ✓ tokens ready\n")
    return platform_token, guest_token


def fetch_playback(content_id, x_access, guest_token):
    """Playback API call — macOS DD token as requested."""
    print(f"[*] Playback request: content_id={content_id}")
    params = {
        "content_id": content_id, "device_id": WEB_DEVICE_ID,
        "ppid": guest_token, "platform_name": "desktop_web",
        "translation": "en", "user_language": "hi",
        "country": "IN", "state": "PB", "app_version": "5.1.4",
        "user_type": "premium", "check_parental_control": "false",
        "gender": "Male", "age_group": "33-44",
        "uid": WEB_UID, "version": "15",
    }
    headers = {
        "User-Agent": WEB_UA, "Accept": "application/json",
        "Content-Type": "application/json",
        "authority": "spapi.zee5.com",
        "origin": "https://www.zee5.com",
        "referer": "https://www.zee5.com/",
        "x-access-token": x_access,
        "X-Z5-Guest-Token": guest_token,
        "x-dd-token": MACOS_DD_TOKEN,
    }
    body = {
        "x-access-token": x_access,
        "x-dd-token": MACOS_DD_TOKEN,
        "X-Z5-Guest-Token": guest_token,
    }
    r = requests.post(PLAYBACK_URL, params=params, headers=headers,
                      json=body, cookies={"variant": "v2"},
                      timeout=20, verify=False)
    return r


def main():
    print("=" * 58)
    print("  ZEE5 Guest Playback Fetcher".center(58))
    print("=" * 58)
    print("  ⚠️  Educational only — no DRM key extraction".center(58))
    print("  ⚠️  Free content works, premium returns errors".center(58))
    print("=" * 58 + "\n")

    content_id = input("Content ID (e.g. 0-0-1234567): ").strip()
    if not content_id:
        print("[!] Content ID required.")
        sys.exit(1)

    try:
        x_access, guest_token = generate_guest_tokens()
    except Exception as e:
        print(f"[!] Token generation failed: {e}")
        sys.exit(1)

    r = fetch_playback(content_id, x_access, guest_token)
    print(f"[←] HTTP {r.status_code}\n")

    try:
        print(json.dumps(r.json(), indent=2, ensure_ascii=False))
    except Exception:
        print(r.text[:5000])


if __name__ == "__main__":
    main()
