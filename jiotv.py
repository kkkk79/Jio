#!/usr/bin/env python3
"""
zee5_playback.py — सिर्फ playback response print करने के लिए

Usage:
    python zee5_playback.py <url_or_content_id> [--range DV|HDR10|SDR] [--show SHOW_ID]
    python zee5_playback.py "https://www.zee5.com/movies/details/.../0-0-xxxxx"
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import re
import sys
import time

import httpx

# ══════════════════════════════════════════════════════════════════════════
#  SESSION (आपके tokens inline — चाहें तो file से भी load कर सकते हैं)
# ══════════════════════════════════════════════════════════════════════════

SESSION = {
    "access_token": "eyJraWQiOiJkZjViZjBjOC02YTAxLTQ0MWEtOGY2MS0yMDllMjE2MGU4MTUiLCJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJzdWIiOiI3QTlENjI4My1BN0VGLTQ2RjMtQTRCNy0yRDVGOTcxQTQzQ0UiLCJkZXZpY2VfaWQiOiI5OTYxOGE0My0wY2JkLTQ5YjMtYjk1NC1hYTFhNGVhODIzN2YiLCJhbXIiOlsiZGVsZWdhdGlvbiJdLCJ0YXJnZXRlZF9pZCI6dHJ1ZSwiaXNzIjoiaHR0cHM6Ly91c2VyYXBpLnplZTUuY29tIiwidmVyc2lvbiI6MTEsImNsaWVudF9pZCI6InJlZnJlc2hfdG9rZW4iLCJhdWQiOlsidXNlcmFwaSIsInN1YnNjcmlwdGlvbmFwaSIsInByb2ZpbGVhcGkiLCJnYW1lLXBsYXkiXSwidXNlcl90eXBlIjoiUmVnaXN0ZXJlZCIsIm5iZiI6MTc5MzE5NjE5MiwidXNlcl9pZCI6IjdhOWQ2MjgzLWE3ZWYtNDZmMy1hNGI3LTJkNWY5NzFhNDNjZSIsInNjb3BlIjpbInVzZXJhcGkiLCJzdWJzY3JpcHRpb25hcGkiLCJwcm9maWxlYXBpIl0sInNlc3Npb25fdHlwZSI6IkdFTkVSQUwiLCJleHAiOjE3OTM1NDE3OTIsImlhdCI6MTc5MzE5NjE5MiwidGVuYW50IjoiemVlNSIsImp0aSI6ImFiODMyYzQ4LWUyZDgtNGM3NS04MzQzLTk3ZWQ2ZWJkNWYwMyJ9.ZsIkZGT3MHEu5JYeKK0MKmPwVrXNskgQi6srklxCeMtiXmzmE_LtA3VQvb10kx4QNCMC4g13gh6uN3N1hEAEh__iL4R_jVLftX7S54M2eADbrJC_GtHu1m5gUiyDwLV34nAviX7CHSP6Rq7HKR10-ensup0GKOChcSL_A8Vce31-fpV1cc4-mByJDA21q1nZxekjr9TJR1VDfrxfZI-kTEap7as_x8ZcrrsLkExdYjGOX8dexBLaCpgaaBzrfy1i-AtH36Bu9-4pUgV-hx0J8cPF1e3gTDCtzG-bZjquL0bVWndUAc0cac-3t03WdKeRgtDT1zoN13LHXxwskDc1RQ",
    "refresh_token": "c550507215f072495f31c9e637e9b9d7e62fa55c4e6d13003a2a1784b5cf2dc7",
    "uid": "",
    "device_id": "00a70c56-d007-4343-83b1-f0d3ef8abb7f",
    "expires_at": 1793700434.118982,
    "platform_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJwbGF0Zm9ybV9jb2RlIjoiYW5kcm9pZF90dkBhcHBsaWNhdGlvbiIsImlzc3VlZEF0IjoiMjAyNi0xMC0zMFQwOTo0ODozNC4zMzNaIiwicHJvZHVjdF9jb2RlIjoiemVlNUA5NzUiLCJ0dGwiOjg2NDAwMDAwLCJpYXQiOjE3OTMzNTM3MTR9.qGx7-_P3hZ7PrKZPD2TI5BcvaK7w2U-tZz_4RWkSUZg",
}

SPAPI_URL = "https://spapi.zee5.com/singlePlayback/v2/getDetails/secure"


# ══════════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════════

def build_xdd(range_mode: str = "DV") -> str:
    """x-dd-token (device capabilities JSON → base64)"""
    if range_mode == "DV":
        dr = ["SDR", "DolbyVision"]
    elif range_mode == "HDR10":
        dr = ["SDR", "HDR10+", "HDR"]
    else:
        dr = ["SDR"]
    caps = {
        "os_name": "Android", "os_version": "9",
        "platform_name": "ctv_android", "platform_version": "28",
        "device_name": "4K Hisense Android TV", "device_type": "tv",
        "app_name": "ctv_android", "app_version": "5.42.0",
        "player_capabilities": {
            "audio_channel": ["DOLBY_ATMOS"],
            "video_codec": ["HEVC"],
            "resolution": ["UHD"],
            "dynamic_range": dr,
        },
        "security_capabilities": {
            "encryption": ["WIDEVINE_AES_CTR", "WIDEVINE_AES_CBCS"],
            "widevine_security_level": ["L1"],
            "hdcp_version": ["HDCP_V2_2"],
        },
    }
    return base64.b64encode(
        json.dumps(caps, separators=(",", ":")).encode()
    ).decode()


def extract_id(url_or_id: str) -> str:
    if re.match(r"^\d+-\d+-\w+$", url_or_id):
        return url_or_id
    path = url_or_id.rstrip("/").split("?")[0]
    for part in reversed(path.split("/")):
        if re.match(r"^\d+-\d+-\w+$", part):
            return part
    sys.exit(f"[!] Cannot extract content ID from: {url_or_id}")


# ══════════════════════════════════════════════════════════════════════════
#  PLAYBACK CALL
# ══════════════════════════════════════════════════════════════════════════

async def spapi_call(content_id: str, show_id: str = "",
                     range_mode: str = "DV") -> dict:
    pt  = SESSION["platform_token"] or SESSION["access_token"]
    jwt = SESSION["access_token"]
    did = SESSION["device_id"]
    xdd = build_xdd(range_mode)

    params = {
        "content_id": content_id, "show_id": show_id,
        "device_id": did, "session_id": "",
        "check_parental_control": "false", "current_parental_control": "",
        "country": "IN", "platform_name": "ctv_android", "state": "IN",
        "translation": "en", "display_language": "en",
        "user_language": "hi,en", "collection_id": "",
        "app_version": "5.42.0", "gender": "", "age": "",
        "brand": "zee5dl", "model": "zee5dl", "version": "12",
    }
    body = {
        "x-access-token":   pt,
        "Authorization":    f"bearer {jwt}",
        "X-Z5-Guest-Token": "",
        "x-dd-token":       xdd,
    }
    headers = {
        "Authorization":     f"bearer {jwt}",
        "Content-Type":      "application/json; charset=utf-8",
        "X-ACCESS-TOKEN":    pt,
        "X-User-Type":       "premium",
        "X-Z5-AppPlatform":  "Android TV",
        "X-Z5-Appversion":   "5.40.0",
        "profile-id":        "df717b00-4c56-431e-8fa7-3e885a3f47b5",
    }

    async with httpx.AsyncClient(follow_redirects=True, timeout=30.0) as c:
        r = await c.post(SPAPI_URL, params=params, json=body, headers=headers)
        r.raise_for_status()
        return r.json()


# ══════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════

def main():
    ap = argparse.ArgumentParser(description="ZEE5 playback response printer")
    ap.add_argument("url", help="ZEE5 URL or content_id")
    ap.add_argument("--show", default="", help="show_id (episodes ke liye)")
    ap.add_argument("--range", "-r", default="DV",
                    choices=["DV", "HDR10", "HDR", "SDR"],
                    help="Dynamic range (default: DV)")
    ap.add_argument("--raw", action="store_true",
                    help="Only print raw JSON (no pretty summary)")
    args = ap.parse_args()

    content_id = extract_id(args.url)

    print(f"[*] Calling SPAPI for: {content_id}")
    print(f"[*] device_id : {SESSION['device_id']}")
    print(f"[*] range     : {args.range}\n")

    try:
        data = asyncio.run(spapi_call(content_id, show_id=args.show,
                                      range_mode=args.range))
    except httpx.HTTPStatusError as e:
        print(f"[✗] HTTP {e.response.status_code}: {e.response.text[:500]}")
        sys.exit(1)
    except Exception as e:
        print(f"[✗] {e}")
        sys.exit(1)

    # ── Raw JSON ─────────────────────────────────────────────
    print("=" * 70)
    print("RAW RESPONSE")
    print("=" * 70)
    print(json.dumps(data, indent=2, ensure_ascii=False))

    if args.raw:
        return

    # ── Pretty summary ───────────────────────────────────────
    asset  = data.get("assetDetails") or {}
    key_os = data.get("keyOsDetails") or {}
    title  = asset.get("title", "—")
    dur    = asset.get("duration", 0)
    is_drm = bool(asset.get("is_drm", 0))
    mpd    = (asset.get("video_url") or {}).get("mpd", "")
    hls    = (asset.get("video_url") or {}).get("hls", "")

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"  title        : {title}")
    print(f"  content_id   : {content_id}")
    if show_id := args.show:
        print(f"  show_id      : {show_id}")
    print(f"  duration     : {dur // 60}m{dur % 60:02d}s ({dur}s)")
    print(f"  DRM          : {'Widevine L1' if is_drm else 'Clear'}")

    if mpd:
        print(f"  MPD          : {mpd}")
    if hls:
        print(f"  HLS          : {hls}")

    # DRM tokens (license call में चाहिए)
    nl   = key_os.get("nl", "")
    sdrm = key_os.get("sdrm", "")
    if nl or sdrm:
        print("\n  ── DRM tokens ──")
        if nl:
            print(f"  nl           : {nl}")
        if sdrm:
            print(f"  sdrm         : {sdrm}")
        if nl:
            print(f"  license hdr  : customdata = Nagra_{nl}")
            print(f"                 nl         = {nl}")

    # Languages
    al = asset.get("audio_languages") or []
    sl = asset.get("subtitle_languages") or []
    if al:
        print(f"  audio langs  : {', '.join(al)}")
    if sl:
        print(f"  subs langs   : {', '.join(sl)}")

    # License URL hint
    if is_drm and nl:
        print("\n  ── License endpoint ──")
        print("  POST https://spapi.zee5.com/widevine/getLicense")
        print(f"    headers: customdata=Nagra_{nl}, nl={nl}")

    print()


if __name__ == "__main__":
    main()
