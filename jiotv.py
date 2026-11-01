import requests
import json
import time
from datetime import datetime, timezone, timedelta

# --- AAPKA LOGIN DATA HARDCODED HAI ---
ACCESS_TOKEN = "kyONv3t8BnCown484bJAx5OO99d2bdsE"
SID = "1067183937"
SNAME = "Jasbir Singh"
PROFILE_ID = "4f7e1724-6780-476a-9d25-91bd4feaecc3"

# Aapke login data se special package ID
BID = "1000001274" 

IST = timezone(timedelta(hours=5, minutes=30))
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36"

def fetch_jwt():
    url = "https://tm.tapi.videoready.tv/auth-service/v3/sampling/token-service/token"
    
    body = {
        "action": "stream",
        "epids": [{"epid": "Subscription", "bid": BID}],
        "samplingExpiry": "ucPtCl63EsD1qBrlIhY9nw==#v2"
    }
    
    device_details = {
        "pl": "web", "os": "WINDOWS", "lo": "en-us", "app": "1.44.7",
        "dn": "PC", "bv": 129, "bn": "CHROME",
        "device_id": "7683d93848b0f472c508e38b1827038a",
        "device_type": "WEB", "device_platform": "PC",
        "device_category": "open",
        "manufacturer": "WINDOWS_CHROME_129", "model": "PC",
        "sname": SNAME,
    }
    
    headers = {
        "accept": "*/*",
        "accept-language": "en-US,en;q=0.9",
        "authorization": f"bearer {ACCESS_TOKEN}",
        "content-type": "application/json",
        "device_details": json.dumps(device_details, separators=(",", ":")),
        "locale": "ENG",
        "platform": "android",  # Android platform use kiya hai jaisa PHP script me tha
        "pragma": "no-cache",
        "profileid": PROFILE_ID,
        "x-device-platform": "PC",
        "x-device-type": "WEB",
        "x-subscriber-id": SID,
        "x-subscriber-name": SNAME,
        "Referer": "https://watch.tataplay.com/",
        "Origin": "https://watch.tataplay.com",
        "User-Agent": USER_AGENT,
    }
    
    print("Fetching JWT from Tata Play...")
    response = requests.post(url, headers=headers, json=body, timeout=15)
    
    if response.status_code != 200:
        print(f"Error: HTTP {response.status_code}")
        print(response.text)
        return
        
    data = response.json().get("data", {})
    jwt = data.get("token")
    expires_in = data.get("expiresIn")
    
    if not jwt:
        print("Token nahi mila. Response:", response.text)
        return
        
    # Expiry calculate karna
    if expires_in:
        expires_sec = int(expires_in)
        if expires_sec > 10000000000: # Agar milliseconds me hai
            expires_sec = expires_sec // 1000
        expire_time = datetime.fromtimestamp(expires_sec, tz=IST).strftime("%d/%m/%Y %I:%M %p")
    else:
        expire_time = "Unknown"

    print("\n" + "="*50)
    print("YOUR JWT TOKEN:")
    print(jwt)
    print("="*50)
    print(f"Expires at: {expire_time} (IST)")
    print("="*50 + "\n")

if __name__ == "__main__":
    fetch_jwt()
