#!/usr/bin/env python3
import requests

URL = "https://pubads.g.doubleclick.net/ssai/event/W499Tna_T1y9td-jD7bw_w/streams"

ZEE5_UA = "Zee5/20.43.12.616 (Linux; Android 11; CPH2223 Build/RP1A.200720.011) ExoPlayerLib/2.18.1"

HEADERS = {
    "Content-Type": "application/x-www-form-urlencoded;charset=utf-8",
    "Origin": "https://imasdk.googleapis.com",
    "Referer": "https://imasdk.googleapis.com/",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "User-Agent": ZEE5_UA,
}

# Pura payload ek hi string mein (jaisa aapne diya)
PAYLOAD = "vid=0-9-zeebusiness&cust_params=platform_name%3Dandroid_app%26app_version%3D204312616%26user_display_language%3Den%26user_content_language%3Den%2Chi%2Cpa%26brand%3DOPPO%26model%3DCPH2223%26user_type%3Dpremium%26age%3D27%26gender%3DMale%26uid%3D4a0d43fb-ce63-4b7e-ba65-32c87d758a56%26zid%3D4a0d43fb-ce63-4b7e-ba65-32c87d758a56%26audio_language%3Dhi&dai-ah=0&tfcd=0&ppid=Z5X_0da74e0e3a506e1f8b51f993d9f1b8ca7a0a921ae0171d7994a9656816901435&auth-token=event%3DLUMV7wj4SkmISKqpzrJJVA~exp%3D1792807783~hma"

resp = requests.post(URL, headers=HEADERS, data=PAYLOAD, timeout=30)

print(f"HTTP {resp.status_code} {resp.reason}")
print("=" * 60)
print("### RESPONSE HEADERS ###")
for k, v in resp.headers.items():
    print(f"{k}: {v}")
print("=" * 60)
print("### RESPONSE BODY ###")
try:
    print(resp.json())
except ValueError:
    print(resp.text)
print("=" * 60)
print(f"Size: {len(resp.content)} bytes")
