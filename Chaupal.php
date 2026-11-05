from flask import Flask, jsonify, request
import requests
import secrets
import json
import os
import time
import random
import struct
import base64
import re

# ─── NEW: crypto libs (for CK extraction from Script 2) ───────────────────
try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.cmac import CMAC
    CRYPTO_OK = True
except ImportError:
    CRYPTO_OK = False
    print("[!] 'cryptography' missing -> run: pip install cryptography. Falling back to Widevine.")

app = Flask(__name__)

# ─── Irdeto Widevine material (from Script 2) ─────────────────────────────
IRDETO_PRIVKEY = """-----BEGIN RSA PRIVATE KEY-----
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

IRDETO_CLIENT_ID = (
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
WV_SYS_ID_HEX = 'edef8ba979d64acea3c827dcd51d21ed'

# ─── Session (unchanged) ──────────────────────────────────────────────────
SESSION_FILE = "Chaupal.json"
SESSION = {"hz": "", "ks": "", "user_id": "", "udid": "", "logged_in": False}


def load_session():
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, 'r') as f:
                SESSION.update(json.load(f))
            print("[*] Loaded session")
        except Exception as e:
            print(f"[!] Load session err: {e}")


def save_session():
    try:
        with open(SESSION_FILE, 'w') as f:
            json.dump(SESSION, f, indent=4)
    except Exception as e:
        print(f"[!] Save session err: {e}")


load_session()

GENERATE_URL = "https://sms-prod.dish.watcho.com/v1/generate-otp"
VERIFY_URL   = "https://sms-prod.dish.watcho.com/v1/login"
WATCHO_API_KEY = "xHQ3Gdzbqp57D6Smu1a1fnJwEfo190H5oHTUHy43"

HEADERS_WATCHO = {
    "Host": "sms-prod.dish.watcho.com",
    "x-api-key": WATCHO_API_KEY,
    "Content-Type": "application/json; charset=UTF-8",
    "Accept-Encoding": "gzip",
    "User-Agent": "okhttp/4.12.0",
}

URL_HOME = "https://chaupalapi.revlet.net/service/api/v1/page/content"
URL_CHAUPAL_SEARCH = "https://chaupalapi.revlet.net/service/api/v3/get/search/query"
URL_PAGE_CONTENT = "https://chaupalapi.revlet.net/service/api/v1/page/content"

HEADERS_CHAUPAL = {
    "accept": "application/json, text/plain, */*",
    "tenant-code": "chaupal",
    "box-id": "70c8d518-4f65-a369-0645-a2117728e559",
    "user-agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Mobile Safari/537.36",
    "origin": "https://www.chaupal.com",
    "x-requested-with": "mark.via.gp",
    "sec-fetch-site": "cross-site",
    "sec-fetch-mode": "cors",
    "sec-fetch-dest": "empty",
    "referer": "https://www.chaupal.com/",
    "accept-language": "en-IN,en-US;q=0.9,en;q=0.8"
}


def refresh_chaupal_session():
    url = ("https://chaupalapi.revlet.net/service/api/v1/get/token?"
           "tenant_code=chaupal&box_id=70c8d518-4f65-a369-0645-a2117728e559&"
           "product=chaupal&device_id=61&display_lang_code=ENG&"
           "device_sub_type=Chrome,148.0.0.0,Linux&timezone=Asia/Calcutta")
    req_headers = HEADERS_CHAUPAL.copy()
    req_headers.pop("session-id", None)
    try:
        resp = requests.get(url, headers=req_headers, timeout=10)
        if resp.status_code == 200:
            new_session = resp.json().get("response", {}).get("sessionId")
            if new_session:
                HEADERS_CHAUPAL["session-id"] = new_session
                print(f"[*] New session-id: {new_session}")
                return True
        print(f"[!] Token err: {resp.status_code}")
    except Exception as e:
        print(f"[!] Token exception: {e}")
    return False


def get_chaupal_data(url, params=None):
    if "session-id" not in HEADERS_CHAUPAL:
        refresh_chaupal_session()
    resp = requests.get(url, params=params, headers=HEADERS_CHAUPAL, timeout=15)
    if resp.status_code in [401, 403]:
        if refresh_chaupal_session():
            resp = requests.get(url, params=params, headers=HEADERS_CHAUPAL, timeout=15)
    resp.raise_for_status()
    return resp.json()


refresh_chaupal_session()

URL_STREAM = "https://vzy-sso.dish.watcho.com/v1/stream"

HEADERS_STREAM = {
    "host": "vzy-sso.dish.watcho.com",
    "accept": "application/json, text/plain, */*",
    "user-agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Mobile Safari/537.36",
    "origin": "https://www.vzy.one",
    "x-requested-with": "mark.via.gp",
    "referer": "https://www.vzy.one/",
    "accept-language": "en-IN,en-US;q=0.9,en;q=0.8"
}

# ═════════════════════════════════════════════════════════════════════════
# NEW: WIDEVINE CK EXTRACTION (ported from Script 2 PHP)
# ═════════════════════════════════════════════════════════════════════════

def _pb_varint_encode(v):
    v = int(v)
    if v == 0:
        return b'\x00'
    r = b''
    while v > 0:
        b = v & 0x7F
        v >>= 7
        r += bytes([b | (0x80 if v > 0 else 0)])
    return r


def _pb_field(fn, wt, val):
    key = _pb_varint_encode((fn << 3) | wt)
    if wt == 0:
        return key + _pb_varint_encode(val)
    if wt == 2:
        if isinstance(val, str):
            val = val.encode()
        return key + _pb_varint_encode(len(val)) + val
    return b''


def _pb_varint_read(data, pos):
    r, sh = 0, 0
    while pos < len(data):
        b = data[pos]; pos += 1
        r |= (b & 0x7F) << sh
        if not (b & 0x80):
            break
        sh += 7
        if sh > 63:
            break
    return r, pos


def _pb_decode(data):
    f, pos = {}, 0
    while pos < len(data):
        key, pos = _pb_varint_read(data, pos)
        if not key:
            break
        fn, wt = key >> 3, key & 7
        if wt == 0:
            v, pos = _pb_varint_read(data, pos)
            f.setdefault(fn, []).append(v)
        elif wt == 2:
            vl, pos = _pb_varint_read(data, pos)
            f.setdefault(fn, []).append(data[pos:pos + vl])
            pos += vl
        elif wt == 1:
            f.setdefault(fn, []).append(data[pos:pos + 8]); pos += 8
        elif wt == 5:
            f.setdefault(fn, []).append(data[pos:pos + 4]); pos += 4
        else:
            break
    return f


def _aes_cmac(key, msg):
    c = CMAC(algorithms.AES(key))
    c.update(msg)
    return c.finalize()


def _pssh_to_proto(pssh_b64):
    try:
        box = base64.b64decode(pssh_b64)
    except Exception:
        return None
    if len(box) < 32:
        return None
    if box[12:28].hex() != WV_SYS_ID_HEX:
        return None
    ver = box[8]
    if ver == 0:
        sz = struct.unpack('>I', box[28:32])[0]
        return box[32:32 + sz]
    kc = struct.unpack('>I', box[28:32])[0]
    off = 32 + kc * 16
    sz = struct.unpack('>I', box[off:off + 4])[0]
    return box[off + 4:off + 4 + sz]


def _wv_challenge(pssh_b64, privkey):
    init_data = _pssh_to_proto(pssh_b64)
    if not init_data:
        raise Exception('Bad PSSH')
    client_id = base64.b64decode(IRDETO_CLIENT_ID)
    request_id = os.urandom(16)
    cenc_id = _pb_field(1, 2, init_data) + _pb_field(2, 0, 1) + _pb_field(4, 2, request_id)
    content_id = _pb_field(1, 2, cenc_id)
    lic_req = (_pb_field(1, 2, client_id) + _pb_field(2, 2, content_id)
               + _pb_field(3, 0, 1) + _pb_field(4, 0, int(time.time()))
               + _pb_field(6, 0, 21) + _pb_field(7, 0, random.randint(1, 2147483647)))
    sig = privkey.sign(
        lic_req,
        padding.PSS(mgf=padding.MGF1(hashes.SHA1()), salt_length=20),
        hashes.SHA1()
    )
    challenge = _pb_field(1, 0, 1) + _pb_field(2, 2, lic_req) + _pb_field(3, 2, sig)
    return challenge, lic_req


def _wv_parse(response_bytes, lic_req_bytes, privkey):
    sm = _pb_decode(response_bytes)
    enc_sk = sm.get(4, [b''])[0]
    if not enc_sk:
        raise Exception('No session_key')
    session_key = privkey.decrypt(
        enc_sk,
        padding.OAEP(mgf=padding.MGF1(hashes.SHA1()), algorithm=hashes.SHA1(), label=None)
    )
    enc_key = _aes_cmac(session_key, b'\x01ENCRYPTION\x00' + lic_req_bytes + b'\x00\x00\x00\x80')
    lic_msg = sm.get(2, [b''])[0]
    if not lic_msg:
        raise Exception('No license msg')
    lic = _pb_decode(lic_msg)
    out = []
    for tf in range(1, 11):
        for kc_raw in lic.get(tf, []):
            if not isinstance(kc_raw, bytes) or len(kc_raw) < 10:
                continue
            kc = _pb_decode(kc_raw)
            kid = kc.get(1, [b''])[0]
            iv = kc.get(2, [b''])[0]
            enc_k = kc.get(3, [b''])[0]
            ktype = kc.get(4, [0])[0]
            if not isinstance(enc_k, bytes) or not isinstance(iv, bytes) or len(iv) != 16:
                continue
            try:
                d = Cipher(algorithms.AES(enc_key), modes.CBC(iv)).decryptor()
                dec = d.update(enc_k) + d.finalize()
            except Exception:
                continue
            out.append({
                'kid': kid.hex(),
                'key': dec[:16].hex(),
                'type': ktype,
            })
    return out


def _extract_kid_from_segment(data):
    h = data.hex()
    off = h.find('70737368')
    if off == -1 or off < 8:
        return None
    try:
        hdr_size = int(h[off - 8:off], 16)
    except Exception:
        return None
    if hdr_size <= 0 or hdr_size > 100000:
        return None
    pssh_hex = h[off - 8:off - 8 + hdr_size * 2]
    if len(pssh_hex) < 100:
        return None
    kid_hex = pssh_hex[68:100]
    if len(kid_hex) != 32:
        return None
    new_pssh_hex = '0000003270737368' + '00000000' + WV_SYS_ID_HEX + '000000121210' + kid_hex
    return {
        'pssh': base64.b64encode(bytes.fromhex(new_pssh_hex)).decode(),
        'kid_hex': kid_hex.lower()
    }


def _extract_pssh(mpd_content, mpd_url, ua=''):
    # 1) look for cenc:pssh directly in XML
    m = re.search(r'<cenc:pssh[^>]*>([^<]+)</cenc:pssh>', mpd_content, re.IGNORECASE)
    if m:
        return {'pssh': m.group(1).strip(), 'kid_hex': ''}

    # 2) fetch an audio segment, hunt for pssh box bytes
    try:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(mpd_content)
    except Exception:
        return None
    ns = {'mpd': 'urn:mpeg:dash:schema:mpd:2011'}
    parts = mpd_url.split('?', 1)
    base_dir = os.path.dirname(parts[0])
    query = parts[1] if len(parts) > 1 else ''

    for aset in root.findall('.//mpd:Period/mpd:AdaptationSet[@contentType="audio"]', ns):
        for rep in aset.findall('.//mpd:Representation', ns):
            tpl = rep.find('.//mpd:SegmentTemplate', ns)
            if tpl is None:
                continue
            media = tpl.get('media', '')
            start = int(tpl.get('startNumber') or 0)
            sn = tpl.find('.//mpd:SegmentTimeline/mpd:S', ns)
            if sn is not None:
                start += int(sn.get('r') or 0)
            rid = rep.get('id', '')
            filled = media.replace('$RepresentationID$', rid).replace('$Number$', str(start))
            seg_url = f"{base_dir}/dash/{filled}"
            if query:
                seg_url += ('&' if '?' in seg_url else '?') + query
            try:
                r = requests.get(seg_url, headers={'User-Agent': ua or 'Mozilla/5.0', 'Accept': '*/*'}, timeout=8)
                if r.status_code == 200 and r.content:
                    got = _extract_kid_from_segment(r.content)
                    if got:
                        return got
            except Exception:
                continue
    return None


# Cache: mpd_url -> {"keys": [...], "ts": epoch} to avoid re-extracting
_KEY_CACHE = {}
_KEY_FAIL_CACHE = {}


def extract_widevine_keys(mpd_url, license_url, ua=''):
    """Return list of {'kid','key'} content keys, or None on failure."""
    if not CRYPTO_OK:
        return None

    # Cache hit?
    now = time.time()
    c = _KEY_CACHE.get(mpd_url)
    if c and now - c['ts'] < 900:
        return c['keys']
    # Recently failed? skip
    if mpd_url in _KEY_FAIL_CACHE and now - _KEY_FAIL_CACHE[mpd_url] < 180:
        return None

    try:
        privkey = serialization.load_pem_private_key(IRDETO_PRIVKEY.encode(), password=None)
    except Exception as e:
        print(f"[!] Load privkey err: {e}")
        return None

    # Fetch MPD
    try:
        r = requests.get(mpd_url, headers={'User-Agent': ua or 'Mozilla/5.0', 'Accept': '*/*'}, timeout=8)
        if r.status_code != 200:
            print(f"[!] MPD fetch HTTP {r.status_code}")
            _KEY_FAIL_CACHE[mpd_url] = now
            return None
        mpd = r.text
    except Exception as e:
        print(f"[!] MPD fetch err: {e}")
        _KEY_FAIL_CACHE[mpd_url] = now
        return None

    # Extract PSSH
    pssh_data = _extract_pssh(mpd, mpd_url, ua=ua)
    if not pssh_data:
        print("[!] PSSH not found in MPD/segments")
        _KEY_FAIL_CACHE[mpd_url] = now
        return None

    # Build challenge
    try:
        challenge, lic_req = _wv_challenge(pssh_data['pssh'], privkey)
    except Exception as e:
        print(f"[!] Challenge err: {e}")
        _KEY_FAIL_CACHE[mpd_url] = now
        return None

    # POST license
    lic_headers = {
        'Content-Type': 'application/octet-stream',
        'User-Agent': 'com.ryzmedia.tatasky/502.0 (Linux;Android 12) AndroidXMedia3/1.8.0',
        'Accept-Encoding': 'gzip',
    }
    try:
        lr = requests.post(license_url, data=challenge, headers=lic_headers, timeout=15)
        if lr.status_code != 200:
            print(f"[!] License HTTP {lr.status_code}: {lr.text[:120]}")
            _KEY_FAIL_CACHE[mpd_url] = now
            return None
    except Exception as e:
        print(f"[!] License err: {e}")
        _KEY_FAIL_CACHE[mpd_url] = now
        return None

    # Decrypt
    try:
        all_keys = _wv_parse(lr.content, lic_req, privkey)
    except Exception as e:
        print(f"[!] Parse err: {e}")
        _KEY_FAIL_CACHE[mpd_url] = now
        return None

    content = [k for k in all_keys if k['type'] == 2] or all_keys
    if not content:
        print("[!] No keys parsed")
        _KEY_FAIL_CACHE[mpd_url] = now
        return None

    print(f"[✓] Extracted {len(content)} key(s) for {mpd_url[-40:]}")
    _KEY_CACHE[mpd_url] = {'keys': content, 'ts': now}
    return content


# ═════════════════════════════════════════════════════════════════════════
# Existing helpers (unchanged)
# ═════════════════════════════════════════════════════════════════════════

def fix_image_url(img_url):
    if not img_url: return "https://via.placeholder.com/300x450?text=No+Image"
    if img_url.startswith("http"): return img_url
    base = "https://d229kpbsb5jevy.cloudfront.net/chaupal/500/750/content/common/"
    if "," in img_url:
        p = img_url.split(",")
        img_url = f"{p[0]}/{p[1]}"
    return base + img_url


def get_slug(path):
    return path.split("/")[-1] if path else ""


def fetch_home_movies():
    try:
        data = get_chaupal_data(URL_HOME, params={"path": "home", "count": 24})
        panes = data.get('response', {}).get('data', [])
        all_movies, seen = [], set()
        for pane in panes:
            if pane.get('contentCode') == 'banner-sections':
                for item in pane.get('section', {}).get('sectionData', {}).get('data', []):
                    attrs = item.get('target', {}).get('pageAttributes', {})
                    cid = attrs.get('contentId')
                    if not cid or cid in seen: continue
                    seen.add(cid)
                    all_movies.append({
                        "id": cid,
                        "name": item.get('display', {}).get('title', 'Unknown'),
                        "image": fix_image_url(item.get('display', {}).get('imageUrl', '')),
                        "genres": [g.strip().title() for g in attrs.get('genre', 'Drama').split(',')],
                        "type": attrs.get('contentType', 'movie'),
                        "slug": get_slug(attrs.get('detailPagePath', ''))
                    })
        top10 = all_movies[:10]
        cats = {}
        for m in all_movies[10:]:
            for g in m['genres']:
                cats.setdefault(g, []).append(m)
        return {"top10": top10, "categories": {k: v for k, v in cats.items() if len(v) >= 3}}
    except Exception as e:
        print(f"Home err: {e}")
        return {"top10": [], "categories": {}}


def fetch_search_movies(query):
    params = {"query": query, "page_size": 24, "bucket": "all", "sort_criteria": "releaseDate:desc"}
    try:
        data = get_chaupal_data(URL_CHAUPAL_SEARCH, params=params)
        res = []
        for item in data.get('response', {}).get('searchResults', {}).get('data', []):
            try:
                a = item['target']['pageAttributes']
                res.append({
                    "id": a['contentId'],
                    "name": item['display']['title'],
                    "image": fix_image_url(item['display'].get('imageUrl', '')),
                    "type": a.get('contentType', 'movie'),
                    "slug": get_slug(a.get('detailPagePath', ''))
                })
            except KeyError:
                continue
        return res
    except Exception as e:
        print(f"Search err: {e}")
        return []


@app.route('/')
def home():
    return HTML_TEMPLATE


@app.route('/api/home')
def api_home():
    return jsonify(fetch_home_movies())


@app.route('/api/search')
def api_search():
    q = request.args.get('q', '')
    return jsonify(fetch_search_movies(q) if q else [])


@app.route('/api/episodes/<slug>')
def api_episodes(slug):
    params = {"path": f"tvshow/{slug}", "count": 24}
    try:
        data = get_chaupal_data(URL_PAGE_CONTENT, params=params)
        eps = []
        for pane in data.get('response', {}).get('data', []):
            if pane.get('paneType') == 'section' and pane.get('contentCode', '').startswith('season_'):
                sname = pane.get('section', {}).get('sectionInfo', {}).get('name', 'Season')
                for item in pane.get('section', {}).get('sectionData', {}).get('data', []):
                    a = item.get('target', {}).get('pageAttributes', {})
                    cid = a.get('contentId')
                    if not cid: continue
                    title = item.get('display', {}).get('title', 'Unknown')
                    ep_seq = str(a.get('episodeSeqNo', '0'))
                    s_seq = str(a.get('seasonSeqNo', '0'))
                    eps.append({
                        "id": cid,
                        "name": f"{sname} - Ep {ep_seq}: {title}",
                        "season_num": int(s_seq) if s_seq.isdigit() else 0,
                        "ep_num": int(ep_seq) if ep_seq.isdigit() else 0,
                        "image": fix_image_url(item.get('display', {}).get('imageUrl', ''))
                    })
        eps.sort(key=lambda x: (x['season_num'], x['ep_num']))
        return jsonify(eps)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/login/status')
def login_status():
    return jsonify({"logged_in": SESSION["logged_in"], "user_id": SESSION["user_id"]})


@app.route('/api/login/send-otp', methods=['POST'])
def send_otp():
    data = request.json
    phone = data.get('phone')
    city = data.get('city', 'Ludhiana')
    if not phone or len(phone) != 10:
        return jsonify({"error": "Invalid phone"}), 400
    device_id = "Android_" + secrets.token_hex(16)
    payload = {"City": city, "DeviceID": device_id, "Source": "Android",
               "countryCode": 91, "phoneNumber": phone}
    try:
        r = requests.post(GENERATE_URL, headers=HEADERS_WATCHO, json=payload, timeout=15)
        if r.status_code == 200:
            SESSION["udid"] = device_id
            save_session()
            return jsonify({"success": True, "message": "OTP Sent"})
        return jsonify({"error": f"Failed: {r.status_code}"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/login/verify-otp', methods=['POST'])
def verify_otp():
    data = request.json
    phone = data.get('phone')
    otp = data.get('otp')
    device_id = SESSION.get("udid")
    if not device_id:
        return jsonify({"error": "Request OTP first"}), 400
    payload = {"City": "Ludhiana", "Source": "Android", "apiVersion": "11.2.0.1",
               "ClientTag": "KSPAND-1.0.3(100)", "countryCode": 91, "otp": otp,
               "partnerId": "5093", "phoneNumber": phone, "udid": device_id}
    try:
        r = requests.post(VERIFY_URL, headers=HEADERS_WATCHO, json=payload, timeout=15)
        resp = r.json()
        if resp.get('hzStatus') == 200:
            inner = resp.get('data', {})
            SESSION["hz"] = inner.get("hz", "")
            SESSION["ks"] = inner.get("result", {}).get("loginSession", {}).get("ks", "")
            SESSION["user_id"] = inner.get("result", {}).get("user", {}).get("username", phone)
            SESSION["logged_in"] = True
            save_session()
            return jsonify({"success": True})
        return jsonify({"error": "Invalid OTP"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/logout', methods=['POST'])
def logout_api():
    for k in ["hz", "ks", "user_id", "udid"]:
        SESSION[k] = ""
    SESSION["logged_in"] = False
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)
    return jsonify({"success": True})


@app.route('/api/stream')
def api_stream():
    if not SESSION["logged_in"]:
        return jsonify({"error": "Not logged in"}), 401

    content_id = request.args.get('id')
    content_type = request.args.get('type', 'movie')
    pid = f"episode_{content_id}" if 'episode' in content_type or 'tvshow' in content_type else f"movie_{content_id}"
    params = {
        "userId": SESSION["user_id"], "pid": pid, "contentPartner": "chaupal",
        "scheme": "widevine", "deviceType": "web", "deviceId": "123445",
        "isDrm": "true", "entitlementId": "", "isLinear": "false", "refrenceId": "chaupal18"
    }
    headers = HEADERS_STREAM.copy()
    headers["authorization"] = SESSION["hz"]

    try:
        resp = requests.get(URL_STREAM, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        license_url = data.get("streams", {}).get("keys", {}).get("licenseKey", "")
        raw_mpd = data.get("streams", {}).get("streamData", {}).get("stream_url", "")
        clean_mpd = ""

        if raw_mpd:
            base_mpd = raw_mpd.split("?")[0]
            parts = base_mpd.split("/")
            fn = parts[-1]
            if "master" in fn:
                parts[-1] = "master.mpd"
            elif "manifest" in fn:
                parts[-1] = "manifest.mpd"
            clean_mpd = "/".join(parts)

        result = {"license_url": license_url, "mpd_url": clean_mpd, "use_clearkey": False}

        # ─── NEW: try to extract CK via Irdeto challenge ──────────────
        if license_url and clean_mpd:
            try:
                keys = extract_widevine_keys(
                    clean_mpd, license_url,
                    ua=HEADERS_STREAM.get("user-agent", "")
                )
                if keys:
                    result["keys"] = [{"kid": k["kid"], "key": k["key"]} for k in keys]
                    result["use_clearkey"] = True
                    print(f"[✓] ClearKey ready: {len(keys)} key(s)")
            except Exception as e:
                print(f"[!] CK extract exception: {e}")

        return jsonify(result)

    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 401:
            return jsonify({"error": "Token expired. Logout and login again."}), 401
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ═════════════════════════════════════════════════════════════════════════
# FRONTEND — only initShaka() changes for ClearKey support
# ═════════════════════════════════════════════════════════════════════════
# (Rest of HTML/CSS/JS unchanged — I'm only rewriting initShaka + startPlayer)

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Chaupal</title>
<script src="https://ajax.googleapis.com/ajax/libs/shaka-player/4.7.11/shaka-player.compiled.js"></script>
<style>
:root{
  --bg:#0a0a0a;--surface:#111;--card:#181818;--border:#222;
  --gold:#d4a843;--gold2:#b8902e;--text:#f0f0f0;--muted:#888;--dim:#444;
  --radius:12px;--nav-h:64px;
}
*{margin:0;padding:0;box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;overflow-x:hidden;min-height:100%;-webkit-font-smoothing:antialiased}
body{padding-bottom:calc(var(--nav-h) + env(safe-area-inset-bottom))}
.view{display:none;min-height:calc(100vh - var(--nav-h))}
.view.active{display:block}
.page-header{padding:16px 16px 8px;display:flex;align-items:center;justify-content:space-between}
.app-brand{display:flex;flex-direction:column;line-height:1}
.app-brand .brand-main{font-size:28px;font-weight:900;letter-spacing:2px;text-transform:uppercase;font-family:Impact,'Arial Black',sans-serif;color:var(--gold);text-shadow:0 0 20px rgba(212,168,67,.3)}
.app-brand .brand-sub{font-size:9px;font-weight:700;letter-spacing:4px;text-transform:uppercase;color:var(--muted);margin-top:1px}
.user-pill{display:flex;align-items:center;gap:6px;background:var(--card);border:1px solid var(--border);border-radius:20px;padding:5px 10px 5px 5px;font-size:12px;color:var(--muted);cursor:pointer}
.user-pill .dot{width:8px;height:8px;border-radius:50%;background:var(--dim)}
.user-pill .dot.on{background:#4ade80}
.hero-wrap{padding:0 16px 16px;position:relative}
.hero-card{position:relative;border-radius:14px;overflow:hidden;cursor:pointer;background:var(--card);border:2px solid var(--gold)}
.hero-card img{width:100%;height:440px;object-fit:cover;object-position:top center;display:block}
.hero-grad{position:absolute;inset:0;background:linear-gradient(to top,rgba(0,0,0,.92) 0%,rgba(0,0,0,.25) 45%,transparent 100%)}
.hero-info{position:absolute;bottom:0;left:0;right:0;padding:20px 16px}
.hero-genres{display:flex;gap:6px;margin-bottom:8px;flex-wrap:wrap}
.genre-tag{font-size:10px;color:var(--gold);border:1px solid rgba(212,168,67,.5);border-radius:4px;padding:2px 7px;text-transform:uppercase;letter-spacing:.5px}
.hero-title{font-size:22px;font-weight:800;line-height:1.2;margin-bottom:12px;text-shadow:0 2px 8px rgba(0,0,0,.8)}
.hero-actions{display:flex;gap:8px}
.btn-play{display:flex;align-items:center;gap:7px;background:rgba(255,255,255,.95);color:#000;border:none;border-radius:8px;padding:11px 22px;font-size:15px;font-weight:700;cursor:pointer;flex:1;justify-content:center}
.btn-play svg{width:14px;height:14px;fill:#000}
.btn-info{background:rgba(255,255,255,.15);color:#fff;border:1px solid rgba(255,255,255,.3);border-radius:8px;padding:11px 16px;font-size:14px;cursor:pointer;backdrop-filter:blur(4px)}
.hero-dots{display:flex;justify-content:center;gap:5px;margin-top:10px}
.hero-dot{width:6px;height:6px;border-radius:3px;background:var(--dim);transition:all .2s}
.hero-dot.active{width:18px;background:var(--gold)}
.section{margin-bottom:24px}
.section-label{font-size:13px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.8px;padding:0 16px 10px}
.row-scroll{display:flex;overflow-x:auto;gap:12px;padding:0 16px;scrollbar-width:none}
.row-scroll::-webkit-scrollbar{display:none}
.poster{flex:0 0 110px;cursor:pointer;position:relative}
.poster img{width:110px;height:160px;object-fit:cover;border-radius:8px;display:block;background:var(--card)}
.poster-title{font-size:11px;color:var(--muted);margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:center}
.poster-badge{position:absolute;top:5px;left:5px;background:var(--gold);color:#000;font-size:9px;font-weight:700;padding:2px 5px;border-radius:4px}
.search-wrap{padding:16px 16px 8px;width:100%;overflow:hidden}
.search-bar{display:flex;align-items:center;gap:10px;background:#1c1c1e;border:1px solid #2c2c2e;border-radius:12px;padding:0 14px;margin-bottom:16px}
.search-bar:focus-within{border-color:#3a3a3c}
.search-bar svg{width:18px;height:18px;fill:none;stroke:#8e8e93;stroke-width:2;flex-shrink:0}
.search-bar input{flex:1;background:none;border:none;color:#f5f5f7;font-size:16px;padding:13px 0;outline:none;width:100%}
.search-bar input::placeholder{color:#636366}
.search-clear{background:none;border:none;color:#8e8e93;font-size:20px;cursor:pointer;padding:0 4px;line-height:1;display:none}
.search-clear.show{display:block}
.results-header{font-size:15px;color:#aeaeb2;margin-bottom:14px;padding:0 2px}
.content-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;width:100%}
.g-card{cursor:pointer;position:relative;min-width:0}
.g-card-img{width:100%;height:220px;object-fit:cover;border-radius:10px;display:block;background:#1c1c1e}
.g-card-title{font-size:13px;color:#f5f5f7;margin-top:8px;text-align:center;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;font-weight:500}
.search-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 12px;padding-bottom:20px;width:100%}
.s-card{cursor:pointer;position:relative;display:flex;flex-direction:column;min-width:0;width:100%}
.s-card-img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:6px;display:block;background:#1c1c1e}
.s-card-title{font-size:13px;color:#f5f5f7;margin-top:8px;text-align:left;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;font-weight:500;line-height:1.3;width:100%}
.sub-header{display:flex;align-items:center;gap:12px;padding:16px;border-bottom:1px solid var(--border);position:sticky;top:0;background:var(--bg);z-index:10}
.back-btn{background:var(--card);border:1px solid var(--border);color:var(--text);width:34px;height:34px;border-radius:8px;display:flex;align-items:center;justify-content:center;cursor:pointer;flex-shrink:0}
.back-btn svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:2.5}
.sub-title{font-size:16px;font-weight:600;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.ep-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;padding:16px}
.ep-card{background:var(--card);border-radius:10px;overflow:hidden;cursor:pointer;border:1px solid var(--border);min-width:0}
.ep-card img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block}
.ep-info{padding:10px}
.ep-name{font-size:12px;color:var(--text);line-height:1.4;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.account-wrap{padding:20px 16px}
.acct-card{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);padding:20px;margin-bottom:16px}
.acct-card h3{font-size:14px;font-weight:600;margin-bottom:4px}
.acct-card p{font-size:13px;color:var(--muted)}
.acct-logged{display:flex;align-items:center;gap:14px;background:var(--card);border:1px solid var(--border);border-radius:var(--radius);padding:16px;margin-bottom:20px}
.acct-avatar{width:46px;height:46px;border-radius:50%;background:var(--gold);display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:700;color:#000;flex-shrink:0}
.acct-meta{flex:1;overflow:hidden}
.acct-meta strong{font-size:15px;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.status-pill{display:inline-flex;align-items:center;gap:5px;font-size:11px;color:#4ade80;background:rgba(74,222,128,.1);border:1px solid rgba(74,222,128,.2);border-radius:20px;padding:3px 8px;margin-top:4px}
.status-pill::before{content:'';width:6px;height:6px;border-radius:50%;background:#4ade80}
.form-group{margin-bottom:14px}
.form-group label{display:block;font-size:12px;color:var(--muted);margin-bottom:6px;text-transform:uppercase;letter-spacing:.5px}
.form-input{width:100%;background:var(--card);border:1px solid var(--border);border-radius:8px;padding:12px 14px;color:var(--text);font-size:15px;outline:none;transition:border-color .2s;-webkit-appearance:none}
.form-input:focus{border-color:var(--gold)}
.form-input::placeholder{color:var(--dim)}
.btn-primary{width:100%;background:var(--gold);color:#000;border:none;border-radius:8px;padding:13px;font-size:15px;font-weight:700;cursor:pointer;transition:background .15s}
.btn-primary:disabled{opacity:.4;cursor:not-allowed}
.btn-secondary{width:100%;background:transparent;color:var(--muted);border:1px solid var(--border);border-radius:8px;padding:12px;font-size:14px;cursor:pointer;margin-top:10px}
.btn-danger{width:100%;background:transparent;color:#f87171;border:1px solid rgba(248,113,113,.3);border-radius:8px;padding:12px;font-size:14px;cursor:pointer;margin-top:10px}
.form-msg{font-size:13px;color:#f87171;margin-top:10px;text-align:center;min-height:18px}
.form-msg.ok{color:#4ade80}
.bottom-nav{position:fixed;bottom:0;left:0;right:0;background:rgba(10,10,10,.95);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-top:1px solid var(--border);display:flex;justify-content:space-around;align-items:center;height:var(--nav-h);padding-bottom:env(safe-area-inset-bottom);z-index:100}
.nav-btn{display:flex;flex-direction:column;align-items:center;gap:4px;font-size:10px;color:var(--dim);cursor:pointer;padding:0 16px;transition:color .15s;user-select:none}
.nav-btn.active{color:var(--gold)}
.nav-btn svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
#player-view{position:fixed;inset:0;background:#000;z-index:9999;display:none;flex-direction:column}
#player-view.open{display:flex}
.pl-topbar{position:absolute;top:0;left:0;right:0;z-index:20;padding:calc(env(safe-area-inset-top,0px)+12px) 14px 16px;background:linear-gradient(to bottom,rgba(0,0,0,.85),transparent);display:flex;align-items:center;gap:10px;transition:opacity .3s}
.pl-topbar.hidden{opacity:0;pointer-events:none}
.pl-back{background:rgba(255,255,255,.1);border:none;color:#fff;width:36px;height:36px;border-radius:8px;display:flex;align-items:center;justify-content:center;cursor:pointer;flex-shrink:0}
.pl-back svg{width:18px;height:18px;stroke:#fff;fill:none;stroke-width:2.5}
.pl-title{flex:1;font-size:14px;font-weight:600;color:#fff;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.pl-links-btn{background:rgba(212,168,67,.9);color:#000;border:none;border-radius:7px;padding:6px 12px;font-size:12px;font-weight:700;cursor:pointer;white-space:nowrap}
.pl-video-wrap{flex:1;position:relative;overflow:hidden;cursor:pointer}
#video-el{width:100%;height:100%;object-fit:contain;visibility:hidden}
#video-el.ready{visibility:visible}
.pl-spinner-wrap{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;background:rgba(0,0,0,.7)}
.pl-spinner-wrap.hidden{display:none}
.spinner{width:46px;height:46px;border:3px solid rgba(255,255,255,.1);border-top-color:var(--gold);border-radius:50%;animation:spin .7s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.pl-spin-txt{font-size:13px;color:#aaa}
.pl-err-wrap{position:absolute;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;gap:12px;padding:30px;background:rgba(0,0,0,.85);text-align:center}
.pl-err-wrap.show{display:flex}
.pl-err-icon{font-size:44px}
.pl-err-msg{font-size:13px;color:#f87171;max-width:280px;line-height:1.6}
.pl-retry{background:var(--gold);color:#000;border:none;border-radius:8px;padding:10px 28px;font-weight:700;font-size:14px;cursor:pointer}
.pl-controls{position:absolute;bottom:0;left:0;right:0;z-index:20;padding:12px 14px calc(env(safe-area-inset-bottom,0px)+14px);background:linear-gradient(to top,rgba(0,0,0,.88),transparent);display:flex;flex-direction:column;gap:10px;transition:opacity .3s}
.pl-controls.hidden{opacity:0;pointer-events:none}
.seek-row{display:flex;align-items:center;gap:8px}
.time-lbl{font-size:11px;color:#ccc;min-width:38px}
input[type=range].seek-bar{flex:1;-webkit-appearance:none;height:3px;border-radius:2px;outline:none;cursor:pointer;background:linear-gradient(to right,var(--gold) 0%,rgba(255,255,255,.2) 0%)}
input[type=range].seek-bar::-webkit-slider-thumb{-webkit-appearance:none;width:14px;height:14px;border-radius:50%;background:var(--gold);cursor:pointer}
.ctrl-row{display:flex;align-items:center;gap:10px}
.c-btn{background:none;border:none;color:#fff;cursor:pointer;padding:4px;line-height:1;display:flex;align-items:center;justify-content:center}
.c-btn svg{width:22px;height:22px;stroke:#fff;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.c-btn.play-btn svg{width:30px;height:30px}
.spacer{flex:1}
.vol-wrap{display:flex;align-items:center;gap:6px}
.vol-wrap svg{width:18px;height:18px;stroke:#fff;fill:none;stroke-width:2;flex-shrink:0;cursor:pointer}
input[type=range].vol-bar{width:60px;-webkit-appearance:none;height:3px;border-radius:2px;outline:none;cursor:pointer;background:linear-gradient(to right,#fff 100%,rgba(255,255,255,.2) 100%)}
input[type=range].vol-bar::-webkit-slider-thumb{-webkit-appearance:none;width:12px;height:12px;border-radius:50%;background:#fff;cursor:pointer}
.q-pill{background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.2);border-radius:5px;padding:3px 9px;font-size:11px;font-weight:700;cursor:pointer}
.fs-btn svg{width:20px;height:20px}
#q-menu{position:absolute;bottom:76px;right:14px;background:rgba(15,15,15,.97);border:1px solid #2a2a2a;border-radius:10px;overflow:hidden;display:none;min-width:120px;z-index:30}
#q-menu.show{display:block}
.q-item{display:flex;align-items:center;gap:8px;padding:10px 14px;font-size:13px;color:#aaa;cursor:pointer}
.q-item:hover{background:rgba(212,168,67,.1);color:var(--gold)}
.q-item.on{color:var(--gold);font-weight:700}
.q-dot{width:6px;height:6px;border-radius:50%;background:var(--gold);opacity:0}
.q-item.on .q-dot{opacity:1}
.modal-overlay{display:none;position:fixed;inset:0;z-index:10000;background:rgba(0,0,0,.85);align-items:flex-end;justify-content:center;padding:16px}
.modal-overlay.show{display:flex}
.modal-sheet{background:#161616;border-radius:16px 16px 12px 12px;width:100%;max-width:480px;padding:0 0 calc(env(safe-area-inset-bottom)+16px)}
.modal-drag{width:36px;height:4px;background:var(--dim);border-radius:2px;margin:12px auto 0}
.modal-head{display:flex;align-items:center;justify-content:space-between;padding:16px 20px}
.modal-head h3{font-size:16px;font-weight:600;color:var(--gold)}
.modal-close-btn{background:none;border:none;color:var(--muted);font-size:24px;cursor:pointer}
.modal-body{padding:0 20px 4px}
.field-block{margin-bottom:16px}
.field-block label{display:block;font-size:11px;color:var(--dim);margin-bottom:6px;text-transform:uppercase;letter-spacing:.5px}
.copy-row{display:flex;gap:8px}
.copy-row input{flex:1;padding:9px 11px;border-radius:7px;border:1px solid var(--border);background:#0a0a0a;color:#3ef;font-size:11px;font-family:monospace;outline:none}
.copy-row button{background:var(--gold);color:#000;border:none;border-radius:7px;padding:0 14px;font-size:12px;font-weight:700;cursor:pointer;white-space:nowrap}
.copy-row button.copied{background:#4ade80}
.skeleton{background:var(--card);border-radius:8px;overflow:hidden;position:relative}
.skeleton::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,rgba(255,255,255,.04),transparent);animation:shimmer 1.4s infinite}
@keyframes shimmer{0%{transform:translateX(-100%)}100%{transform:translateX(100%)}}
.empty-state{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:60px 20px;text-align:center;color:var(--muted)}
.empty-state svg{width:48px;height:48px;stroke:var(--dim);fill:none;stroke-width:1.5;margin-bottom:14px}
.empty-state p{font-size:14px;line-height:1.6}
.toast{position:fixed;bottom:calc(var(--nav-h)+12px);left:50%;transform:translateX(-50%) translateY(20px);background:#1e1e1e;border:1px solid var(--border);color:var(--text);font-size:13px;padding:9px 16px;border-radius:8px;white-space:nowrap;opacity:0;transition:all .25s;z-index:9998;pointer-events:none}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
.ck-badge{position:absolute;top:8px;right:8px;background:rgba(74,222,128,.9);color:#000;font-size:10px;font-weight:700;padding:2px 7px;border-radius:4px;letter-spacing:.5px;z-index:5}
</style>
</head>
<body>

<div id="view-home" class="view active">
  <div class="page-header">
    <div class="app-brand"><span class="brand-main">CHAUPAL</span><span class="brand-sub">BY PHOENIX</span></div>
    <div class="user-pill" id="user-pill" onclick="switchTab('account')">
      <div class="dot" id="login-dot"></div>
      <span id="pill-text">Sign in</span>
    </div>
  </div>
  <div class="hero-wrap">
    <div class="hero-card" id="hero-card"><div class="skeleton" style="width:100%;height:220px"></div></div>
    <div class="hero-dots" id="hero-dots"></div>
  </div>
  <div id="home-sections"></div>
</div>

<div id="view-search" class="view">
  <div class="search-wrap">
    <div class="search-bar">
      <svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input type="text" id="search-input" placeholder="Search Punjabi content…" autocomplete="off" oninput="onSearchInput(this)" onkeydown="onSearchKey(event)">
      <button class="search-clear" id="search-clear" onclick="clearSearch()">×</button>
    </div>
    <div id="search-body"></div>
  </div>
</div>

<div id="view-episodes" class="view">
  <div class="sub-header">
    <button class="back-btn" onclick="closeEpisodes()"><svg viewBox="0 0 24 24"><polyline points="15 18 9 12 15 6"/></svg></button>
    <div class="sub-title" id="ep-show-title">Episodes</div>
  </div>
  <div class="ep-grid" id="ep-grid"></div>
</div>

<div id="view-account" class="view">
  <div class="page-header"><h1>Account</h1></div>
  <div class="account-wrap">
    <div id="acct-logged-state" style="display:none">
      <div class="acct-logged">
        <div class="acct-avatar" id="acct-avatar">?</div>
        <div class="acct-meta">
          <strong id="acct-name">—</strong>
          <div class="status-pill">Active session</div>
        </div>
      </div>
      <button class="btn-danger" onclick="doLogout()">Sign out</button>
    </div>
    <div id="acct-login-state">
      <div class="acct-card" style="margin-bottom:20px">
        <h3>Sign in with Watcho</h3>
        <p>Use your registered mobile number to get an OTP.</p>
      </div>
      <div id="login-step1">
        <div class="form-group"><label>Mobile number</label>
          <input type="tel" id="phone-in" class="form-input" placeholder="10-digit number" maxlength="10" inputmode="numeric">
        </div>
        <button class="btn-primary" id="btn-otp" onclick="sendOTP()">Send OTP</button>
      </div>
      <div id="login-step2" style="display:none">
        <div class="form-group"><label>OTP sent to <span id="otp-num" style="color:var(--text)"></span></label>
          <input type="number" id="otp-in" class="form-input" placeholder="Enter 6-digit OTP" maxlength="6" inputmode="numeric">
        </div>
        <button class="btn-primary" id="btn-verify" onclick="verifyOTP()">Verify &amp; Login</button>
        <button class="btn-secondary" onclick="resetLoginForm()">Change number</button>
      </div>
      <div class="form-msg" id="login-msg"></div>
    </div>
  </div>
</div>

<nav class="bottom-nav">
  <div class="nav-btn active" id="nav-home" onclick="switchTab('home')"><svg viewBox="0 0 24 24"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>Home</div>
  <div class="nav-btn" id="nav-search" onclick="switchTab('search')"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>Search</div>
  <div class="nav-btn" id="nav-account" onclick="switchTab('account')"><svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>Account</div>
</nav>

<div id="player-view">
  <div class="pl-topbar" id="pl-topbar">
    <button class="pl-back" onclick="closePlayer()"><svg viewBox="0 0 24 24"><polyline points="15 18 9 12 15 6"/></svg></button>
    <div class="pl-title" id="pl-title">Loading…</div>
    <button class="pl-links-btn" onclick="openModal()">Links</button>
  </div>
  <div class="pl-video-wrap" id="pl-video-wrap" onclick="tapToggle()">
    <video id="video-el" playsinline webkit-playsinline></video>
    <div class="pl-spinner-wrap" id="pl-spinner">
      <div class="spinner"></div>
      <div class="pl-spin-txt" id="pl-spin-txt">Fetching stream…</div>
    </div>
    <div class="pl-err-wrap" id="pl-err">
      <div class="pl-err-icon">⚠️</div>
      <div class="pl-err-msg" id="pl-err-msg">Unknown error.</div>
      <button class="pl-retry" onclick="retryPlay()">Retry</button>
    </div>
    <div id="q-menu"></div>
  </div>
  <div class="pl-controls" id="pl-controls">
    <div class="seek-row">
      <span class="time-lbl" id="t-cur">0:00</span>
      <input type="range" class="seek-bar" id="seek-bar" min="0" max="1000" value="0">
      <span class="time-lbl" id="t-tot" style="text-align:right">0:00</span>
    </div>
    <div class="ctrl-row">
      <button class="c-btn" onclick="skip(-10)"><svg viewBox="0 0 24 24"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 .49-6"/></svg></button>
      <button class="c-btn play-btn" id="play-btn" onclick="togglePlay()"><svg id="play-icon" viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3" fill="white" stroke="none"/></svg></button>
      <button class="c-btn" onclick="skip(10)"><svg viewBox="0 0 24 24"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-.49-6"/></svg></button>
      <div class="spacer"></div>
      <div class="vol-wrap">
        <svg id="vol-icon" onclick="toggleMute()" viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path id="vol-wave" d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"/></svg>
        <input type="range" class="vol-bar" id="vol-bar" min="0" max="1" step="0.05" value="1">
      </div>
      <button class="q-pill" id="q-pill" onclick="toggleQMenu(event)">AUTO</button>
      <button class="c-btn fs-btn" onclick="toggleFS()"><svg viewBox="0 0 24 24"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg></button>
    </div>
  </div>
</div>

<div class="modal-overlay" id="stream-modal">
  <div class="modal-sheet">
    <div class="modal-drag"></div>
    <div class="modal-head"><h3>Stream links</h3><button class="modal-close-btn" onclick="closeModal()">×</button></div>
    <div class="modal-body">
      <div class="field-block"><label>License URL (Widevine)</label>
        <div class="copy-row"><input type="text" id="lic-in" readonly onclick="this.select()"><button id="lic-btn" onclick="copyVal('lic-in','lic-btn')">Copy</button></div>
      </div>
      <div class="field-block"><label>MPD URL</label>
        <div class="copy-row"><input type="text" id="mpd-in" readonly onclick="this.select()"><button id="mpd-btn" onclick="copyVal('mpd-in','mpd-btn')">Copy</button></div>
      </div>
      <div class="field-block" id="ck-block" style="display:none"><label>Extracted Content Keys (KID:KEY)</label>
        <div class="copy-row"><input type="text" id="ck-in" readonly onclick="this.select()"><button id="ck-btn" onclick="copyVal('ck-in','ck-btn')">Copy</button></div>
      </div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
let isLoggedIn = false;
let homeData = null;
let gContentId='', gContentType='movie', gMovieName='';
let gLic='', gMpd='', gKeys=null, gUseClearKey=false;
let shakaPlayer=null, hideTimer=null, ctrlVisible=true, isSeeking=false;
let heroItems=[], heroIdx=0, heroTimer=null;

function showToast(msg){
  const t=document.getElementById('toast');
  t.textContent=msg; t.classList.add('show');
  setTimeout(()=>t.classList.remove('show'),2200);
}

function switchTab(tab){
  document.querySelectorAll('.view').forEach(v=>v.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(n=>n.classList.remove('active'));
  document.getElementById('view-'+tab).classList.add('active');
  document.getElementById('nav-'+tab).classList.add('active');
  if(tab==='search'&&!document.getElementById('search-body').children.length) renderTrending();
}

async function checkAuth(){
  try{
    const d=await(await fetch('/api/login/status')).json();
    isLoggedIn=d.logged_in;
    updateAuthUI(d.user_id);
  }catch(e){}
}
function updateAuthUI(userId=''){
  const dot=document.getElementById('login-dot'),pill=document.getElementById('pill-text');
  if(isLoggedIn){
    dot.classList.add('on'); pill.textContent=userId.slice(0,10);
    document.getElementById('acct-login-state').style.display='none';
    document.getElementById('acct-logged-state').style.display='block';
    document.getElementById('acct-name').textContent=userId;
    document.getElementById('acct-avatar').textContent=(userId[0]||'U').toUpperCase();
  } else {
    dot.classList.remove('on'); pill.textContent='Sign in';
    document.getElementById('acct-login-state').style.display='block';
    document.getElementById('acct-logged-state').style.display='none';
  }
}

async function sendOTP(){
  const ph=document.getElementById('phone-in').value.trim();
  if(ph.length!==10){setLoginMsg('Enter 10-digit number');return;}
  const btn=document.getElementById('btn-otp');
  btn.disabled=true; btn.textContent='Sending…'; setLoginMsg('');
  try{
    const r=await(await fetch('/api/login/send-otp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:ph})})).json();
    if(r.success){
      document.getElementById('login-step1').style.display='none';
      document.getElementById('login-step2').style.display='block';
      document.getElementById('otp-num').textContent=ph;
    } else setLoginMsg(r.error);
  }catch(e){setLoginMsg('Network error');}
  btn.disabled=false; btn.textContent='Send OTP';
}
async function verifyOTP(){
  const ph=document.getElementById('phone-in').value.trim();
  const otp=document.getElementById('otp-in').value.trim();
  if(!otp){setLoginMsg('Enter OTP');return;}
  const btn=document.getElementById('btn-verify');
  btn.disabled=true; btn.textContent='Verifying…'; setLoginMsg('');
  try{
    const r=await(await fetch('/api/login/verify-otp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:ph,otp})})).json();
    if(r.success){isLoggedIn=true;checkAuth();showToast('Logged in!');}
    else setLoginMsg(r.error);
  }catch(e){setLoginMsg('Network error');}
  btn.disabled=false; btn.textContent='Verify & Login';
}
function resetLoginForm(){
  document.getElementById('login-step1').style.display='block';
  document.getElementById('login-step2').style.display='none';
  document.getElementById('otp-in').value=''; setLoginMsg('');
}
async function doLogout(){await fetch('/api/logout',{method:'POST'});location.reload();}
function setLoginMsg(m,ok=false){const el=document.getElementById('login-msg');el.textContent=m;el.className='form-msg'+(ok?' ok':'');}

async function loadHome(){
  try{
    homeData=await(await fetch('/api/home')).json();
    renderHero(); renderSections(); renderTrending();
  }catch(e){console.error(e);}
}
function renderHero(){
  heroItems=homeData.top10.slice(0,5); heroIdx=0;
  buildHeroCard(); buildHeroDots();
  clearInterval(heroTimer);
  heroTimer=setInterval(()=>{heroIdx=(heroIdx+1)%heroItems.length;buildHeroCard();buildHeroDots();},4000);
}
function buildHeroCard(){
  const m=heroItems[heroIdx]; if(!m)return;
  document.getElementById('hero-card').innerHTML=
    `<img src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
     <div class="hero-grad"></div>
     <div class="hero-info">
       <div class="hero-genres">${m.genres.slice(0,3).map(g=>`<span class="genre-tag">${g}</span>`).join('')}</div>
       <div class="hero-title">${m.name}</div>
       <div class="hero-actions">
         <button class="btn-play" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')"><svg viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3"/></svg>Play</button>
         <button class="btn-info" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">Info</button>
       </div>
     </div>`;
}
function buildHeroDots(){
  document.getElementById('hero-dots').innerHTML=heroItems.map((_,i)=>`<div class="hero-dot${i===heroIdx?' active':''}" onclick="heroGo(${i})"></div>`).join('');
}
function heroGo(i){heroIdx=i;buildHeroCard();buildHeroDots();clearInterval(heroTimer);heroTimer=setInterval(()=>{heroIdx=(heroIdx+1)%heroItems.length;buildHeroCard();buildHeroDots();},4000);}
function renderSections(){
  const wrap=document.getElementById('home-sections'); wrap.innerHTML='';
  for(const [genre,movies] of Object.entries(homeData.categories)){
    let html=`<div class="section"><div class="section-label">${genre}</div><div class="row-scroll">`;
    movies.forEach((m,i)=>{
      html+=`<div class="poster" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">
        ${i<3?`<div class="poster-badge">#${i+1}</div>`:''}
        <img src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
        <div class="poster-title">${m.name}</div>
      </div>`;
    });
    html+='</div></div>'; wrap.innerHTML+=html;
  }
}
function renderTrending(){
  if(!homeData)return;
  const all=[...homeData.top10].sort(()=>Math.random()-.5).slice(0,12);
  document.getElementById('search-body').innerHTML=
    `<div class="results-header">Trending</div>
     <div class="content-grid">${all.map(m=>trendingCard(m)).join('')}</div>`;
}
function trendingCard(m){
  return `<div class="g-card" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">
    <img class="g-card-img" src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
    <div class="g-card-title">${m.name}</div>
  </div>`;
}
function searchCard(m){
  const isRent=m.type==='rent'||m.name.includes('Jigree');
  return `<div class="s-card" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">
    ${isRent?`<div class="s-card-badge">Rent</div>`:''}
    <img class="s-card-img" src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
    <div class="s-card-title">${m.name}</div>
  </div>`;
}
let searchDebounce=null;
function onSearchInput(el){
  document.getElementById('search-clear').classList.toggle('show',el.value.length>0);
  clearTimeout(searchDebounce);
  if(!el.value.trim()){renderTrending();return;}
  searchDebounce=setTimeout(()=>doSearch(),450);
}
function onSearchKey(e){if(e.key==='Enter'){e.preventDefault();clearTimeout(searchDebounce);doSearch();}}
function clearSearch(){
  const inp=document.getElementById('search-input'); inp.value='';
  document.getElementById('search-clear').classList.remove('show');
  renderTrending(); inp.focus();
}
async function doSearch(){
  const q=document.getElementById('search-input').value.trim();
  if(!q){renderTrending();return;}
  const body=document.getElementById('search-body');
  body.innerHTML=`<div class="empty-state"><p>Searching…</p></div>`;
  try{
    const data=await(await fetch('/api/search?q='+encodeURIComponent(q))).json();
    if(!data.length){body.innerHTML=`<div class="empty-state"><p>No results for '${q}'</p></div>`;return;}
    body.innerHTML=`<div class="results-header" style="margin-bottom:12px">${data.length} Results for '${q}'</div>
      <div class="search-grid">${data.map(m=>searchCard(m)).join('')}</div>`;
  }catch(e){body.innerHTML='<div class="empty-state"><p>Search failed.</p></div>';}
}

async function playContent(id,name,type,slug){
  if(!isLoggedIn){showToast('Sign in to watch');switchTab('account');return;}
  if(type==='tvshowdetails'||type==='tvshow'){
    document.querySelectorAll('.view').forEach(v=>v.classList.remove('active'));
    document.getElementById('view-episodes').classList.add('active');
    document.getElementById('ep-show-title').textContent=name;
    const grid=document.getElementById('ep-grid');
    grid.innerHTML=`<div style="grid-column:span 2;padding:40px 0;text-align:center;color:var(--muted);font-size:13px">Loading episodes…</div>`;
    try{
      const eps=await(await fetch(`/api/episodes/${slug}`)).json();
      if(!eps.length||eps.error){grid.innerHTML=`<div style="grid-column:span 2;padding:40px 0;text-align:center;color:#f87171;font-size:13px">No episodes found.</div>`;return;}
      grid.innerHTML=eps.map(ep=>`<div class="ep-card" onclick="startPlayer('${ep.id}','${esc(ep.name)}','episode')">
        <img src="${ep.image}" referrerpolicy="no-referrer" loading="lazy">
        <div class="ep-info"><div class="ep-name">${ep.name}</div></div>
      </div>`).join('');
    }catch(e){grid.innerHTML=`<div style="grid-column:span 2;text-align:center;color:#f87171;font-size:13px;padding:40px 0">Failed to load episodes.</div>`;}
  } else { startPlayer(id,name,'movie'); }
}
function closeEpisodes(){
  document.getElementById('view-episodes').classList.remove('active');
  document.getElementById('view-home').classList.add('active');
  document.getElementById('nav-home').classList.add('active');
}

async function startPlayer(contentId,movieName,type){
  gContentId=contentId; gMovieName=movieName; gContentType=type;
  document.getElementById('player-view').classList.add('open');
  document.getElementById('pl-title').textContent=movieName;
  setSpinner(true,'Fetching stream…'); setErr(false);
  const vid=document.getElementById('video-el'); vid.classList.remove('ready');
  showCtrls();
  if(shakaPlayer){await shakaPlayer.destroy();shakaPlayer=null;}

  try{
    const data=await(await fetch(`/api/stream?id=${contentId}&type=${type}`)).json();
    if(data.error){
      showErr(data.error);
      if(data.error.includes('Not logged in')||data.error.includes('Unauthorized')){isLoggedIn=false;updateAuthUI();}
      return;
    }
    gLic=data.license_url||'';
    gMpd=data.mpd_url||'';
    gKeys=data.keys||null;
    gUseClearKey=!!data.use_clearkey && !!gKeys && gKeys.length>0;

    if(gUseClearKey){
      console.log('[✓] Using ClearKey:',gKeys);
      setSpinner(true,'ClearKey loaded — starting player…');
    } else {
      console.log('[i] Using Widevine license fallback');
      setSpinner(true,'Initializing Widevine player…');
    }
    await initShaka();
  }catch(e){showErr('Network error'); console.error(e);}
}

async function retryPlay(){if(gContentId)await startPlayer(gContentId,gMovieName,gContentType);}

async function initShaka(){
  const vid=document.getElementById('video-el');
  if(!shaka.Player.isBrowserSupported()){showErr('Browser not supported');return;}
  shakaPlayer=new shaka.Player(vid);

  // ─── NEW: pick ClearKey vs Widevine ──────────────────────────────
  if(gUseClearKey){
    const clearKeys={};
    for(const k of gKeys){
      // Shaka wants lowercase hex KID + KEY
      clearKeys[k.kid.toLowerCase()] = k.key.toLowerCase();
    }
    shakaPlayer.configure({
      drm:{ clearKeys: clearKeys },
      streaming:{ bufferingGoal:30, rebufferingGoal:2, bufferBehind:30 }
    });
    console.log('[ClearKey] configured', clearKeys);
  } else {
    shakaPlayer.configure({
      drm:{ servers:{'com.widevine.alpha':gLic} },
      streaming:{ bufferingGoal:30, rebufferingGoal:2, bufferBehind:30 }
    });
  }

  shakaPlayer.addEventListener('error',e=>showErr('Shaka '+e.detail.code+': '+e.detail.message));
  shakaPlayer.addEventListener('adaptation',syncQLabel);

  vid.addEventListener('timeupdate',onTimeUpdate);
  vid.addEventListener('waiting',()=>setSpinner(true,'Buffering…'));
  vid.addEventListener('playing',()=>{setSpinner(false);schedHide();});
  vid.addEventListener('pause',showCtrls);
  vid.addEventListener('ended',()=>{showCtrls();setPlayIcon(false);});
  vid.addEventListener('canplay',()=>setSpinner(false));

  const sb=document.getElementById('seek-bar');
  sb.addEventListener('mousedown',()=>isSeeking=true);
  sb.addEventListener('touchstart',()=>isSeeking=true,{passive:true});
  sb.addEventListener('input',onSeekInput);
  sb.addEventListener('change',onSeekCommit);
  sb.addEventListener('mouseup',()=>isSeeking=false);
  sb.addEventListener('touchend',()=>isSeeking=false);
  document.getElementById('vol-bar').addEventListener('input',onVolInput);

  try{
    await shakaPlayer.load(gMpd);
    vid.classList.add('ready');
    setSpinner(false); showCtrls();
    await vid.play();
    setPlayIcon(true); buildQMenu(); schedHide();
  }catch(err){
    // If ClearKey failed, try Widevine fallback
    if(gUseClearKey && gLic){
      console.warn('[ClearKey failed, retrying with Widevine]',err);
      showToast('ClearKey failed — trying Widevine…');
      gUseClearKey=false;
      try{ await shakaPlayer.destroy(); }catch(e){}
      await initShaka();
      return;
    }
    showErr('Load failed — '+(err.code||err.message));
  }
}

function togglePlay(){
  const v=document.getElementById('video-el');
  if(v.paused){v.play();setPlayIcon(true);}else{v.pause();setPlayIcon(false);}
  showCtrls();
}
function setPlayIcon(playing){
  document.getElementById('play-icon').innerHTML=playing
    ?'<rect x="6" y="4" width="4" height="16" fill="white" stroke="none"/><rect x="14" y="4" width="4" height="16" fill="white" stroke="none"/>'
    :'<polygon points="5 3 19 12 5 21 5 3" fill="white" stroke="none"/>';
}
function skip(s){const v=document.getElementById('video-el');v.currentTime=Math.max(0,Math.min(v.duration||0,v.currentTime+s));showCtrls();}
function toggleMute(){
  const v=document.getElementById('video-el'),vb=document.getElementById('vol-bar'),path=document.getElementById('vol-wave');
  v.muted=!v.muted; vb.value=v.muted?0:v.volume;
  path.style.display=v.muted?'none':'';
  updateVolGrad(v.muted?0:v.volume);
}
function onVolInput(e){
  const v=document.getElementById('video-el');
  v.volume=parseFloat(e.target.value); v.muted=v.volume===0;
  document.getElementById('vol-wave').style.display=v.volume===0?'none':'';
  updateVolGrad(v.volume);
}
function updateVolGrad(val){document.getElementById('vol-bar').style.background=`linear-gradient(to right,#fff ${val*100}%,rgba(255,255,255,.2) ${val*100}%)`;}
function onSeekInput(e){
  const v=document.getElementById('video-el');
  if(!v.duration)return;
  document.getElementById('t-cur').textContent=fmt(parseInt(e.target.value)/1000*v.duration);
  updateSeekGrad(parseInt(e.target.value)/10);
  showCtrls();
}
function onSeekCommit(e){
  const v=document.getElementById('video-el');
  if(!v.duration)return;
  v.currentTime=parseInt(e.target.value)/1000*v.duration;
}
function onTimeUpdate(){
  const v=document.getElementById('video-el');
  if(!v.duration||isSeeking)return;
  const pct=v.currentTime/v.duration;
  document.getElementById('seek-bar').value=Math.round(pct*1000);
  document.getElementById('t-cur').textContent=fmt(v.currentTime);
  document.getElementById('t-tot').textContent=fmt(v.duration);
  updateSeekGrad(pct*100);
}
function updateSeekGrad(pct){document.getElementById('seek-bar').style.background=`linear-gradient(to right,var(--gold) ${pct}%,rgba(255,255,255,.2) ${pct}%)`;}
function fmt(s){if(!s||isNaN(s))return '0:00';const m=Math.floor(s/60),sc=Math.floor(s%60);return m+':'+String(sc).padStart(2,'0');}

function toggleFS(){
  const wrap=document.getElementById('player-view');
  if(!(document.fullscreenElement||document.webkitFullscreenElement)){
    const req=wrap.requestFullscreen||wrap.webkitRequestFullscreen;
    if(req){req.call(wrap).then(()=>{if(screen.orientation&&screen.orientation.lock)screen.orientation.lock('landscape').catch(()=>{});}).catch(()=>{});}
  } else {
    const ex=document.exitFullscreen||document.webkitExitFullscreen;
    if(ex&&(document.fullscreenElement||document.webkitFullscreenElement))ex.call(document);
    if(screen.orientation&&screen.orientation.unlock)screen.orientation.unlock();
  }
}
function showCtrls(){ctrlVisible=true;clearTimeout(hideTimer);document.getElementById('pl-controls').classList.remove('hidden');document.getElementById('pl-topbar').classList.remove('hidden');}
function hideCtrls(){const v=document.getElementById('video-el');if(!v||v.paused)return;ctrlVisible=false;document.getElementById('pl-controls').classList.add('hidden');document.getElementById('pl-topbar').classList.add('hidden');document.getElementById('q-menu').classList.remove('show');}
function schedHide(){clearTimeout(hideTimer);const v=document.getElementById('video-el');if(v&&!v.paused)hideTimer=setTimeout(hideCtrls,4000);}
function tapToggle(){if(ctrlVisible)hideCtrls();else{showCtrls();schedHide();}}

function buildQMenu(){
  if(!shakaPlayer)return;
  const tracks=shakaPlayer.getVariantTracks().filter(t=>t.type==='variant').sort((a,b)=>b.height-a.height);
  const menu=document.getElementById('q-menu'); menu.innerHTML='';
  const autoEl=mkQItem('Auto',true,()=>{shakaPlayer.configure({abr:{enabled:true}});document.getElementById('q-pill').textContent='AUTO';setQActive(autoEl);menu.classList.remove('show');});
  menu.appendChild(autoEl);
  const seen=new Set();
  tracks.forEach(t=>{
    const lbl=t.height?t.height+'p':Math.round(t.bandwidth/1000)+'k';
    if(seen.has(lbl))return; seen.add(lbl);
    const el=mkQItem(lbl,false,()=>{shakaPlayer.configure({abr:{enabled:false}});shakaPlayer.selectVariantTrack(t,true);document.getElementById('q-pill').textContent=lbl;setQActive(el);menu.classList.remove('show');});
    menu.appendChild(el);
  });
}
function mkQItem(label,active,cb){const el=document.createElement('div');el.className='q-item'+(active?' on':'');el.innerHTML=`<span class="q-dot"></span>${label}`;el.onclick=cb;return el;}
function setQActive(el){document.querySelectorAll('.q-item').forEach(i=>i.classList.remove('on'));el.classList.add('on');}
function toggleQMenu(e){e.stopPropagation();document.getElementById('q-menu').classList.toggle('show');showCtrls();}
function syncQLabel(){if(shakaPlayer&&shakaPlayer.getConfiguration().abr.enabled)document.getElementById('q-pill').textContent='AUTO';}

function closePlayer(){
  document.getElementById('player-view').classList.remove('open');
  clearTimeout(hideTimer);
  const v=document.getElementById('video-el');
  v.pause(); v.src=''; v.classList.remove('ready');
  if(shakaPlayer){shakaPlayer.destroy();shakaPlayer=null;}
  document.getElementById('q-menu').innerHTML=''; showCtrls();
  if(document.fullscreenElement||document.webkitFullscreenElement){
    const ex=document.exitFullscreen||document.webkitExitFullscreen;
    if(ex)ex.call(document);
  }
  if(screen.orientation&&screen.orientation.unlock)screen.orientation.unlock();
}
function setSpinner(on,txt){const el=document.getElementById('pl-spinner');el.classList.toggle('hidden',!on);if(txt)document.getElementById('pl-spin-txt').textContent=txt;}
function setErr(on,msg){const el=document.getElementById('pl-err');el.classList.toggle('show',on);if(msg)document.getElementById('pl-err-msg').textContent=msg;}
function showErr(msg){setSpinner(false);setErr(true,msg);showCtrls();}

function openModal(){
  document.getElementById('lic-in').value=gLic;
  document.getElementById('mpd-in').value=gMpd;
  const ckBlock=document.getElementById('ck-block');
  if(gUseClearKey&&gKeys){
    ckBlock.style.display='block';
    document.getElementById('ck-in').value=gKeys.map(k=>k.kid+':'+k.key).join('\n');
  } else {
    ckBlock.style.display='none';
  }
  document.getElementById('stream-modal').classList.add('show');
}
function closeModal(){document.getElementById('stream-modal').classList.remove('show');}
function copyVal(inputId,btnId){
  const inp=document.getElementById(inputId);inp.select();inp.setSelectionRange(0,99999);
  navigator.clipboard.writeText(inp.value).then(()=>{
    const btn=document.getElementById(btnId);btn.textContent='Copied!';btn.classList.add('copied');
    setTimeout(()=>{btn.textContent='Copy';btn.classList.remove('copied');},1500);
  });
}
function esc(s){return String(s).replace(/'/g,"\\'").replace(/"/g,'&quot;');}

checkAuth();
loadHome();
</script>
</body>
</html>"""


if __name__ == '__main__':
    print("Server: http://127.0.0.1:5000")
    print("Requires: pip install cryptography")
    app.run(debug=True, port=5000)
