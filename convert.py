#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pallycon Widevine Key Extractor v12 (Auto-Repair JSON)
──────────────────────────────────────────────────────
1. fw.json ko padhta hai (Syntax errors ko khud theek karta hai).
2. User ko list dikhata hai.
3. Pallycon se Keys extract karta hai.
4. Keys ko wapas usi fw.json me save karta hai.

Usage:
  python pallycon_json.py
"""
import sys, os, re, base64, json, time
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import requests, urllib3
import xml.etree.ElementTree as ET
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from pywidevine import Cdm
from pywidevine.device import Device, DeviceTypes
from pywidevine.pssh import PSSH
from pathlib import Path

# ═══════════════════════════════════════════════════════════════════
# COLORS
# ═══════════════════════════════════════════════════════════════════
C_R="\033[91m"; C_G="\033[92m"; C_Y="\033[93m"; C_C="\033[96m"
C_W="\033[97m"; C_D="\033[90m"; C_0="\033[0m"
C_BG="\033[1;92m"; C_BY="\033[1;93m"

def ok(m,d=""):   print(f"  {C_G}✓{C_0}  {m}  {C_D}{d}{C_0}")
def info(m,d=""): print(f"  {C_C}→{C_0}  {m}  {C_D}{d}{C_0}")
def warn(m,d=""): print(f"  {C_Y}!{C_0}  {m}  {C_D}{d}{C_0}")
def err(m,d=""):  print(f"  {C_R}✗{C_0}  {m}  {C_D}{d}{C_0}")
def sep():        print(f"  {C_D}{'═'*66}{C_0}")

MPD_NS = "{urn:mpeg:dash:schema:mpd:2011}"

# ═══════════════════════════════════════════════════════════════════
# CONFIG & ENDPOINTS
# ═══════════════════════════════════════════════════════════════════
LICENSE_URL = "https://license-global.pallycon.com/ri/licenseManager.do"
TOKEN_URL   = "http://fwlivetvapp.netplus.co.in:8080/apiv2/pallycon/TokenIssueV3"

DEFAULT_AUTH_TOKEN   = "auth=L293ENi8GS0P+9V2pa6kvSP6jEe+YUsHFVlSup1OrZ7dxHnXL+cR/DavMIujFLOSf7KYZzlvQUy0yuYNFA3pGQEA/VfSdUOvJAbmCORcME2hw1pwxXcF9pTTsOnOrwYqcrGpzWXk0p23eGJglLFQTQK1TQJQDo02TX4QOH5UwRvO3EpaBVs916u7sDNWMByJ2PbXIgMGeTViBkExIub47Gj8ejvC3TgiaUhxre8UdZDe4klI9b8bvWUG44kpPtsYK46fy2/4rHeTjfqVoXRyzA=="
DEFAULT_DEVICE_ID    = "kDetgczjh57u6H8/kbFLWGA1ba8mHvwj2CSGtgNFz8s="
DEFAULT_MAC_ADDRESS  = "6C:01:1B:09:BF:13"
DEFAULT_DEVICE_BRAND = "AndroidTV"
DEFAULT_APP_VERSION  = "2.1"
DEFAULT_API_LEVEL    = "28"

# ═══════════════════════════════════════════════════════════════════
# JSON AUTO-REPAIR LOADER
# ═══════════════════════════════════════════════════════════════════
def load_json_safely(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()
    
    try:
        # 1. Try standard JSON parse
        return json.loads(text)
    except json.JSONDecodeError as e:
        print(f"\n{C_Y}⚠️  JSON Syntax Error detected: {e}{C_0}")
        print(f"{C_C}→{C_0} Auto-fixing the JSON file, please wait...")
        
        # 2. Try 'json_repair' library (Best for missing brackets/commas)
        try:
            import json_repair
            data = json_repair.loads(text)
            print(f"{C_G}✓{C_0} Successfully repaired using 'json_repair'!")
            
            # Overwrite the broken fw.json with a clean, valid JSON
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            print(f"{C_G}✓{C_0} Clean JSON saved back to '{filepath}'.")
            return data
        except ImportError:
            pass
            
        # 3. Fallback: Simple Regex Repairs (if json_repair not installed)
        print(f"{C_Y}!{C_0} 'json_repair' not installed. Using basic regex fallback...")
        text = re.sub(r"'([^']*)'", r'"\1"', text)                   # Single to double quotes
        text = re.sub(r'([\{\,]\s*)([a-zA-Z0-9_]+)(\s*:)', r'\1"\2"\3', text) # Unquoted keys
        text = re.sub(r',\s*\}', '}', text)                          # Trailing commas in dict
        text = re.sub(r',\s*\]', ']', text)                          # Trailing commas in list
        text = re.sub(r'\}\s*\{', '}, {', text)                      # Missing commas
        text = re.sub(r'("\w+"\s*:\s*)\{\s*\{', r'\1[ {', text)      # "CAT": { { -> "CAT": [ {
        
        try:
            data = json.loads(text)
            print(f"{C_G}✓{C_0} Repaired using basic regex!")
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            return data
        except json.JSONDecodeError as e2:
            print(f"{C_R}✗{C_0} Auto-repair failed. Manual fix required.")
            print(f"{C_D}Error details: {e2}{C_0}")
            print(f"{C_Y}Tip:{C_0} Run: pip install json_repair")
            return None

# ═══════════════════════════════════════════════════════════════════
# TOKEN FETCH & PSSH EXTRACTION
# ═══════════════════════════════════════════════════════════════════
def fetch_pallycon_token(content_id):
    headers = {
        "auth": DEFAULT_AUTH_TOKEN, "User-Agent": "okhttp/4.9.2",
        "Connection": "Keep-Alive", "Accept-Encoding": "gzip",
        "X-Device-Id": DEFAULT_DEVICE_ID, "X-Device-Mac": DEFAULT_MAC_ADDRESS,
        "X-Device-Brand": DEFAULT_DEVICE_BRAND, "X-App-Version": DEFAULT_APP_VERSION,
        "X-API-Level": DEFAULT_API_LEVEL,
    }
    params = {
        "contentId": content_id, "device_id": DEFAULT_DEVICE_ID,
        "device_mac": DEFAULT_MAC_ADDRESS, "device_brand": DEFAULT_DEVICE_BRAND,
        "api_version": DEFAULT_API_LEVEL,
    }
    try:
        r = requests.get(TOKEN_URL, params=params, headers=headers, timeout=15, verify=False)
        j = r.json()
        if "response_object" in j and isinstance(j["response_object"], list) and len(j["response_object"]) > 0:
            obj = j["response_object"][0]
            if isinstance(obj, dict):
                for key in ["base64Token", "token", "customdata"]:
                    if key in obj and isinstance(obj[key], str):
                        return obj[key]
    except Exception:
        pass
    return None

def extract_kid_from_bytes(data):
    hex_content = data.hex()
    off = hex_content.find("70737368")
    if off == -1: return None
    hdr_size = int(hex_content[off - 8:off], 16)
    pssh_hex = hex_content[off - 8: off - 8 + hdr_size * 2]
    if len(pssh_hex) < 100: return None
    kid_hex = pssh_hex[68:68 + 32]
    new_pssh_hex = ("0000003270737368" "00000000" "edef8ba979d64acea3c827dcd51d21ed" "000000121210" + kid_hex)
    return base64.b64encode(bytes.fromhex(new_pssh_hex)).decode()

def get_pssh_from_mpd(mpd_xml, mpd_url):
    m = re.search(r'<cenc:pssh[^>]*>([^<]+)</cenc:pssh>', mpd_xml)
    if m: return m.group(1).strip()

    if "?" in mpd_url:
        base_path, query = mpd_url.split("?", 1)
    else:
        base_path, query = mpd_url, ""
    base_dir = base_path.rsplit("/", 1)[0]

    try:
        root = ET.fromstring(mpd_xml)
        for period in root.iter(f"{MPD_NS}Period"):
            for aset in period.iter(f"{MPD_NS}AdaptationSet"):
                if aset.get("contentType") != "audio": continue
                for rep in aset.iter(f"{MPD_NS}Representation"):
                    template = rep.find(f"{MPD_NS}SegmentTemplate")
                    if template is None: continue
                    media = template.get("media", "")
                    start_num = int(template.get("startNumber", 0))
                    rep_id = rep.get("id", "")
                    media_filled = media.replace("$RepresentationID$", rep_id).replace("$Number$", str(start_num))
                    seg_url = f"{base_dir}/dash/{media_filled}"
                    if query: seg_url = f"{seg_url}?{query}"
                    r = requests.get(seg_url, timeout=20, verify=False)
                    if r.status_code == 200 and r.content:
                        pssh = extract_kid_from_bytes(r.content)
                        if pssh: return pssh
    except Exception:
        pass
    return None

# ═══════════════════════════════════════════════════════════════════
# CDM (EMBEDDED L3)
# ═══════════════════════════════════════════════════════════════════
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

EMBEDDED_CLIENT_ID = (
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

def load_cdm():
    return Cdm.from_device(Device(
        type_=DeviceTypes.ANDROID, security_level=3, flags={},
        private_key=EMBEDDED_PRIVKEY, client_id=base64.b64decode(EMBEDDED_CLIENT_ID)
    ))

# ═══════════════════════════════════════════════════════════════════
# MAIN EXTRACTOR & JSON UPDATER
# ═══════════════════════════════════════════════════════════════════
def extract_keys(mpd_url, content_id, cdm):
    token = fetch_pallycon_token(content_id)
    if not token: return None, "Token fetch failed (Invalid Auth/ContentID)"

    try:
        r = requests.get(mpd_url, timeout=15, verify=False)
        mpd_xml = r.text
    except Exception as e:
        return None, f"MPD download failed: {e}"

    pssh_b64 = get_pssh_from_mpd(mpd_xml, mpd_url)
    if not pssh_b64: return None, "PSSH extraction failed from MPD"

    sid = cdm.open()
    try:
        challenge = cdm.get_license_challenge(sid, PSSH(pssh_b64))
        lic_headers = {
            "pallycon-customdata-v2": token,
            "Content-Type": "application/octet-stream",
            "User-Agent": "UlkaExoPlayer/2.1 (Linux;Android 13.0) ExoPlayerLib/2.13.3",
        }
        rl = requests.post(LICENSE_URL, data=challenge, headers=lic_headers, timeout=30, verify=False)
        
        if rl.status_code != 200: return None, f"License Server HTTP {rl.status_code}"

        cdm.parse_license(sid, rl.content)
        all_keys = cdm.get_keys(sid)

        results = []
        for k in all_keys:
            try: kt = k.type.name
            except Exception: kt = str(k.type)
            if "CONTENT" in kt.upper() or "OPERATOR" not in kt.upper():
                kid = k.kid.hex if isinstance(k.kid, (bytes, bytearray)) else str(k.kid).replace("-", "").lower()
                key = k.key.hex if isinstance(k.key, (bytes, bytearray)) else str(k.key)
                if kid and key: results.append(f"{kid}:{key}")
        return results, "Success"
    except Exception as e:
        return None, f"Extraction Error: {e}"
    finally:
        cdm.close(sid)

def main():
    print(f"""
 {C_BG}╔══════════════════════════════════════════════════════════╗
 ║   PALLYCON WIDEVINE  —  JSON AUTO-REPAIR  v12           ║
 ╚══════════════════════════════════════════════════════════╝{C_0}
""")
    json_path = Path("fw.json")
    if not json_path.exists():
        err("fw.json file nahi mili is folder me! Pehle fw.json create karein.")
        return

    data = load_json_safely(json_path)
    if not data:
        return

    # Flatten channels
    channel_list = []
    for category, channels in data.items():
        # Auto-fix single dictionary instead of list
        if isinstance(channels, dict):
            channels = [channels]
            data[category] = channels
            
        if not isinstance(channels, list):
            warn(f"Skipping category '{category}' (Valid List [] format nahi hai)")
            continue
            
        for i, ch in enumerate(channels):
            channel_list.append({
                "cat": category, "index": i,
                "title": ch.get("title", "Unknown"),
                "cid": ch.get("encryption_url") or ch.get("contentId"),
                "mpd": ch.get("stream_url"),
                "has_keys": bool(ch.get("keys")),
                "data_ref": ch
            })

    if not channel_list:
        err("fw.json me koi valid channel list nahi mili.")
        return

    # Print Menu
    sep()
    print(f" {C_BY}AVAILABLE CHANNELS:{C_0}\n")
    print(f" {'No.':<4} | {'Category':<15} | {'Channel Title':<25} | {'Status':<10}")
    print(f" {C_D}{'-'*66}{C_0}")
    
    for idx, ch in enumerate(channel_list):
        status = "[KEY SAVED]" if ch["has_keys"] else "[PENDING]  "
        print(f" {idx+1:<4} | {ch['cat'][:15]:<15} | {ch['title'][:25]:<25} | {status}")
    
    sep()
    print(f" {C_Y}Tips:{C_0}")
    print("  - Kisi ek channel ke liye uska number dalein (e.g. 5)")
    print("  - Saare pending channels ke liye 'all' type karein")
    print("  - Exit karne ke liye 'q' type karein\n")

    choice = input(f" {C_C}?{C_0} Select channel number (or 'all'): ").strip().lower()
    if choice == 'q': return

    targets = []
    if choice == 'all':
        targets = [ch for ch in channel_list if not ch["has_keys"]]
        if not targets:
            ok("Saare channels ki keys pehle se saved hain!"); return
    else:
        try:
            idx = int(choice) - 1
            targets = [channel_list[idx]]
        except (ValueError, IndexError):
            err("Invalid input."); return

    cdm = load_cdm()
    success_count = 0

    for t in targets:
        print()
        sep()
        info(f"Processing: {t['title']} ({t['cat']})")
        if not t["mpd"] or not t["cid"]:
            err("Missing MPD URL or encryption_url in JSON.")
            continue

        print(f"      {C_D}MPD: {t['mpd']}{C_0}")
        print(f"      {C_D}CID: {t['cid']}{C_0}")
        print(f"      {C_D}Extracting keys...{C_0}")

        keys, msg = extract_keys(t["mpd"], t["cid"], cdm)

        if keys:
            ok("Keys extracted successfully!", f"{len(keys)} keys")
            for k in keys:
                print(f"      {C_G}→{C_0} {k}")
            
            # JSON Update
            t["data_ref"]["keys"] = keys
            success_count += 1
        else:
            err("Failed to extract keys", msg)

    if success_count > 0:
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            print()
            ok(f"fw.json updated successfully ({success_count} channels saved)!")
        except Exception as e:
            err("JSON save failed", str(e))

if __name__ == "__main__":
    main()
