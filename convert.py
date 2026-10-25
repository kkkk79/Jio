#!/usr/bin/env python3
"""
sonyliv.py — Live events lister (Android app API) + per-event stream-link fetcher (Safari web API)
   python sonyliv.py                 # interactive
   python sonyliv.py <ASSET_ID>      # direct
   python sonyliv.py <ASSET_ID> HIN
   python sonyliv.py --debug         # verbose HTTP logging
"""

import sys, json, uuid, time, secrets, gzip, zlib, re, os
import requests

# ═══════════════════════════════════════════════════════════════════════════
#  CONFIG
# ═══════════════════════════════════════════════════════════════════════════
APIV2  = "https://apiv2.sonyliv.com"
APIV3  = "https://apiv3.sonyliv.com"
ORIGIN = "https://www.sonyliv.com"

REGION             = os.environ.get("SONYLIV_REGION", "MH")  # MH/DL/KA/TN...
DEFAULT_PROBE_LANG = "HIN"
REQUEST_DELAY      = 0.8
DAI_URL_TEMPLATE   = "https://dai.google.com/ssai/event/{key}/master.m3u8"

# ── Android-app identity (for TRAY / LIVELISTING / GETTOKEN) ──
APP_VERSION_A = "6.12.35"
BUILD_A       = "10491"
UA_ANDROID    = ("com.onemainstream.sonyliv.android/8.95 "
                 "(Android 7.1.2; en_IN; AFTMM; Build/NS6281 )")

# ── Safari identity (ONLY for VIDEOURL/VOD stream fetch) ──
UA_SAFARI = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) "
             "Version/17.0 Safari/605.1.15")

TRAY_SPORTS   = f"{APIV3}/AGL/4.9/R/ENG/WEB/IN/{REGION}/TRAY/EXTCOLLECTION/3937924064"
TRAY_TRENDING = f"{APIV3}/AGL/4.9/R/ENG/WEB/IN/{REGION}/TRAY/EXTCOLLECTION/9014016"
LIVELISTING   = f"{APIV2}/AGL/1.4/R/ENG/WEB/IN/{REGION}/LIVE/LIVELISTING"

NON_LIVE_RE = re.compile(
    r"(highlights?|interview|preview|recap|top\s*moments?|best\s*of|"
    r"press\s*conference|magazine|promo|trailer|shorts?|"
    r"taarak|mehta|crime\s*patrol|kbc|kaun\s*banega|"
    r"episode|web\s*series|"
    r"it\'?s\s*always|privilege\s*to\s*play)",
    re.I,
)

DEBUG = False

# ═══════════════════════════════════════════════════════════════════════════
#  UTIL
# ═══════════════════════════════════════════════════════════════════════════
def gen_device_id() -> str:
    return f"{uuid.uuid4().hex}-{int(time.time()*1000)}"


def _decode(data: bytes) -> str:
    try:
        return gzip.decompress(data).decode("utf-8", errors="replace")
    except Exception:
        try:
            return zlib.decompress(data, -15).decode("utf-8", errors="replace")
        except Exception:
            return data.decode("utf-8", errors="replace")


def _dbg(*a):
    if DEBUG:
        print("    [dbg]", *a)


def _save(name: str, text: str):
    if DEBUG:
        with open(name, "w", encoding="utf-8") as f:
            f.write(text)


# ═══════════════════════════════════════════════════════════════════════════
#  EVENT FETCH (Android-app headers — SAME as original working script)
# ═══════════════════════════════════════════════════════════════════════════
def _android_headers(device_id: str, sec_tok: str = "") -> dict:
    h = {
        "User-Agent":      UA_ANDROID,
        "Accept":          "application/json, text/plain, */*",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en-IN,en-US;q=0.9",
        "Origin":          ORIGIN,
        "Referer":         ORIGIN + "/",
        "x-via-device":    "true",
        "app_version":     APP_VERSION_A,
        "build_number":    BUILD_A,
        "device_id":       device_id,
        "session_id":      f"{secrets.token_hex(16)}-{int(time.time()*1000)}",
    }
    if sec_tok:
        h["security_token"] = sec_tok
    return h


def _http_get_json(url: str, sec_tok: str = "", device_id: str = None,
                   tag: str = "") -> dict | None:
    device_id = device_id or gen_device_id()
    h = _android_headers(device_id, sec_tok)
    try:
        r = requests.get(url, headers=h, timeout=25)
        _dbg(f"{tag}: HTTP {r.status_code} len={len(r.content)} url={url[:110]}")
        if r.status_code != 200:
            print(f"    [!] {tag}: HTTP {r.status_code}")
            _save(f"dbg_{tag}_err.txt", r.text[:2000])
            return None
        txt = _decode(r.content)
        _save(f"dbg_{tag}.json", txt)
        return json.loads(txt)
    except Exception as e:
        print(f"    [!] {tag}: {type(e).__name__}: {e}")
        return None


def _get_sec_tok() -> str:
    url = f"{APIV2}/AGL/1.5/A/ENG/FIRE_TV/IN/GETTOKEN"
    try:
        r = requests.get(url, headers={
            "Host": "apiv2.sonyliv.com",
            "User-Agent": "okhttp/3.14.9",
        }, timeout=15)
        _dbg(f"GETTOKEN: HTTP {r.status_code}")
        tok = json.loads(_decode(r.content)).get("resultObj") or ""
        _dbg(f"GETTOKEN result: {tok[:40]}...")
        return tok
    except Exception as e:
        print(f"    [!] GETTOKEN: {type(e).__name__}: {e}")
        return ""


def _pick_logo(m):
    emf = m.get("emfAttributes") or {}
    cands = [
        m.get("portrait_thumb"), emf.get("portrait_thumb"),
        m.get("poster_portrait"), emf.get("poster_portrait"),
        m.get("thumbnail"), emf.get("thumbnail"),
        m.get("masthead_logo"), emf.get("masthead_logo"),
        m.get("landscape_thumb"), emf.get("landscape_thumb"),
        m.get("imageUrl"), m.get("image"),
    ]
    for pic in (m.get("pictures") or []):
        if isinstance(pic, dict):
            cands.extend([pic.get("url"), pic.get("imageUrl"),
                          pic.get("portrait_thumb"), pic.get("landscape_thumb")])
    for c in cands:
        if isinstance(c, str) and c.strip().startswith("http"):
            return c.strip()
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
            "id": cid, "title": title,
            "league": league if league != title else "",
            "live": is_live, "ctype": ctype,
            "genres": m.get("genres") or [], "is_show": is_show,
            "duration": m.get("duration") or "",
            "logo": _pick_logo(m),
            "start": m.get("startDate") or m.get("broadcastDate") or "",
            "end":   m.get("endDate") or "",
        })


def _fetch_tray(base_url, sec_tok, device_id, tag, live_only=True):
    url = f"{base_url}?layout=portrait_layout&SSR=false&from=0&to=30&kids_safe=false"
    data = _http_get_json(url, sec_tok, device_id, tag)
    if not data:
        return []
    if data.get("resultCode") != "OK":
        print(f"    [!] {tag}: resultCode={data.get('resultCode')}")
        return []
    out = []
    _walk((data.get("resultObj") or {}).get("containers") or [], out, live_only)
    print(f"    [+] {tag}: {len(out)} item(s)")
    return out


def _fetch_livelisting(sec_tok, device_id):
    url = f"{LIVELISTING}?SSR=false&from=0&to=30&kids_safe=false"
    data = _http_get_json(url, sec_tok, device_id, "livelisting")
    if not data:
        return []
    if data.get("resultCode") != "OK":
        print(f"    [!] livelisting: resultCode={data.get('resultCode')}")
        return []
    out = []
    _walk((data.get("resultObj") or {}).get("containers") or [], out, True)
    print(f"    [+] livelisting: {len(out)} item(s)")
    return out


def _is_real_live_match(item):
    title = (item.get("title") or "").strip()
    if not title or NON_LIVE_RE.search(title):
        return False
    if not item.get("live") or item.get("is_show"):
        return False
    ctype = (item.get("ctype") or "").upper()
    if ctype in ("SHOW","SERIES","TVSHOW","TVSERIES","EPISODE",
                 "CLIP","SHORT","SPORTS_CLIPS","VOD","HIGHLIGHT","HIGHLIGHTS"):
        return False
    tl = title.lower()
    if ctype in ("LIVE_SPORT","LIVE","EVENT","MATCH","FULL_MATCH") \
       or any(x in tl for x in (" vs ", " v ", " vs. ", " v/s ")):
        return True
    return False


def get_live_events(device_id: str):
    print(f"[*] Region: {REGION}")
    sec_tok = _get_sec_tok()
    print(f"[*] Security token: {'OK' if sec_tok else 'MISSING'}\n")

    items = []
    print("[*] Fetching sources...")
    items.extend(_fetch_tray(TRAY_SPORTS,   sec_tok, device_id, "sports",   True))
    items.extend(_fetch_tray(TRAY_TRENDING, sec_tok, device_id, "trending", True))
    items.extend(_fetch_livelisting(sec_tok, device_id))

    if not items:
        print("\n[*] Strict-live empty → retrying without live filter...")
        items.extend(_fetch_tray(TRAY_SPORTS,   sec_tok, device_id, "sports_rlx",   False))
        items.extend(_fetch_tray(TRAY_TRENDING, sec_tok, device_id, "trending_rlx", False))

    # Dedupe
    seen, uniq = set(), []
    for it in items:
        if it["id"] in seen:
            continue
        seen.add(it["id"])
        uniq.append(it)

    print(f"\n[*] Total unique items: {len(uniq)}")

    live = [it for it in uniq if _is_real_live_match(it)]
    print(f"[*] Strict live matches  : {len(live)}")

    if not live:
        live = [it for it in uniq
                if it.get("live") and not NON_LIVE_RE.search(it.get("title") or "")]
        print(f"[*] Relaxed live events : {len(live)}")

    return live


# ═══════════════════════════════════════════════════════════════════════════
#  STREAM FETCH (Safari + WEB/IN/MH)
# ═══════════════════════════════════════════════════════════════════════════
def _safari_headers(device_id: str) -> dict:
    return {
        "accept": "*/*",
        "accept-language": "en-IN,en;q=0.9",
        "accept-encoding": "gzip, deflate, br",
        "user-agent": UA_SAFARI,
        "referer": ORIGIN + "/",
        "origin": ORIGIN,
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


def _build_query(asset_id, audio, device_id):
    return {"audio": audio, "deviceId": device_id,
            "assetId": asset_id, "platform": "web"}


def _build_post_body(asset_id, device_id):
    return {
        "adsParams": {"Idtype": "uuid", "rdid": device_id, "Is_lat": "0",
                      "appV": "3.8.14", "VID": asset_id, "spty": "guest",
                      "preroll": False, "ppid": device_id},
        "gId": "", "hasLAURLEnabled": True, "platform": "web",
        "deviceId": device_id, "actionType": "play",
        "browser": "safari", "assetId": int(asset_id), "os": "macos",
    }


def call_api(asset_id, audio, device_id, save_path=None):
    url = (f"{APIV2}/AGL/5.0/A/ENG/WEB/IN/{REGION}/CONTENT/"
           f"VIDEOURL/VOD/{asset_id}/freepreview")
    headers = _safari_headers(device_id)
    params  = _build_query(asset_id, audio, device_id)

    try:
        r = requests.get(url, headers=headers, params=params, timeout=60)
    except Exception as e:
        print(f"    [!] Network error (GET): {e}")
        return None

    if r.status_code != 200:
        print(f"    [!] GET {r.status_code}, retrying as POST ...")
        try:
            body = json.dumps(_build_post_body(asset_id, device_id), separators=(",", ":"))
            h2 = dict(headers); h2["content-length"] = str(len(body))
            r = requests.post(url, headers=h2, params={"audio": audio},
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


def dai_url(key):
    return DAI_URL_TEMPLATE.format(key=key) if key else ""


def fetch_streams(asset_id, probe_lang, device_id):
    print(f"\n[*] Asset ID   : {asset_id}")
    print(f"[*] Probe Lang : {probe_lang}\n")

    print(f"[*] Step 1: probing with {probe_lang} ...")
    first = call_api(asset_id, probe_lang, device_id,
                     save_path=f"raw_{asset_id}_{probe_lang}.json")

    if not first or not first.get("resultObj"):
        print("[!] No resultObj. Response preview:")
        print(json.dumps(first, indent=2)[:1200] if first else "(none)")
        return None

    langs_raw = first["resultObj"].get("audioLanguages", [])
    lang_codes = [x.get("audioLanguageName") for x in langs_raw if x.get("audioLanguageName")]
    if not lang_codes:
        lang_codes = [probe_lang]
        print(f"[!] No audioLanguages — using probe only: {probe_lang}")
    else:
        print(f"[*] Found {len(lang_codes)} languages: {lang_codes}\n")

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
        results[code] = {"dai_asset_key": key, "dai_url": dai_url(key), "video_url": url}
        print(f"    DAI URL   : {dai_url(key) or '(no dai_asset_key)'}")
        print(f"    Video URL : {url or '(empty)'}\n")

    print("=" * 70)
    print("SUMMARY  (per language)")
    print("=" * 70)
    for code in lang_codes:
        r = results.get(code, {})
        print(f"\n[{code}]")
        print(f"  DAI   : {r.get('dai_url','') or '-'}")
        print(f"  Video : {r.get('video_url','') or '-'}")

    print("\n" + "=" * 70)
    print("DAI URLs  (LANG=dai_url)")
    print("=" * 70)
    for code in lang_codes:
        print(f"{code}={results.get(code,{}).get('dai_url','') or ''}")

    with open(f"summary_{asset_id}.json", "w", encoding="utf-8") as f:
        json.dump({"asset_id": asset_id, "device_id": device_id,
                   "languages": lang_codes, "results": results},
                  f, indent=2)
    print(f"\n[+] Saved: summary_{asset_id}.json")
    return results


# ═══════════════════════════════════════════════════════════════════════════
#  UI
# ═══════════════════════════════════════════════════════════════════════════
def _print_events(items):
    if not items:
        print("❌ Koi live event nahi mila.")
        return
    print("╔" + "═" * 70 + "╗")
    print(f"║  🔴 {len(items)} LIVE EVENT(S) FOUND")
    print("╚" + "═" * 70 + "╝\n")
    for i, it in enumerate(items, 1):
        mark = "🔴 LIVE" if it.get("live") else "⏳ UPCOMING"
        print(f"[{i:2d}] {it['title']}   [{mark}]")
        if it.get("league") and it["league"] != it["title"]:
            print(f"     League   : {it['league']}")
        print(f"     ID       : {it['id']}")
        if it.get("ctype"):
            print(f"     Type     : {it['ctype']}")
        if it.get("start"):
            print(f"     Start    : {it['start']}")
        print(f"     Image    : {it.get('logo') or '(no image)'}")
        print()


def _choose_event(items):
    if not items:
        return None
    while True:
        try:
            raw = input(f"Event number daalein (1-{len(items)}, 0 to exit): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[!] Exiting.")
            return None
        if raw == "0":
            return None
        if not raw.isdigit():
            print("  [!] Sirf number daalein.")
            continue
        n = int(raw)
        if 1 <= n <= len(items):
            return items[n - 1]
        print(f"  [!] 1 se {len(items)} ke beech choose karein.")


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════
def _parse_cli():
    global DEBUG
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    flags = [a for a in sys.argv[1:] if a.startswith("-")]

    if any(f in ("-v", "--debug") for f in flags):
        DEBUG = True
        print("[*] Debug mode ON\n")

    if len(args) >= 1:
        aid = args[0].strip()
        if not aid.isdigit():
            print(f"[!] ASSET_ID must be numeric. Got: {aid!r}")
            sys.exit(1)
        probe = args[1].strip().upper() if len(args) >= 2 else DEFAULT_PROBE_LANG
        return aid, probe
    return None, DEFAULT_PROBE_LANG


def main():
    asset_id, probe_lang = _parse_cli()
    device_id = gen_device_id()

    if not asset_id:
        print("[*] Fetching SonyLIV live events...\n")
        events = get_live_events(device_id)

        if not events:
            print("\n❌ Koi live event nahi mila.")
            print("   Try karo:")
            print("     SONYLIV_REGION=DL python sonyliv.py")
            print("     SONYLIV_REGION=KA python sonyliv.py")
            print("     python sonyliv.py --debug       (HTTP details)")
            print("   Ya direct ID do: python sonyliv.py <ASSET_ID> [LANG]")
            sys.exit(1)

        _print_events(events)
        chosen = _choose_event(events)
        if not chosen:
            print("[!] Exit.")
            return
        asset_id = chosen["id"]
        print(f"\n[+] Selected: {chosen['title']}  (ID: {asset_id})")

    fetch_streams(asset_id, probe_lang, device_id)


if __name__ == "__main__":
    main()
