import asyncio
import httpx
import json
import base64
import hashlib
from datetime import datetime

# ── Device profile (same as original) ───────────────────────────────────────
DEVICE_ID   = "5d4ea872-7d2b-40b4-9835-cc2d5cfd37c3"
DEVICE_NAME = "OP4F11L1"
DEVICE_MODEL = "CPH2223"
DEVICE_MFR  = "OPPO"
DEVICE_BRAND = "OPPO"
DEVICE_OS   = "13"
APP_DEVICE_ID = "6a113481-f524-4f58-a5e4-50ea5749b435"

# ── 1. DD Token (local generation) ──────────────────────────────────────────
dd_payload = {
    "schema_version": "1",
    "os_name": "Android OS",
    "os_version": DEVICE_OS,
    "platform_name": "android",
    "platform_version": "33",
    "device_name": f"{DEVICE_MFR}{DEVICE_MODEL}",
    "app_device_id": APP_DEVICE_ID,
    "app_name": "android_app",
    "app_version": "39.61.0",
    "player_capabilities": {
        "audio_channel": ["STEREO"],
        "video_codec": ["H264"],
        "container": ["FMP4", "MATROSKA", "TS", "WEBM"],
        "package": ["DASH", "HLS", "MSS"],
        "resolution": ["SD", "HD", "FHD"],
        "dynamic_range": ["SDR"]
    },
    "security_capabilities": {
        "encryption": ["WIDEVINE_AES_CBCS", "WIDEVINE_AES_CTR"],
        "widevine_security_level": ["L1"],
        "hdcp_version": ["HDCP-2.3"]
    }
}

DD_TOKEN = base64.b64encode(
    json.dumps(dd_payload, separators=(",", ":")).encode()
).decode()

ESK_RAW = f"{DEVICE_ID}__HOBNPuy7H3T5meJJAfyLkJlHaX2dXeEB__1790933073"
ESK = base64.b64encode(ESK_RAW.encode()).decode()

# ── Shared headers ──────────────────────────────────────────────────────────
DEVICE_HEADERS = {
    "app-name": "ZEE5",
    "app-version": "39.61.0",
    "app-version-code": "204312616",
    "app-build-type": "release",
    "app-signature-sha1": "22:3C:73:66:3F:2C:8C:78:E9:49:BD:47:3B:B2:52:C0:5D:9A:29:17",
    "app-identifier": "com.graymatrix.did",
    "device-name": DEVICE_NAME,
    "device-model": DEVICE_MODEL,
    "device-manufacturer": DEVICE_MFR,
    "device-brand": DEVICE_BRAND,
    "device-os-version": DEVICE_OS,
    "device-platform": "android_mobile",
    "device-rooted": "false",
    "device-identifier": DEVICE_ID,
    "x-z5-appplatform": "mobile_android",
    "x-z5-appversion": "39.61.0",
    "g_id": "754f0e8e-b476-456f-99dc-255afcfd5ade",
    "accept-encoding": "gzip",
}

# ── Fetch X-access-token (platform_token) ───────────────────────────────────
async def fetch_x_access_token(client):
    r = await client.get(
        "https://launchapi.zee5.com/appconfig",
        params={
            "country": "IN", "state": "PB",
            "platform_name": "android_app",
            "lang": "en", "version": "1"
        },
        headers={
            **DEVICE_HEADERS,
            "host": "launchapi.zee5.com",
            "user-agent": "okhttp/5.3.2"
        }
    )
    r.raise_for_status()
    data = r.json()
    return data["platform_token"]["token"]

# ── Fetch guest_token (jo aage authorization mein use hota hai) ─────────────
async def fetch_guest_token(client, platform_token):
    r = await client.post(
        "https://useraction.zee5.com/user/",
        headers={
            **DEVICE_HEADERS,
            "host": "useraction.zee5.com",
            "content-type": "application/json; charset=UTF-8",
            "authorization": f"Bearer {platform_token}",
            "user-agent": "okhttp/5.3.2",
        },
        json={"user": {"apikey": "6BAE650FFC9A3CAA61CE54D", "aid": DEVICE_ID}}
    )
    r.raise_for_status()
    return r.json()["guest_user"]

# ── Main ─────────────────────────────────────────────────────────────────────
async def main():
    async with httpx.AsyncClient(http2=True, timeout=15.0) as client:
        print("Fetching X-access-token...")
        platform_token = await fetch_x_access_token(client)

        print("Fetching guest token...")
        guest_token = await fetch_guest_token(client, platform_token)

        # Authorization token = "Bearer " + platform_token (jo useraction par use hota hai)
        auth_token = f"Bearer {platform_token}"

        print("\n" + "=" * 60)
        print("  TOKENS")
        print("=" * 60)
        print(f"\n[1] DD TOKEN (x-dd-token):\n{DD_TOKEN}")
        print(f"\n[2] X-ACCESS-TOKEN:\n{platform_token}")
        print(f"\n[3] AUTHORIZATION TOKEN:\n{auth_token}")
        print(f"\n[BONUS] Guest Token (x-z5-guest-token):\n{guest_token}")
        print("\n" + "=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
