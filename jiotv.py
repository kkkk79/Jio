#!/usr/bin/env python3
import sys
import requests
import xml.etree.ElementTree as ET
import base64
import urllib3
from pywidevine import Cdm
from pywidevine.device import Device, DeviceTypes
from pywidevine.pssh import PSSH

urllib3.disable_warnings()

LICENSE_URL = "https://spapi.zee5.com/widevine/getlicense"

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


def extract_pssh(mpd_url: str) -> str:
    wv_uuid = "edef8ba9-79d6-4ace-a3c8-27dcd51d21ed"
    cenc_ns = "urn:mpeg:cenc:2013"
    r = requests.get(mpd_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15, verify=False)
    r.raise_for_status()
    try:
        root = ET.fromstring(r.text)
    except ET.ParseError as e:
        raise RuntimeError(f"MPD parse failed: {e}")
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
    cdm = Cdm.from_device(Device(
        type_=DeviceTypes.ANDROID,
        security_level=3,
        flags={},
        private_key=EMBEDDED_PRIVKEY,
        client_id=base64.b64decode(EMBEDDED_CLIENT_ID),
    ))
    sid = cdm.open()
    try:
        challenge = cdm.get_license_challenge(sid, PSSH(pssh_b64))
        headers = {
            "content-type": "application/octet-stream",
            "user-agent": "com.graymatrix.did;android_mobile;39.61.0(204312616);Android(12);Xiaomi(M2010J19SI)",
            "nl": nl,
            "customdata": customdata,
            "accept-encoding": "gzip",
        }
        r = requests.post(LICENSE_URL, data=challenge, headers=headers, timeout=40, verify=False)
        if r.status_code != 200 or not r.content:
            raise RuntimeError(f"License server HTTP {r.status_code}: {r.text[:200]}")
        cdm.parse_license(sid, r.content)
        keys = []
        for k in cdm.get_keys(sid):
            ktype = k.type.name if hasattr(k.type, "name") else str(k.type)
            if "CONTENT" in ktype.upper():
                keys.append(f"{k.kid.hex}:{k.key.hex()}")
        return keys
    finally:
        cdm.close(sid)


def main():
    print("=== ZEE5 Widevine Key Extractor ===\n")

    mpd_url = input("MPD URL  : ").strip()
    if not mpd_url:
        print("[!] MPD URL required.")
        sys.exit(1)

    nl = input("NL token : ").strip()
    if not nl:
        print("[!] NL token required.")
        sys.exit(1)

    customdata = input("CustomData (sdrm): ").strip()
    if not customdata:
        print("[!] CustomData required.")
        sys.exit(1)

    print("\n[*] Fetching PSSH from MPD...")
    try:
        pssh = extract_pssh(mpd_url)
    except Exception as e:
        print(f"[!] PSSH extraction failed: {e}")
        sys.exit(1)

    if not pssh:
        print("[!] No Widevine PSSH found in MPD.")
        sys.exit(1)

    print(f"[+] PSSH: {pssh[:60]}...")
    print("[*] Requesting license keys...\n")

    try:
        keys = extract_keys(pssh, nl, customdata)
    except Exception as e:
        print(f"[!] Key extraction failed: {e}")
        sys.exit(1)

    if not keys:
        print("[!] No CONTENT keys returned.")
        sys.exit(1)

    print("=" * 45)
    print("  CLEARKEYS")
    print("=" * 45)
    for k in keys:
        print(f"  {k}")
    print("=" * 45)

    print(f"\n[+] Clearkey format:")
    for k in keys:
        kid, key = k.split(":", 1)
        print(f"  {mpd_url}?|drmScheme=clearkey&drmLicense={kid}:{key}")


if __name__ == "__main__":
    main()
