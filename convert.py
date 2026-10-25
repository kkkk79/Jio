#!/usr/bin/env python3
"""
sonyliv_live_events_only.py — SonyLiv ke sirf LIVE events ka data fetch karta hai
(logo / image URL ke saath). Koi login, koi stream URL — sirf events list.
"""

import gzip, json, re, secrets, time, zlib
import urllib.request as ureq

# ═══════════════════════════════════════════════════════════════════════════
#  SONYLIV CONFIG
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


# ═══════════════════════════════════════════════════════════════════════════
#  FILTERING
# ═══════════════════════════════════════════════════════════════════════════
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


# ═══════════════════════════════════════════════════════════════════════════
#  LOGO / IMAGE PICKER
# ═══════════════════════════════════════════════════════════════════════════
def _pick_logo(m):
    emf = m.get("emfAttributes") or {}

    # Priority order: portrait > poster > landscape > generic
    cands = [
        m.get("portrait_thumb"),      emf.get("portrait_thumb"),
        m.get("poster_portrait"),     emf.get("poster_portrait"),
        m.get("thumbnail"),           emf.get("thumbnail"),
        m.get("masthead_logo"),       emf.get("masthead_logo"),
        m.get("landscape_thumb"),     emf.get("landscape_thumb"),
        m.get("imageUrl"),            m.get("image"),
    ]

    # Nested pictures[] array (SonyLiv often returns this)
    for pic in (m.get("pictures") or []):
        if isinstance(pic, dict):
            cands.extend([
                pic.get("url"),
                pic.get("imageUrl"),
                pic.get("portrait_thumb"),
                pic.get("landscape_thumb"),
            ])

    for c in cands:
        if isinstance(c, str) and c.strip().startswith("http"):
            return c.strip()
    return ""


# ═══════════════════════════════════════════════════════════════════════════
#  WALKER — containers se metadata nikaalna
# ═══════════════════════════════════════════════════════════════════════════
def _walk(containers, out, live_only=True):
    for c in containers or []:
        if not isinstance(c, dict):
            continue

        # Recurse into nested containers first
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

        is_live = bool(
            m.get("isLive") or m.get("isOnAir") or m.get("isLiveEvent")
        )
        if live_only and not is_live:
            continue

        ctype   = m.get("contentSubtype") or m.get("objectSubtype") or ""
        is_show = str(ctype).upper() in (
            "SHOW", "SERIES", "TVSHOW", "TVSERIES", "EPISODE"
        )

        out.append({
            "id":       cid,
            "title":    title,
            "league":   league if league != title else "",
            "live":     is_live,
            "ctype":    ctype,
            "genres":   m.get("genres") or [],
            "is_show":  is_show,
            "duration": m.get("duration") or "",
            "logo":     _pick_logo(m),      # ⬅️ image / logo URL
            "start":    m.get("startDate") or m.get("broadcastDate") or "",
            "end":      m.get("endDate") or "",
        })


# ═══════════════════════════════════════════════════════════════════════════
#  FETCHERS
# ═══════════════════════════════════════════════════════════════════════════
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
    """Sirf live events return karta hai (with logo URLs)."""
    sec_tok = _get_sec_tok()
    items = []

    items.extend(_fetch_tray(TRAY_SPORTS,   sec_tok, True))
    items.extend(_fetch_tray(TRAY_TRENDING, sec_tok, True))
    items.extend(_fetch_livelisting(sec_tok))

    # Fallback agar kuch na mile — non-live filter hatake try
    if not items:
        items.extend(_fetch_tray(TRAY_SPORTS,   sec_tok, False))
        items.extend(_fetch_tray(TRAY_TRENDING, sec_tok, False))

    # Dedupe by ID
    seen, uniq = set(), []
    for it in items:
        if it["id"] in seen:
            continue
        seen.add(it["id"])
        uniq.append(it)

    # Sirf real live matches
    live = [it for it in uniq if _is_real_live_match(it)]

    # Agar strict filter se kuch na bache, thoda dheela karo
    if not live:
        live = [
            it for it in uniq
            if it.get("live") and not NON_LIVE_RE.search(it.get("title") or "")
        ]
    return live


# ═══════════════════════════════════════════════════════════════════════════
#  PRINTING
# ═══════════════════════════════════════════════════════════════════════════
def _fmt_event(i, it):
    mark = "🔴 LIVE" if it.get("live") else "⏳ UPCOMING"
    lines = [f"[{i:2d}] {it['title']}   [{mark}]"]
    if it.get("league") and it["league"] != it["title"]:
        lines.append(f"     League   : {it['league']}")
    lines.append(f"     ID       : {it['id']}")
    if it.get("ctype"):
        lines.append(f"     Type     : {it['ctype']}")
    if it.get("genres"):
        lines.append(f"     Genres   : {', '.join(it['genres'])}")
    if it.get("start"):
        lines.append(f"     Start    : {it['start']}")
    if it.get("end"):
        lines.append(f"     End      : {it['end']}")
    if it.get("duration"):
        lines.append(f"     Duration : {it['duration']}")
    lines.append(f"     Image    : {it.get('logo') or '(no image)'}")
    return "\n".join(lines)


def print_events(items):
    if not items:
        print("❌ Koi live event nahi mila.")
        return
    print("╔" + "═" * 68 + "╗")
    print(f"║  🔴 {len(items)} LIVE EVENT(S) FOUND")
    print("╚" + "═" * 68 + "╝\n")
    for i, it in enumerate(items, 1):
        print(_fmt_event(i, it))
        print()


def print_json(items):
    """Raw JSON output — kisi doosre program me use karne ke liye."""
    out = [
        {
            "id":       it["id"],
            "title":    it["title"],
            "league":   it["league"],
            "live":     it["live"],
            "type":     it["ctype"],
            "genres":   it["genres"],
            "start":    it["start"],
            "end":      it["end"],
            "duration": it["duration"],
            "image":    it["logo"],
        }
        for it in items
    ]
    print(json.dumps(out, indent=2, ensure_ascii=False))


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════
def main():
    print("Fetching SonyLiv live events...\n")
    items = get_live_events()

    if not items:
        print("❌ Koi live event nahi mila. Baad me try karo.")
        return

    # Human-readable
    print_events(items)

    # JSON format me bhi print karo (optional)
    if input("JSON format me bhi chahiye? (y/N): ").strip().lower() == "y":
        print("\n" + "─" * 70 + "\n")
        print_json(items)


if __name__ == "__main__":
    main()
