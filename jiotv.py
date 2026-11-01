#!/usr/bin/env python3
"""
Tata Play JWT fetcher (Python port of the PHP script).
Flow:
  1. Read login session from  secure/_sessionData
  2. GET  content-detail/pub/api/v6/channels/{id}   -> entitlements
  3. POST auth-service/v3/sampling/token-service/token -> JWT
  4. Cache in cache/jwt_{id} until expiresIn
"""
import json
import os
import sys
import time
import requests
from datetime import datetime, timezone, timedelta

# --- config ---------------------------------------------------------------
IST            = timezone(timedelta(hours=5, minutes=30))
USER_AGENT     = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/129.0.0.0 Safari/537.36")
SESSION_FILE   = "secure/_sessionData"
CHANNELS_FILE  = "secure/TP_Custom.json"
CACHE_DIR      = "cache"
SPECIAL_ID     = "1000001274"
SAMPLING_TOKEN = "ucPtCl63EsD1qBrlIhY9nw==#v2"
DEVICE_ID      = "7683d93848b0f472c508e38b1827038a"   # hard-coded like PHP
DATE_FMT       = "%d/%m/%Y %I:%M %p"

# --- helpers --------------------------------------------------------------
def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def load_credentials():
    """Extract the 5 auth fields from the login JSON."""
    raw = load_json(SESSION_FILE)
    d = raw["data"]
    return {
        "accessToken": d["accessToken"],
        "refreshToken": d.get("refreshToken"),
        "sid":         d["userDetails"]["sid"],
        "sname":       d["userDetails"]["sName"],
        "profileId":   d["userProfile"]["id"],
    }

def to_seconds(v):
    """Convert unix seconds OR milliseconds to seconds."""
    try:
        v = int(v)
    except (TypeError, ValueError):
        return None
    return v // 1000 if v > 10_000_000_000 else v

def find_license_url(channel_id):
    """Look up widevine license_url from the local channels JSON."""
    try:
        channels = load_json(CHANNELS_FILE)
    except FileNotFoundError:
        return None
    for ch in channels:
        if str(ch.get("channel_id")) == str(channel_id):
            return ch.get("license_url")
    return None

# --- API calls ------------------------------------------------------------
def fetch_channel_details(channel_id, auth):
    """GET channel details to obtain the entitlement `bid`."""
    url = (f"https://tm.tapi.videoready.tv/content-detail/pub/api/v6/"
           f"channels/{channel_id}?platform=WEB")

    device_details = {
        "pl": "web", "os": "WINDOWS", "lo": "en-us", "app": "1.44.7",
        "dn": "PC", "bv": 129, "bn": "CHROME",
        "device_id": "",                    # empty in call #1
        "device_type": "WEB", "device_platform": "PC",
        "device_category": "open",
        "manufacturer": "WINDOWS_CHROME_129", "model": "PC",
        "sname": auth["sname"],
    }
    headers = {
        "accept":              "*/*",
        "accept-language":     "en-US,en;q=0.9",
        "authorization":       f"bearer {auth['accessToken']}",
        "cache-control":       "no-cache",
        "device_details":      json.dumps(device_details, separators=(",", ":")),
        "platform":            "web",
        "pragma":              "no-cache",
        "profileid":           auth["profileId"],
        "Referer":             "https://watch.tataplay.com/",
        "Origin":              "https://watch.tataplay.com",
        "Referrer-Policy":     "strict-origin-when-cross-origin",
        "User-Agent":          USER_AGENT,
    }
    r = requests.get(url, headers=headers, timeout=15)
    r.raise_for_status()
    return r.json()

def fetch_jwt(auth, epids):
    """POST to token-service -> returns full JSON response."""
    url = ("https://tm.tapi.videoready.tv/auth-service/v3/"
           "sampling/token-service/token")
    body = {
        "action":          "stream",
        "epids":           epids,
        "samplingExpiry":  SAMPLING_TOKEN,
    }
    device_details = {
        "pl": "web", "os": "WINDOWS", "lo": "en-us", "app": "1.44.7",
        "dn": "PC", "bv": 129, "bn": "CHROME",
        "device_id": DEVICE_ID,             # hard-coded in call #2
        "device_type": "WEB", "device_platform": "PC",
        "device_category": "open",
        "manufacturer": "WINDOWS_CHROME_129", "model": "PC",
        "sname": auth["sname"],
    }
    headers = {
        "accept":              "*/*",
        "accept-language":     "en-US,en;q=0.9",
        "authorization":       f"bearer {auth['accessToken']}",
        "content-type":        "application/json",
        "device_details":      json.dumps(device_details, separators=(",", ":")),
        "locale":              "ENG",
        "platform":            "android",   # <-- as in PHP
        "pragma":              "no-cache",
        "profileid":           auth["profileId"],
        "x-device-platform":   "PC",
        "x-device-type":       "WEB",
        "x-subscriber-id":     auth["sid"],
        "x-subscriber-name":   auth["sname"],
        "Referer":             "https://watch.tataplay.com/",
        "Origin":              "https://watch.tataplay.com",
        "User-Agent":          USER_AGENT,
    }
    r = requests.post(url, headers=headers, data=json.dumps(body), timeout=15)
    r.raise_for_status()
    return r.json()

# --- orchestration --------------------------------------------------------
def get_jwt(channel_id):
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_file = os.path.join(CACHE_DIR, f"jwt_{channel_id}")

    # 1) cache hit?
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached = json.load(f)
            if cached.get("expire"):
                dt = datetime.strptime(cached["expire"], DATE_FMT).replace(tzinfo=IST)
                if dt.timestamp() > time.time():
                    return cached
        except Exception:
            pass  # corrupt cache -> refetch

    # 2) creds
    auth = load_credentials()

    # 3) entitlement bid
    try:
        details = fetch_channel_details(channel_id, auth)
    except Exception as e:
        return {"error": f"channel-details failed: {e}"}

    entitlements = (details.get("data", {})
                            .get("detail", {})
                            .get("entitlements") or [])
    if not entitlements:
        return {"error": "Missing entitlements data."}

    str_ent = [str(x) for x in entitlements]
    if SPECIAL_ID in str_ent:
        epids = [{"epid": "Subscription", "bid": SPECIAL_ID}]
    else:
        epids = [{"epid": "Subscription", "bid": str_ent[0]}]

    # 4) JWT
    try:
        tok = fetch_jwt(auth, epids)
    except Exception as e:
        return {"error": f"token-service failed: {e}"}

    payload = tok.get("data") or {}
    jwt = payload.get("token")
    if not jwt:
        return {"error": tok}

    # 5) format expiry in IST
    secs = to_seconds(payload.get("expiresIn"))
    expire_str = datetime.fromtimestamp(secs, tz=IST).strftime(DATE_FMT) if secs else ""

    result = {
        "Type":     "TP Jwt API (Python)",
        "widevine": find_license_url(channel_id),
        "jwt":      jwt,
        "expire":   expire_str,
        "NOTE":     "Personal Use only!",
    }

    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    return result

# --- CLI ------------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: python tp_jwt.py <channel_id>"}, indent=2))
        sys.exit(1)
    print(json.dumps(get_jwt(sys.argv[1]), indent=2, ensure_ascii=False))
