#!/usr/bin/env python3
"""
GET /apiv2/channels/subgenre
Fetches sub-genre list from Netplus Live TV API
"""

import sys
import json
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
URL = "http://fwlivetvapp.netplus.co.in:8080/apiv2/channels/subgenre"

AUTH_TOKEN = "auth=L293ENi8GS0P+9V2pa6kvSP6jEe+YUsHFVlSup1OrZ7dxHnXL+cR/DavMIujFLOSf7KYZzlvQUy0yuYNFA3pGQEA/VfSdUOvJAbmCORcME2hw1pwxXcF9pTTsOnOrwYqcrGpzWXk0p23eGJglLFQTQK1TQJQDo02TX4QOH5UwRvO3EpaBVs916u7sDNWMByJ2PbXIgMGeTViBkExIub47Gj8ejvC3TgiaUhxre8UdZDe4klI9b8bvWUG44kpPtsYK46fy2/4rHeTjfqVoXRyzA=="

DEVICE_ID    = "kDetgczjh57u6H8/kbFLWGA1ba8mHvwj2CSGtgNFz8s="
MAC_ADDRESS  = "6C:01:1B:09:BF:13"
DEVICE_BRAND = "AndroidTV"
APP_VERSION  = "2.1"
API_LEVEL    = "28"


def build_headers() -> dict:
    return {
        "auth":            AUTH_TOKEN,
        "User-Agent":      "okhttp/4.9.2",
        "Connection":      "Keep-Alive",
        "Accept-Encoding": "gzip",

        "X-Device-Id":     DEVICE_ID,
        "X-Device-Mac":    MAC_ADDRESS,
        "X-Device-Brand":  DEVICE_BRAND,
        "X-App-Version":   APP_VERSION,
        "X-API-Level":     API_LEVEL,
    }


def main():
    print(f"[*] GET {URL}\n")

    try:
        r = requests.get(URL, headers=build_headers(), timeout=15, verify=False)
    except requests.exceptions.RequestException as e:
        print(f"[!] Request failed: {e}")
        sys.exit(1)

    print(f"[+] HTTP {r.status_code} {r.reason}")
    print(f"[+] Content-Type : {r.headers.get('Content-Type')}")
    print(f"[+] ETag         : {r.headers.get('ETag')}")
    print(f"[+] Length       : {len(r.content)} bytes\n")

    if "application/json" in (r.headers.get("Content-Type") or "").lower():
        try:
            data = r.json()
            print(json.dumps(data, indent=2, ensure_ascii=False))

            # count items
            def count_list(obj):
                if isinstance(obj, list):
                    return len(obj)
                if isinstance(obj, dict):
                    for k in ("subgenres", "subgenre", "sub_genres",
                              "data", "result", "items"):
                        v = obj.get(k)
                        if isinstance(v, list):
                            return len(v)
                return None

            n = count_list(data)
            if n is not None:
                print(f"\n[✓] {n} sub-genres received")
        except Exception as e:
            print(f"[!] JSON parse error: {e}")
            print(r.text)
    else:
        print(r.text)


if __name__ == "__main__":
    main()
