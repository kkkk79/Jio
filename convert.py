import sys
import json
import uuid
import time
import requests

DEFAULT_PROBE_LANG = "HIN"   # pehla request is lang pe (list nikalne ke liye)
REQUEST_DELAY      = 0.8     # seconds between requests
DAI_URL_TEMPLATE   = "https://dai.google.com/ssai/event/{key}/master.m3u8"

# ==============================
# RANDOM DEVICE ID
# ==============================
def gen_device_id() -> str:
    return f"{uuid.uuid4().hex}-{int(time.time() * 1000)}"

# ==============================
# CLI ARGS
# ==============================
def parse_args():
    if len(sys.argv) < 2:
        print("Usage: python sonyliv.py <ASSET_ID> [PROBE_LANG]")
        print("Example: python sonyliv.py 1090550278")
        print("         python sonyliv.py 1090550278 HIN")
        sys.exit(1)
    asset_id = sys.argv[1].strip()
    if not asset_id.isdigit():
        print(f"[!] ASSET_ID must be numeric. Got: {asset_id!r}")
        sys.exit(1)
    probe = sys.argv[2].strip().upper() if len(sys.argv) >= 3 else DEFAULT_PROBE_LANG
    return asset_id, probe

# ==============================
# REQUEST BUILDERS
# ==============================
def build_headers(device_id: str) -> dict:
    """Safari 17 on macOS — no sec-ch-ua / no td_client_hints."""
    return {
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
        "sec-fetch-site": "same-site",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "device_id": device_id,
        "advertiserid": device_id,
        "app_version": "3.8.14",
        "x-via-device": "true",
        "content-type": "application/json",
    }


def build_query(asset_id: str, audio: str, device_id: str) -> dict:
    """GET query params — replaces the old JSON body."""
    return {
        "audio": audio,
        "deviceId": device_id,
        "assetId": asset_id,
        "platform": "web",
    }


def build_body(asset_id: str, device_id: str) -> dict:
    """Fallback POST body (only used if GET fails)."""
    return {
        "adsParams": {
            "Idtype": "uuid", "rdid": device_id, "Is_lat": "0",
            "appV": "3.8.14", "VID": asset_id, "spty": "guest",
            "preroll": False, "ppid": device_id,
        },
        "gId": "", "hasLAURLEnabled": True, "platform": "web",
        "deviceId": device_id, "actionType": "play",
        "browser": "safari", "assetId": int(asset_id), "os": "macos",
    }


def call_api(asset_id: str, audio: str, device_id: str, save_path: str = None):
    # NEW URL: WEB platform, MH region
    url = (
        f"https://apiv2.sonyliv.com/AGL/5.0/A/ENG/WEB/IN/MH/CONTENT/"
        f"VIDEOURL/VOD/{asset_id}/freepreview"
    )
    headers = build_headers(device_id)
    params  = build_query(asset_id, audio, device_id)

    # ---------- PRIMARY: GET ----------
    try:
        r = requests.get(url, headers=headers, params=params, timeout=60)
    except Exception as e:
        print(f"    [!] Network error (GET): {e}")
        return None

    # ---------- FALLBACK: POST ----------
    if r.status_code != 200:
        print(f"    [!] GET returned {r.status_code}, retrying as POST ...")
        try:
            body = json.dumps(build_body(asset_id, device_id), separators=(",", ":"))
            h2 = dict(headers)
            h2["content-length"] = str(len(body))
            r = requests.post(url, headers=h2,
                              params={"audio": audio},
                              data=body, timeout=60)
        except Exception as e:
            print(f"    [!] Network error (POST): {e}")
            return None

    if save_path:
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(r.text)

    try:
        return r.json()
    except Exception:
        return None

# ==============================
# URL BUILDERS
# ==============================
def dai_url(dai_key: str) -> str:
    return DAI_URL_TEMPLATE.format(key=dai_key) if dai_key else ""

# ==============================
# MAIN
# ==============================
def main():
    asset_id, probe_lang = parse_args()
    device_id = gen_device_id()

    print(f"[*] Asset ID   : {asset_id}")
    print(f"[*] Device ID  : {device_id}")
    print(f"[*] Probe Lang : {probe_lang}\n")

    # ---------- STEP 1: probe request ----------
    print(f"[*] Step 1: probing languages with {probe_lang} ...")
    first = call_api(asset_id, probe_lang, device_id,
                     save_path=f"raw_{asset_id}_{probe_lang}.json")

    if not first or not first.get("resultObj"):
        print("[!] Initial response has no resultObj. Full response:")
        print(json.dumps(first, indent=2)[:1500] if first else "(none)")
        return

    langs_raw = first["resultObj"].get("audioLanguages", [])
    lang_codes = [x.get("audioLanguageName") for x in langs_raw if x.get("audioLanguageName")]

    if not lang_codes:
        print("[!] No audioLanguages found in response.")
        return

    print(f"[*] Found {len(lang_codes)} languages: {lang_codes}\n")

    # ---------- STEP 2: hit each language ----------
    results = {}

    for idx, code in enumerate(lang_codes, 1):
        print(f"[{idx}/{len(lang_codes)}] Requesting {code} ...")

        if code == probe_lang and first.get("resultObj"):
            r = first
        else:
            time.sleep(REQUEST_DELAY)
            r = call_api(asset_id, code, device_id,
                         save_path=f"raw_{asset_id}_{code}.json")

        if not r or not r.get("resultObj"):
            print(f"    [!] No resultObj for {code}")
            results[code] = {"dai_url": "", "dai_asset_key": "", "video_url": ""}
            continue

        obj = r["resultObj"]
        key = obj.get("dai_asset_key", "") or ""
        url = obj.get("videoURL", "") or ""
        d   = dai_url(key)

        results[code] = {
            "dai_asset_key": key,
            "dai_url": d,
            "video_url": url,
        }

        print(f"    DAI URL    : {d if d else '(no dai_asset_key)'}")
        print(f"    Video URL  : {url if url else '(empty)'}")
        print()

    # ---------- STEP 3: summary ----------
    print("=" * 70)
    print("SUMMARY  (per language: 2 URLs)")
    print("=" * 70)
    for code in lang_codes:
        r = results.get(code, {})
        print(f"\n[{code}]")
        print(f"  DAI   : {r.get('dai_url', '') or '-'}")
        print(f"  Video : {r.get('video_url', '') or '-'}")

    print("\n" + "=" * 70)
    print("DAI URLs  (LANG=dai_url)")
    print("=" * 70)
    for code in lang_codes:
        r = results.get(code, {})
        print(f"{code}={r.get('dai_url', '') or ''}")

    with open(f"summary_{asset_id}.json", "w", encoding="utf-8") as f:
        json.dump({
            "asset_id": asset_id,
            "device_id": device_id,
            "languages": lang_codes,
            "results": results,
        }, f, indent=2)
    print(f"\n[+] Saved: summary_{asset_id}.json")


if __name__ == "__main__":
    main()
