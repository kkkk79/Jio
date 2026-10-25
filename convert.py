# -*- coding: utf-8 -*-
"""
Zee5 Widevine Key Extractor  v9 (Full Script)
────────────────────────────────────────────────────────────────
• CDM Loader: --wvd / device.wvd / Embedded WVD / android_generic
• Certificate: Custom hardcoded (F98Lv6Q...)
• Interactive: MPD URL, nl, customdata prompts
• Headers: Custom Android App (OPPO CPH2223)
"""
import sys
import os
import re
import base64
import argparse
import requests
import urllib3
from pathlib import Path

urllib3.disable_warnings()

# ═══════════════════════════════════════════════════════════════
# PYWIDEVINE L3 FORK IMPORT
# ═══════════════════════════════════════════════════════════════
try:
    from pywidevine.L3.cdm import cdm, deviceconfig
    from pywidevine.L3.decrypt.wvdecryptcustom import WvDecrypt
except ModuleNotFoundError:
    print("\n[!] ERROR: 'pywidevine.L3' module nahi mila.")
    print("[!] Pehle 'pip uninstall pywidevine -y' karein, phir WKS-KEYS ka local 'pywidevine' folder script ke sath rakhein.")
    sys.exit(1)

# Device class import (for custom .wvd loading)
try:
    from pywidevine.L3.device import Device, DeviceTypes
    HAS_DEVICE_CLS = True
except ImportError:
    try:
        from pywidevine.device import Device, DeviceTypes
        HAS_DEVICE_CLS = True
    except ImportError:
        HAS_DEVICE_CLS = False

# ═══════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════
LICENSE_URL = "https://spapi.zee5.com/widevine/getLicense"
CERT_B64    = "F98Lv6Q/Kh0FfAoMluEbnCDFlfQ4cziLJxnrCn4j4Ms="
WV_SYS_ID   = bytes.fromhex("edef8ba979d64acea3c827dcd51d21ed")
MPD_UA      = "com.graymatrix.did;android_mobile;39.61.0(204312616);Android(13);OPPO(CPH2223)"

# ═══════════════════════════════════════════════════════════════
# EMBEDDED WVD (Original from your script)
# ═══════════════════════════════════════════════════════════════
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

# ═══════════════════════════════════════════════════════════════
# CDM LOADER (The part that was missing)
# ═══════════════════════════════════════════════════════════════
def load_cdm_device(wvd=None):
    """Load CDM via .wvd, embedded key, or bundled fallback."""
    # 1. Custom --wvd flag
    if wvd and Path(wvd).exists():
        try:
            dev = Device.load(wvd)
            print(f"[+] CDM loaded from --wvd: {wvd}")
            return dev
        except Exception as e:
            print(f"[!] --wvd load failed: {e}")
            
    # 2. device.wvd in same folder
    p = Path(__file__).parent / "device.wvd"
    if p.exists():
        try:
            dev = Device.load(str(p))
            print(f"[+] CDM loaded from device.wvd")
            return dev
        except Exception as e:
            print(f"[!] device.wvd load failed: {e}")
            
    # 3. Embedded WVD (Private Key + Client ID)
    if HAS_DEVICE_CLS:
        try:
            dev = Device(
                type_=DeviceTypes.ANDROID,
                security_level=3,
                flags={},
                private_key=EMBEDDED_PRIVKEY,
                client_id=base64.b64decode(EMBEDDED_CLIENT_ID),
            )
            print("[+] CDM loaded from Embedded WVD")
            return dev
        except Exception as e:
            print(f"[!] Embedded CDM failed: {e}")
            
    # 4. Bundled fallback
    print("[!] Falling back to bundled device_android_generic")
    return deviceconfig.device_android_generic

# ═══════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════
def fetch_mpd(mpd_url):
    h = {"User-Agent": MPD_UA}
    print(f"[*] Fetching MPD...")
    try:
        r = requests.get(mpd_url, headers=h, verify=False, timeout=20)
        if r.status_code == 200:
            return r.text
        print(f"[!] MPD fetch failed: HTTP {r.status_code}")
    except Exception as e:
        print(f"[!] MPD fetch error: {e}")
    return None

def extract_pssh(mpd_xml):
    cands = re.findall(r'<[^>]*pssh[^>]*>([^<]+)</[^>]*pssh>', mpd_xml, re.IGNORECASE)
    if not cands:
        return None
    for b64 in cands:
        b64 = "".join(b64.split())
        try:
            raw = base64.b64decode(b64)
            if len(raw) >= 28 and raw[12:28] == WV_SYS_ID:
                print(f"[+] Widevine PSSH matched ({len(raw)} bytes)")
                return b64
        except Exception:
            continue
    print("[!] No WV-tagged pssh found; falling back to first tag")
    return "".join(cands[0].split())

# ═══════════════════════════════════════════════════════════════
# LICENSE FLOW (WvDecrypt)
# ═══════════════════════════════════════════════════════════════
def get_keys(pssh, nl_data, sdrm_data, device):
    headers = {
        "host": "spapi.zee5.com",
        "customdata": sdrm_data,
        "nl": nl_data,
        "content-type": "application/octet-stream",
        "user-agent": "com.graymatrix.did;android_mobile;39.61.0(204312616);Android(13);OPPO(CPH2223)",
        "accept-encoding": "gzip",
    }

    print(f"[*] Initialising WvDecrypt (Cert: {CERT_B64[:15]}...)")
    try:
        wvdecrypt = WvDecrypt(
            init_data_b64=pssh, 
            cert_data_b64=CERT_B64, 
            device=device
        )

        challenge = wvdecrypt.get_challenge()
        print(f"[*] Challenge built: {len(challenge)} bytes (prefix: {challenge[:8].hex()})")
        print(f"[*] POST -> {LICENSE_URL}")

        r = requests.post(LICENSE_URL, data=challenge, headers=headers, timeout=30, verify=False)
        print(f"[*] HTTP {r.status_code} | Response length: {len(r.content)} bytes")

        if r.status_code != 200:
            print(f"[!] License request failed. Server Response (hex): {r.content[:100].hex()}")
            return None

        wvdecrypt.update_license(base64.b64encode(r.content))
        correct, keys = wvdecrypt.start_process()

        if not correct:
            print("[!] start_process() returned False — License parse failed!")
            return None
        return keys

    except Exception as e:
        print(f"[!] Exception in WvDecrypt: {e}")
        return None

# ═══════════════════════════════════════════════════════════════
# MAIN EXECUTION
# ═══════════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wvd", help="Path to .wvd file (optional)")
    args = parser.parse_args()

    print("\n" + "═" * 60)
    print("  ZEE5 WIDEVINE KEY EXTRACTOR (Full Custom)")
    print("═" * 60)
    
    mpd_url = input("  Enter MPD URL: ").strip()
    if not mpd_url:
        print("[!] MPD URL required."); return
        
    nl_data = input("  Enter nl value: ").strip()
    sdrm_data = input("  Enter customdata value: ").strip()
    
    if not nl_data or not sdrm_data:
        print("[!] nl aur customdata dono zaroori hain.")
        return

    print("\n" + "─" * 60)
    print("  STEP 1 — Fetch MPD & PSSH")
    print("─" * 60)
    mpd_xml = fetch_mpd(mpd_url)
    if not mpd_xml:
        return
    pssh = extract_pssh(mpd_xml)
    if not pssh:
        print("[!] PSSH not found in MPD.")
        return
    print(f"[+] PSSH: {pssh}")

    print("\n" + "─" * 60)
    print("  STEP 2 — Load CDM & Request License")
    print("─" * 60)
    device = load_cdm_device(args.wvd)
    
    keys = get_keys(pssh, nl_data, sdrm_data, device)
    if not keys:
        print("\n[!] Key extraction failed.")
        return

    print("\n" + "─" * 60)
    print(f"  KEYS ({len(keys)})")
    print("─" * 60)
    for k in keys:
        print(f"  --key {k}")
        
    with open("zee5_keys.txt", "w") as f:
        f.write("\n".join(keys))
    print(f"\n[+] Keys saved to zee5_keys.txt")

if __name__ == "__main__":
    main()
