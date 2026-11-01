import requests
import json
from datetime import datetime, timezone, timedelta

# --- CREDENTIALS ---
# Note: accessToken expire ho sakta hai, isliye hum refreshToken ka use karenge
REFRESH_TOKEN = "cj0ODp1iurutIgRfmQut9g4Wa\/4HXsOveYqNA21RKI5Em9XR62cMl3c5YbeZx5hi"
SID = "1067183937"
SNAME = "Jasbir Singh"
PROFILE_ID = "4f7e1724-6780-476a-9d25-91bd4feaecc3"
BID = "1000001274" 
DEVICE_ID = "YVJNVFZWVlZ7S01UZmRZTWNNQ3lHe0RvS0VYS0NHSwA" # Akamai bot detection bypass ke liye

IST = timezone(timedelta(hours=5, minutes=30))
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36"

def get_fresh_access_token():
    print("Refreshing Access Token...")
    url = "https://tm.tapi.videoready.tv/auth-service/v3/oauth/token"
    headers = {
        "accept": "*/*",
        "content-type": "application/json",
        "user-agent": USER_AGENT,
        "origin": "https://watch.tataplay.com",
        "referer": "https://watch.tataplay.com/"
    }
    body = {
        "grant_type": "refresh_token",
        "refresh_token": REFRESH_TOKEN
    }
    res = requests.post(url, headers=headers, json=body, timeout=15)
    if res.status_code == 200:
        return res.json()["data"]["accessToken"]
    else:
        print(f"Token Refresh Failed: {res.text}")
        return None

def fetch_jwt(access_token):
    url = "https://tm.tapi.videoready.tv/auth-service/v3/sampling/token-service/token"
    
    body = {
        "action": "stream",
        "epids": [{"epid": "Subscription", "bid": BID}],
        "samplingExpiry": "ucPtCl63EsD1qBrlIhY9nw==#v2"
    }
    
    device_details = {
        "pl": "web", "os": "WINDOWS", "lo": "en-us", "app": "1.44.7",
        "dn": "PC", "bv": 129, "bn": "CHROME",
        "device_id": DEVICE_ID,
        "device_type": "WEB", "device_platform": "PC",
        "device_category": "open",
        "manufacturer": "WINDOWS_CHROME_129", "model": "PC",
        "sname": SNAME,
    }
    
    # Akamai Bot Manager ko bypass karne ke liye updated headers
    headers = {
        "accept": "*/*",
        "accept-language": "en-GB,en-US;q=0.9,en;q=0.8",
        "authorization": f"bearer {access_token}",
        "content-type": "application/json",
        "device_details": json.dumps(device_details, separators=(",", ":")),
        "kp": "false",
        "locale": "ENG",
        "origin": "https://watch.tataplay.com",
        "platform": "android",  # Android platform bypass
        "profileid": PROFILE_ID,
        "referer": "https://watch.tataplay.com/",
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "cross-site",
        "sec-gpc": "1",
        "user-agent": USER_AGENT,
        "x-device-id": DEVICE_ID,
        "x-device-platform": "PC",
        "x-device-type": "WEB",
        "x-subscriber-id": SID,
        "x-subscriber-name": SNAME,
    }
    
    print("Fetching JWT...")
    response = requests.post(url, headers=headers, json=body, timeout=15)
    
    if response.status_code != 200:
        print(f"Error: HTTP {response.status_code}")
        print(response.text)
        return
        
    data = response.json().get("data", {})
    jwt = data.get("token")
    
    if not jwt:
        print("Token nahi mila. Response:", response.text)
        return
        
    print("\n" + "="*50)
    print("YOUR JWT TOKEN:")
    print(jwt)
    print("="*50 + "\n")

if __name__ == "__main__":
    # Pehle naya access token lao
    fresh_token = get_fresh_access_token()
    
    if fresh_token:
        # Fir JWT fetch karo
        fetch_jwt(fresh_token)
