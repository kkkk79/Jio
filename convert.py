#!/usr/bin/env python3
"""
sonyliv_live_events.py — clean live events fetcher
Sirf live events ka data print karti hai. Koi extra log nahi.
"""

import gzip, json, re, sys, time, zlib, secrets
import urllib.request as ureq

# ── Config ────────────────────────────────────────────────────────────────────
APIV2 = "https://apiv2.sonyliv.com"
APIV3 = "https://apiv3.sonyliv.com"
ORIGIN = "https://www.sonyliv.com"

APP_VERSION  = "6.12.35"
BUILD_NUMBER = "10491"
UA = ("com.onemainstream.sonyliv.android/8.95 "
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


# ── HTTP helpers ──────────────────────────────────────────────────────────────
def _decode(data: bytes) -> str:
    try:
        return gzip.decompress(data).decode("utf-8", errors="replace")
    except Exception:
        try:
            return zlib.decompress(data, -15).decode("utf-8", errors="replace")
        except Exception:
            return data.decode("utf-8", errors="replace")


def _headers(sec_tok: str = "") -> dict:
    h = {
        "User-Agent":      UA,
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
    return h


def http_get(url: str, sec_tok: str = "") -> dict | None:
    """Silent — koi error print nahi hoti."""
    try:
        req = ureq.Request(url, headers=_headers(sec_tok))
        with ureq.urlopen(req, timeout=25) as r:
            return json.loads(_decode(r.read()))
    except Exception:
        return None


def fetch_security_token() -> str:
    try:
        req = ureq.Request(
            f"{APIV2}/AGL/1.5/A/ENG/FIRE_TV/IN/GETTOKEN",
            headers={"Host": "apiv2.sonyliv.com", "User-Agent": "okhttp/3.14.9"},
        )
        with ureq.urlopen(req, timeout=15) as r:
            return json.loads(_decode(r.read())).get("resultObj") or ""
    except Exception:
        return ""


# ── Filters ───────────────────────────────────────────────────────────────────
def is_sport(item: dict) -> bool:
    blob = " ".join(item.get("genres", [])).lower() + " " + item.get("title", "").lower()
    return any(k in blob for k in SPORT_KW)


def is_real_live_match(item: dict) -> bool:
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
    if is_sport(item) and any(x in tl for x in
                              ("final", "semi", "qualifier", "eliminator",
                               "round", "day ")):
        return True
    return False


# ── Logo picker ───────────────────────────────────────────────────────────────
def _pick_logo(m: dict) -> str:
    """Metadata se best portrait / poster / thumbnail image pick karo."""
    emf = m.get("emfAttributes") or {}
    candidates = [
        m.get("portrait_thumb"),
        m.get("poster_portrait"),
        emf.get("portrait_thumb"),
        emf.get("poster_portrait"),
        m.get("thumbnail"),
        emf.get("thumbnail"),
        m.get("mweb_thumbnail"),
        emf.get("mweb_thumbnail"),
        m.get("masthead_logo_square"),
        emf.get("masthead_logo_square"),
        m.get("masthead_logo"),
        emf.get("masthead_logo"),
        m.get("imageUrl"),
        emf.get("imageUrl"),
    ]
    for pic in (m.get("pictures") or emf.get("pictures") or []):
        if isinstance(pic, dict):
            candidates.append(pic.get("url") or pic.get("imageUrl"))
        elif isinstance(pic, str):
            candidates.append(pic)
    for c in candidates:
        if isinstance(c, str) and c.startswith("http"):
            return c
    return ""


# ── Container walker ──────────────────────────────────────────────────────────
def walk_containers(containers, collected: list, live_only: bool = True):
    for c in containers or []:
        if not isinstance(c, dict):
            continue
        if c.get("containers"):
            walk_containers(c["containers"], collected, live_only)

        m = c.get("metadata") or {}
        cid = str(c.get("id") or m.get("contentId") or "").strip()
        if not cid:
            continue

        league = (m.get("title") or m.get("seriesTitle") or m.get("showTitle") or "").strip()
        match  = (m.get("episodeTitle") or "").strip()
        title  = match or league
        if not title:
            continue

        is_live = bool(m.get("isLive") or m.get("isOnAir") or m.get("isLiveEvent"))
        if live_only and not is_live:
            continue

        ctype = m.get("contentSubtype") or m.get("objectSubtype") or ""
        is_show = str(ctype).upper() in ("SHOW", "SERIES", "TVSHOW", "TVSERIES", "EPISODE")

        collected.append({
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


# ── Fetchers ──────────────────────────────────────────────────────────────────
def fetch_tray(base_url: str, sec_tok: str, from_n=0, to_n=30,
               live_only=True, label="") -> list:
    url = f"{base_url}?layout=portrait_layout&SSR=false&from={from_n}&to={to_n}&kids_safe=false"
    data = http_get(url, sec_tok)
    if not data or data.get("resultCode") != "OK":
        return []
    out = []
    walk_containers((data.get("resultObj") or {}).get("containers") or [], out, live_only)
    for e in out:
        e["source"] = label
    return out


def fetch_livelisting(sec_tok: str) -> list:
    url = f"{LIVELISTING}?SSR=false&from=0&to=30&kids_safe=false"
    data = http_get(url, sec_tok)
    if not data or data.get("resultCode") != "OK":
        return []
    out = []
    walk_containers((data.get("resultObj") or {}).get("containers") or [], out, True)
    for e in out:
        e["source"] = "LIVELISTING"
    return out


def dedupe(items: list) -> list:
    seen, out = set(), []
    for it in items:
        if it["id"] in seen:
            continue
        seen.add(it["id"])
        out.append(it)
    return out


def get_live_events() -> list:
    sec_tok = fetch_security_token()
    collected = []
    collected.extend(fetch_tray(TRAY_SPORTS,   sec_tok, 0, 30, True, "sports_tray"))
    collected.extend(fetch_tray(TRAY_TRENDING, sec_tok, 0, 30, True, "trending_tray"))
    collected.extend(fetch_livelisting(sec_tok))
    if not collected:
        collected.extend(fetch_tray(TRAY_SPORTS, sec_tok, 0, 40, False, "sports_tray_raw"))

    collected = dedupe(collected)
    live = [it for it in collected if is_real_live_match(it)]
    if not live:
        live = [it for it in collected
                if it.get("live") and not NON_LIVE_RE.search(it.get("title") or "")]
    return live


# ── Printer — ONLY this prints ────────────────────────────────────────────────
def print_events(items: list):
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
        print(f"     Source   : {it.get('source', '?')}")
        print()


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    items = get_live_events()
    print_events(items)
    if items:
        try:
            with open("sonyliv_live_events.json", "w", encoding="utf-8") as f:
                json.dump(items, f, indent=2, ensure_ascii=False)
        except Exception:
            pass


if __name__ == "__main__":
    main()
