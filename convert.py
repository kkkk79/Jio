#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zee5 (Nagra) Widevine Key Extractor  v1
──────────────────────────────────────────
- MPD → audio media segment se PSSH/KID nikalta hai (Tata Play v3 logic)
- License POST: https://spapi.zee5.com/widevine/getLicense
- Headers: customdata, nl  (user se manually input)
- Service certificate CDM ke protobuf (LicenseRequest) mein include hota hai

Interactive flow (default):
    python zee5_extract.py
    → MPD URL prompt
    → NL prompt
    → CustomData prompt
    → Certificate prompt (Enter = default hash)
    → challenge POST

CLI flow:
    python zee5_extract.py --mpd "URL" --nl "..." --customdata "Nagra_..." --cert "base64"
"""
import sys, os, re, base64, struct, json, time, argparse, uuid
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import requests, urllib3
import xml.etree.ElementTree as ET
urllib3.disable_warnings()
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

WV_SYS_ID = bytes.fromhex("edef8ba979d64acea3c827dcd51d21ed")
MPD_NS    = "{urn:mpeg:dash:schema:mpd:2011}"

# ═══════════════════════════════════════════════════════════════════
# ZEE5 CONFIG
# ═══════════════════════════════════════════════════════════════════
ZEE5_LICENSE_URL  = "https://spapi.zee5.com/widevine/getLicense"
ZEE5_LICENSE_HOST = "spapi.zee5.com"
ZEE5_USER_AGENT   = "com.graymatrix.did;android_mobile;39.61.0"

# User-provided hash certificate (SHA-256 digest, 32 bytes)
# NOTE: pywidevine ko FULL SignedMessage service-cert chahiye.
# Yeh sirf hash hai — agar server full cert maange to prompt mein full cert daalein.
DEFAULT_CERT_B64  = "F98Lv6Q/Kh0FfAoMluEbnCDFlfQ4cziLJxnrCn4j4Ms="

def build_zee5_license_headers(nl, customdata):
    """Zee5 license POST ke liye exact headers (as per requirement)."""
    return {
        "host":         ZEE5_LICENSE_HOST,
        "customdata":   customdata,
        "nl":           nl,
        "content-type": "application/octet-stream",
        "user-agent":   ZEE5_USER_AGENT,
    }

# ═══════════════════════════════════════════════════════════════════
# MPD / SEGMENT headers  (generic web UA — CDN ke liye)
# ═══════════════════════════════════════════════════════════════════
USER_AGENT_WEB = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/146.0.0.0 Safari/537.36 Edg/146.0.0.0")

def segment_headers(cookie=None):
    h = {"accept": "*/*", "User-Agent": USER_AGENT_WEB}
    if cookie: h["Cookie"] = cookie
    return h

# ═══════════════════════════════════════════════════════════════════
# PSSH / KID EXTRACTION  (same working logic as Tata Play v3)
# ═══════════════════════════════════════════════════════════════════
def format_kid(kid_hex):
    if not kid_hex or len(kid_hex) < 32:
        return None
    return (f"{kid_hex[0:8]}-{kid_hex[8:12]}-{kid_hex[12:16]}-"
            f"{kid_hex[16:20]}-{kid_hex[20:32]}")

def extract_kid_from_bytes(data, source):
    hex_content = data.hex()
    off = hex_content.find("70737368")   # "pssh"
    if off == -1:
        return None
    hdr_size = int(hex_content[off - 8:off], 16)
    pssh_hex = hex_content[off - 8: off - 8 + hdr_size * 2]
    if len(pssh_hex) < 100:
        return None
    kid_hex = pssh_hex[68:68 + 32]
    new_pssh_hex = ("0000003270737368" "00000000"
                    "edef8ba979d64acea3c827dcd51d21ed"
                    "000000121210" + kid_hex)
    return {
        "pssh":    base64.b64encode(bytes.fromhex(new_pssh_hex)).decode(),
        "kid":     format_kid(kid_hex),
        "kid_hex": kid_hex,
        "source":  source,
    }

def extract_pssh_kid(mpd_content, mpd_url, cookie=None):
    m = re.search(r'<cenc:pssh[^>]*>([^<]+)</cenc:pssh>', mpd_content)
    if m:
        k = re.search(r'cenc:default_KID="([^"]+)"', mpd_content)
        kid = k.group(1).replace('-', '') if k else None
        ok("PSSH found directly in MPD")
        return {"pssh": m.group(1).strip(), "kid": format_kid(kid),
                "kid_hex": kid, "source": "MPD"}

    info("No PSSH in MPD — falling back to audio media segment...")

    if "?" in mpd_url:
        base_path, query = mpd_url.split("?", 1)
    else:
        base_path, query = mpd_url, ""
    base_dir = base_path.rsplit("/", 1)[0]

    try:
        root = ET.fromstring(mpd_content)
    except Exception as e:
        err("XML parse failed", str(e)); return None

    for period in root.iter(f"{MPD_NS}Period"):
        for aset in period.iter(f"{MPD_NS}AdaptationSet"):
            if aset.get("contentType") != "audio":
                continue
            for rep in aset.iter(f"{MPD_NS}Representation"):
                template = rep.find(f"{MPD_NS}SegmentTemplate")
                if template is None:
                    continue
                media     = template.get("media", "")
                start_num = int(template.get("startNumber", 0))
                tl = template.find(f"{MPD_NS}SegmentTimeline")
                if tl is not None:
                    s = tl.find(f"{MPD_NS}S")
                    if s is not None:
                        start_num += int(s.get("r", 0))
                rep_id = rep.get("id", "")
                media_filled = (media.replace("$RepresentationID$", rep_id)
                                     .replace("$Number$", str(start_num)))
                seg_url = f"{base_dir}/dash/{media_filled}"
                if query:
                    c = "&" if "?" in seg_url else "?"
                    seg_url = f"{seg_url}{c}{query}"

                info("Downloading audio media segment...")
                print(f"      {C_D}{seg_url[:110]}...{C_0}")
                try:
                    r = requests.get(seg_url,
                                     headers=segment_headers(cookie),
                                     timeout=25, verify=False)
                except Exception as e:
                    warn("Segment fetch error", str(e)[:60]); continue

                info("Segment status", f"HTTP {r.status_code}  {len(r.content):,} bytes")
                if r.status_code != 200 or not r.content:
                    continue
                result = extract_kid_from_bytes(r.content, "media-segment")
                if result:
                    return result
    return None

# ═══════════════════════════════════════════════════════════════════
# EMBEDDED CDM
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

def load_cdm(wvd=None):
    if wvd and Path(wvd).exists():
        ok("WVD loaded", wvd)
        return Cdm.from_device(Device.load(wvd))
    p = Path(__file__).parent / "device.wvd"
    if p.exists():
        ok("WVD loaded", str(p))
        return Cdm.from_device(Device.load(str(p)))
    info("using embedded L3 device")
    return Cdm.from_device(Device(
        type_=DeviceTypes.ANDROID, security_level=3, flags={},
        private_key=EMBEDDED_PRIVKEY,
        client_id=base64.b64decode(EMBEDDED_CLIENT_ID),
    ))

# ═══════════════════════════════════════════════════════════════════
# SERVICE CERTIFICATE
# ═══════════════════════════════════════════════════════════════════
def apply_service_certificate(cdm, sid, cert_b64):
    """Set service cert into CDM protobuf (challenge mein embed hoga)."""
    if not cert_b64:
        info("No service certificate provided — skipping")
        return False
    try:
        raw = base64.b64decode(cert_b64)
    except Exception as e:
        err("Certificate is not valid base64", str(e)[:80])
        return False

    if len(raw) < 100:
        warn(f"Provided certificate is only {len(raw)} bytes")
        warn("Yeh SHA-256 hash lagta hai, full SignedMessage service cert NAHI")
        warn("pywidevine ko FULL base64-encoded SignedMessage chahiye")
        warn("Attempting anyway (may fail)...")

    try:
        cdm.set_service_certificate(sid, raw)
        ok("Service certificate injected into CDM protobuf", f"{len(raw)} bytes")
        return True
    except Exception as e:
        err("set_service_certificate failed", str(e)[:120])
        warn("Challenge bina service cert ke banega — server reject kar sakta hai")
        return False

# ═══════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════
def to_hex(v):
    if v is None: return ""
    if isinstance(v, (bytes, bytearray)): return v.hex()
    return str(v).replace("-", "").lower()

def b64url(h):
    return base64.urlsafe_b64encode(bytes.fromhex(h)).rstrip(b"=").decode()

# ═══════════════════════════════════════════════════════════════════
# MAIN FLOW
# ═══════════════════════════════════════════════════════════════════
def run(mpd_url, nl, customdata, cert_b64=None, wvd=None, cookie=None):
    print(f"""
 {C_BG}╔══════════════════════════════════════════════════════════╗
 ║      ZEE5  /  NAGRA  —  WIDEVINE KEY EXTRACTOR  v1      ║
 ║      License: spapi.zee5.com/widevine/getLicense        ║
 ╚══════════════════════════════════════════════════════════╝{C_0}
""")
    sess = requests.Session()
    sess.verify = False

    sep()
    info("MPD URL",     mpd_url[:90]  + ("..." if len(mpd_url) > 90 else ""))
    info("NL",          nl[:60])
    info("CustomData",  customdata[:70])
    info("Certificate", (cert_b64[:40] + "...") if cert_b64 else "(none)")
    sep()

    # ── STEP 1: Fetch MPD ─────────────────────────────────────────
    print()
    info("STEP 1 — Fetching MPD...")
    try:
        r = sess.get(mpd_url, headers=segment_headers(cookie), timeout=25)
    except Exception as e:
        err("MPD request failed", str(e)); return
    if r.status_code != 200:
        err(f"MPD fetch failed: HTTP {r.status_code}"); return
    ok("MPD fetched", f"{len(r.text):,} bytes")

    # ── STEP 2: Extract PSSH + KID ────────────────────────────────
    print()
    info("STEP 2 — Extracting PSSH + KID...")
    pssh_data = extract_pssh_kid(r.text, mpd_url, cookie)
    if not pssh_data:
        err("PSSH/KID extraction failed from all sources!"); return

    pssh_b64 = pssh_data["pssh"]
    kid_hex  = pssh_data["kid_hex"]

    print()
    print(f" {C_BY}┌─── PSSH / KID ───────────────────────────────────────{C_0}")
    print(f" {C_BY}│{C_0} PSSH b64:  {C_G}{pssh_b64}{C_0}")
    print(f" {C_BY}│{C_0} KID fmt :  {C_G}{pssh_data['kid']}{C_0}")
    print(f" {C_BY}│{C_0} KID hex :  {C_G}{kid_hex}{C_0}")
    print(f" {C_BY}│{C_0} Source  :  {C_C}{pssh_data['source']}{C_0}")
    print(f" {C_BY}└───────────────────────────────────────────────────────{C_0}")

    # ── STEP 3: Load CDM ─────────────────────────────────────────
    print()
    info("STEP 3 — Loading CDM...")
    cdm = load_cdm(wvd)
    sid = cdm.open()
    try:
        # ── STEP 4: Apply service certificate ─────────────────────
        print()
        info("STEP 4 — Injecting service certificate (CDM protobuf)...")
        apply_service_certificate(cdm, sid, cert_b64)

        # ── STEP 5: Build challenge ──────────────────────────────
        print()
        info("STEP 5 — Building Widevine challenge...")
        challenge = cdm.get_license_challenge(sid, PSSH(pssh_b64))
        ok("Challenge built", f"{len(challenge):,} bytes")

        # ── STEP 6: POST to Zee5 license ─────────────────────────
        info("STEP 6 — POST to Zee5 license server...")
        lic_headers = build_zee5_license_headers(nl, customdata)

        print()
        print(f" {C_BY}┌─── License Request ──────────────────────────────────{C_0}")
        print(f" {C_BY}│{C_0} URL:     {C_W}{ZEE5_LICENSE_URL}{C_0}")
        print(f" {C_BY}│{C_0} Body:    {C_W}Widevine challenge ({len(challenge)} bytes){C_0}")
        for k, v in lic_headers.items():
            print(f" {C_BY}│{C_0} {C_D}{k:15s}{C_0} {C_W}{str(v)[:55]}{C_0}")
        print(f" {C_BY}└───────────────────────────────────────────────────────{C_0}")

        t0 = time.perf_counter()
        rl = sess.post(ZEE5_LICENSE_URL, data=challenge,
                       headers=lic_headers, timeout=40)
        dt = time.perf_counter() - t0

        if rl.status_code != 200:
            err(f"License HTTP {rl.status_code}", f"{dt:.2f}s")
            try:
                print(f"  {C_R}Response: {rl.text[:400]}{C_0}")
            except Exception:
                pass
            return

        ok("License received", f"{len(rl.content):,} bytes in {dt:.2f}s")

        # ── STEP 7: Parse keys ──────────────────────────────────
        info("STEP 7 — Parsing keys...")
        cdm.parse_license(sid, rl.content)
        all_keys = cdm.get_keys(sid)

        pairs = []
        for k in all_keys:
            try:    kt = k.type.name
            except: kt = str(k.type)
            kid2 = to_hex(k.kid); key = to_hex(k.key)
            if kid2 and key:
                pairs.append((kid2, key, kt))

        content = [(k, v, t) for k, v, t in pairs if "CONTENT" in t.upper()] or pairs

        print()
        sep()
        print(f" {C_BG}  EXTRACTED KEYS ({len(content)} keys)  {C_0}")
        sep()
        print()
        for kid2, key, kt in content:
            print(f"  {C_G}{kid2}{C_0}:{C_W}{key}{C_0}  {C_D}[{kt}]{C_0}")

        print()
        sep()

        ck = [{"kty": "oct", "kid": b64url(k), "k": b64url(v)}
              for k, v, _ in content]
        print(f"\n {C_BY}ClearKey JSON:{C_0}")
        print(f" {C_D}{json.dumps({'keys': ck, 'type': 'temporary'}, indent=2)}{C_0}")

        print(f"\n {C_BY}mp4decrypt:{C_0}")
        for kid2, key, _ in content:
            print(f"  {C_D}--key {kid2}:{key}{C_0}")

        print(f"\n {C_BY}KID:KEY (paste):{C_0}")
        lines = [f"{k}:{v}" for k, v, _ in content]
        for ln in lines:
            print(f"  {C_W}{ln}{C_0}")

        out = Path("zee5_keys.txt")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n  {C_G}✓ Saved: {out.resolve()}{C_0}\n")
        sep()

    finally:
        cdm.close(sid)


# ═══════════════════════════════════════════════════════════════════
# INTERACTIVE PROMPTS
# ═══════════════════════════════════════════════════════════════════
def _prompt(label, required=False, default=None):
    while True:
        d = f" {C_D}[{default}]{C_0}" if default else ""
        val = input(f"  {C_C}?{C_0}  {label}{d}: ").strip()
        if val:
            return val
        if default is not None:
            return default
        if not required:
            return ""
        err("This field is required, please re-enter")


def main():
    p = argparse.ArgumentParser(
        description="Zee5 / Nagra Widevine Extractor (interactive by default)")
    p.add_argument("--mpd", "-m",         help="MPD URL")
    p.add_argument("--nl",                help="NL header value")
    p.add_argument("--customdata", "--cd", help="CustomData header value")
    p.add_argument("--cert",              help="Service certificate (base64)")
    p.add_argument("--wvd",               help="Path to .wvd device file")
    p.add_argument("--cookie", "-c",      help="Cookie header for MPD fetch")
    args = p.parse_args()

    # Banner
    print(f"""
 {C_BG}╔══════════════════════════════════════════════════════════╗
 ║      ZEE5  /  NAGRA  —  WIDEVINE KEY EXTRACTOR  v1      ║
 ╚══════════════════════════════════════════════════════════╝{C_0}
""")

    print(f"  {C_D}Enter values below (or press Enter to use defaults){C_0}\n")

    mpd_url     = args.mpd        or _prompt("MPD URL", required=True)
    nl          = args.nl         or _prompt("NL value", required=True)
    customdata  = args.customdata or _prompt("CustomData (Nagra_...)",
                                             required=True)
    if args.cert is not None:
        cert = args.cert
    else:
        cert = _prompt(f"Service certificate (base64)",
                       default=DEFAULT_CERT_B64) if not args.cert else args.cert

    print()
    sep()
    print(f"  {C_G}Starting extraction...{C_0}\n")

    run(mpd_url, nl, customdata, cert, args.wvd, args.cookie)


if __name__ == "__main__":
    main()
