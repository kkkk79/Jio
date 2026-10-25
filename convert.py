#!/usr/bin/env python3
"""
sony_live_debug.py — SonyLiv Live Events Raw API Debugger
Every request URL + full raw JSON response printed at each step.
Auth: tokens.json (cached from sony.py) or unauthenticated fallback
"""

import gzip, http.cookiejar, json, os, re, secrets, sys, time, zlib
import urllib.error  as uerror
import urllib.request as ureq
from typing import Dict, List, Optional

# ── Colors ────────────────────────────────────────────────────────────────────
G="\033[92m";  Y="\033[93m";  R="\033[91m";  C="\033[96m";  W="\033[97m"
M="\033[95m";  RS="\033[0m";  BY="\033[1;33m"; BW="\033[1;97m"
OR="\033[38;5;208m"; TQ="\033[38;5;44m"; LM="\033[38;5;154m"
VL="\033[38;5;141m"; GD="\033[38;5;220m"; SK="\033[38;5;117m"
CR="\033[38;5;203m"; PK="\033[38;5;213m"

# ── Constants ─────────────────────────────────────────────────────────────────
TOKENS_FILE    = "tokens.json"
APP_VERSION    = "6.12.35"
APP_VERSION_TV = "6.12.35"
BUILD_NUMBER   = "10491"
UA_ANDROID     = (
    "com.onemainstream.sonyliv.android/8.95 "
    "(Android 7.1.2; en_IN; AFTMM; Build/NS6281 )"
)
APIV2  = "https://apiv2.sonyliv.com"
APIV3  = "https://apiv3.sonyliv.com"
ORIGIN = "https://www.sonyliv.com"


# ── Raw print helper ──────────────────────────────────────────────────────────
def dump(label: str, url: str, raw: str, status: int = 200):
    print(f"\n{BY}{'═'*72}{RS}")
    print(f"{BW}▶ STEP: {label}{RS}")
    print(f"{TQ}REQUEST URL:{RS}")
    print(f"  {W}{url}{RS}")
    print(f"{TQ}HTTP STATUS: {G if status < 300 else R}{status}{RS}")
    print(f"{TQ}RAW RESPONSE:{RS}")
    try:
        pretty = json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
        lines  = pretty.splitlines()
        # Print first 300 lines — full response, not truncated for normal payloads
        for line in lines[:300]:
            print(f"  {W}{line}{RS}")
        if len(lines) > 300:
            print(f"  {Y}... (+{len(lines)-300} more lines — full response in dump file){RS}")
    except Exception:
        print(f"  {W}{raw[:4000]}{RS}")
    print(f"{BY}{'─'*72}{RS}")

    # Always write full response to file
    safe = re.sub(r'[^a-zA-Z0-9_]', '_', label)[:40]
    fname = f"debug_{safe}_{int(time.time())}.json"
    try:
        with open(fname, "w", encoding="utf-8") as f:
            f.write(raw)
        print(f"  {LM}[saved] {fname}{RS}")
    except Exception as e:
        print(f"  {Y}[save failed] {e}{RS}")


# ── Session ───────────────────────────────────────────────────────────────────
class Session:
    def __init__(self):
        self.cj             = http.cookiejar.MozillaCookieJar()
        self.opener         = ureq.build_opener(ureq.HTTPCookieProcessor(self.cj))
        self.device_id      = f"{secrets.token_hex(16)}-{int(time.time()*1000)}"
        self.session_id     = f"{secrets.token_hex(16)}-{int(time.time()*1000)}"
        self.access_token   = ""
        self.security_token = ""
        self.contact_id     = ""

    @staticmethod
    def _decode(data: bytes) -> str:
        for fn in (gzip.decompress, lambda d: zlib.decompress(d, -15)):
            try:
                return fn(data).decode("utf-8", errors="replace")
            except Exception:
                pass
        return data.decode("utf-8", errors="replace")

    def _headers(self, extra: Optional[Dict] = None) -> Dict:
        h: Dict = {
            "User-Agent":      UA_ANDROID,
            "Accept":          "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate, br",
            "Accept-Language": "en-IN,en-US;q=0.9,en;q=0.8",
            "Content-Type":    "application/json",
            "Origin":          ORIGIN,
            "Referer":         ORIGIN + "/",
            "x-via-device":    "true",
            "app_version":     APP_VERSION,
            "build_number":    BUILD_NUMBER,
            "device_id":       self.device_id,
            "session_id":      self.session_id,
        }
        if self.access_token:
            h["Authorization"] = self.access_token
        if self.security_token:
            h["security_token"] = self.security_token
        if extra:
            h.update(extra)
        return h

    def get_raw(self, url: str, label: str, extra: Optional[Dict] = None) -> Optional[Dict]:
        """GET with full raw response dump."""
        status = 0
        raw    = ""
        try:
            req = ureq.Request(url, headers=self._headers(extra))
            with self.opener.open(req, timeout=25) as r:
                status = r.status
                raw    = self._decode(r.read())
            dump(label, url, raw, status)
            return json.loads(raw)
        except uerror.HTTPError as e:
            status = e.code
            raw    = self._decode(e.read())
            dump(label, url, raw, status)
            try:
                return json.loads(raw)
            except Exception:
                return None
        except Exception as e:
            print(f"  {R}✗ {label}: {e}{RS}")
            return None

    def post_raw(self, url: str, body: Dict, label: str,
                 extra: Optional[Dict] = None) -> Optional[Dict]:
        """POST with full raw response dump."""
        status = 0
        raw    = ""
        data   = json.dumps(body).encode()
        try:
            headers = self._headers(extra)
            headers["Content-Length"] = str(len(data))
            req = ureq.Request(url, data=data, headers=headers, method="POST")

            print(f"\n{TQ}POST BODY ({label}):{RS}")
            print(f"  {W}{json.dumps(body, indent=2)}{RS}")

            with self.opener.open(req, timeout=30) as r:
                status = r.status
                raw    = self._decode(r.read())
            dump(label, url, raw, status)
            return json.loads(raw)
        except uerror.HTTPError as e:
            status = e.code
            raw    = self._decode(e.read())
            dump(label, url, raw, status)
            try:
                return json.loads(raw)
            except Exception:
                return None
        except Exception as e:
            print(f"  {R}✗ {label}: {e}{RS}")
            return None

    def load_tokens(self) -> bool:
        for loc in [TOKENS_FILE, os.path.join(os.path.expanduser("~"), TOKENS_FILE)]:
            if os.path.exists(loc):
                try:
                    with open(loc, encoding="utf-8") as f:
                        t = json.load(f)
                    self.access_token   = t.get("token", "")
                    self.session_id     = t.get("session_id", self.session_id)
                    self.security_token = t.get("security_token", "")
                    self.device_id      = t.get("device_id", self.device_id)
                    self.contact_id     = t.get("contact_id", "")
                    if self.access_token:
                        print(f"{LM}✓ tokens.json loaded{RS}")
                        return True
                except Exception:
                    pass
        return False


# ── Step 1: Security Token ────────────────────────────────────────────────────
def step_security_token(sess: Session) -> bool:
    url = f"{APIV2}/AGL/1.5/A/ENG/FIRE_TV/IN/GETTOKEN"
    print(f"\n{GD}[STEP 1] GETTOKEN (public — no auth){RS}")
    try:
        req = ureq.Request(url, headers={
            "Host":       "apiv2.sonyliv.com",
            "User-Agent": "okhttp/3.14.9",
        })
        status = 0
        with ureq.urlopen(req, timeout=15) as r:
            status = r.status
            raw    = sess._decode(r.read())
        dump("GETTOKEN", url, raw, status)
        data  = json.loads(raw)
        token = data.get("resultObj") or ""
        if token and isinstance(token, str):
            sess.security_token = token
            print(f"  {G}✓ security_token acquired{RS}")
            return True
        print(f"  {Y}⚠ security_token empty in response{RS}")
        return False
    except Exception as e:
        print(f"  {R}✗ GETTOKEN failed: {e}{RS}")
        return False


# ── Step 2: Live Events Tray ──────────────────────────────────────────────────
def step_live_tray(sess: Session) -> List[Dict]:
    """
    Fetch live events from all known Sony tray endpoints.
    Dumps raw response for each.
    Returns list of {id, title, league, is_live, ctype, genres}
    """
    print(f"\n{GD}[STEP 2] LIVE EVENTS TRAY FETCH{RS}")

    tray_urls = [
        (
            "EXTCOLLECTION_3937924064",
            f"{APIV3}/AGL/4.9/R/ENG/WEB/IN/MH/TRAY/EXTCOLLECTION/3937924064"
            f"?layout=portrait_layout&SSR=false&from=0&to=40&kids_safe=false"
        ),
        (
            "EXTCOLLECTION_9014016",
            f"{APIV3}/AGL/4.9/R/ENG/WEB/IN/MH/TRAY/EXTCOLLECTION/9014016"
            f"?layout=portrait_layout&SSR=false&from=0&to=40&kids_safe=false"
        ),
        (
            "LIVELISTING",
            f"{APIV2}/AGL/1.4/R/ENG/WEB/IN/MH/LIVE/LIVELISTING"
        ),
        (
            "LIVELISTING_SPORT",
            f"{APIV2}/AGL/1.4/R/ENG/WEB/IN/MH/LIVE/LIVELISTING?type=SPORT"
        ),
    ]

    items: List[Dict] = []
    seen:  set        = set()

    NON_LIVE_RE = re.compile(
        r"(highlights?|interview|preview|recap|top\s*moments?|best\s*of|"
        r"press\s*conference|magazine|promo|trailer|shorts?|"
        r"part\s*\d|episode|web\s*series)",
        re.I,
    )

    def _walk(containers, source: str):
        for c in (containers or []):
            if not isinstance(c, dict):
                continue
            if c.get("containers"):
                _walk(c["containers"], source)
            m      = c.get("metadata") or {}
            cid    = str(c.get("id") or m.get("contentId") or "").strip()
            league = (m.get("title") or m.get("seriesTitle") or "").strip()
            match  = (m.get("episodeTitle") or "").strip()
            title  = match or league
            if not cid or not title or cid in seen:
                continue
            is_live = bool(m.get("isLive") or m.get("isOnAir") or m.get("isLiveEvent"))
            ctype   = m.get("contentSubtype") or m.get("objectSubtype") or ""
            if NON_LIVE_RE.search(title):
                continue
            seen.add(cid)
            items.append({
                "id":      cid,
                "title":   title,
                "league":  league if league != title else "",
                "is_live": is_live,
                "ctype":   ctype,
                "genres":  m.get("genres") or [],
                "source":  source,
            })

    for label, url in tray_urls:
        data = sess.get_raw(url, label)
        if data and data.get("resultCode") == "OK":
            _walk((data.get("resultObj") or {}).get("containers") or [], label)

    return items


# ── Step 3: VIDEOURL for selected content ID ──────────────────────────────────
def step_videourl(sess: Session, content_id: str):
    """
    Hit all VIDEOURL endpoints for the given content_id.
    Print request URL + raw response for every single one.
    """
    print(f"\n{GD}[STEP 3] VIDEOURL — content_id: {BW}{content_id}{RS}")

    contact_qs = f"?contactId={sess.contact_id}" if sess.contact_id else ""
    ppid       = sess.device_id

    body_base = {
        "actionType":      "play",
        "browser":         "Chrome",
        "deviceId":        sess.device_id,
        "os":              "Android",
        "platform":        "web",
        "hasLAURLEnabled": True,
        "adsParams":       {"Idtype": "uuid", "Is_lat": "0", "ppid": ppid},
    }
    body_tv = {
        "actionType":      "play",
        "browser":         "Android",
        "deviceId":        sess.device_id,
        "os":              "Android",
        "platform":        "sony_android_tv",
        "hasLAURLEnabled": True,
        "adsParams":       {"Idtype": "uuid", "Is_lat": "0", "ppid": ppid},
    }
    body_firetv = {
        "actionType":      "play",
        "browser":         "Android",
        "deviceId":        sess.device_id,
        "os":              "Android",
        "platform":        "fire_tv",
        "hasLAURLEnabled": True,
        "adsParams":       {"Idtype": "uuid", "Is_lat": "0", "ppid": ppid},
    }

    extra_web = {
        "app_version":  "3.6.79",
        "advertiserid": sess.device_id,
    }
    extra_tv = {
        "app_version":     APP_VERSION_TV,
        "advertiserid":    sess.device_id,
        "td_client_hints": json.dumps({
            "os_name": "Android", "os_version": "10",
            "device_make": "Sony", "device_model": "BRAVIA_4K_UR2",
            "display_res": "1080", "viewport_res": "1080",
            "supp_codec": "H264,AAC,EAC3,AC3",
            "audio_decoder": "EAC3,AAC,AC3",
            "hdr_decoder": "SDR",
        }),
    }
    extra_firetv = {
        "app_version":     APP_VERSION_TV,
        "advertiserid":    sess.device_id,
        "td_client_hints": json.dumps({
            "os_name": "Android", "os_version": "10",
            "device_make": "Amazon", "device_model": "AFTMM",
            "display_res": "1080", "viewport_res": "1080",
            "supp_codec": "H264,AAC,EAC3,AC3",
            "audio_decoder": "EAC3,AAC,AC3",
            "hdr_decoder": "SDR",
        }),
    }

    endpoints = [
        # TV endpoints (long-lived tokens)
        (f"VIDEOURL_LIVE_SONY_TV",
         f"{APIV2}/AGL/3.3/SR/ENG/SONY_ANDROID_TV/IN/TN/CONTENT/VIDEOURL/LIVE/{content_id}{contact_qs}",
         body_tv, extra_tv),
        (f"VIDEOURL_VOD_SONY_TV",
         f"{APIV2}/AGL/3.3/SR/ENG/SONY_ANDROID_TV/IN/TN/CONTENT/VIDEOURL/VOD/{content_id}{contact_qs}",
         body_tv, extra_tv),
        (f"VIDEOURL_LIVE_FIRE_TV",
         f"{APIV2}/AGL/3.3/SR/ENG/FIRE_TV/IN/TN/CONTENT/VIDEOURL/LIVE/{content_id}{contact_qs}",
         body_firetv, extra_firetv),
        (f"VIDEOURL_VOD_FIRE_TV",
         f"{APIV2}/AGL/3.3/SR/ENG/FIRE_TV/IN/TN/CONTENT/VIDEOURL/VOD/{content_id}{contact_qs}",
         body_firetv, extra_firetv),
        # Web endpoints
        (f"VIDEOURL_LIVE_WEB",
         f"{APIV2}/AGL/5.0/A/ENG/WEB/IN/MH/CONTENT/VIDEOURL/LIVE/{content_id}{contact_qs}",
         body_base, extra_web),
        (f"VIDEOURL_VOD_WEB",
         f"{APIV2}/AGL/5.0/A/ENG/WEB/IN/MH/CONTENT/VIDEOURL/VOD/{content_id}{contact_qs}",
         body_base, extra_web),
        # Freepreview fallbacks (no auth needed)
        (f"VIDEOURL_LIVE_FREEPREVIEW",
         f"{APIV2}/AGL/5.0/A/ENG/WEB/IN/MH/CONTENT/VIDEOURL/LIVE/{content_id}/freepreview",
         body_base, extra_web),
        (f"VIDEOURL_VOD_FREEPREVIEW",
         f"{APIV2}/AGL/5.0/A/ENG/WEB/IN/MH/CONTENT/VIDEOURL/VOD/{content_id}/freepreview",
         body_base, extra_web),
    ]

    for label, url, body, extra in endpoints:
        sess.post_raw(url, body, label, extra)


# ── Step 4: DETAIL (metadata) ─────────────────────────────────────────────────
def step_detail(sess: Session, content_id: str):
    print(f"\n{GD}[STEP 4] DETAIL — content_id: {BW}{content_id}{RS}")

    detail_urls = [
        (
            "DETAIL_V2_APIV3_MH",
            f"{APIV3}/AGL/4.8/A/ENG/WEB/IN/MH/DETAIL-V2/{content_id}?kids_safe=false&from=0&to=9"
        ),
        (
            "DETAIL_V2_APIV2_DL",
            f"{APIV2}/AGL/2.6/SR/ENG/WEB/IN/DL/DETAIL-V2/{content_id}"
        ),
    ]
    for label, url in detail_urls:
        sess.get_raw(url, label)


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print(f"{GD}SonyLiv Live Events Raw Debugger{RS}\n")

    sess = Session()

    # Load cached tokens if available
    authed = sess.load_tokens()
    if not authed:
        print(f"{Y}tokens.json nahi mila — unauthenticated mode{RS}")
        print(f"{C}Tip: pehle sony.py se login karo, tokens.json generate hoga{RS}\n")

    # Step 1: Always fetch security token
    step_security_token(sess)

    # Step 2: Fetch live events tray
    items = step_live_tray(sess)

    if not items:
        print(f"\n{Y}Koi live event nahi mila trays mein.{RS}")
        cid = input(f"{OR}Manual content ID daalo (ya Enter skip): {RS}").strip()
        if cid.isdigit():
            step_detail(sess, cid)
            step_videourl(sess, cid)
        return

    # Display menu
    print(f"\n{GD}{'═'*50}{RS}")
    print(f"{BW}  LIVE EVENTS{RS}")
    print(f"{GD}{'═'*50}{RS}")
    for i, it in enumerate(items, 1):
        live_badge = f" {R}🔴 LIVE{RS}" if it["is_live"] else ""
        league_str = f"  {VL}[{it['league']}]{RS}" if it["league"] else ""
        src_str    = f"  {CR}({it['source']}){RS}"
        print(f"{LM}{{{i}}}{RS} {it['title']}{live_badge}{league_str}{src_str}")

    print(f"\n{C}(Number select karo — sabhi VIDEOURL + DETAIL raw dump hoga){RS}")
    print(f"{C}(Multiple: 1,2,3 — All: 'all'){RS}")
    choice = input(f"{OR}Select ➤ {RS}").strip()

    if not choice:
        return

    selected: List[Dict] = []
    if choice.lower() in ("all", "*"):
        selected = items[:10]
    elif "," in choice or " " in choice:
        for p in re.split(r"[,\s]+", choice):
            if p.isdigit():
                idx = int(p) - 1
                if 0 <= idx < len(items):
                    selected.append(items[idx])
    elif choice.isdigit() and len(choice) >= 7:
        # Raw content ID pasted
        selected = [{"id": choice, "title": f"Manual:{choice}"}]
    elif choice.isdigit():
        idx = int(choice) - 1
        if 0 <= idx < len(items):
            selected.append(items[idx])

    if not selected:
        print(f"{Y}Invalid selection.{RS}")
        return

    for it in selected:
        cid = it["id"]
        print(f"\n{PK}{'▓'*60}{RS}")
        print(f"{BW}Processing: {it.get('title','?')} [ID: {cid}]{RS}")
        print(f"{PK}{'▓'*60}{RS}")

        step_detail(sess, cid)
        step_videourl(sess, cid)

    print(f"\n{G}Done. Saare raw responses debug_*.json files mein saved hain.{RS}")


if __name__ == "__main__":
    main()
