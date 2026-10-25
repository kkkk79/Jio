#!/usr/bin/env python3
"""
sonyliv_live_events.py
Live events ka data fetch karne wali minimal script.
- Koi login nahi, koi auth nahi
- Sirf public tray/listing endpoints
- Output: JSON / text table
"""

import gzip, json, re, sys, time, zlib, secrets
import urllib.request as ureq
import urllib.error   as uerror

# ── Config ────────────────────────────────────────────────────────────────────
APIV2 = "https://apiv2.sonyliv.com"
APIV3 = "https://apiv3.sonyliv.com"
ORIGIN = "https://www.sonyliv.com"

APP_VERSION  = "6.12.35"
BUILD_NUMBER = "10491"
UA = ("com.onemainstream.sonyliv.android/8.95 "
      "(Android 7.1.2; en_IN; AFTMM; Build/NS6281 )")

# Sports tray / listing endpoints (public, no auth)
TRAY_SPORTS   = f"{APIV3}/AGL/4.9/R/ENG/WEB/IN/MH/TRAY/EXTCOLLECTION/3937924064"
TRAY_TRENDING = f"{APIV3}/AGL/4.9/R/ENG/WEB/IN/MH/TRAY/EXTCOLLECTION/9014016"
LIVELISTING   = f"{APIV2}/AGL/1.4/R/ENG/WEB/IN/MH/LIVE/LIVELISTING"

# Non-live title filter (highlight / interview / episode etc.)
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


# ── Helpers ───────────────────────────────────────────────────────────────────
def _decode(data: bytes) -> str:
    try:
        return gzip.decompress(data).decode("utf-8", errors="replace")
    except Exception:
        try:
            return zlib.decompress(data, -15).decode("utf-8", errors="replace")
        except Exception:
            return data.decode("utf-8", errors="replace")


def _headers(security_token: str = "") -> dict:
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
    if security_token:
        h["security_token"] = security_token
    return h


def http_get(url: str, security_token: str = "") -> dict | None:
    try:
        req = ureq.Request(url, headers=_headers(security_token))
        with ureq.urlopen(req, timeout=25) as r:
            return json.loads(_decode(r.read()))
    except uerror.HTTPError as e:
        body = _decode(e.read())[:200]
        print(f"  ⚠ HTTP {e.code} ← {url[-60:]}  ({body})", file=sys.stderr)
    except Exception as e:
        print(f"  ⚠ {e}", file=sys.stderr)
    return None


# ── Security token (public GETTOKEN) ──────────────────────────────────────────
def fetch_security_token() -> str:
    url = f"{APIV2}/AGL/1.5/A/ENG/FIRE_TV/IN/GETTOKEN"
    try:
        req = ureq.Request(url, headers={
            "Host": "apiv2.sonyliv.com",
            "User-Agent": "okhttp/3.14.9",
        })
        with ureq.urlopen(req, timeout=15) as r:
            data = json.loads(_decode(r.read()))
        return data.get("resultObj") or ""
    except Exception:
        return ""


# ── Filters ───────────────────────────────────────────────────────────────────
def is_sport(item: dict) -> bool:
    blob = " ".join(item.get("genres", [])).lower() + " " + item.get("title", "").lower()
    return any(k in blob for k in SPORT_KW)


def is_real_live_match(item: dict) -> bool:
    """Only true live sport matches — no highlights/interviews/shows."""
    title = (item.get("title") or "").strip()
    if not title:
        return False
    if NON_LIVE_RE.search(title):
        return False
    if not item.get("live"):
        return False
    if item.get("is_show"):
        return False

    ctype = (item.get("ctype") or "").upper()
    if ctype in ("SHOW", "SERIES", "TVSHOW", "TVSERIES", "EPISODE",
                 "CLIP", "SHORT", "SPORTS_CLIPS", "VOD",
                 "HIGHLIGHT", "HIGHLIGHTS"):
        return False

    tl = title.lower()
    has_vs = any(x in tl for x in (" vs ", " v ", " vs. ", " v/s "))
    if ctype in ("LIVE_SPORT", "LIVE", "EVENT", "MATCH") or has_vs:
        return True
    if is_sport(item) and any(x in tl for x in
                              ("final", "semi", "qualifier", "eliminator",
                               "round", "day ")):
        return True
    return False


# ── Container parser ──────────────────────────────────────────────────────────
def walk_containers(containers, collected: list, live_only: bool = True):
    """Recursively walk containers → extract clean dict entries."""
    for c in containers or []:
        if not isinstance(c, dict):
            continue

        # nested tray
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

        # language / description extras
        langs = []
        for la in (m.get("audioLanguages") or []):
            if isinstance(la, dict):
                code = la.get("audioLanguageName") or ""
                if code:
                    langs.append(code.upper())

        entry = {
            "id":       cid,
            "title":    title,
            "league":   league if league != title else "",
            "live":     is_live,
            "ctype":    ctype,
            "genres":   m.get("genres") or [],
            "is_show":  is_show,
            "language": m.get("language") or "",
            "languages": langs,
            "year":     m.get("year") or "",
            "duration": m.get("duration") or "",
            "description": (m.get("description") or "")[:200],
            "start_time": m.get("startTime") or m.get("broadcastDate") or "",
            "end_time":   m.get("endTime") or "",
            "is_encrypted": bool(m.get("isEncrypted")),
            "thumbnail": (m.get("portrait_thumb") or m.get("thumbnail")
                          or m.get("masthead_logo") or ""),
        }
        collected.append(entry)


# ── Data fetchers ─────────────────────────────────────────────────────────────
def fetch_tray(base_url: str, sec_tok: str,
               from_n: int = 0, to_n: int = 30, live_only: bool = True,
               label: str = "") -> list:
    url = f"{base_url}?layout=portrait_layout&SSR=false&from={from_n}&to={to_n}&kids_safe=false"
    data = http_get(url, sec_tok)
    if not data or data.get("resultCode") != "OK":
        return []
    out: list = []
    walk_containers((data.get("resultObj") or {}).get("containers") or [],
                    out, live_only=live_only)
    if label:
        for e in out:
            e["source"] = label
    return out


def fetch_livelisting(sec_tok: str) -> list:
    url = f"{LIVELISTING}?SSR=false&from=0&to=30&kids_safe=false"
    data = http_get(url, sec_tok)
    if not data or data.get("resultCode") != "OK":
        return []
    out: list = []
    walk_containers((data.get("resultObj") or {}).get("containers") or [],
                    out, live_only=True)
    for e in out:
        e["source"] = "LIVELISTING"
    return out


def dedupe(items: list) -> list:
    seen = set()
    out = []
    for it in items:
        if it["id"] in seen:
            continue
        seen.add(it["id"])
        out.append(it)
    return out


# ── Main fetch pipeline ───────────────────────────────────────────────────────
def get_live_events():
    """Full pipeline: token → trays → filter → dedupe."""
    print("→ Fetching security token...", end=" ", flush=True)
    sec_tok = fetch_security_token()
    print("OK" if sec_tok else "FAILED")

    collected: list = []

    print("→ Sports tray (3937924064)...", end=" ", flush=True)
    r1 = fetch_tray(TRAY_SPORTS, sec_tok, 0, 30, live_only=True,
                    label="sports_tray")
    print(f"{len(r1)} items")
    collected.extend(r1)

    print("→ Trending tray (9014016)...", end=" ", flush=True)
    r2 = fetch_tray(TRAY_TRENDING, sec_tok, 0, 30, live_only=True,
                    label="trending_tray")
    print(f"{len(r2)} items")
    collected.extend(r2)

    print("→ LIVELISTING...", end=" ", flush=True)
    r3 = fetch_livelisting(sec_tok)
    print(f"{len(r3)} items")
    collected.extend(r3)

    # fallback: unfiltered tray if nothing found
    if not collected:
        print("→ Fallback: unfiltered sports tray...", end=" ", flush=True)
        r4 = fetch_tray(TRAY_SPORTS, sec_tok, 0, 40, live_only=False,
                        label="sports_tray_raw")
        print(f"{len(r4)} items")
        collected.extend(r4)

    collected = dedupe(collected)

    # Strict filter: real live matches only
    live_matches = [it for it in collected if is_real_live_match(it)]

    # Fallback: live-flagged items minus obvious non-live
    if not live_matches:
        live_matches = [
            it for it in collected
            if it.get("live") and not NON_LIVE_RE.search(it.get("title") or "")
        ]

    return live_matches


# ── Output ────────────────────────────────────────────────────────────────────
def print_table(items: list):
    if not items:
        print("\n❌ Koi live event nahi mila.\n")
        return

    print(f"\n{'='*80}")
    print(f"  🔴  LIVE EVENTS  ({len(items)} found)")
    print(f"{'='*80}\n")

    for i, it in enumerate(items, 1):
        live_mark = "🔴 LIVE" if it.get("live") else "⏳ UPCOMING"
        print(f"[{i:2d}] {it['title']}   [{live_mark}]")
        if it.get("league") and it["league"] != it["title"]:
            print(f"     League   : {it['league']}")
        print(f"     ID       : {it['id']}")
        if it.get("ctype"):
            print(f"     Type     : {it['ctype']}")
        if it.get("genres"):
            print(f"     Genres   : {', '.join(it['genres'])}")
        if it.get("languages"):
            print(f"     Languages: {', '.join(it['languages'])}")
        if it.get("start_time"):
            print(f"     Start    : {it['start_time']}")
        if it.get("duration"):
            print(f"     Duration : {it['duration']}")
        if it.get("is_encrypted"):
            print(f"     DRM      : Yes")
        print(f"     Source   : {it.get('source', '?')}")
        print()


def save_json(items: list, fname: str = "sonyliv_live_events.json"):
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2, ensure_ascii=False)
    print(f"✓ JSON saved → {fname}")


def save_csv(items: list, fname: str = "sonyliv_live_events.csv"):
    import csv
    if not items:
        return
    keys = ["id", "title", "league", "live", "ctype", "genres",
            "languages", "language", "start_time", "duration",
            "is_encrypted", "source"]
    with open(fname, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(keys)
        for it in items:
            row = []
            for k in keys:
                v = it.get(k, "")
                if isinstance(v, list):
                    v = "|".join(str(x) for x in v)
                row.append(v)
            w.writerow(row)
    print(f"✓ CSV saved  → {fname}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print("SonyLiv Live Events Fetcher")
    print("─" * 40)

    items = get_live_events()
    print_table(items)

    if items:
        print("─" * 40)
        save_json(items)
        save_csv(items)


if __name__ == "__main__":
    main()
