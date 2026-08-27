import json
import base64
import requests
import urllib.parse
import time
import os
from datetime import datetime, timezone
from http.cookies import SimpleCookie

# ----------------------------------------------------------------------
# Embedded encrypted credentials (content of creds.jtv)
ENCRYPTED_CREDS = (
    "eyJhdXRoVG9rZW4iOiJleUpoYkdjaU9pSkZVekkxTmlJc0luUjVjQ0k2SWtwWFZDSjkuZXlKa1lYUmhJanA3SW1GMWRHaFViMnRsYmtsa0lqb2laR1ppT1dWa09USXRaV0V3TUMwME9EZzJMVGxqTWpBdE56aGxNREpoWkRjNFpqRTVJaXdpZFhObGNrbGtJam9pWXpJMU56UTJNRE10TldFNU5pMDBNV0ZsTFRsaU0yTXRNbVV3TlRJNU1qWTJNemxoSWl3aWRYTmxjbFI1Y0dVaU9pSktTVThpTENKdmN5STZJbUZ1WkhKdmFXUWlMQ0prWlhacFkyVlVlWEJsSWpvaWNHaHZibVVpTENKaFkyTmxjM05NWlhabGJDSTZJamtpTENKa1pYWnBZMlZKWkNJNklqVXhNVFJpWkRaak1EazNNemRrWXpRaUxDSmxlSFJ5WVNJNkludGNJbTUxYldKbGNsd2lPbHdpUzFCVVpYVmtkM2RxWW5oRGMwOUphamRpWlVreFkxSjVaVEI2Tnk5YWRsVlJkbEp6TWxKYVQyRjNMeTlaVW5wUk0wUkpkVE5KWnoxY0lpeGNJbkJzWVc1a1pYUmhhV3h6WENJNmUxd2lVR0ZqYTJGblpVbHVabTljSWpwYmUxd2ljR3hoYm1sa1hDSTZYQ0l4WENJc1hDSnpkV0p6WTNKcGNIUnBiMjV6ZEdGeWRGd2lPakUyTmpFMU56QXdOemNzWENKemRXSnpZM0pwY0hScGIyNWxibVJjSWpveE9ERTVNelExTXpVMUxGd2ljR3hoYm5SNWNHVmNJanBjSWx3aUxGd2lZblZ6YVc1bGMzTlVlWEJsWENJNlhDSnFhVzljSWl4Y0ltNXZkR1Z6WENJNlhDSmNJbjFkZlN4Y0ltcFViMnRsYmx3aU9sd2laV1F3TlRFek1EUTVOMlJqT0RoaU9XTTBaR1F4TlRReVlXVmxNemczTURndU5EQTNZbVkwWWpFd1l6RmhOVEF5TlRVek1UUTNOREZsWmpkbU56RTFOamt3TVdFNU5UazRPR0ptWlRFNE16TXhZbUl6WmpjeE1HUTFZalEwTVdaak1HTTVNMk5qTkRRME16STJPREV6TjJRM09ESmxaR1V3TTJOak16STVZV015WldZMU1EZzJNemxpTTJNMk1EVTVZamhpTUdZeE5qQmlPVFJrTmpVek1UTTBPR0ppWVdZd09HUXpNRE5sTkROak5tWTBZVGswWkdVek5UbGpNbU13TkRCa01tVmlZek16WlRSbVl6WTFOMll4T1dZellqYzFZak00TkRVeU1EWmtNelprT0dabFpHUTVaakppTURneE1UUXdPRFptTTJZeVlXUXlNVFZoTUdZell6QXlOVEppWVRWbE1tUXlabUptTjJOaFlqZ3hNVFZoTjJGa1lUbG1OakUzWXpjeU5UbGlZbVk1T1RnM01EUmxPVEF4TkdFeE56aGxPRFZrT0dSbE5USXdOV0UxTmpsalpUbG1PREU1WWpZMk1ETTJabU5pTVRFek1qVXpPREptTnpZek16UTBPR0V4T0dWbU1USTVNVEl3TW1NNVl6aGhPV0pqTmpjeU9HUTJOemd5WVRjelpETmhPRGcyT0RZNU0ySm1PRFUxWVRoa05XSTBaR1JqTVRFeE1qaGtOakptTnpJMFptVXhPVGhqTmpGaU16Qmxaak13TlRNME1qUmlNMlkwWmpNeVpXVTJOREUyTlRCaVpqY3dOVFl3TUdWbU9HSmxOV1l4WldJeU9EZzVOREEzTlRsbFlXWTFOekkwWlRRNU5tWmxNR0U1TmpOaU1qUTNOVFppT1RZNFl6SmxPRFpoWkdJek1UVm1ZVFF6TkRnd1pESmtNREU0WldVME5qTmxaVGsxTlRGbFlqTXlOV1JqTnpreU9ERmhNRFkzWVRFeU1qVTRORGMyTlROaFlXUmpZemRoTURRNFpqVXlOV0ZqWmpabE16RXlNemhpTTJJd01EUTJPRGM0WkRjell6bGlOV0UzWkRFek9ERTJZMlZpTXpSaU5XVXdOamN3TTJJME5UUTROMlZtTXpZeU5HRXpOalZoT1dVek0yRTJZek0wT1RoalpUVm1aalV6TnpNNU1tVmtNbVV4T1dFeVpHSm1ObUV3Tnpoak5UVmpOekEwWVdWbFlXTTFNMlZpTnpFeE5tSm1NalUwT0RVNU56TTRabU00WWpobE1qbGNJaXhjSW5WelpYSkVaWFJoYVd4elhDSTZYQ0o1T1hsbksxQlNRVzAxZUV4RWIxaFhabUZUZGxadFprZ3JabVJsYm5oNmJrUTVUSGhuYUdGaGNIRnRaR2QxUzBoR0wybFlWVzFVUjJGVFJVaEtTRkUxTkZsRGVVOTBZa3hqUmpJMlowTndjbE52YlVscVUyaDZVR2xZU3l0eWVEWXJOek56TmxaeU1tZEZNMXB5YXpWWFZuSXljRWMxYTBNNFowVnZOMDVCTlZWbGFFMHdOM0p0YW5sRlRWRXZTVTR2Tkd0NWIwTTBWbFp0Vm1kTlFtVTRkekl3UlhaWk4wSXZRalJyVkdOaWVIUTJlRkZ2TWswellUSmFiVWRNTTJ3Mk5HRXhPRlEyT1VaTGQzSmtUR056YlV4blFXMU9URmxIWnpOcVdWQllOR1k0V1ROb2NFWlNhVE5pVkRFd2FHMDNWVGhMUldKNlUyd3plbG8yVERCSVNUQlJOSEFyWnpJMlEzWlZkMFl6Y1dkdFJuSm5TR3RCWVU1emJTdEtRMWR6V0dWaU1UTkJkVVZDZDFselFUMDlYQ0o5SWl3aWMzVmljMk55YVdKbGNrbGtJam9pTnpBMU5EWTVNak15T1NJc0ltRndjRTVoYldVaU9pSlNTa2xNWDBwcGIxUldJaXdpZG1WeWMybHZiaUk2SW5ZeExqRWlMQ0p3YkdGMFptOXliU0k2SWlKOUxDSmxlSEFpT2pFM09EYzROVEkxTlRVc0ltbGhkQ0k2TVRjNE56Z3dPVE0xTlgwLjQ0WTV3YjBjUktUMDh6OFhLbTlsNlE2MG54cnhodnhTUWZIQmFZNFFRTzVVajNxUE9hSElqY2RzeUpCSVdmOU84TWxyMlBBSmZyZktGcnZiNXBjUmhnIiwicmVmcmVzaFRva2VuIjoiODdiOWQ5MGMtNjc1OS00NjAzLTk1MTgtOTNlMmYyZDI2OTBlIiwic3NvVG9rZW4iOiJleUpoYkdjaU9pSklVekkxTmlJc0luUjVjQ0k2SWtwWFZDSjkuZXlKamNtVmhkR1ZrUm05eUlqb2lTbWx2VkZZaUxDSmtaWFpwWTJWSlpDSTZJalV4TVRSaVpEWmpNRGszTXpka1l6UWlMQ0pwWVhRaU9qRTNPRGMwTlRrNE1EWXNJbk5KWkNJNklsVXlSbk5rUjFacldERXZVbkZ3YVdwbFZqTTBjR0pUVmxadWVYTjBibGRGU1ZFNE4wdHBTR3RTTlZFOUlpd2lkVzVwY1hWbElqb2lZekkxTnpRMk1ETXROV0U1TmkwME1XRmxMVGxpTTJNdE1tVXdOVEk1TWpZMk16bGhJaXdpZFhObGNsUjVjR1VpT2lKS1NVOGlmUS5RS3kybkpTVlNhUnMzcTVOX2EwZTBMUHllVzJ5cXRJb1Nmbm9GaU9tVG9rIiwic2Vzc2lvbkF0dHJpYnV0ZXMiOnsidXNlciI6eyJjb21tb25OYW1lIjoiS3Jpc2hhbiBLdW1hciIsIm1vYmlsZSI6Iis5MTc5NzMyODM3NjgiLCJwcmVmZXJyZWRMb2NhbGUiOiJlbi1VUyIsInNzb0xldmVsIjoiMjAiLCJzdWJzY3JpYmVySWQiOiI3MDU0NjkyMzI5IiwidWlkIjoia3Jpc2hhbmt1bWFyMjgwMyIsInVuaXF1ZSI6ImMyNTc0NjAzLTVhOTYtNDFhZS05YjNjLTJlMDUyOTI2NjM5YSJ9fSwialRva2VuIjoiZWQwNTEzMDQ5N2RjODhiOWM0ZGQxNTQyYWVlMzg3MDguNDA3YmY0YjEwYzFhNTAyNTUzMTQ3NDFlZjdmNzE1NjkwMWE5NTk4OGJmZTE4MzMxYmIzZjcxMGQ1YjQ0MWZjMGM5M2NjNDQ0MzI2ODEzN2Q3ODJlZGUwM2NjMzI5YWMyZWY1MDg2MzliM2M2MDU5YjhiMGYxNjBiOTRkNjUzMTM0OGJiYWYwOGQzMDNlNDNjNmY0YTk0ZGUzNTljMmMwNDBkMmViYzMzZTRmYzY1N2YxOWYzYjc1YjM4NDUyMDZkMzZkOGZlZGQ5ZjJiMDgxMTQwODZmM2YyYWQyMTVhMGYzYzAyNTJiYTVlMmQyZmJmN2NhYjgxMTVhN2FkYTlmNjE3YzcyNTliYmY5OTg3MDRlOTAxNGExNzhlODVkOGRlNTIwNWE1NjljZTlmODE5YjY2MDM2ZmNiMTEzMjUzODJmNzYzMzQ0OGExOGVmMTI5MTIwMmM5YzhhOWJjNjcyOGQ2NzgyYTczZDNhODg2ODY5M2JmODU1YThkNWI0ZGRjMTExMjhkNjJmNzI0ZmUxOThjNjFiMzBlZjMwNTM0MjRiM2Y0ZjMyZWU2NDE2NTBiZjcwNTYwMGVmOGJlNWYxZWIyODg5NDA3NTllYWY1NzI0ZTQ5NmZlMGE5NjNiMjQ3NTZiOTY4YzJlODZhZGIzMTVmYTQzNDgwZDJkMDE4ZWU0NjNlZTk1NTFlYjMyNWRjNzkyODFhMDY3YTEyMjU4NDc2NTNhYWRjYzdhMDQ4ZjUyNWFjZjZlMzEyMzhiM2IwMDQ2ODc4ZDczYzliNWE3ZDEzODE2Y2ViMzRiNWUwNjcwM2I0NTQ4N2VmMzYyNGEzNjVhOWUzM2E2YzM0OThjZTVmZjUzNzM5MmVkMmUxOWEyZGJmNmEwNzhjNTVjNzA0YWVlYWM1M2ViNzExNmJmMjU0ODU5NzM4ZmM4YjhlMjkiLCJzc29MZXZlbCI6IjIwIiwibGJDb29raWUiOiIxIiwibmV3VXNlciI6ZmFsc2UsImlwIjoiM2U3NTU2OTU3ZjFkN2RkY2NhMzEwMzM4YjU5NTE2NTQiLCJkZXZpY2VJZCI6IjUxMTRiZDZjMDk3MzdkYzQiLCJhbmFseXRpY3NJZCI6ImMyNTc0NjAzLTVhOTYtNDFhZS05YjNjLTJlMDUyOTI2NjM5YSIsInByb2ZpbGVJZCI6IiIsIm5hbWUiOiIifQ=="
)

# ----------------------------------------------------------------------
# Decryption functions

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

def get_cred() -> dict:
    key = find_key(ENCRYPTED_CREDS)
    plain = decrypt_data(ENCRYPTED_CREDS, key)
    return json.loads(plain)

# ----------------------------------------------------------------------
# Cookie handling with file storage

COOKIE_FILE = "jtv_cook.json"   # changed filename

def load_cookie() -> dict | None:
    """Load saved cookie data from file, return dict or None."""
    if os.path.exists(COOKIE_FILE):
        try:
            with open(COOKIE_FILE, 'r') as f:
                data = json.load(f)
                # now we expect "cookie" and "cookie_expire"
                if 'cookie' in data and 'cookie_expire' in data:
                    return data
                # backward compatibility: if old key "set_cookie" is present, convert
                if 'set_cookie' in data and 'cookie_expire' in data:
                    return {"cookie": data['set_cookie'], "cookie_expire": data['cookie_expire']}
        except Exception:
            pass
    return None

def save_cookie(cookie_str: str, expire_ts: int) -> bool:
    """Save cookie string and expiration timestamp to file. Return True on success."""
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
    """Parse the Set-Cookie header and extract expiration as Unix timestamp."""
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
    """Fetches a fresh list of free Indian HTTP proxies from ProxyScrape."""
    print("Fetching free Indian proxies...")
    proxy_api_url = "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&proxy_format=protocolipport&format=text&country=in"
    try:
        response = requests.get(proxy_api_url, timeout=10)
        if response.status_code == 200:
            # Split the text by newlines and filter out empty strings
            proxies = [p.strip() for p in response.text.split('\n') if p.strip()]
            print(f"Found {len(proxies)} proxies.")
            return proxies
    except Exception as e:
        print(f"Failed to fetch proxy list: {e}")
    return []

def get_hdnea_cookie(url: str, proxy: str = None) -> tuple[str | None, int | None]:
    """Perform a HEAD request and extract __hdnea__ cookie and its expiration.
       Optionally use a proxy (string like 'http://ip:port').
    """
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
        # manual fallback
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

# ----------------------------------------------------------------------
# HTTP POST helper

def post_request(url: str, headers: dict, data: str, proxy: str = None) -> dict | None:
    """Perform a POST request, optionally using a proxy."""
    proxies = {'http': proxy, 'https': proxy} if proxy else None
    # Merge with default headers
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
    import sys
    channel_id = 143

    # 1. Decrypt credentials
    try:
        cred = get_cred()
    except Exception as e:
        print(json.dumps({"success": False, "error": f"Failed to decrypt credentials: {e}"}))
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
        "User-Agent": HEADERS["User-Agent"],   # added desktop UA
        "versionCode": "452",
        "Content-Length": str(len(post_data))
    }

    # 4. Get MPD URL (without proxy – you may also proxy this if needed)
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
                print("[INFO] Saved cookie expired or invalid, fetching new.", file=sys.stderr)

        if cookie_str is None:
            # --- PROXY LOGIC STARTS HERE ---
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
                print("[INFO] No proxy worked or no proxies; trying without proxy.", file=sys.stderr)
                cookie_str, cookie_expire = get_hdnea_cookie(modified_mpd, proxy=None)

            if cookie_str:
                if cookie_expire is None:
                    cookie_expire = int(time.time()) + 3600
                # Save to file
                saved_ok = save_cookie(cookie_str, cookie_expire)
                if saved_ok:
                    print(f"[INFO] Cookie saved to {COOKIE_FILE}", file=sys.stderr)
                else:
                    print(f"[ERROR] Failed to save cookie to {COOKIE_FILE}", file=sys.stderr)
            else:
                print("[WARN] Could not obtain __hdnea__ cookie", file=sys.stderr)

        # Output result with key "cookie"
        result = {
            "code": response.get('code', 200),
            "message": response.get('message', 'success'),
            "cookie": cookie_str,
            "cookie_expire": cookie_expire
        }
        print(json.dumps(result, indent=4))
    else:
        # error case
        result = {
            "code": response.get('code', 500) if response else 500,
            "message": response.get('message', 'Failed to get MPD URL contact @CloudPlay') if response else 'No response',
            "cookie": None,
            "cookie_expire": None
        }
        print(json.dumps(result, indent=4))

if __name__ == "__main__":
    main()
