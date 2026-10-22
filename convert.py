import asyncio
import httpx
import json
import base64
import re
import os

# ─── OPPO device profile ──────────────────────────────────────────────────────

DEVICE_ID     = "5d4ea872-7d2b-40b4-9835-cc2d5cfd37c3"
DEVICE_NAME   = "OP4F11L1"
DEVICE_MODEL  = "CPH2223"
DEVICE_MFR    = "OPPO"
DEVICE_BRAND  = "OPPO"
DEVICE_OS     = "13"
APP_DEVICE_ID = "6a113481-f524-4f58-a5e4-50ea5749b435"
M3U_FILE      = "zee.m3u"

# ─── DD Token ─────────────────────────────────────────────────────────────────

dd_payload = {
    "schema_version": "1",
    "os_name": "Android OS",
    "os_version": DEVICE_OS,
    "platform_name": "android",
    "platform_version": "33",
    "device_name": f"{DEVICE_MFR}{DEVICE_MODEL}",
    "app_device_id": APP_DEVICE_ID,
    "app_name": "android_app",
    "app_version": "39.61.0",
    "player_capabilities": {
        "audio_channel": ["STEREO"],
        "video_codec": ["H264"],
        "container": ["FMP4", "MATROSKA", "TS", "WEBM"],
        "package": ["DASH", "HLS", "MSS"],
        "resolution": ["SD", "HD", "FHD"],
        "dynamic_range": ["SDR"]
    },
    "security_capabilities": {
        "encryption": ["WIDEVINE_AES_CBCS", "WIDEVINE_AES_CTR"],
        "widevine_security_level": ["L1"],
        "hdcp_version": ["HDCP-2.3"]
    }
}

DD_TOKEN = base64.b64encode(
    json.dumps(dd_payload, separators=(",", ":")).encode()
).decode()

ESK_RAW = f"{DEVICE_ID}__HOBNPuy7H3T5meJJAfyLkJlHaX2dXeEB__1790933073"
ESK     = base64.b64encode(ESK_RAW.encode()).decode()

# ─── Shared headers ───────────────────────────────────────────────────────────

DEVICE_HEADERS = {
    "app-name": "ZEE5",
    "app-version": "39.61.0",
    "app-version-code": "204312616",
    "app-build-type": "release",
    "app-signature-sha1": "22:3C:73:66:3F:2C:8C:78:E9:49:BD:47:3B:B2:52:C0:5D:9A:29:17",
    "app-identifier": "com.graymatrix.did",
    "device-name": DEVICE_NAME,
    "device-model": DEVICE_MODEL,
    "device-manufacturer": DEVICE_MFR,
    "device-brand": DEVICE_BRAND,
    "device-os-version": DEVICE_OS,
    "device-platform": "android_mobile",
    "device-rooted": "false",
    "device-identifier": DEVICE_ID,
    "x-z5-appplatform": "mobile_android",
    "x-z5-appversion": "39.61.0",
    "g_id": "754f0e8e-b476-456f-99dc-255afcfd5ade",
    "accept-encoding": "gzip",
}

USER_AGENT = f"Dalvik/2.1.0 (Linux; U; Android {DEVICE_OS}; {DEVICE_MODEL} Build/TP1A.220905.001)"

# ─── Pretty print helpers ─────────────────────────────────────────────────────

def dump_json(label: str, data, max_len: int = 100000):
    """Pretty-print any JSON-serializable object with a label."""
    print(f"\n{'═'*60}")
    print(f"  {label}")
    print(f"{'═'*60}")
    try:
        text = json.dumps(data, indent=2, ensure_ascii=False)
        if len(text) > max_len:
            print(text[:max_len])
            print(f"\n... [truncated, total {len(text)} chars]")
        else:
            print(text)
    except Exception:
        print(repr(data))
    print(f"{'═'*60}\n")


def dump_text(label: str, text: str, max_len: int = 5000):
    print(f"\n{'═'*60}")
    print(f"  {label}")
    print(f"{'═'*60}")
    print(text[:max_len] if len(text) > max_len else text)
    print(f"{'═'*60}\n")

# ─── URL path → content type map ──────────────────────────────────────────────

URL_PATH_TYPE_MAP = {
    "channels":  "Live Channel",
    "movies":    "Movie",
    "tvshows":   "TV Show",
    "episode":   "Episode",
    "kids":      "Kids Content",
    "music":     "Music Video",
    "originals": "ZEE5 Original",
    "sports":    "Sports",
    "webseries": "Web Series",
}

CHANNEL_TYPES = {"Live Channel"}

# ─── Extract content ID + type ────────────────────────────────────────────────

def extract_content_id(user_input: str) -> tuple[str, str]:
    user_input = user_input.strip()

    if re.match(r'^\d+-\d+-[\w]+$', user_input):
        parts = user_input.split('-')
        if len(parts) >= 2 and parts[1] in ('6', '9'):
            return user_input, "Live Channel"
        return user_input, "Content"

    try:
        parts        = user_input.rstrip('/').split('/')
        content_id   = parts[-1].split('?')[0].split('#')[0]
        path_seg     = parts[3].lower() if len(parts) > 3 else ""
        content_type = URL_PATH_TYPE_MAP.get(path_seg, "Content")
        return content_id, content_type
    except (IndexError, AttributeError):
        return user_input.strip(), "Content"

# ─── Auth (with full response dumps) ──────────────────────────────────────────

async def authenticate(client):
    # Step 1 — appconfig
    print("\n[AUTH 1/3] GET https://launchapi.zee5.com/appconfig")
    r1 = await client.get(
        "https://launchapi.zee5.com/appconfig",
        params={
            "country": "IN", "state": "PB",
            "platform_name": "android_app",
            "lang": "en", "version": "1"
        },
        headers={
            **DEVICE_HEADERS,
            "host": "launchapi.zee5.com",
            "user-agent": "okhttp/5.3.2"
        }
    )
    print(f"[AUTH 1/3] status={r1.status_code}")
    r1.raise_for_status()
    appconfig_json = r1.json()
    dump_json("AUTH 1/3 RESPONSE — launchapi/appconfig", appconfig_json)
    platform_token = appconfig_json["platform_token"]["token"]
    print(f"[AUTH 1/3] platform_token = {platform_token[:40]}...")

    # Step 2 — useraction
    print("\n[AUTH 2/3] POST https://useraction.zee5.com/user/")
    r2 = await client.post(
        "https://useraction.zee5.com/user/",
        headers={
            **DEVICE_HEADERS,
            "host": "useraction.zee5.com",
            "content-type": "application/json; charset=UTF-8",
            "authorization": f"Bearer {platform_token}",
            "user-agent": "okhttp/5.3.2",
        },
        json={"user": {"apikey": "6BAE650FFC9A3CAA61CE54D", "aid": DEVICE_ID}}
    )
    print(f"[AUTH 2/3] status={r2.status_code}")
    r2.raise_for_status()
    useraction_json = r2.json()
    dump_json("AUTH 2/3 RESPONSE — useraction/user", useraction_json)
    guest_token = useraction_json["guest_user"]
    print(f"[AUTH 2/3] guest_token = {guest_token[:40]}...")

    # Step 3 — guestUserRegistration
    print("\n[AUTH 3/3] POST https://auth.zee5.com/v1/user/guestUserRegistration")
    r3 = await client.post(
        "https://auth.zee5.com/v1/user/guestUserRegistration",
        headers={
            **DEVICE_HEADERS,
            "host": "auth.zee5.com",
            "x-access-token": platform_token,
            "x-dd-token": DD_TOKEN,
            "x-z5-guest-token": guest_token,
            "device_id": DEVICE_ID,
            "esk": ESK,
            "content-type": "application/json; charset=utf-8",
            "user-agent": "okhttp/5.3.2",
        },
        json={"guestToken": guest_token}
    )
    print(f"[AUTH 3/3] status={r3.status_code}")
    try:
        reg_json = r3.json()
        dump_json("AUTH 3/3 RESPONSE — guestUserRegistration", reg_json)
    except Exception:
        dump_text("AUTH 3/3 RESPONSE (raw text)", r3.text)
    r3.raise_for_status()

    return platform_token, guest_token

# ─── Core playback fetch (full response dump) ─────────────────────────────────

async def get_playback(client, platform_token, guest_token, content_id,
                       content_type="Content",
                       verbose: bool = True,
                       dump_max_len: int = 100_000):
    id_param = "channel_id" if content_type in CHANNEL_TYPES else "content_id"

    params = {
        id_param:                     content_id,
        "device_id":                  DEVICE_ID,
        "ppid":                       guest_token,
        "brand":                      DEVICE_BRAND,
        "model":                      DEVICE_MODEL,
        "check_parental_control":     "false",
        "platform_name":              "android_mobile",
        "country":                    "IN",
        "translation":                "en",
        "user_language":              "hi%2Cen%2Cpa",
        "is_latest":                  "0",
        "is_marketing":               "0",
        "state":                      "PB",
        "app_version":                "39.61.0",
        "version":                    "15",
        "dl":                         "false",
        "is_kids_profile":            "false",
        "preferred_ranked_languages": "hi"
    }

    req_headers = {
        **DEVICE_HEADERS,
        "host":             "spapi.zee5.com",
        "accept":           "application/json",
        "content-type":     "application/json",
        "x-access-token":   platform_token,
        "x-z5-guest-token": guest_token,
        "user-agent":       USER_AGENT,
    }

    req_body = {
        "x-access-token":   platform_token,
        "x-dd-token":       DD_TOKEN,
        "X-Z5-Guest-Token": guest_token
    }

    print(f"\n[PLAYBACK] POST https://spapi.zee5.com/singlePlayback/v2/getDetails/secure")
    print(f"[PLAYBACK] param: {id_param}={content_id}")

    r = await client.post(
        "https://spapi.zee5.com/singlePlayback/v2/getDetails/secure",
        params=params,
        headers=req_headers,
        json=req_body
    )
    print(f"[PLAYBACK] status={r.status_code}")

    # ── Response dump (JSON ya raw) ──
    if verbose:
        try:
            data = r.json()
            dump_json(
                "PLAYBACK RESPONSE — singlePlayback/getDetails/secure",
                data,
                max_len=dump_max_len
            )
        except Exception:
            dump_text(
                "PLAYBACK RESPONSE (raw text)",
                r.text,
                max_len=dump_max_len
            )
            r.raise_for_status()
            raise
    else:
        data = r.json()

    r.raise_for_status()
    return data

# ─── Print summary (short) ────────────────────────────────────────────────────

def print_summary(data, content_type="Content"):
    asset  = data.get("assetDetails", {})
    key_os = data.get("keyOsDetails", {})
    vid    = asset.get("video_url", {})

    hls = key_os.get("hls_token") or vid.get("m3u8") or "N/A"
    mpd = vid.get("mpd") or "N/A"
    nl  = key_os.get("nl") or "N/A"

    print(f"\n{'─'*40}")
    print(f"Type        : {content_type}")
    print(f"Title       : {asset.get('title', 'N/A')}")
    print(f"Content ID  : {asset.get('id', 'N/A')}")
    print(f"DRM         : {'Yes' if asset.get('is_drm') else 'No'}")
    print(f"DRM Key ID  : {asset.get('drm_key_id', 'N/A')}")
    print(f"Age Rating  : {asset.get('age_rating', 'N/A')}")
    print(f"Duration    : {asset.get('duration', 'N/A')} sec")
    print(f"Language    : {asset.get('languages', 'N/A')}")
    print(f"{'─'*40}")
    print(f"HLS URL     : {hls}")
    print(f"MPD URL     : {mpd}")
    print(f"NL Token    : {nl}")
    print(f"License TTL : {key_os.get('licenseDuration', 'N/A')} sec")
    print(f"Playback TTL: {key_os.get('playbackDuration', 'N/A')} sec")
    print(f"{'─'*40}")

# ─── Function 1: M3U refresh ──────────────────────────────────────────────────

async def refresh_m3u(client, platform_token, guest_token):
    if not os.path.exists(M3U_FILE):
        print(f"ERR: {M3U_FILE} nahi mila.")
        return

    with open(M3U_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(
        r'#EXTINF:[^\n]+tvg-id="([^"]+)"[^\n]*\n'
        r'(?:#EXTVLCOPT:[^\n]+\n)?'
        r'([^\n]+)',
        re.MULTILINE
    )

    matches = [(m.group(1), m.group(2).strip()) for m in pattern.finditer(content)]
    sem = asyncio.Semaphore(10)

    async def fetch_one(tvg_id, old_url):
        async with sem:
            try:
                parts = tvg_id.split('-')
                ctype = "Live Channel" if (len(parts) >= 2 and parts[1] in ('6', '9')) else "Content"
                data    = await get_playback(
                    client, platform_token, guest_token,
                    tvg_id, ctype,
                    verbose=False             # M3U refresh ke waqt full dump skip
                )
                key_os  = data.get("keyOsDetails", {})
                vid     = data.get("assetDetails", {}).get("video_url", {})
                new_url = key_os.get("hls_token") or vid.get("m3u8") or ""
                if new_url:
                    print(f"OK   {tvg_id}")
                    return old_url, new_url
                print(f"SKIP {tvg_id}: URL nahi mili")
                return None
            except Exception as e:
                print(f"ERR  {tvg_id}: {e}")
                return None

    results = await asyncio.gather(*[fetch_one(tid, url) for tid, url in matches])

    updated = content
    for r in results:
        if r:
            old_url, new_url = r
            updated = updated.replace(old_url, new_url)

    out_path = os.path.splitext(M3U_FILE)[0] + "_updated.m3u"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(updated)
    print(f"\nSaved: {out_path}")

# ─── Function 2: Universal fetch ──────────────────────────────────────────────

async def fetch_universal(client, platform_token, guest_token, user_input):
    content_id, content_type = extract_content_id(user_input)

    if not content_id:
        print("ERR: ID nikaal nahi paya.")
        return

    print(f"Content ID  : {content_id}")
    print(f"Detected    : {content_type}")
    print(f"Param used  : {'channel_id' if content_type in CHANNEL_TYPES else 'content_id'}")

    try:
        data = await get_playback(
            client, platform_token, guest_token,
            content_id, content_type,
            verbose=True,
            dump_max_len=10_000_000       # ← full response, effectively no truncation
        )

        # Extra safety: guarantee full JSON print even if dump_json hit its cap
        full_text = json.dumps(data, indent=2, ensure_ascii=False)
        print(f"\n[PLAYBACK] Full response size: {len(full_text):,} chars")

        print_summary(data, content_type)

        save = input("Response JSON save karo? (y/n): ").strip().lower()
        if save == "y":
            out_file = f"{content_id}_response.json"
            with open(out_file, "w", encoding="utf-8") as f:
                f.write(full_text)
            print(f"Saved → {out_file}")
        else:
            print("Save nahi kiya.")

    except httpx.HTTPStatusError as e:
        print(f"HTTP {e.response.status_code}: {e.response.text[:500]}")
    except Exception as e:
        print(f"ERR: {e}")

# ─── Main ─────────────────────────────────────────────────────────────────────

async def main():
    print("=" * 40)
    print("       ZEE5 Stream Tool")
    print("=" * 40)
    print("1. Channels refresh  (zee.m3u update)")
    print("2. Stream nikalo     (URL ya ID)")
    print("=" * 40)

    choice = input("Option choose karo (1/2): ").strip()

    async with httpx.AsyncClient(http2=True, timeout=30.0) as client:
        print("\nAuthenticating...")
        try:
            platform_token, guest_token = await authenticate(client)
            print("Auth OK\n")
        except Exception as e:
            print(f"Auth failed: {e}")
            return

        if choice == "1":
            await refresh_m3u(client, platform_token, guest_token)
        elif choice == "2":
            print("ZEE5 URL ya Content ID daalo:")
            print("  https://www.zee5.com/movies/details/simmba/0-0-35166")
            print("  https://www.zee5.com/channels/details/zee-zest-hd/0-9-348")
            print("  https://www.zee5.com/tvshows/details/kundali-bhagya/2-0-1234")
            print("  0-9-348  (direct ID bhi chalta hai)")
            user_input = input("\nInput: ").strip()
            await fetch_universal(client, platform_token, guest_token, user_input)
        else:
            print("Invalid option.")

if __name__ == "__main__":
    asyncio.run(main())
