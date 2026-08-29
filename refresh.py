import json
import time
import datetime
import requests
import os
import random

# File paths
FILE_PATH = 'Star_channels.json'
PROXY_URL = "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&proxy_format=protocolipport&format=text&country=in"

def fetch_indian_proxies():
    """ProxyScrape API se Indian Proxies fetch karta hai"""
    print("🌐 Fetching Indian proxies from ProxyScrape...")
    try:
        resp = requests.get(PROXY_URL, timeout=10)
        if resp.status_code == 200:
            # Lines split karke empty strings filter out karna
            proxies = [line.strip() for line in resp.text.splitlines() if line.strip()]
            print(f"✅ Found {len(proxies)} Indian proxies.")
            return proxies
    except Exception as e:
        print(f"❌ Failed to fetch proxies: {e}")
    return []

def get_working_proxy_session(proxy_list):
    """List se random proxy check karta hai jo chal rahi ho"""
    # Randomly shuffle karte hain taaki har baar alag proxy try ho
    random.shuffle(proxy_list)
    
    for proxy in proxy_list[:15]: # Max 15 proxies test karenge fast execution ke liye
        formatted_proxy = proxy if "://" in proxy else f"http://{proxy}"
        proxies_dict = {
            "http": formatted_proxy,
            "https": formatted_proxy
        }
        try:
            # Fast test check (3 second timeout)
            test_resp = requests.get("https://httpbin.org/ip", proxies=proxies_dict, timeout=3)
            if test_resp.status_code == 200:
                print(f"🎯 Working Proxy Selected: {formatted_proxy}")
                session = requests.Session()
                session.proxies = proxies_dict
                return session
        except Exception:
            continue
            
    print("⚠️ No working proxy found from list! Fallback to Direct Connection.")
    return requests.Session()


def get_special_stream_logic(session, bts_url):
    """
    Checks if token expiry is near (<= 5 hours remaining).
    If yes, sends a GET request via PROXY to extract new Set-Cookie header.
    """
    if '?' not in bts_url:
        return bts_url

    try:
        url_parts = bts_url.split('?')
        base_link = url_parts[0]
        master_cookie = url_parts[1]
        
        should_refresh = False
        if "exp=" in master_cookie:
            current_time = int(time.time())
            exp_str = master_cookie.split("exp=")[1].split("~")[0].strip()
            expiry_time = int(exp_str)
            diff = expiry_time - current_time
            
            # 5 ghante (18000 seconds) se kam expiry par trigger hoga
            if diff <= 18000:
                should_refresh = True
            else:
                print(f"  └─ Token still valid (Remaining: {diff // 3600}h {(diff % 3600) // 60}m). Skipping HTTP refresh.")

    except Exception as e:
        print(f"  └─ Error parsing URL expiry: {e}")
        return bts_url

    if should_refresh:
        print("  └─ Token expiring soon. Fetching new cookie via Proxy...")
        try:
            headers = {"User-Agent": "JioTV.Plus/1.0.6.9 (Linux;Android 7.1.2) ExoPlayerLib/2.11.4"}
            # Proxy request
            resp = session.get(bts_url, headers=headers, timeout=12, stream=True)
            
            if "Set-Cookie" in resp.headers:
                new_c = resp.headers["Set-Cookie"].split(';')[0]
                updated_url = f"{base_link}?{new_c}"
                print("  └─ ✅ Cookie refreshed successfully!")
                return updated_url
            else:
                print("  └─ ⚠️ Set-Cookie header not found in response.")
        except Exception as e:
            print(f"  └─ ❌ Error fetching new cookie with proxy: {e}")

    return bts_url


def main():
    print("🔄 JioTV+ Link Refresher Started...\n")

    if not os.path.exists(FILE_PATH):
        print(f"❌ Error: '{FILE_PATH}' file nahi mili.")
        return

    try:
        with open(FILE_PATH, 'r', encoding='utf-8') as f:
            pllive_data = json.load(f)
    except Exception as e:
        print(f"❌ Error loading JSON: {e}")
        return

    # Proxies fetch karna
    proxy_list = fetch_indian_proxies()
    session = get_working_proxy_session(proxy_list)

    refreshed_count = 0
    all_expiries = []

    for item in pllive_data:
        c_id = item.get('id')
        url = item.get('url', '')

        if url and "jiotvpllive.cdn.jio.com" in url.lower():
            print(f"📺 Processing Channel ID: {c_id}")
            
            updated_url = get_special_stream_logic(session, url)
            item['url'] = updated_url
            refreshed_count += 1

            try:
                exp_val = int(updated_url.split("exp=")[1].split("~")[0].strip())
                all_expiries.append(exp_val)
            except Exception:
                pass

    # Updated JSON save karna
    with open(FILE_PATH, 'w', encoding='utf-8') as f:
        json.dump(pllive_data, f, indent=4)

    print(f"\n✨ Done! Total {refreshed_count} JioTV+ channels checked/updated.")

    if all_expiries:
        earliest_expiry = min(all_expiries)
        refresh_timestamp = earliest_expiry - 1800
        
        readable_time = datetime.datetime.fromtimestamp(
            refresh_timestamp, 
            tz=datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        ).strftime('%Y-%m-%d %I:%M:%S %p')
        
        print(f"⏰ NEXT SCHEDULED REFRESH: {readable_time}")


if __name__ == "__main__":
    main()
