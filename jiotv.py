#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZEE5 Full DRM Extractor (Android TV Profile + Widevine Decryption)
"""

import sys
import json
import base64
import requests
import urllib3
import xml.etree.ElementTree as ET
from pywidevine import Cdm
from pywidevine.device import Device, DeviceTypes
from pywidevine.pssh import PSSH

urllib3.disable_warnings()

# ═════════════════════════════════════════════════════════════════════════════
#  CONSTANTS & DEVICE PROFILES (ANDROID TV)
# ═════════════════════════════════════════════════════════════════════════════
PLAYBACK_URL   = "https://spapi.zee5.com/singlePlayback/v2/getDetails/secure"
LICENSE_URL    = "https://spapi.zee5.com/widevine/getlicense"
APPCONFIG_URL  = "https://launchapi.zee5.com/appconfig"
USERACTION_URL = "https://useraction.zee5.com/user/"
GUEST_REG_URL  = "https://auth.zee5.com/v1/user/guestUserRegistration"

# --- ANDROID TV DEVICE PROFILE ---
DEVICE_ID     = "a9f3c2d1-7b4e-4f8a-b6c5-2d1e3f4a5b6c"
DEVICE_NAME   = "sdk_gphone16k_x86_64"
DEVICE_MODEL  = "sdk_gphone16k_x86_64"
DEVICE_MFR    = "Google"
DEVICE_BRAND  = "google"
DEVICE_OS     = "17"
APP_DEVICE_ID = "b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e"
APP_VERSION   = "5.78.8"
APP_VERSION_CODE = "50070008"
ESK_KEY_TV    = "HOBNPuy7H3T5meJJAfyLkJlHaX2dXeEB"
ATV_UA        = f"Dalvik/2.1.0 (Linux; U; Android {DEVICE_OS}; {DEVICE_MODEL} Build/UPP1.230905.013)"

WEB_DEVICE_ID  = "8d94eb97-73be-441d-a77b-76d72cc4ee75"
WEB_UID        = "8a3ed4e0-d40e-4ef9-913e-34cf58ac52a4"
WEB_UA         = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/104.0.0.0 Safari/537.36"
MACOS_DD_TOKEN = "eyJvc19uYW1lIjoiQW5kcm9pZCIsIm9zX3ZlcnNpb24iOiIxNyIsInBsYXRmb3JtX25hbWUiOiJHb29nbGUiLCJwbGF0Zm9ybV92ZXJzaW9uIjoiMzciLCJkZXZpY2VfbmFtZSI6InNka19ncGhvbmUxNmtfeDg2XzY0IiwiZGV2aWNlX3R5cGUiOiJ0diIsImFwcF9uYW1lIjoiY3R2X2FuZHJvaWQiLCJhcHBfdmVyc2lvbiI6IjUuNzguOCIsInBsYXllcl9jYXBhYmlsaXRpZXMiOnsiYXVkaW9fY2hhbm5lbCI6WyJET0xCWV9BVE1PUyIsIkRPSkJZX0RJR0lUQUxfUExVUyIsIkFBQyIsIlNURVJFTyJdLCJ2aWRlb19jb2RlYyI6WyJIRVZDIiwiQVZDIiwiSDI2NCIsIlZQOSJdLCJyZXNvbHV0aW9uIjpbIkhEIiwiRkhEIiwiVUhEIl0sImR5bmFtaWNfcmFuZ2UiOlsiU0RSIiwiSERSMTAiLCJEb2xieVZpc2lvbiJdfSwic2VjdXJpdHlfY2FwYWJpbGl0aWVzIjp7ImVuY3J5cHRpb24iOlsid0lERVZJTkVfQUVTX0NUUiIsIndJREVWSU5FX0FFU19DQkNTIl0sIndpZGV2aW5lX3NlY3VyaXR5X2xldmVsIjpbIkwxIl0sImhkY3BfdmVyc2lvbiI6WyJIREpQX1YyXzIiXX19"

EMBEDDED_PRIVKEY = """-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA4dEBkfGhaiEflwtV1eUZg2QMSazx4EzTttdAeggxzfaGD0rF
1Y6Gieo49WGJnj+9UlTHUeLhMl67+ad7YjnKREEyQFR1Ji95jMlhAk4y0JY3Oh15
fvN2h8zRDUgdqSrWa3dO04Qn1vlVirNENQylAc3Ee6r9upjf4nA92fsOmMEfK2V/
4w6rvNJ5YMrzn9yqoFhIY5J1o+xx/6yRZHILf5SVxbqZ3NrpZXHhDF66Oz4ykzMg
oQsU5Hw6ghiZmTx/E102f132pfgUzI0dwRvwvTAIFmblX3ymhb+aRQA1nm9iSwTY
2NnhcZ1uvZrtk93hGuJbN2yXXbcc49a1dkhaGwIDAQABAoIBAF83Axv4D/ERhWHp
WCiH4MGbgmjgYN6MVmrOiTPLV8C6FV3GT/OTlJv7ZEfm+CF/S8M21xJqgTz9X/JN
EcPhjS1JdjhUxE61DuHzmZFgyqFT7XZ2Lh/+5TgufulEQqltVBrdJCIgo7HL0Sta
GkTqD3tauWHRwAmZYzF11UafytBSNxpJP+hUWHbhFRCOiH0pIdpC6W7CGCVCewE9
nYgcrquq6Qczu5o50X79yg9VrqBysZssDO74L4xuG8wd+7V0VFQUk9TM7FVs6MBK
HuFSgeJS4tePYGhzEikH5rT8l9QbnNdG5cFKFKG5S9IvdBCwst5npFgSer3w5sXe
Uaj4mekCgYEA9FyKB3pAFBnsvEpNjMWAxhwSGFrTX4A2EsKqJK6g8zDdsCFm7uTB
Lt4IspEN22j+GF2GcQAt9j1IBJlMwWkbkeM53WMXptnx/B1SfBP/B6/3trK0ZxbC
fNjcUbn/1OgEUuDKhU8ihWLFq1e/2621QzjrgHqR1wroCyCqquzcDrkCgYEA7JJZ
n2ft3+FluRIQuVbAdFtk0CFks7bYDJ0+d650VwlFFeXMbpvySNr4du46+/lpV1JY
ddkPDGzHQNDWL1J+VrBLS7hlVgO8aHJbDxvwzB8RxxTPriFXS4x0Hct0K/TI5/zm
V5gKQ9H6bd8oVcC0vZfBA4MBoA6qUj9WkV01JXMCgYAdlDoND6pEBKNYY3IhsSKW
WH2EPzJI5B8nhDLOP+kxpt+e21w3XK9Zufy5iL9xqLLhRijo8smdfeuCyv+0hcGV
ljjB6KXLR6R4DSCX7l+3kYBduCIIPIQMUr/QkMA8CF3FnnpFSr/1/2/H/tY1hEBl
w7UWF0AiFKrj9e9Sw1sb2QKBgC8Pae6w8PwBTYgEVPlZjY1YBPT2P58Ud2QC/8M1
HAWYXXrerM0wDoF5tcWK3Ib1dYQeaGSBGmJBXV3CbWkagvFhvojAlMAInDk2znBy
AXPJlnLA7BNapI/tz8eBiomX90NW5sd0Ak69fZDPvKlaXVn9zzKQpAkgAbe8y868
+O6LAoGBALSGhzrIQ35ZDSOGMrpEDGviub882IFlvdUY57qlTjFjm/7PiIIwtpJg
mdFsbLM+HT0YLdKcXrMPqxemsrL67Pq4DurpZ/3cwl5306WVozrEdOI/y5UZmsaM
KEAWd672ERnMLDEB9zz4E45pFwHWisFGljginly9ed91pXT60P8X
-----END RSA PRIVATE KEY-----"""

EMBEDDED_CLIENT_ID_B64 = (
    "CAESngsK3gMIAhIQErpxKtNQ2K/L12xxhkQsKRjLurDRBiKOAjCCAQoCggEBAOHRAZHxoWohH5cL"
    "VdXlGYNkDEms8eBM07bXQHoIMc32hg9KxdWOhonqOPVhiZ4/vVJUx1Hi4TJeu/mne2I5ykRBMkBU"
    "dSYveYzJYQJOMtCWNzodeX7zdofM0Q1IHakq1mt3TtOEJ9b5VYqzRDUMpQHNxHuq/bqY3+JwPdn7"
    "DpjBHytlf+MOq7zSeWDK85/cqqBYSGOSdaPscf+skWRyC3+UlcW6mdza6WVx4Qxeujs+MpMzIKEL"
    "FOR8OoIYmZk8fxNdNn9d9qX4FMyNHcEb8L0wCBZm5V98poW/mkUANZ5vYksE2NjZ4XGdbr2a7ZPd"
    "4RriWzdsl123HOPWtXZIWhsCAwEAASj9iQFIAVKqAQgBEAAagQEEKLJ9YNbWwXFQ3JxIJdpXObD1"
    "j+Gf6xXrc0R5t9RU+n2IOoHlEJTKx8nZumoI+CpgcuvaDkP9Dq2CYtL+nAFBcl4TltDaLfKDwMjZ"
    "L3YtVDkcKJMForhaFzZlj+iFbyZZcOE/MKn6M5eBs3qr7Jb4mMBK2ZnNfi6GzJD1XkVZ8xIiIClU"
    "6NETMIrKio/9bnZwS3ffmA1675g5R2mUDZsdCnMbEoACfoa1R8ChcMgQdRGIHHB+6jfCv+z+UxZI"
    "08ceJ/M1RmiSC2qdvhkquMsMY4ndzWlz1SpxQkH6xVN1vkI8p1mutezXjtbfx1M+fGMpkPve0BAx"
    "AUS7PmV0WXj5zP+36RQUJt5SfV6tqbr+8olUbPYZ5vC3oc5GuV0t5D5CikvLM/OdCFbSASMAKV0v"
    "RR717e2gUyko55BAVVsnP2fffqh+UkLRtH8CDuDb2nM6KSuI8yNrQNcm9rsBHj0ghtTaVOwFiLrz"
    "UrsmC3yY5l7TADgJSimmjm5YwdiR4PGhHBYaG5lp7mypPHm+KmF7VHICtFUQ/wManqmRxFamMo9O"
    "8IkCvRq3BQqxAggBEhCIubb/XzC7Dee3BOIFi/0uGJqswfIFIo4CMIIBCgKCAQEAl3Pe8lay32Gj"
    "norFbjXp1wxYj/22QXxFRfoeu0f/vBsIeGGSWzsCv33Tayioow9nzEu+iSlg1Pnqg+Z2g2Jch7+R"
    "+VHBhRyn3lgNAeQ1tXX34MOCeqYBc443GUUQPVY+z1xQrTZ+p419ZnyxI+yupk0s6JhclCjWimxm"
    "2444vDaHzJoOsRdVzT1R1WHPCvjtIdXgGf/9vrlfgMHIcARsL6d3/1Ecp4lJ70q7PxLv5Czfaare"
    "lNBfzXDd9DHCek+BHSe7vSgWlhdA4vsHL1ioQR5TKu/3oZqSu4jdDrwfASsS1tE1cH3VRN1Iu7hv"
    "LK9i0FjHhM6s4y3GToVwK+PiewIDAQABKP2JAUgBEoADsfI+fRY0cPG8KbKUnk9cSfone0G2f1Db"
    "Zwu50K1qZRA6peW73HU5b2+tJlVob+5d0fDNORlIddGDgN5ATEId+LlnbW7L2Pg/zH0aJxO61eem"
    "caEnxEbQ5iFBWUXkqx9kfNB3rkN8dbSdsg1nLdVHRw5IAMMBcfFdBR2QzCbbYTd4aUBpsmy/5xKy"
    "qkB/gTWAvxBiYQs10MLhmcH8H0BVOcKQJycgm4iyfeZ4jvsV8Olhiwmc0q3xaw/Zp7Cnu5qA34yj"
    "LeacKbTdXqoKhj5XBqtvhHTmPEVbc35k2wtoh7sDcwwbhucWqT4Jw4CA4LDCevWXesO7AKLzkP9E"
    "HG02Wo8q3Vvl6ZCpY1aGqrff6t5imoISSStmyZfP/RDM7FJp0JdjphemjvMc0FwNf9QceBdQ8UPH"
    "56Rz0n3JQcYHGriL39XIDHzbHxFE66eVOER0ku851umiUhcoSlYEuUKj6jPAHjS9NXRG1zDvsLHP"
    "4bvQqRl2fjAPyO5uhJXz442XGjAKDGNvbXBhbnlfbmFtZRIgU2hlbnpoZW4gS1RDIHRlY2hub2xv"
    "Z3kgQ28uLEx0ZC4aEQoKbW9kZWxfbmFtZRIDNjVGGiAKEWFyY2hpdGVjdHVyZV9uYW1lEgthcm1l"
    "YWJpLXY3YRoZCgtkZXZpY2VfbmFtZRIKQW5kcm9pZCBUVhoYCgxwcm9kdWN0X25hbWUSCFNNQVJU"
    "IFRWGmQKCmJ1aWxkX2luZm8SVjkuMCB8IEFuZHJvaWQgfCBUViB8IGFybWVhYmktdjdhIHwgQ0Ug"
    "Q0RNIDE0LjEuMiB8IEFBcmNoMzIgfCBMb2dnaW5nIEVuYWJsZWQgfCBSZWxlYXNlGh4KFHdpZGV2"
    "aW5lX2NkbV92ZXJzaW9uEgYxNC4wLjAaJAofb2VtX2NyeXB0b19zZWN1cml0eV9wYXRjaF9sZXZl"
    "bBIBMDIUCAEQASAEKA4wAUAASABIAVABWAA="
)

# ═════════════════════════════════════════════════════════════════════════════
#  HELPERS & TOKEN GENERATION
# ═════════════════════════════════════════════════════════════════════════════
def get_atv_dd_token() -> str:
    """
    Build the DD token identifying this session as an Android TV device.
    device_type='tv' and app_name='ctv_android' are the two fields the
    server keys on — everything else is cosmetic support.
    """
    payload = {
        "schema_version": "1",
        "os_name": "Android",
        "os_version": DEVICE_OS,
        "platform_name": "Google",
        "platform_version": "37",
        "device_name": DEVICE_MODEL,
        "device_type": "tv",                      # <-- CTV surface
        "app_name": "ctv_android",                # <-- Android TV app identifier
        "app_version": APP_VERSION,
        "player_capabilities": {
            "audio_channel": ["DOLBY_ATMOS", "DOJBY_DIGITAL_PLUS", "AAC", "STEREO"],
            "video_codec": ["HEVC", "AVC", "H264", "VP9"],
            "resolution": ["HD", "FHD", "UHD"],
            "dynamic_range": ["SDR", "HDR10", "DolbyVision"]
        },
        "security_capabilities": {
            "encryption": ["wIDEVINE_AES_CTR", "wIDEVINE_AES_CBCS"],
            "widevine_security_level": ["L1"],
            "hdcp_version": ["HDJP_V2_2"]
        }
    }
    return base64.b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()

ATV_DD_TOKEN = get_atv_dd_token()


def get_atv_headers() -> dict:
    """
    Android TV app headers. x-z5-appplatform must be 'androidtv' and
    device-platform must be 'androidtv' — mobile values get a different
    playback response and break L1 license routing.
    """
    return {
        "app-name": "ZEE5",
        "app-version": APP_VERSION,
        "app-version-code": APP_VERSION_CODE,
        "app-build-type": "release",
        "app-signature-sha1": "22:3C:73:66:3F:2C:8C:78:E9:49:BD:47:3B:B2:52:C0:5D:9A:29:17",
        "app-identifier": "com.zee5.androidtv",  # TV package name, not mobile
        "device-name": DEVICE_NAME,
        "device-model": DEVICE_MODEL,
        "device-manufacturer": DEVICE_MFR,
        "device-brand": DEVICE_BRAND,
        "device-os-version": DEVICE_OS,
        "device-platform": "androidtv",           # <-- TV platform
        "device-rooted": "false",
        "device-type": "tv",                      # <-- explicit device type
        "device-identifier": DEVICE_ID,
        "x-z5-appplatform": "androidtv",          # <-- TV platform token
        "x-z5-appversion": APP_VERSION,
        "g_id": "754f0e8e-b476-456f-99dc-255afcfd5ade",
        "accept-encoding": "gzip",
    }


def is_live_channel(content_id: str) -> bool:
    parts = content_id.split("-")
    return len(parts) >= 3 and parts[1] in ("6", "9")


def generate_guest_tokens() -> tuple[str, str]:
    # Step 1: platform token from appconfig using TV platform
    r1 = requests.get(
        APPCONFIG_URL,
        params={
            "country": "IN", "state": "PB",
            "platform_name": "ctv_android",       # TV platform name here too
            "lang": "en", "version": "1"
        },
        headers={
            **get_atv_headers(),
            "host": "launchapi.zee5.com",
            "user-agent": "okhttp/5.3.2"
        },
        timeout=15
    )
    r1.raise_for_status()
    pt = r1.json().get("platform_token", {}).get("token", "")
    if not pt:
        raise Exception("No platform_token returned from appconfig")

    # Step 2: guest token from useraction
    h2 = {
        **get_atv_headers(),
        "host": "useraction.zee5.com",
        "content-type": "application/json; charset=UTF-8",
        "authorization": f"Bearer {pt}",
        "user-agent": "okhttp/5.3.2"
    }
    r2 = requests.post(
        USERACTION_URL,
        headers=h2,
        json={"user": {"apikey": "6BAE650FFC9A3CAA61CE54D", "aid": DEVICE_ID}},
        timeout=15
    )
    r2.raise_for_status()
    gt = r2.json().get("guest_user", "")
    if not gt:
        raise Exception("No guest_user token returned from useraction")

    # Step 3: guest registration
    esk = base64.b64encode(f"{DEVICE_ID}__{ESK_KEY_TV}__1790933073".encode()).decode()
    h3 = {
        **get_atv_headers(),
        "host": "auth.zee5.com",
        "x-access-token": pt,
        "x-dd-token": ATV_DD_TOKEN,
        "x-z5-guest-token": gt,
        "device_id": DEVICE_ID,
        "esk": esk,
        "content-type": "application/json; charset=utf-8",
        "user-agent": "okhttp/5.3.2"
    }
    requests.post(GUEST_REG_URL, headers=h3, json={"guestToken": gt}, timeout=15)

    return pt, gt


# ═════════════════════════════════════════════════════════════════════════════
#  PLAYBACK & DRM
# ═════════════════════════════════════════════════════════════════════════════
def fetch_playback(content_id: str, platform_token: str, guest_token: str) -> dict:
    is_chan = is_live_channel(content_id)
    id_key = "channel_id" if is_chan else "content_id"

    if is_chan:
        params = {
            id_key: content_id,
            "device_id": DEVICE_ID,
            "ppid": guest_token,
            "brand": DEVICE_BRAND,
            "model": DEVICE_MODEL,
            "check_parental_control": "false",
            "platform_name": "androidtv",         # TV platform in playback params
            "country": "IN",
            "translation": "en",
            "user_language": "hi%2Cen%2Cpa",
            "is_latest": "0",
            "is_marketing": "0",
            "state": "PB",
            "app_version": APP_VERSION,
            "version": "15",
            "dl": "false",
            "is_kids_profile": "false",
            "preferred_ranked_languages": "hi"
        }
        headers = {
            **get_atv_headers(),
            "host": "spapi.zee5.com",
            "accept": "application/json",
            "content-type": "application/json",
            "x-access-token": platform_token,
            "x-z5-guest-token": guest_token,
            "user-agent": ATV_UA
        }
        body = {
            "x-access-token": platform_token,
            "x-dd-token": ATV_DD_TOKEN,
            "X-Z5-Guest-Token": guest_token
        }
    else:
        # VOD falls back to web profile — live channels are the TV-specific surface
        params = {
            id_key: content_id,
            "device_id": WEB_DEVICE_ID,
            "ppid": guest_token,
            "platform_name": "desktop_web",
            "translation": "en",
            "user_language": "hi",
            "country": "IN",
            "state": "PB",
            "app_version": "5.1.4",
            "user_type": "premium",
            "check_parental_control": "false",
            "gender": "Male",
            "age_group": "33-44",
            "uid": WEB_UID,
            "version": "15"
        }
        headers = {
            "User-Agent": WEB_UA,
            "Accept": "application/json",
            "Content-Type": "application/json",
            "authority": "spapi.zee5.com",
            "origin": "https://www.zee5.com",
            "referer": "https://www.zee5.com/",
            "x-access-token": platform_token,
            "X-Z5-Guest-Token": guest_token,
            "x-dd-token": MACOS_DD_TOKEN
        }
        body = {
            "x-access-token": platform_token,
            "x-dd-token": MACOS_DD_TOKEN,
            "X-Z5-Guest-Token": guest_token
        }

    r = requests.post(
        PLAYBACK_URL,
        params=params,
        headers=headers,
        json=body,
        cookies={"variant": "v2"},
        timeout=20,
        verify=False
    )
    if r.status_code != 200:
        raise Exception(f"Playback HTTP {r.status_code}: {r.text}")
    return r.json()


def extract_pssh(mpd_content: str) -> str:
    wv_uuid = "edef8ba9-79d6-4ace-a3c8-27dcd51d21ed"
    cenc_ns = "urn:mpeg:cenc:2013"
    try:
        root = ET.fromstring(mpd_content)
    except ET.ParseError:
        return ""

    for cp in root.iter():
        if not cp.tag.endswith("ContentProtection"):
            continue
        if cp.get("schemeIdUri") != f"urn:uuid:{wv_uuid}":
            continue
        for child in cp.iter(f"{{{cenc_ns}}}pssh"):
            if child.text:
                return child.text.strip()

    for pssh in root.iter(f"{{{cenc_ns}}}pssh"):
        if pssh.text:
            return pssh.text.strip()

    return ""


def extract_keys(pssh_b64: str, nl: str, customdata: str) -> list[str]:
    client_id_bytes = base64.b64decode(EMBEDDED_CLIENT_ID_B64)
    dev = Device(
        type_=DeviceTypes.ANDROID,
        security_level=3,
        flags={},
        private_key=EMBEDDED_PRIVKEY,
        client_id=client_id_bytes
    )
    cdm = Cdm.from_device(dev)
    sid = cdm.open()
    try:
        challenge = cdm.get_license_challenge(sid, PSSH(pssh_b64))
        lic_headers = {
            "content-type": "application/octet-stream",
            "user-agent": (
                f"com.zee5.androidtv;androidtv;{APP_VERSION}({APP_VERSION_CODE});"
                f"Android({DEVICE_OS});{DEVICE_MFR}({DEVICE_MODEL})"
            ),
            "nl": nl,
            "customdata": customdata,
            "accept-encoding": "gzip"
        }
        r = requests.post(
            LICENSE_URL,
            data=challenge,
            headers=lic_headers,
            timeout=40,
            verify=False
        )
        if r.status_code != 200 or not r.content:
            raise Exception(f"License HTTP {r.status_code}: {r.text[:200]}")

        cdm.parse_license(sid, r.content)

        keys = []
        for k in cdm.get_keys(sid):
            ktype = k.type.name if hasattr(k.type, "name") else str(k.type)
            if "CONTENT" in ktype.upper():
                keys.append(f"{k.kid.hex}:{k.key.hex()}")
        return keys
    finally:
        cdm.close(sid)


# ═════════════════════════════════════════════════════════════════════════════
#  MAIN
# ═════════════════════════════════════════════════════════════════════════════
def main():
    if len(sys.argv) < 2:
        print("Usage: python zee5_atv.py <content_id>")
        print("Example: python zee5_atv.py 0-6-35166")
        sys.exit(1)

    content_id = sys.argv[1]

    try:
        print("[*] 1. Generating Guest Tokens (Android TV Profile)...")
        platform_token, guest_token = generate_guest_tokens()
        print(f"    Platform Token: {platform_token[:40]}...")

        print("[*] 2. Fetching Playback Details...")
        playback = fetch_playback(content_id, platform_token, guest_token)

        asset   = playback.get("assetDetails", {})
        key_os  = playback.get("keyOsDetails", {})

        mpd_url = asset.get("video_url", {}).get("mpd")
        nl      = key_os.get("nl")
        sdrm    = key_os.get("sdrm", "")

        print(f"    Title  : {asset.get('title')}")
        print(f"    MPD URL: {mpd_url}")

        if not mpd_url:
            print("[-] No MPD URL found.")
            return

        if not nl:
            print("[-] No NL token — cannot proceed with DRM.")
            return

        print("[*] 3. Fetching MPD to extract PSSH...")
        r = requests.get(
            mpd_url,
            headers={"User-Agent": ATV_UA},
            verify=False,
            timeout=15
        )
        pssh = extract_pssh(r.text)

        if not pssh:
            print("[-] No PSSH found in MPD.")
            return
        print(f"    PSSH: {pssh}")

        print("[*] 4. Requesting Widevine license...")
        keys = extract_keys(pssh, nl, sdrm)

        print("\n" + "=" * 50)
        print(" CLEARKEYS EXTRACTED SUCCESSFULLY")
        print("=" * 50)
        for k in keys:
            print(f"ClearKey : {k}")
            kid, key = k.split(":")
            print(f"DRM Line : {mpd_url}?|drmScheme=clearkey&drmLicense={kid}:{key}")
        print("=" * 50)

    except Exception as e:
        print(f"\n[-] Error: {e}")
        raise


if __name__ == "__main__":
    main()
