import json
import base64
import requests
import urllib.parse
import time
import os
import sys
import re
from datetime import datetime, timezone
from http.cookies import SimpleCookie

# ----------------------------------------------------------------------
# Credentials Fetcher from GitHub

CREDS_URL = "https://plain-dust-3e4d.goyal-iptv.workers.dev/?token=Token1234554321"

def decrypt_data(enc_data: str, key: int) -> str:
    raw = base64.b64decode(enc_data)
    decrypted = bytes([b - key for b in raw])
    return decrypted.decode('utf-8', errors='ignore')

def find_key(enc_data: str) -> int:
    for k in range(10):
        try:
            text = decrypt_data(enc_data, k)
            json.loads(text)
            return k
        except Exception:
            continue
    return 1

def fetch_creds_from_url(url: str) -> dict:
    """Fetch credentials dynamically from the provided URL."""
    print(f"[INFO] Fetching credentials from {url}...", file=sys.stderr)
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    content = resp.text.strip()

    # Case 1: File directly contains JSON format
    try:
        return json.loads(content)
    except Exception:
        pass

    # Case 2: File contains base64 encrypted creds string
    # Cleaning up line breaks or quotation marks if present
    cleaned_content = re.sub(r'[^A-Za-z0-9+/=]', '', content)
    
    key = find_key(cleaned_content)
    plain = decrypt_data(cleaned_content, key)
    return json.loads(plain)

# ----------------------------------------------------------------------
# Cookie handling with file storage

COOKIE_FILE = "jtv_cook.json"

def load_cookie() -> dict | None:
    """Load saved cookie data from file, return dict or None."""
    if os.path.exists(COOKIE_FILE):
        try:
            with open(COOKIE_FILE, 'r') as f:
                data = json.load(f)
                if 'cookie' in data and 'cookie_expire' in data:
                    return data
                if 'set_cookie' in data and 'cookie_expire' in data:
                    return {"cookie": data['set_cookie'], "cookie_expire": data['cookie_expire']}
        except Exception:
            pass
    return None

def save_cookie(cookie_str: str, expire_ts: int) -> bool:
    """Save cookie string and expiration timestamp to file."""
    data = {
        "cookie": cookie_str,
        "cookie_expire": expire_ts
    }
    try:
        with open(COOKIE_FILE, 'w') as f:
            json.dump(data, f, indent=4)
        return True
    except Exception:
        return False

def parse_cookie_expiry(set_cookie_header: str) -> int | None:
    """Parse the Set-Cookie header and extract expiration timestamp."""
    cookie = SimpleCookie()
    try:
        cookie.load(set_cookie_header)
    except Exception:
        return None
    for key, morsel in cookie.items():
        if morsel.get('expires'):
            try:
                dt = datetime.strptime(morsel['expires'], '%a, %d %b %Y %H:%M:%S %Z')
                dt = dt.replace(tzinfo=timezone.utc)
                return int(dt.timestamp())
            except ValueError:
                pass
        if morsel.get('max-age'):
            try:
                max_age = int(morsel['max-age'])
                return int(time.time()) + max_age
            except ValueError:
                pass
    return None

# ----------------------------------------------------------------------
# Proxy fetching and helpers

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def get_free_indian_proxies():
    """Fetches a fresh list of free Indian HTTP proxies."""
    print("[INFO] Fetching free Indian proxies...", file=sys.stderr)
    proxy_api_url = "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&proxy_format=protocolipport&format=text&country=in"
    try:
        response = requests.get(proxy_api_url, timeout=10)
        if response.status_code == 200:
            proxies = [p.strip() for p in response.text.split('\n') if p.strip()]
            print(f"[INFO] Found {len(proxies)} proxies.", file=sys.stderr)
            return proxies
    except Exception as e:
        print(f"[WARN] Failed to fetch proxy list: {e}", file=sys.stderr)
    return []

def get_hdnea_cookie(url: str, proxy: str = None) -> tuple[str | None, int | None]:
    """Perform HEAD request and extract __hdnea__ cookie."""
    proxies = {'http': proxy, 'https': proxy} if proxy else None
    try:
        resp = requests.head(
            url,
            allow_redirects=True,
            timeout=30,
            verify=False,
            headers=HEADERS,
            proxies=proxies
        )
        for cookie in resp.cookies:
            if cookie.name == '__hdnea__':
                set_cookie_header = resp.headers.get('Set-Cookie', '')
                expire_ts = parse_cookie_expiry(set_cookie_header)
                if expire_ts is None:
                    expire_ts = int(time.time()) + 3600
                return f"{cookie.name}={cookie.value}", expire_ts

        set_cookie_header = resp.headers.get('Set-Cookie', '')
        if '__hdnea__=' in set_cookie_header:
            parts = set_cookie_header.split(';')
            cookie_str = None
            for p in parts:
                p = p.strip()
                if p.startswith('__hdnea__='):
                    cookie_str = p
                    break
            if cookie_str:
                expire_ts = parse_cookie_expiry(set_cookie_header)
                if expire_ts is None:
                    expire_ts = int(time.time()) + 3600
                return cookie_str, expire_ts
        return None, None
    except Exception:
        return None, None

def post_request(url: str, headers: dict, data: str, proxy: str = None) -> dict | None:
    """Perform a POST request."""
    proxies = {'http': proxy, 'https': proxy} if proxy else None
    headers = headers.copy()
    headers.setdefault('User-Agent', HEADERS['User-Agent'])
    try:
        resp = requests.post(url, headers=headers, data=data, timeout=30, proxies=proxies)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"success": False, "error": str(e)}

# ----------------------------------------------------------------------
# Main logic

def main():
    channel_id = 143

    # 1. Dynamically fetch credentials from GitHub URL
    try:
        cred = fetch_creds_from_url(CREDS_URL)
    except Exception as e:
        print(json.dumps({"success": False, "error": f"Failed to fetch/decrypt credentials from URL: {e}"}))
        return

    # 2. Extract required fields
    user = cred['sessionAttributes']['user']
    access_token = cred['authToken']
    crm = user['subscriberId']
    unique_id = user['unique']
    device_id = cred['deviceId']

    # 3. Build POST data and headers
    post_data = urllib.parse.urlencode({
        'stream_type': 'Seek',
        'channel_id': str(channel_id)
    })

    headers = {
        "Host": "jiotvapi.media.jio.com",
        "Content-Type": "application/x-www-form-urlencoded",
        "appkey": "NzNiMDhlYzQyNjJm",
        "channel_id": str(channel_id),
        "userid": crm,
        "crmid": crm,
        "deviceId": device_id,
        "devicetype": "phone",
        "isott": "true",
        "languageId": "6",
        "lbcookie": "1",
        "os": "android",
        "accesstoken": access_token,
        "subscriberid": crm,
        "uniqueId": unique_id,
        "usergroup": "tvYR7NSNn7rymo3F",
        "User-Agent": HEADERS["User-Agent"],
        "versionCode": "452",
        "Content-Length": str(len(post_data))
    }

    # 4. Request MPD URL
    response = post_request(
        "https://jiotvapi.media.jio.com/playback/apis/v1/geturl?langId=6",
        headers,
        post_data
    )

    if response and isinstance(response, dict) and response.get('mpd', {}).get('result'):
        original_mpd = response['mpd']['result']
        modified_mpd = original_mpd.replace('jiotvbpkmob.cdn.jio.com', 'jiotvmblive.cdn.jio.com')

        # Check saved cookie
        saved_cookie_data = load_cookie()
        cookie_str = None
        cookie_expire = None
        if saved_cookie_data:
            expire_ts = saved_cookie_data.get('cookie_expire')
            if expire_ts and time.time() < expire_ts:
                cookie_str = saved_cookie_data.get('cookie')
                cookie_expire = expire_ts
                print("[INFO] Using saved cookie (valid until {})".format(
                    datetime.fromtimestamp(expire_ts, tz=timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
                ), file=sys.stderr)
            else:
                print("[INFO] Saved cookie expired, fetching new.", file=sys.stderr)

        if cookie_str is None:
            proxies = get_free_indian_proxies()
            found = False
            if proxies:
                for proxy in proxies:
                    print(f"[INFO] Trying proxy: {proxy}", file=sys.stderr)
                    hdnea_cookie, expire = get_hdnea_cookie(modified_mpd, proxy=proxy)
                    if hdnea_cookie:
                        cookie_str = hdnea_cookie
                        cookie_expire = expire
                        print(f"[INFO] Success with proxy: {proxy}", file=sys.stderr)
                        found = True
                        break
                    else:
                        print(f"[WARN] Proxy {proxy} failed", file=sys.stderr)
            if not found:
                print("[INFO] No proxy worked or no proxies; trying directly.", file=sys.stderr)
                cookie_str, cookie_expire = get_hdnea_cookie(modified_mpd, proxy=None)

            if cookie_str:
                if cookie_expire is None:
                    cookie_expire = int(time.time()) + 3600
                save_cookie(cookie_str, cookie_expire)
                print(f"[INFO] Cookie saved to {COOKIE_FILE}", file=sys.stderr)
            else:
                print("[WARN] Could not obtain __hdnea__ cookie", file=sys.stderr)

        result = {
            "code": response.get('code', 200),
            "message": response.get('message', 'success'),
            "cookie": cookie_str,
            "cookie_expire": cookie_expire
        }
        print(json.dumps(result, indent=4))
    else:
        result = {
            "code": response.get('code', 500) if response else 500,
            "message": response.get('message', 'Failed to get MPD URL') if response else 'No response',
            "cookie": None,
            "cookie_expire": None
        }
        print(json.dumps(result, indent=4))

if __name__ == "__main__":
    main()
