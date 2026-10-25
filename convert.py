#!/usr/bin/env python3
"""
sonyliv_live_events.py — SonyLiv live events → Watcho login → Watcho stream
Prints only: (1) server stream_url  (2) Google DAI URL built from adKey
"""

import base64, gzip, json, os, re, time, uuid, zlib, secrets
import requests
import urllib.request as ureq

# ═══════════════════════════════════════════════════════════════════════════
#  WATCHO LOGIN CONFIG
# ═══════════════════════════════════════════════════════════════════════════
GENERATE_URL = "https://sms-prod.dish.watcho.com/v1/generate-otp"
VERIFY_URL   = "https://sms-prod.dish.watcho.com/v1/login"
LOGIN_FILE   = "vzy_login.json"

OTP_API_KEY = "xHQ3Gdzbqp57D6Smu1a1fnJwEfo190H5oHTUHy43"

OTP_HEADERS = {
    "Host":            "sms-prod.dish.watcho.com",
    "x-api-key":       OTP_API_KEY,
    "Content-Type":    "application/json; charset=UTF-8",
    "Accept-Encoding": "gzip",
    "User-Agent":      "okhttp/4.12.0",
}

# ═══════════════════════════════════════════════════════════════════════════
#  WATCHO STREAM CONFIG
# ═══════════════════════════════════════════════════════════════════════════
STREAM_API         = "https://vzy-sso.dish.watcho.com/v1/stream"
STREAM_API_KEY     = "OtQoJFYdAy8H8fOARcvXS39GtcvjCfEF8ZGJujRw"
STREAM_REF_ID      = "sonyliv05"
STREAM_CONTENT     = "sonyliv"
STREAM_ENTITLEMENT = "2404171500310245159"

GOOGLE_DAI_BASE = "https://dai.google.com/ssai/event"

# ═══════════════════════════════════════════════════════════════════════════
#  SONYLIV EVENT CONFIG
# ═══════════════════════════════════════════════════════════════════════════
APIV2  = "https://apiv2.sonyliv.com"
APIV3  = "https://apiv3.sonyliv.com"
ORIGIN = "https://www.sonyliv.com"

APP_VERSION  = "6.12.35"
BUILD_NUMBER = "10491"
UA_ANDROID = ("com.onemainstream.sonyliv.android/8.95 "
              "(Android 7.1.2; en_IN; AFTMM; Build/NS6281 )")

TRAY_SPORTS   = f"{APIV3}/AGL/4.9/R/ENG/WEB/IN/MH/TRAY/EXTCOLLECTION/3937924064"
TRAY_TRENDING = f"{APIV3}/AGL/4.9/R/ENG/WEB/IN/MH/TRAY/EXTCOLLECTION/9014016"
LIVELISTING   = f"{APIV2}/AGL/1.4/R/ENG/WEB/IN/MH/LIVE/LIVELISTING"

NON_LIVE_RE = re.compile(
    r"(highlights?|interview|preview|recap|top\s*moments?|best\s*of|"
    r"press\s*conference|magazine|promo|trailer|shorts?|"
    r"taarak|mehta|crime\s*patrol|kbc|kaun\s*banega|"
    r"episode|web\s*series|"
    r"it\'?s\s*always|privilege\s*to\s*play)",
    re.I,
)
SPORT_KW = {
    "cricket", "football", "soccer", "tennis", "hockey", "kabaddi",
    "wrestling", "wwe", "basketball", "golf", "athletics", "sport",
    "badminton", "boxing", "racing", "formula", "ipl", "icc", "t20",
    "test match", "odi", "world cup", "rugby", "volleyball",
    "masters", "league", "cup", "vs", "v/s",
}


# ═══════════════════════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════════════════════
def _decode(data: bytes) -> str:
    try:
        return gzip.decompress(data).decode("utf-8", errors="replace")
    except Exception:
        try:
            return zlib.decompress(data, -15).decode("utf-8", errors="replace")
        except Exception:
            return data.decode("utf-8", errors="replace")


def decode_jwt_payload(token: str) -> dict:
    try:
        parts = token.split(".")
        if len(parts) < 2:
            return {}
        payload = parts[1]
        pad = 4 - len(payload) % 4
        if pad != 4:
            payload += "=" * pad
        return json.loads(base64.urlsafe_b64decode(payload))
    except Exception:
        return {}


# ═══════════════════════════════════════════════════════════════════════════
#  WATCHO LOGIN
# ═══════════════════════════════════════════════════════════════════════════
def _post_json(url: str, body: dict) -> requests.Response:
    payload = json.dumps(body, separators=(",", ":"))
    headers = dict(OTP_HEADERS)
    headers["Content-Length"] = str(len(payload.encode("utf-8")))
    return requests.post(url, headers=headers, data=payload, timeout=15)


def do_watcho_login() -> dict:
    phone     = input("Mobile number (10 digits): ").strip()
    city      = input("City (default Ludhiana): ").strip() or "Ludhiana"
    device_id = "Android_" + uuid.uuid4().hex

    try:
        gen_resp = _post_json(GENERATE_URL, {
            "City":        city,
            "DeviceID":    device_id,
            "Source":      "Android",
            "countryCode": 91,
            "phoneNumber": phone,
        })
    except requests.exceptions.RequestException as e:
        print(f"❌ Network error: {e}")
        raise SystemExit(1)

    if gen_resp.status_code != 200:
        print(f"❌ OTP generate nahi hua (status: {gen_resp.status_code})")
        raise SystemExit(1)

    otp = input("OTP enter karo: ").strip()

    try:
        login_resp = _post_json(VERIFY_URL, {
            "City":        city,
            "Source":      "Android",
            "apiVersion":  "11.2.0.1",
            "ClientTag":   "KSPAND-1.0.3(100)",
            "countryCode": 91,
            "otp":         otp,
            "partnerId":   "5093",
            "phoneNumber": phone,
            "udid":        device_id,
        })
    except requests.exceptions.RequestException as e:
        print(f"❌ Network error: {e}")
        raise SystemExit(1)

    if login_resp.status_code != 200:
        print(f"❌ Login failed (status: {login_resp.status_code})")
        raise SystemExit(1)

    try:
        data = login_resp.json()
    except ValueError:
        print("❌ Response JSON parse nahi hua.")
        raise SystemExit(1)

    with open(LOGIN_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(f"✓ Login successful — saved to {LOGIN_FILE}")
    return data


def ensure_watcho_login() -> dict:
    data = None
    if os.path.exists(LOGIN_FILE):
        try:
            with open(LOGIN_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except ValueError:
            data = None

    if not data:
        print("[!] Login file nahi mila — pehle login karo.\n")
        return do_watcho_login()

    inner   = data.get("data", {})
    hz      = inner.get("hz", "")
    udid    = inner.get("udid", "")
    user_id = inner.get("result", {}).get("user", {}).get("id", "")

    if not hz or not udid:
        print("[!] Saved credentials invalid/expired — fresh login karo.\n")
        return do_watcho_login()

    print(f"✓ Already logged in — user_id: {user_id}")
    return data


# ═══════════════════════════════════════════════════════════════════════════
#  WATCHO STREAM FETCH  (silent — only extracts URLs)
# ═══════════════════════════════════════════════════════════════════════════
def _build_device_id(udid: str, ottsmsid: str) -> str:
    """Watcho udid usually already has '_OTTSMSID' suffix — dedupe to avoid duplicate."""
    if not ottsmsid:
        return udid
    suffix = f"_{ottsmsid}"
    if udid.endswith(suffix):
        return udid
    return udid + suffix


def fetch_watcho_stream(login_data: dict, event_id: str) -> dict:
    """
    Silent stream fetch. Returns dict:
        { "stream_url": str, "dai_url": str, "ad_key": str }
    """
    result = {"stream_url": "", "dai_url": "", "ad_key": ""}

    inner   = login_data.get("data", {})
    hz      = inner.get("hz", "")
    udid    = inner.get("udid", "")
    user_id = str(inner.get("result", {}).get("user", {}).get("id", ""))

    if not hz or not udid or not user_id:
        print("❌ Login data incomplete (hz/udid/user_id missing)")
        return result

    payload   = decode_jwt_payload(hz)
    ottsmsid  = str(payload.get("OTTSMSID", "")).strip()
    device_id = _build_device_id(udid, ottsmsid)

    params = {
        "userId":         user_id,
        "pid":            str(event_id),
        "contentPartner": STREAM_CONTENT,
        "scheme":         "widevine",
        "deviceId":       device_id,
        "deviceType":     "android",
        "isDrm":          "false",
        "isLinear":       "false",
        "refrenceId":     STREAM_REF_ID,
        "entitlementId":  STREAM_ENTITLEMENT,
    }

    headers = {
        "host":            "vzy-sso.dish.watcho.com",
        "x-api-key":       STREAM_API_KEY,
        "authorization":   hz,
        "accept-encoding": "gzip",
        "user-agent":      "okhttp/4.12.0",
    }

    try:
        resp = requests.get(STREAM_API, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"❌ Stream API error: {e}")
        return result

    try:
        data = resp.json()
    except ValueError:
        print("❌ Response JSON parse fail")
        return result

    streams     = data.get("streams") or {}
    stream_data = streams.get("streamData") or {}
    ad_data     = streams.get("adData") or {}

    # stream_url
    result["stream_url"] = (
        stream_data.get("stream_url")
        or (data.get("data") or {}).get("streams", {}).get("streamData", {}).get("stream_url")
        or (data.get("data") or {}).get("streamData", {}).get("stream_url")
        or data.get("streamData", {}).get("stream_url")
        or data.get("stream_url")
        or data.get("streamUrl")
        or ""
    )

    # adKey → DAI URL
    ad_key = str(ad_data.get("adKey") or "").strip()
    result["ad_key"] = ad_key
    if ad_key:
        result["dai_url"] = f"{GOOGLE_DAI_BASE}/{ad_key}/master.m3u8"

    return result


# ═══════════════════════════════════════════════════════════════════════════
#  SONYLIV EVENT FETCHING (silent)
# ═══════════════════════════════════════════════════════════════════════════
def _http_get(url, sec_tok=""):
    h = {
        "User-Agent":      UA_ANDROID,
        "Accept":          "application/json, text/plain, */*",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en-IN,en-US;q=0.9",
        "Origin":          ORIGIN,
        "Referer":         ORIGIN + "/",
        "x-via-device":    "true",
        "app_version":     APP_VERSION,
        "build_number":    BUILD_NUMBER,
        "device_id":       f"{secrets.token_hex(16)}-{int(time.time()*1000)}",
        "session_id":      f"{secrets.token_hex(16)}-{int(time.time()*1000)}",
    }
    if sec_tok:
        h["security_token"] = sec_tok
    try:
        req = ureq.Request(url, headers=h)
        with ureq.urlopen(req, timeout=25) as r:
            return json.loads(_decode(r.read()))
    except Exception:
        return None


def _get_sec_tok():
    try:
        req = ureq.Request(
            f"{APIV2}/AGL/1.5/A/ENG/FIRE_TV/IN/GETTOKEN",
            headers={"Host": "apiv2.sonyliv.com", "User-Agent": "okhttp/3.14.9"},
        )
        with ureq.urlopen(req, timeout=15) as r:
            return json.loads(_decode(r.read())).get("resultObj") or ""
    except Exception:
        return ""


def _is_real_live_match(item):
    title = (item.get("title") or "").strip()
    if not title or NON_LIVE_RE.search(title):
        return False
    if not item.get("live") or item.get("is_show"):
        return False
    ctype = (item.get("ctype") or "").upper()
    if ctype in ("SHOW", "SERIES", "TVSHOW", "TVSERIES", "EPISODE",
                 "CLIP", "SHORT", "SPORTS_CLIPS", "VOD",
                 "HIGHLIGHT", "HIGHLIGHTS"):
        return False
    tl = title.lower()
    if ctype in ("LIVE_SPORT", "LIVE", "EVENT", "MATCH", "FULL_MATCH") \
       or any(x in tl for x in (" vs ", " v ", " vs. ", " v/s ")):
        return True
    return False


def _pick_logo(m):
    emf = m.get("emfAttributes") or {}
    cands = [
        m.get("portrait_thumb"), emf.get("portrait_thumb"),
        m.get("poster_portrait"), emf.get("poster_portrait"),
        m.get("thumbnail"), m.get("masthead_logo"), m.get("imageUrl"),
    ]
    for pic in (m.get("pictures") or []):
        if isinstance(pic, dict):
            cands.append(pic.get("url") or pic.get("imageUrl"))
    for c in cands:
        if isinstance(c, str) and c.startswith("http"):
            return c
    return ""


def _walk(containers, out, live_only=True):
    for c in containers or []:
        if not isinstance(c, dict):
            continue
        if c.get("containers"):
            _walk(c["containers"], out, live_only)
        m = c.get("metadata") or {}
        cid = str(c.get("id") or m.get("contentId") or "").strip()
        if not cid:
            continue
        league = (m.get("title") or m.get("seriesTitle") or "").strip()
        match  = (m.get("episodeTitle") or "").strip()
        title  = match or league
        if not title:
            continue
        is_live = bool(m.get("isLive") or m.get("isOnAir") or m.get("isLiveEvent"))
        if live_only and not is_live:
            continue
        ctype   = m.get("contentSubtype") or m.get("objectSubtype") or ""
        is_show = str(ctype).upper() in ("SHOW", "SERIES", "TVSHOW", "TVSERIES", "EPISODE")
        out.append({
            "id":       cid,
            "title":    title,
            "league":   league if league != title else "",
            "live":     is_live,
            "ctype":    ctype,
            "genres":   m.get("genres") or [],
            "is_show":  is_show,
            "duration": m.get("duration") or "",
            "logo":     _pick_logo(m),
        })


def _fetch_tray(base_url, sec_tok, live_only=True):
    url = f"{base_url}?layout=portrait_layout&SSR=false&from=0&to=30&kids_safe=false"
    data = _http_get(url, sec_tok)
    if not data or data.get("resultCode") != "OK":
        return []
    out = []
    _walk((data.get("resultObj") or {}).get("containers") or [], out, live_only)
    return out


def _fetch_livelisting(sec_tok):
    url = f"{LIVELISTING}?SSR=false&from=0&to=30&kids_safe=false"
    data = _http_get(url, sec_tok)
    if not data or data.get("resultCode") != "OK":
        return []
    out = []
    _walk((data.get("resultObj") or {}).get("containers") or [], out, True)
    return out


def get_live_events():
    sec_tok = _get_sec_tok()
    items = []
    items.extend(_fetch_tray(TRAY_SPORTS, sec_tok, True))
    items.extend(_fetch_tray(TRAY_TRENDING, sec_tok, True))
    items.extend(_fetch_livelisting(sec_tok))
    if not items:
        items.extend(_fetch_tray(TRAY_SPORTS, sec_tok, False))

    seen, uniq = set(), []
    for it in items:
        if it["id"] in seen:
            continue
        seen.add(it["id"])
        uniq.append(it)

    live = [it for it in uniq if _is_real_live_match(it)]
    if not live:
        live = [it for it in uniq
                if it.get("live") and not NON_LIVE_RE.search(it.get("title") or "")]
    return live


def print_events(items):
    if not items:
        print("Koi live event nahi mila.")
        return
    for i, it in enumerate(items, 1):
        mark = "🔴 LIVE" if it.get("live") else "⏳ UPCOMING"
        print(f"[{i:2d}] {it['title']}   [{mark}]")
        if it.get("league") and it["league"] != it["title"]:
            print(f"     League   : {it['league']}")
        print(f"     ID       : {it['id']}")
        if it.get("ctype"):
            print(f"     Type     : {it['ctype']}")
        if it.get("genres"):
            print(f"     Genres   : {', '.join(it['genres'])}")
        if it.get("duration"):
            print(f"     Duration : {it['duration']}")
        if it.get("logo"):
            print(f"     Logo     : {it['logo']}")
        print()


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════
def main():
    items = get_live_events()
    print_events(items)
    if not items:
        return

    print()
    choice = input("Event number daalo (ya Q quit): ").strip()
    if not choice or choice.upper() in ("Q", "QUIT", "EXIT"):
        return
    if not choice.isdigit():
        print("❌ Invalid number")
        return
    idx = int(choice) - 1
    if not (0 <= idx < len(items)):
        print("❌ Invalid number")
        return

    selected = items[idx]
    print(f"\n✓ Selected: {selected['title']}")
    print(f"  ID: {selected['id']}\n")

    print("[Watcho login]\n")
    login_data = ensure_watcho_login()

    print()
    res = fetch_watcho_stream(login_data, selected["id"])

    # ── Only print the two URLs ─────────────────────────────────────────────
    stream_url = res["stream_url"]
    dai_url    = res["dai_url"]

    print()
    if stream_url:
        print("╔" + "═" * 68 + "╗")
        print("║ 🌐 URL 1 — SERVER STREAM URL BY PHOENIX")
        print("╚" + "═" * 68 + "╝")
        print(stream_url)
        print()
    else:
        print("⚠️  Server stream_url nahi mila.")

    if dai_url:
        print("╔" + "═" * 68 + "╗")
        print("║ 🎯 URL 2 — GOOGLE DAI SSAI URL BY PHOENIX")
        print("╚" + "═" * 68 + "╝")
        print(dai_url)
        print()
    else:
        print("⚠️  adKey nahi mila — DAI URL generate nahi ho paya.")


if __name__ == "__main__":
    main()
