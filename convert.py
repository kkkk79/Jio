import sys
import json
import uuid
import time
import requests

# ==============================
# RANDOM DEVICE ID GENERATOR
# ==============================
def gen_device_id() -> str:
    hex32 = uuid.uuid4().hex
    ts_ms = str(int(time.time() * 1000))
    return f"{hex32}-{ts_ms}"


# ==============================
# CLI ARGS
# ==============================
def parse_args():
    if len(sys.argv) != 3:
        print("Usage: python sonyliv.py <ASSET_ID> <AUDIO_LANG>")
        print("Example: python sonyliv.py 1090550278 HIN")
        sys.exit(1)

    asset_id = sys.argv[1].strip()
    audio    = sys.argv[2].strip().upper()

    if not asset_id.isdigit():
        print(f"[!] ASSET_ID must be numeric. Got: {asset_id!r}")
        sys.exit(1)

    return asset_id, audio


# ==============================
# MAIN FETCH  (GET + Safari)
# ==============================
def fetch(asset_id: str, audio: str):
    device_id = gen_device_id()
    print(f"[*] Asset ID   : {asset_id}")
    print(f"[*] Audio Lang : {audio}")
    print(f"[*] Device ID  : {device_id}\n")

    # NEW URL: WEB platform, MH region, GET
    url = (
        f"https://apiv2.sonyliv.com/AGL/5.0/A/ENG/WEB/IN/MH/CONTENT/"
        f"VIDEOURL/VOD/{asset_id}/freepreview"
    )

    # GET ke liye params URL me — audio + device identity
    params = {
        "audio": audio,
        "deviceId": device_id,
        "assetId": asset_id,
        "platform": "web",
    }

    # ---------- SAFARI macOS HEADERS ----------
    # Safari sec-ch-ua nahi bhejta, device hints nahi bhejta
    headers = {
        "host": "apiv2.sonyliv.com",
        "accept": "*/*",
        "accept-language": "en-IN,en;q=0.9",
        "accept-encoding": "gzip, deflate, br",
        "user-agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
            "Version/17.0 Safari/605.1.15"
        ),
        "referer": "https://www.sonyliv.com/",
        "origin": "https://www.sonyliv.com",
        "connection": "keep-alive",
        # Safari sec-fetch supports karta hai
        "sec-fetch-site": "same-site",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        # SonyLIV custom app headers (still needed for API auth)
        "device_id": device_id,
        "advertiserid": device_id,
        "app_version": "3.8.14",
        "x-via-device": "true",
        "content-type": "application/json",
    }

    print(f"[*] GET {url}")
    print(f"[*] Params: {params}\n")

    # ---------- GET request ----------
    resp = requests.get(url, headers=headers, params=params, timeout=60)

    print(f"[*] Status: {resp.status_code} {resp.reason}")
    print("-" * 70)

    # Full raw response
    try:
        data = resp.json()
        print(json.dumps(data, indent=2, ensure_ascii=False))
    except Exception:
        print(resp.text)

    # Save
    fname = f"raw_{asset_id}_{audio}.json"
    with open(fname, "w", encoding="utf-8") as f:
        f.write(resp.text)
    print(f"\n[+] Saved: {fname}")

    # Extract URL shortcut
    try:
        result = resp.json().get("resultObj") or {}
        curl = result.get("contentURL") or result.get("contentUrl") or result.get("videoURL")
        if curl:
            print(f"\n[+] CONTENT URL:\n{curl}")
    except Exception:
        pass


# ==============================
# ENTRY
# ==============================
if __name__ == "__main__":
    asset_id, audio = parse_args()
    fetch(asset_id, audio)
