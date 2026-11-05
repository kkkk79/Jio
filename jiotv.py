from flask import Flask, jsonify, request
import requests
import secrets
import json
import os

app = Flask(__name__)

# ══════════════════════════════════════════════════════════════
# GLOBAL SESSION VARIABLES & FILE SETUP
# ══════════════════════════════════════════════════════════════
SESSION_FILE = "Chaupal.json"
SESSION = {
    "hz": "",           
    "ks": "",           
    "user_id": "",      
    "udid": "",         
    "logged_in": False
}

def load_session():
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, 'r') as f:
                data = json.load(f)
                SESSION.update(data)
                print("[*] Loaded session from Chaupal.json")
        except Exception as e:
            print(f"[!] Error loading session file: {e}")

def save_session():
    try:
        with open(SESSION_FILE, 'w') as f:
            json.dump(SESSION, f, indent=4)
        print("[*] Session saved to Chaupal.json")
    except Exception as e:
        print(f"[!] Error saving session: {e}")

load_session()

# ══════════════════════════════════════════════════════════════
# 1. WATCHO OTP LOGIN APIs
# ══════════════════════════════════════════════════════════════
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

# ══════════════════════════════════════════════════════════════
# 2. CHAUPAL APIs & DYNAMIC SESSION FETCH
# ══════════════════════════════════════════════════════════════
URL_HOME = "https://chaupalapi.revlet.net/service/api/v1/page/content"
URL_CHAUPAL_SEARCH = "https://chaupalapi.revlet.net/service/api/v3/get/search/query"
URL_PAGE_CONTENT = "https://chaupalapi.revlet.net/service/api/v1/page/content"
URL_TOKEN = "https://chaupalapi.revlet.net/service/api/v1/get/token"

# Note: 'host' aur 'accept-encoding' requests library khud handle karti hai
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
    """Fetches a fresh session ID from the Chaupal token API."""
    # URL is constructed exactly as the browser sends it to avoid encoding issues
    url = "https://chaupalapi.revlet.net/service/api/v1/get/token?tenant_code=chaupal&box_id=70c8d518-4f65-a369-0645-a2117728e559&product=chaupal&device_id=61&display_lang_code=ENG&device_sub_type=Chrome,148.0.0.0,Linux&timezone=Asia/Calcutta"
    
    req_headers = HEADERS_CHAUPAL.copy()
    if "session-id" in req_headers:
        del req_headers["session-id"]
        
    try:
        resp = requests.get(url, headers=req_headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            new_session = data.get("response", {}).get("sessionId")
            if new_session:
                HEADERS_CHAUPAL["session-id"] = new_session
                print(f"[*] Successfully fetched new Session ID: {new_session}")
                return True
        print(f"[!] Token API Error: {resp.status_code} - {resp.text}")
    except Exception as e:
        print(f"[!] Exception fetching token: {e}")
    return False

def get_chaupal_data(url, params=None):
    """Helper function to fetch data with auto-token retry."""
    if "session-id" not in HEADERS_CHAUPAL:
        refresh_chaupal_session()
        
    resp = requests.get(url, params=params, headers=HEADERS_CHAUPAL, timeout=15)
    
    # Retry if session expired (401/403)
    if resp.status_code in [401, 403]:
        if refresh_chaupal_session():
            resp = requests.get(url, params=params, headers=HEADERS_CHAUPAL, timeout=15)
            
    resp.raise_for_status()
    return resp.json()

# Fetch session on startup
refresh_chaupal_session()

# ══════════════════════════════════════════════════════════════
# 3. VZY STREAM API
# ══════════════════════════════════════════════════════════════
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

def fix_image_url(img_url):
    if not img_url: return "https://via.placeholder.com/300x450?text=No+Image"
    if img_url.startswith("http"): return img_url
    base_url = "https://d229kpbsb5jevy.cloudfront.net/chaupal/500/750/content/common/"
    if "," in img_url:
        parts = img_url.split(",")
        img_url = f"{parts[0]}/{parts[1]}"
    return base_url + img_url

def get_slug(path):
    if not path: return ""
    return path.split("/")[-1]

def fetch_home_movies():
    try:
        data = get_chaupal_data(URL_HOME, params={"path": "home", "count": 24})
        panes = data.get('response', {}).get('data', [])
        all_movies = []
        seen_ids = set()
        for pane in panes:
            if pane.get('contentCode') == 'banner-sections':
                items = pane.get('section', {}).get('sectionData', {}).get('data', [])
                for item in items:
                    attrs = item.get('target', {}).get('pageAttributes', {})
                    content_id = attrs.get('contentId')
                    if not content_id or content_id in seen_ids: continue
                    seen_ids.add(content_id)
                    
                    all_movies.append({
                        "id": content_id,
                        "name": item.get('display', {}).get('title', 'Unknown'),
                        "image": fix_image_url(item.get('display', {}).get('imageUrl', '')),
                        "genres": [g.strip().title() for g in attrs.get('genre', 'Drama').split(',')],
                        "type": attrs.get('contentType', 'movie'),
                        "slug": get_slug(attrs.get('detailPagePath', ''))
                    })
        top10 = all_movies[:10]
        categories = {}
        for movie in all_movies[10:]:
            for genre in movie['genres']:
                if genre not in categories: categories[genre] = []
                categories[genre].append(movie)
        return {"top10": top10, "categories": {k: v for k, v in categories.items() if len(v) >= 3}}
    except Exception as e:
        print(f"Home API Error: {e}")
        return {"top10": [], "categories": {}}

def fetch_search_movies(query):
    params = {"query": query, "page_size": 24, "bucket": "all", "sort_criteria": "releaseDate:desc"}
    try:
        data = get_chaupal_data(URL_CHAUPAL_SEARCH, params=params)
        results = data.get('response', {}).get('searchResults', {}).get('data', [])
        formatted_results = []
        for item in results:
            try:
                attrs = item['target']['pageAttributes']
                formatted_results.append({
                    "id": attrs['contentId'],
                    "name": item['display']['title'],
                    "image": fix_image_url(item['display'].get('imageUrl', '')),
                    "type": attrs.get('contentType', 'movie'),
                    "slug": get_slug(attrs.get('detailPagePath', ''))
                })
            except KeyError: continue
        return formatted_results
    except Exception as e:
        print(f"Search API Error: {e}")
        return []

# ══════════════════════════════════════════════════════════════
# ROUTES
# ══════════════════════════════════════════════════════════════
@app.route('/')
def home(): return HTML_TEMPLATE

@app.route('/api/home')
def api_home(): return jsonify(fetch_home_movies())

@app.route('/api/search')
def api_search():
    q = request.args.get('q', '')
    return jsonify(fetch_search_movies(q) if q else [])

@app.route('/api/episodes/<slug>')
def api_episodes(slug):
    params = {"path": f"tvshow/{slug}", "count": 24}
    try:
        data = get_chaupal_data(URL_PAGE_CONTENT, params=params)
        panes = data.get('response', {}).get('data', [])
        episodes = []
        
        for pane in panes:
            if pane.get('paneType') == 'section' and pane.get('contentCode', '').startswith('season_'):
                season_name = pane.get('section', {}).get('sectionInfo', {}).get('name', 'Season')
                items = pane.get('section', {}).get('sectionData', {}).get('data', [])
                for item in items:
                    attrs = item.get('target', {}).get('pageAttributes', {})
                    cid = attrs.get('contentId')
                    if not cid: continue
                    
                    ep_title = item.get('display', {}).get('title', 'Unknown')
                    ep_seq = str(attrs.get('episodeSeqNo', '0'))
                    season_seq = str(attrs.get('seasonSeqNo', '0'))
                    
                    episodes.append({
                        "id": cid,
                        "name": f"{season_name} - Ep {ep_seq}: {ep_title}",
                        "season_num": int(season_seq) if season_seq.isdigit() else 0,
                        "ep_num": int(ep_seq) if ep_seq.isdigit() else 0,
                        "image": fix_image_url(item.get('display', {}).get('imageUrl', ''))
                    })
        episodes.sort(key=lambda x: (x['season_num'], x['ep_num']))
        return jsonify(episodes)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ══════════════════════════════════════════════════════════════
# LOGIN & STREAM API ROUTES
# ══════════════════════════════════════════════════════════════
@app.route('/api/login/status')
def login_status():
    return jsonify({"logged_in": SESSION["logged_in"], "user_id": SESSION["user_id"]})

@app.route('/api/login/send-otp', methods=['POST'])
def send_otp():
    data = request.json
    phone = data.get('phone')
    city = data.get('city', 'Ludhiana')
    
    if not phone or len(phone) != 10:
        return jsonify({"error": "Invalid phone number"}), 400
        
    device_id = "Android_" + secrets.token_hex(16)
    payload = {
        "City": city, "DeviceID": device_id, "Source": "Android",
        "countryCode": 91, "phoneNumber": phone
    }
    
    try:
        r = requests.post(GENERATE_URL, headers=HEADERS_WATCHO, json=payload, timeout=15)
        if r.status_code == 200:
            SESSION["udid"] = device_id
            save_session() 
            return jsonify({"success": True, "message": "OTP Sent"})
        else:
            return jsonify({"error": f"Failed to send OTP. Code: {r.status_code}"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/login/verify-otp', methods=['POST'])
def verify_otp():
    data = request.json
    phone = data.get('phone')
    otp = data.get('otp')
    
    device_id = SESSION.get("udid")
    if not device_id:
        return jsonify({"error": "Please request OTP first"}), 400
        
    payload = {
        "City": "Ludhiana", "Source": "Android", "apiVersion": "11.2.0.1",
        "ClientTag": "KSPAND-1.0.3(100)", "countryCode": 91, "otp": otp,
        "partnerId": "5093", "phoneNumber": phone, "udid": device_id
    }
    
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
            return jsonify({"success": True, "message": "Logged in successfully"})
        else:
            return jsonify({"error": "Invalid OTP or login failed"}), 400
            
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/logout', methods=['POST'])
def logout_api():
    SESSION["hz"] = ""
    SESSION["ks"] = ""
    SESSION["user_id"] = ""
    SESSION["udid"] = ""
    SESSION["logged_in"] = False
    
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)
        
    return jsonify({"success": True})

@app.route('/api/stream')
def api_stream():
    if not SESSION["logged_in"]:
        return jsonify({"error": "Not logged in. Please login first."}), 401
        
    content_id = request.args.get('id')
    content_type = request.args.get('type', 'movie')
    
    pid = f"episode_{content_id}" if 'episode' in content_type or 'tvshow' in content_type else f"movie_{content_id}"

    params = {
        "userId": SESSION["user_id"],
        "pid": pid,
        "contentPartner": "chaupal",
        "scheme": "widevine",
        "deviceType": "web",
        "deviceId": "123445",
        "isDrm": "true",
        "entitlementId": "",
        "isLinear": "false",
        "refrenceId": "chaupal18"
    }
    
    headers = HEADERS_STREAM.copy()
    headers["authorization"] = SESSION["hz"]
    
    try:
        resp = requests.get(URL_STREAM, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        license_key = data.get("streams", {}).get("keys", {}).get("licenseKey", "Not Found")
        raw_mpd = data.get("streams", {}).get("streamData", {}).get("stream_url", "")
        
        clean_mpd = "Not Found"
        if raw_mpd:
            base_mpd = raw_mpd.split("?")[0]
            parts = base_mpd.split("/")
            filename = parts[-1]
            if "master" in filename: parts[-1] = "master.mpd"
            elif "manifest" in filename: parts[-1] = "manifest.mpd"
            clean_mpd = "/".join(parts)
            
        return jsonify({"license_url": license_key, "mpd_url": clean_mpd})
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 401:
            return jsonify({"error": "Token Expired / Unauthorized. Please logout and login again."}), 401
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ══════════════════════════════════════════════════════════════
# HTML / CSS / JS TEMPLATE (Frontend)
# ══════════════════════════════════════════════════════════════
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0, user-scalable=yes, viewport-fit=cover">
    <title>Chaupal Stream</title>
    <script src="https://ajax.googleapis.com/ajax/libs/shaka-player/4.7.11/shaka-player.compiled.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; font-family: 'Segoe UI', sans-serif; -webkit-tap-highlight-color: transparent; user-select: none; -webkit-user-select: none; }
        body { background: #0f0f0f; color: #fff; padding-bottom: 70px; overflow-x: hidden; }
        .view { display: none; } .view.active { display: block; }
        
        /* ── FIXED APP TITLE ── */
        .app-header { text-align: center; padding: 20px 10px 10px 10px; background: #0f0f0f; width: 100%; overflow: hidden; }
        .app-header h1 { color: #FFD700; font-family: 'Impact', 'Arial Black', sans-serif; font-size: 6.5vw; font-weight: 900; letter-spacing: 1px; margin: 0; text-transform: uppercase; white-space: nowrap; display: inline-block; transform: scaleY(1.2); text-shadow: 0 0 10px rgba(255, 215, 0, 0.3); }

        .section-header { font-size: 18px; font-weight: bold; padding: 15px 15px 5px; }
        .carousel-container { display: flex; overflow-x: auto; scroll-snap-type: x mandatory; padding: 10px 15px; gap: 15px; scrollbar-width: none; }
        .carousel-container::-webkit-scrollbar { display: none; }
        .carousel-card { flex: 0 0 85%; max-width: 350px; scroll-snap-align: center; position: relative; border-radius: 12px; overflow: hidden; border: 2px solid #e5c158; box-shadow: 0 4px 15px rgba(0,0,0,0.6); background: #222; cursor: pointer; }
        .carousel-card img { width: 100%; height: 450px; object-fit: cover; display: block; pointer-events: none; }
        .card-overlay { position: absolute; bottom: 0; width: 100%; padding: 20px 15px; background: linear-gradient(to top, rgba(0,0,0,0.95), transparent); text-align: center; }
        .subscribe-btn { background: #fff; color: #000; font-weight: bold; padding: 8px 25px; border-radius: 5px; border: none; margin-bottom: 8px; font-size: 14px; cursor: pointer; }
        .meta-info { font-size: 12px; color: #ccc; display: flex; justify-content: center; gap: 8px; }
        .badge { border: 1px solid #666; padding: 2px 5px; border-radius: 3px; }
        .category-section { margin-bottom: 20px; }
        .category-title { font-size: 15px; font-weight: 600; padding: 0 15px 8px; color: #ddd; text-transform: uppercase; }
        .horizontal-scroll { display: flex; overflow-x: auto; scroll-snap-type: x mandatory; gap: 12px; padding: 0 15px; scrollbar-width: none; }
        .horizontal-scroll::-webkit-scrollbar { display: none; }
        .h-card { flex: 0 0 120px; scroll-snap-align: start; cursor: pointer; }
        .h-card img { width: 100%; height: 170px; object-fit: cover; border-radius: 6px; border: 1px solid #333; display: block; background: #222; pointer-events: none; }
        .h-card-title { font-size: 12px; margin-top: 5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: center; }
        
        /* SEARCH UI */
        .search-container { padding: 20px 15px; }
        .search-box { display: flex; gap: 10px; margin-bottom: 20px; }
        .search-box input { flex: 1; padding: 12px 15px; border-radius: 8px; border: 1px solid #444; background: #222; color: #fff; outline: none; font-size: 15px; user-select: text; -webkit-user-select: text; }
        .search-box input::-webkit-calendar-picker-indicator { display: none !important; }
        .search-box input:-webkit-autofill { -webkit-box-shadow: 0 0 0 30px #222 inset !important; -webkit-text-fill-color: white !important; }
        .search-box button { padding: 12px 20px; border-radius: 8px; border: none; background: #e5c158; color: #000; font-weight: bold; font-size: 15px; cursor: pointer; }
        .search-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; padding: 0 15px; }
        .s-card { display: flex; flex-direction: column; background: #1a1a1a; border-radius: 8px; overflow: hidden; cursor: pointer; }
        .s-card-img-box { width: 100%; aspect-ratio: 2/3; position: relative; background: #222; }
        .s-card-img-box img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; pointer-events: none; }
        .s-card-title { font-size: 11px; padding: 6px; text-align: center; color: #ccc; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        
        /* ── BOTTOM NAV (SVG Icons) ── */
        .bottom-nav { position: fixed; bottom: 0; left: 0; width: 100%; background: #1a1a1a; display: flex; justify-content: space-around; padding: 10px 0 15px 0; border-top: 1px solid #333; z-index: 100; }
        .nav-item { display: flex; flex-direction: column; align-items: center; font-size: 11px; color: #888; cursor: pointer; gap: 4px; transition: 0.2s; }
        .nav-item.active { color: #e5c158; }
        .nav-item svg { width: 24px; height: 24px; stroke: currentColor; fill: none; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
        
        #view-episodes { padding-bottom: 20px; }
        .episodes-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; padding: 15px; }
        .ep-card { background: #1a1a1a; border-radius: 8px; overflow: hidden; cursor: pointer; }
        .ep-card img { width: 100%; aspect-ratio: 16/9; object-fit: cover; display: block; }
        .ep-card-title { padding: 10px; font-size: 13px; text-align: center; color: #ddd; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
        
        /* LOGIN UI */
        .login-box { background: #1a1a1a; padding: 30px 20px; border-radius: 12px; margin: 20px; border: 1px solid #333; text-align: center; }
        .login-box h2 { color: #e5c158; margin-bottom: 10px; }
        .login-box p { color: #888; margin-bottom: 20px; font-size: 14px; }
        .login-input { width: 100%; padding: 12px; border-radius: 8px; border: 1px solid #444; background: #222; color: #fff; font-size: 16px; margin-bottom: 15px; text-align: center; outline: none; }
        .login-btn { width: 100%; padding: 12px; border-radius: 8px; border: none; background: #e5c158; color: #000; font-weight: bold; font-size: 16px; cursor: pointer; }
        .login-btn:disabled { opacity: 0.5; cursor: not-allowed; }

        #view-player { position: fixed; inset: 0; width: 100vw; height: 100vh; background: #000; z-index: 9999; display: none; flex-direction: column; min-height: -webkit-fill-available; }
        #view-player.open { display: flex; }
        .p-topbar { position: absolute; top: 0; left: 0; right: 0; z-index: 20; padding: 14px 16px; background: linear-gradient(to bottom, rgba(0,0,0,0.80) 0%, transparent 100%); display: flex; align-items: center; gap: 12px; transition: opacity 0.35s; }
        .p-topbar.hide { opacity: 0; pointer-events: none; }
        .p-back { background: none; border: none; color: #fff; font-size: 24px; cursor: pointer; line-height: 1; padding: 2px 6px; border-radius: 50%; }
        .p-title { flex: 1; font-size: 15px; font-weight: 600; color: #fff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .p-links-btn { background: rgba(229,193,88,0.92); color: #000; border: none; border-radius: 6px; padding: 6px 14px; font-size: 12px; font-weight: 700; cursor: pointer; }
        .p-video-wrap { flex: 1; position: relative; background: #000; overflow: hidden; cursor: pointer; padding-bottom: 0; }
        #video-player { width: 100%; height: 100%; object-fit: contain; display: block; visibility: hidden; }
        #video-player.ready { visibility: visible; }
        .p-loading { position: absolute; inset: 0; z-index: 10; background: rgba(0,0,0,0.80); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px; }
        .p-loading.hide { display: none; }
        .spinner { width: 54px; height: 54px; border: 4px solid rgba(255,255,255,0.08); border-top-color: #e5c158; border-radius: 50%; animation: spin 0.75s linear infinite; }
        @keyframes spin { to { transform: rotate(360deg); } }
        .p-loading-txt { font-size: 14px; color: #bbb; }
        .p-error { position: absolute; inset: 0; z-index: 11; background: rgba(0,0,0,0.90); display: none; flex-direction: column; align-items: center; justify-content: center; gap: 14px; padding: 32px; text-align: center; }
        .p-error.show { display: flex; }
        .p-err-icon { font-size: 50px; }
        .p-err-msg { font-size: 14px; color: #f77; max-width: 290px; line-height: 1.6; }
        .p-retry-btn { background: #e5c158; color: #000; border: none; border-radius: 8px; padding: 10px 30px; font-weight: 700; font-size: 14px; cursor: pointer; }
        .p-controls { position: absolute; bottom: 0; left: 0; right: 0; z-index: 20; padding: 10px 16px 22px; background: linear-gradient(to top, rgba(0,0,0,0.88) 0%, transparent 100%); display: flex; flex-direction: column; gap: 10px; transition: opacity 0.35s; }
        .p-controls.hide { opacity: 0; pointer-events: none; }
        .seek-row { display: flex; align-items: center; gap: 10px; }
        .t-lbl { font-size: 12px; color: #ccc; white-space: nowrap; min-width: 40px; }
        input[type=range].seek-bar { flex: 1; -webkit-appearance: none; appearance: none; height: 4px; border-radius: 2px; outline: none; cursor: pointer; background: linear-gradient(to right, #e5c158 0%, rgba(255,255,255,0.25) 0%); }
        input[type=range].seek-bar::-webkit-slider-thumb { -webkit-appearance: none; width: 16px; height: 16px; border-radius: 50%; background: #e5c158; cursor: pointer; box-shadow: 0 0 4px rgba(0,0,0,0.6); }
        .btn-row { display: flex; align-items: center; gap: 14px; }
        .c-btn { background: none; border: none; color: #fff; font-size: 22px; cursor: pointer; padding: 4px; line-height: 1; transition: transform 0.1s, opacity 0.1s; }
        .c-btn:active { transform: scale(0.84); opacity: 0.7; }
        .c-btn.big { font-size: 30px; }
        .gap { flex: 1; }
        .vol-wrap { display: flex; align-items: center; gap: 7px; }
        .vol-icon { font-size: 18px; cursor: pointer; }
        input[type=range].vol-bar { width: 68px; -webkit-appearance: none; appearance: none; height: 3px; border-radius: 2px; outline: none; cursor: pointer; background: linear-gradient(to right, #fff 100%, rgba(255,255,255,0.25) 100%); }
        input[type=range].vol-bar::-webkit-slider-thumb { -webkit-appearance: none; width: 12px; height: 12px; border-radius: 50%; background: #fff; cursor: pointer; }
        .q-btn { background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.18); color: #fff; font-size: 11px; font-weight: 700; padding: 4px 10px; border-radius: 4px; cursor: pointer; letter-spacing: 0.4px; }
        .c-btn.active-zoom { color: #e5c158; }
        .fs-btn { font-size: 20px; }
        #q-picker { position: absolute; bottom: 88px; right: 14px; z-index: 30; background: rgba(18,18,18,0.97); border: 1px solid #333; border-radius: 8px; overflow: hidden; display: none; min-width: 128px; }
        #q-picker.show { display: block; }
        .q-opt { padding: 11px 16px; font-size: 13px; color: #bbb; display: flex; align-items: center; gap: 9px; cursor: pointer; }
        .q-opt:hover { background: rgba(229,193,88,0.12); color: #e5c158; }
        .q-opt.on { color: #e5c158; font-weight: 700; }
        .q-dot { width: 7px; height: 7px; border-radius: 50%; background: #e5c158; opacity: 0; }
        .q-opt.on .q-dot { opacity: 1; }
        @media (orientation: portrait) { .p-video-wrap { padding-bottom: 60px; } .p-controls { bottom: 40px; } #q-picker { bottom: 128px; } }
        .modal { display: none; position: fixed; inset: 0; z-index: 10000; background: rgba(0,0,0,0.88); align-items: center; justify-content: center; padding: 16px; }
        .modal.show { display: flex; }
        .modal-box { background: #1e1e1e; padding: 24px; border-radius: 14px; width: 100%; max-width: 480px; border: 1px solid #2a2a2a; }
        .modal-hdr { display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; padding-bottom: 12px; border-bottom: 1px solid #2a2a2a; }
        .modal-hdr h2 { font-size: 16px; color: #e5c158; }
        .modal-close { background: none; border: none; color: #777; font-size: 26px; cursor: pointer; line-height: 1; }
        .inp-grp { margin-bottom: 14px; }
        .inp-grp label { display: block; font-size: 11px; color: #777; margin-bottom: 6px; text-transform: uppercase; letter-spacing: 0.5px; }
        .copy-row { display: flex; gap: 8px; }
        .copy-row input { flex: 1; padding: 10px 12px; border-radius: 6px; border: 1px solid #333; background: #0f0f0f; color: #0f0; font-size: 11px; outline: none; font-family: monospace; user-select: text; -webkit-user-select: text; }
        .copy-row button { background: #e5c158; color: #111; border: none; border-radius: 6px; padding: 0 14px; font-weight: 700; font-size: 12px; cursor: pointer; white-space: nowrap; }
        .copy-row button.done { background: #4caf50; color: #fff; }
    </style>
</head>
<body>

<!-- HOME -->
<div id="view-home" class="view active">
    <div class="app-header">
        <h1>CHAUPAL BY PHOENIX</h1>
    </div>
    <div class="section-header">Top 10</div>
    <div class="carousel-container" id="carousel-top10"></div>
    <div id="genre-sections"></div>
</div>

<!-- SEARCH -->
<div id="view-search" class="view">
    <div class="search-container">
        <div class="search-box">
            <input type="text" id="search-input" placeholder="Search movies..." onkeydown="handleKey(event)" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" oninput="checkSearchInput(this)">
            <button onclick="doSearch()">Search</button>
        </div>
        
        <div id="search-default-view" class="category-section"></div>
        <div class="search-grid" id="search-results" style="display: none;"></div>
    </div>
</div>

<!-- EPISODES -->
<div id="view-episodes" class="view">
    <div class="p-topbar" style="background:#1a1a1a; position:relative; border-bottom:1px solid #333;">
        <button class="p-back" onclick="closeEpisodes()">&#8592;</button>
        <div class="p-title" id="ep-title" style="color:#e5c158;">Episodes</div>
    </div>
    <div class="episodes-grid" id="episodes-list"></div>
</div>

<!-- ACCOUNT / LOGIN -->
<div id="view-account" class="view">
    <div id="account-logged-in" style="display:none; padding: 30px 20px; text-align: center;">
        <h2 style="color:#e5c158; margin-bottom: 10px;">Welcome!</h2>
        <p style="color: #888; margin-bottom: 30px;">You are logged in as <span id="acc-user-id" style="color: #fff;"></span></p>
        <button class="login-btn" style="background: #d32f2f; color: #fff;" onclick="logout()">Logout</button>
    </div>

    <div id="account-login-box" class="login-box">
        <h2>Login to Watcho</h2>
        <p>Enter your phone number to receive OTP</p>
        
        <div id="step-1">
            <input type="tel" id="phone-input" class="login-input" placeholder="10-digit Mobile Number" maxlength="10">
            <button class="login-btn" id="btn-send-otp" onclick="sendOTP()">Send OTP</button>
        </div>

        <div id="step-2" style="display:none;">
            <p style="font-size: 13px; margin-bottom: 10px;">OTP sent to <span id="otp-phone-display" style="color:#fff;"></span></p>
            <input type="number" id="otp-input" class="login-input" placeholder="Enter OTP" maxlength="6">
            <button class="login-btn" id="btn-verify-otp" onclick="verifyOTP()">Verify & Login</button>
            <button onclick="resetLogin()" style="background:none; border:none; color:#888; margin-top:15px; cursor:pointer; text-decoration:underline;">Change Number</button>
        </div>

        <p id="login-msg" style="color: #f77; margin-top: 15px; font-size: 13px;"></p>
    </div>
</div>

<!-- BOTTOM NAV (SVG Icons) -->
<div class="bottom-nav" id="main-nav">
    <div class="nav-item active" id="nav-home" onclick="switchTab('home')">
        <svg viewBox="0 0 24 24"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path><polyline points="9 22 9 12 15 12 15 22"></polyline></svg>
        <span>Home</span>
    </div>
    <div class="nav-item" id="nav-search" onclick="switchTab('search')">
        <svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
        <span>Search</span>
    </div>
    <div class="nav-item" id="nav-account" onclick="switchTab('account')">
        <svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>
        <span>Account</span>
    </div>
</div>

<!-- PLAYER -->
<div id="view-player">
    <div class="p-topbar" id="p-topbar">
        <button class="p-back" onclick="closePlayer()">&#8592;</button>
        <div class="p-title" id="p-title">Loading...</div>
        <button class="p-links-btn" onclick="openModal()">Links</button>
    </div>

    <div class="p-video-wrap" id="p-video-wrap" onclick="tapToggle()">
        <video id="video-player" playsinline webkit-playsinline></video>
        <div class="p-loading" id="p-loading">
            <div class="spinner"></div>
            <div class="p-loading-txt" id="p-loading-txt">Fetching stream...</div>
        </div>
        <div class="p-error" id="p-error">
            <div class="p-err-icon">⚠️</div>
            <div class="p-err-msg" id="p-err-msg">Unknown error.</div>
            <button class="p-retry-btn" onclick="retryPlay()">Retry</button>
        </div>
        <div id="q-picker"></div>
    </div>

    <div class="p-controls" id="p-controls">
        <div class="seek-row">
            <span class="t-lbl" id="t-cur">0:00</span>
            <input type="range" class="seek-bar" id="seek-bar" min="0" max="1000" value="0" step="1">
            <span class="t-lbl" id="t-tot" style="text-align:right;">0:00</span>
        </div>
        <div class="btn-row">
            <button class="c-btn"     onclick="skip(-10)"       title="-10s">&#8634;</button>
            <button class="c-btn big" id="play-btn" onclick="togglePlay()">&#9654;</button>
            <button class="c-btn"     onclick="skip(10)"        title="+10s">&#8635;</button>
            <div class="gap"></div>
            <button class="c-btn" id="zoom-btn" onclick="toggleZoomLandscape()" title="Fullscreen Landscape">&#x2922;</button>
            <div class="vol-wrap">
                <span class="vol-icon" onclick="toggleMute()" id="vol-icon">🔊</span>
                <input type="range" class="vol-bar" id="vol-bar" min="0" max="1" step="0.05" value="1">
            </div>
            <button class="q-btn" id="q-btn" onclick="toggleQPicker(event)">AUTO</button>
            <button class="c-btn fs-btn" id="fs-btn" onclick="toggleFS()">&#x26F6;</button>
        </div>
    </div>
</div>

<!-- MODAL -->
<div class="modal" id="stream-modal">
    <div class="modal-box">
        <div class="modal-hdr">
            <h2>Stream Links</h2>
            <button class="modal-close" onclick="closeModal()">&times;</button>
        </div>
        <div class="inp-grp">
            <label>License URL (Widevine)</label>
            <div class="copy-row">
                <input type="text" id="lic-input" readonly onclick="this.select()">
                <button id="lic-copy-btn" onclick="copyField('lic-input','lic-copy-btn')">Copy</button>
            </div>
        </div>
        <div class="inp-grp">
            <label>MPD URL</label>
            <div class="copy-row">
                <input type="text" id="mpd-input" readonly onclick="this.select()">
                <button id="mpd-copy-btn" onclick="copyField('mpd-input','mpd-copy-btn')">Copy</button>
            </div>
        </div>
    </div>
</div>

<script>
let gMpd = "", gLic = "", gContentId = "", gMovieName = "", gContentType = "movie";
let shakaPlayer = null, hideTimer = null, ctrlVisible = true, isSeeking = false;
let isLoggedIn = false;
let cachedHomeData = null; 

async function checkLoginStatus() {
    try {
        const res = await fetch('/api/login/status');
        const data = await res.json();
        isLoggedIn = data.logged_in;
        updateAuthUI(data.user_id);
    } catch(e) { console.error("Auth check failed"); }
}

function updateAuthUI(userId = "") {
    if (isLoggedIn) {
        document.getElementById('account-login-box').style.display = 'none';
        document.getElementById('account-logged-in').style.display = 'block';
        document.getElementById('acc-user-id').innerText = userId;
    } else {
        document.getElementById('account-login-box').style.display = 'block';
        document.getElementById('account-logged-in').style.display = 'none';
    }
}

function switchTab(tab) {
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    document.getElementById('view-' + tab).classList.add('active');
    document.getElementById('nav-'  + tab).classList.add('active');
    
    if (tab === 'search' && document.getElementById('search-results').style.display === 'none') {
        populateTrending();
    }
}

function closeEpisodes() {
    document.getElementById('view-episodes').classList.remove('active');
    document.getElementById('view-home').classList.add('active');
    document.getElementById('nav-home').classList.add('active');
}

async function sendOTP() {
    const phone = document.getElementById('phone-input').value.trim();
    if(phone.length !== 10) { alert("Enter valid 10-digit number"); return; }

    const btn = document.getElementById('btn-send-otp');
    const msg = document.getElementById('login-msg');
    btn.innerText = "Sending..."; btn.disabled = true; msg.innerText = "";

    try {
        const res = await fetch('/api/login/send-otp', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ phone: phone })
        });
        const data = await res.json();
        
        if(data.success) {
            document.getElementById('step-1').style.display = 'none';
            document.getElementById('step-2').style.display = 'block';
            document.getElementById('otp-phone-display').innerText = phone;
        } else {
            msg.innerText = data.error;
        }
    } catch(e) { msg.innerText = "Network error"; }
    btn.innerText = "Send OTP"; btn.disabled = false;
}

async function verifyOTP() {
    const phone = document.getElementById('phone-input').value.trim();
    const otp = document.getElementById('otp-input').value.trim();
    if(!otp) return;

    const btn = document.getElementById('btn-verify-otp');
    const msg = document.getElementById('login-msg');
    btn.innerText = "Verifying..."; btn.disabled = true; msg.innerText = "";

    try {
        const res = await fetch('/api/login/verify-otp', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ phone: phone, otp: otp })
        });
        const data = await res.json();
        
        if(data.success) {
            isLoggedIn = true;
            checkLoginStatus();
        } else {
            msg.innerText = data.error;
            btn.innerText = "Verify & Login"; btn.disabled = false;
        }
    } catch(e) { 
        msg.innerText = "Network error";
        btn.innerText = "Verify & Login"; btn.disabled = false;
    }
}

function resetLogin() {
    document.getElementById('step-1').style.display = 'block';
    document.getElementById('step-2').style.display = 'none';
    document.getElementById('otp-input').value = "";
}

async function logout() {
    try {
        await fetch('/api/logout', { method: 'POST' });
        location.reload();
    } catch(e) {
        alert("Logout failed");
    }
}

checkLoginStatus();

async function loadHome() {
    try {
        const data = await (await fetch('/api/home')).json();
        cachedHomeData = data; 
        
        const c = document.getElementById('carousel-top10');
        c.innerHTML = '';
        data.top10.forEach(m => {
            c.innerHTML += `
            <div class="carousel-card" onclick="playMovie('${esc(m.id)}','${esc(m.name)}', '${m.type}', '${esc(m.slug)}')">
                <img src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
                <div class="card-overlay">
                    <button class="subscribe-btn">&#9654; Play</button>
                    <div class="meta-info">
                        <span class="badge">U/A 13+</span>
                        <span>&bull;</span><span>${m.genres.join(', ')}</span>
                    </div>
                    <h3 style="margin-top:8px;font-size:16px;">${m.name}</h3>
                </div>
            </div>`;
        });

        const g = document.getElementById('genre-sections');
        g.innerHTML = '';
        for (const [genre, movies] of Object.entries(data.categories)) {
            let html = `<div class="category-section">
                <div class="category-title">${genre}</div>
                <div class="horizontal-scroll">`;
            movies.forEach(m => {
                html += `
                <div class="h-card" onclick="playMovie('${esc(m.id)}','${esc(m.name)}', '${m.type}', '${esc(m.slug)}')">
                    <img src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
                    <div class="h-card-title">${m.name}</div>
                </div>`;
            });
            html += '</div></div>';
            g.innerHTML += html;
        }
        
        populateTrending();
        
    } catch(e) { console.error('loadHome:', e); }
}

function populateTrending() {
    const container = document.getElementById('search-default-view');
    if (!cachedHomeData || !cachedHomeData.top10 || cachedHomeData.top10.length === 0) {
        container.innerHTML = '<p style="color:#666;text-align:center;margin-top:20px;">Could not load trending movies. Please check your connection.</p>';
        container.style.display = 'block';
        document.getElementById('search-results').style.display = 'none';
        return;
    }
    
    const allMovies = [...cachedHomeData.top10];
    allMovies.sort(() => 0.5 - Math.random());
    
    let html = `<div class="category-title" style="padding-left:0; padding-top:10px;">Trending Now</div>
                <div class="search-grid">`;
    
    allMovies.slice(0, 15).forEach(m => {
        html += `
        <div class="s-card" onclick="playMovie('${esc(m.id)}','${esc(m.name)}', '${m.type}', '${esc(m.slug)}')">
            <div class="s-card-img-box"><img src="${m.image}" referrerpolicy="no-referrer" loading="lazy"></div>
            <div class="s-card-title">${m.name}</div>
        </div>`;
    });
    
    html += `</div>`;
    container.innerHTML = html;
    container.style.display = 'block';
    document.getElementById('search-results').style.display = 'none';
}

function checkSearchInput(el) {
    if (el.value.trim() === "") {
        populateTrending();
    }
}

function handleKey(e) { 
    if (e.key === 'Enter') { 
        e.preventDefault(); 
        doSearch(); 
    } 
}

async function doSearch() {
    const q = document.getElementById('search-input').value.trim();
    
    if (!q) {
        populateTrending();
        return;
    }
    
    document.getElementById('search-default-view').style.display = 'none';
    const box = document.getElementById('search-results');
    box.style.display = 'grid';
    box.innerHTML = '<p style="color:#666;grid-column:span 3; text-align:center; padding:20px;">Searching...</p>';
    
    try {
        const data = await (await fetch('/api/search?q=' + encodeURIComponent(q))).json();
        box.innerHTML = '';
        if (!data.length) {
            box.innerHTML = '<p style="color:#666;grid-column:span 3;text-align:center; padding:20px;">No results found.</p>';
            return;
        }
        data.forEach(m => {
            box.innerHTML += `
            <div class="s-card" onclick="playMovie('${esc(m.id)}','${esc(m.name)}', '${m.type}', '${esc(m.slug)}')">
                <div class="s-card-img-box"><img src="${m.image}" referrerpolicy="no-referrer" loading="lazy"></div>
                <div class="s-card-title">${m.name}</div>
            </div>`;
        });
    } catch(e) { console.error('doSearch:', e); }
}

async function playMovie(contentId, movieName, type, slug) {
    if (!isLoggedIn) {
        switchTab('account');
        return;
    }
    
    if (type === 'tvshowdetails' || type === 'tvshow') {
        document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
        document.getElementById('view-episodes').classList.add('active');
        document.getElementById('ep-title').innerText = movieName + " - Episodes";
        
        const grid = document.getElementById('episodes-list');
        grid.innerHTML = '<p style="grid-column: span 2; text-align:center; margin-top:20px; color:#888;">Loading episodes...</p>';
        
        try {
            const res = await fetch(`/api/episodes/${slug}`);
            const episodes = await res.json();
            grid.innerHTML = '';
            
            if(!episodes || episodes.length === 0 || episodes.error) {
                grid.innerHTML = '<p style="grid-column: span 2; text-align:center; color:#f77;">No episodes found.</p>';
                return;
            }
            
            episodes.forEach(ep => {
                grid.innerHTML += `
                    <div class="ep-card" onclick="startPlayer('${ep.id}', '${esc(ep.name)}', 'episode')">
                        <img src="${ep.image}" referrerpolicy="no-referrer" loading="lazy">
                        <div class="ep-card-title">${ep.name}</div>
                    </div>`;
            });
        } catch(e) {
            grid.innerHTML = '<p style="grid-column: span 2; text-align:center; color:#f77;">Error loading episodes.</p>';
            console.error(e);
        }
    } else {
        startPlayer(contentId, movieName, 'movie');
    }
}

async function startPlayer(contentId, movieName, type) {
    gContentId  = contentId;
    gMovieName  = movieName;
    gContentType = type;

    const pv = document.getElementById('view-player');
    pv.classList.add('open');
    document.getElementById('p-title').textContent = movieName;

    setLoading(true, 'Fetching stream...');
    setError(false);
    const vid = document.getElementById('video-player');
    vid.classList.remove('ready');
    document.getElementById('zoom-btn').classList.remove('active-zoom');

    showControls();
    if (shakaPlayer) { await shakaPlayer.destroy(); shakaPlayer = null; }

    try {
        const data = await (await fetch(`/api/stream?id=${contentId}&type=${type}`)).json();
        
        if (data.error) { 
            showError(data.error); 
            if(data.error.includes("Not logged in") || data.error.includes("Unauthorized")) {
                isLoggedIn = false;
                updateAuthUI();
            }
            return; 
        }
        
        gLic = data.license_url;
        gMpd = data.mpd_url;
        setLoading(true, 'Initializing player...');
        await initShaka();
    } catch(e) {
        showError('Network error — check console.');
        console.error(e);
    }
}

async function retryPlay() {
    if (gContentId) await startPlayer(gContentId, gMovieName, gContentType);
}

async function initShaka() {
    const vid = document.getElementById('video-player');
    if (!shaka.Player.isBrowserSupported()) {
        showError('Browser mein Widevine support nahi.');
        return;
    }

    shakaPlayer = new shaka.Player(vid);
    shakaPlayer.configure({
        drm: { servers: { 'com.widevine.alpha': gLic } },
        streaming: { bufferingGoal: 30, rebufferingGoal: 2, bufferBehind: 30 }
    });

    shakaPlayer.addEventListener('error', e => showError('Shaka ' + e.detail.code + ': ' + e.detail.message));
    shakaPlayer.addEventListener('adaptation', () => syncQLabel());

    vid.addEventListener('timeupdate',  onTimeUpdate);
    vid.addEventListener('waiting',     () => setLoading(true,  'Buffering...'));
    vid.addEventListener('playing',     () => { setLoading(false); scheduleHide(); });
    vid.addEventListener('pause',       () => { showControls(); });
    vid.addEventListener('ended',       () => { showControls(); document.getElementById('play-btn').innerHTML = '&#9654;'; });
    vid.addEventListener('canplay',     () => setLoading(false));

    const sb = document.getElementById('seek-bar');
    sb.addEventListener('mousedown',  () => { isSeeking = true; });
    sb.addEventListener('touchstart', () => { isSeeking = true; }, { passive: true });
    sb.addEventListener('input',      onSeekInput);
    sb.addEventListener('change',     onSeekCommit);
    sb.addEventListener('mouseup',    () => { isSeeking = false; });
    sb.addEventListener('touchend',   () => { isSeeking = false; });

    document.getElementById('vol-bar').addEventListener('input', onVolInput);

    try {
        await shakaPlayer.load(gMpd);
        vid.classList.add('ready');
        setLoading(false);
        showControls();
        await vid.play();
        document.getElementById('play-btn').innerHTML = '&#9646;&#9646;';
        buildQMenu();
        scheduleHide();
    } catch(err) {
        showError('Load failed — code: ' + (err.code || err.message));
    }
}

function toggleZoomLandscape() {
    const wrap = document.getElementById('view-player');
    const btn = document.getElementById('zoom-btn');
    const isFs = !!(document.fullscreenElement || document.webkitFullscreenElement || document.mozFullScreenElement);

    if (!isFs) {
        const req = wrap.requestFullscreen || wrap.webkitRequestFullscreen || wrap.mozRequestFullScreen || wrap.msRequestFullscreen;
        if (req) {
            req.call(wrap).then(() => {
                if (screen.orientation && screen.orientation.lock) {
                    screen.orientation.lock('landscape').catch(e => console.log(e));
                }
                btn.classList.add('active-zoom'); 
            }).catch(e => console.log(e));
        }
    } else {
        exitNativeFullscreen();
        btn.classList.remove('active-zoom');
    }
    showControls(); scheduleHide();
}

function exitNativeFullscreen() {
    const ex = document.exitFullscreen || document.webkitExitFullscreen || document.mozCancelFullScreen || document.msExitFullscreen;
    if (ex && (document.fullscreenElement || document.webkitFullscreenElement)) ex.call(document);
    if (screen.orientation && screen.orientation.unlock) screen.orientation.unlock();
}

function togglePlay() {
    const v = document.getElementById('video-player');
    if (v.paused) { v.play(); document.getElementById('play-btn').innerHTML = '&#9646;&#9646;'; }
    else { v.pause(); document.getElementById('play-btn').innerHTML = '&#9654;'; }
    showControls();
}

function skip(sec) {
    const v = document.getElementById('video-player');
    v.currentTime = Math.max(0, Math.min(v.duration || 0, v.currentTime + sec));
    showControls();
}

function toggleMute() {
    const v = document.getElementById('video-player'), vb = document.getElementById('vol-bar'), ico = document.getElementById('vol-icon');
    v.muted = !v.muted; vb.value = v.muted ? 0 : v.volume; ico.textContent = v.muted ? '🔇' : '🔊';
    updateVolGradient(v.muted ? 0 : v.volume);
}

function onVolInput(e) {
    const v = document.getElementById('video-player');
    v.volume = parseFloat(e.target.value); v.muted  = v.volume === 0;
    document.getElementById('vol-icon').textContent = v.volume === 0 ? '🔇' : '🔊';
    updateVolGradient(v.volume);
}

function updateVolGradient(val) {
    const pct = val * 100;
    document.getElementById('vol-bar').style.background = `linear-gradient(to right, #fff ${pct}%, rgba(255,255,255,0.25) ${pct}%)`;
}

function onSeekInput(e) {
    const v = document.getElementById('video-player');
    if (!v.duration) return;
    const t = (parseInt(e.target.value) / 1000) * v.duration;
    document.getElementById('t-cur').textContent = fmt(t);
    updateSeekGradient(parseInt(e.target.value) / 10);
    showControls();
}

function onSeekCommit(e) {
    const v = document.getElementById('video-player');
    if (!v.duration) return;
    v.currentTime = (parseInt(e.target.value) / 1000) * v.duration;
}

function onTimeUpdate() {
    const v  = document.getElementById('video-player');
    if (!v.duration || isSeeking) return;
    const pct = v.currentTime / v.duration;
    document.getElementById('seek-bar').value = Math.round(pct * 1000);
    document.getElementById('t-cur').textContent = fmt(v.currentTime);
    document.getElementById('t-tot').textContent = fmt(v.duration);
    updateSeekGradient(pct * 100);
}

function updateSeekGradient(pct) {
    document.getElementById('seek-bar').style.background = `linear-gradient(to right, #e5c158 ${pct}%, rgba(255,255,255,0.25) ${pct}%)`;
}

function fmt(s) {
    if (!s || isNaN(s)) return '0:00';
    const m = Math.floor(s / 60), sec = Math.floor(s % 60);
    return m + ':' + String(sec).padStart(2, '0');
}

function toggleFS() {
    const wrap = document.getElementById('view-player');
    const isFs = !!(document.fullscreenElement || document.webkitFullscreenElement || document.mozFullScreenElement);
    if (!isFs) { const req = wrap.requestFullscreen || wrap.webkitRequestFullscreen; if (req) req.call(wrap); }
    else { exitNativeFullscreen(); }
}

function onFSChange() {
    const isFs = !!(document.fullscreenElement || document.webkitFullscreenElement || document.mozFullScreenElement);
    document.getElementById('fs-btn').innerHTML = isFs ? '&#x2715;' : '&#x26F6;';
    if (!isFs) {
        if (screen.orientation && screen.orientation.unlock) screen.orientation.unlock();
        document.getElementById('zoom-btn').classList.remove('active-zoom');
    }
}
document.addEventListener('fullscreenchange', onFSChange);
document.addEventListener('webkitfullscreenchange', onFSChange);

function showControls() {
    ctrlVisible = true; clearTimeout(hideTimer);
    document.getElementById('p-controls').classList.remove('hide');
    document.getElementById('p-topbar').classList.remove('hide');
}
function hideControls() {
    const v = document.getElementById('video-player');
    if (!v || v.paused) return;
    ctrlVisible = false;
    document.getElementById('p-controls').classList.add('hide');
    document.getElementById('p-topbar').classList.add('hide');
    document.getElementById('q-picker').classList.remove('show');
}
function scheduleHide() {
    clearTimeout(hideTimer);
    const v = document.getElementById('video-player');
    if (v && !v.paused) hideTimer = setTimeout(hideControls, 4000);
}
function tapToggle() { if (ctrlVisible) hideControls(); else { showControls(); scheduleHide(); } }

function buildQMenu() {
    if (!shakaPlayer) return;
    const tracks = shakaPlayer.getVariantTracks().filter(t => t.type === 'variant').sort((a, b) => b.height - a.height);
    const picker = document.getElementById('q-picker');
    picker.innerHTML = '';

    const autoEl = mkQOpt('Auto', true, () => {
        shakaPlayer.configure({ abr: { enabled: true } });
        document.getElementById('q-btn').textContent = 'AUTO';
        setActiveQ(autoEl); closePicker();
    });
    picker.appendChild(autoEl);

    const seen = new Set();
    tracks.forEach(t => {
        const lbl = t.height ? t.height + 'p' : Math.round(t.bandwidth / 1000) + 'k';
        if (seen.has(lbl)) return; seen.add(lbl);
        const el = mkQOpt(lbl, false, () => {
            shakaPlayer.configure({ abr: { enabled: false } });
            shakaPlayer.selectVariantTrack(t, true);
            document.getElementById('q-btn').textContent = lbl;
            setActiveQ(el); closePicker();
        });
        picker.appendChild(el);
    });
}
function mkQOpt(label, active, cb) {
    const el = document.createElement('div');
    el.className = 'q-opt' + (active ? ' on' : '');
    el.innerHTML = '<span class="q-dot"></span>' + label;
    el.onclick = cb; return el;
}
function setActiveQ(el) { document.querySelectorAll('.q-opt').forEach(o => o.classList.remove('on')); el.classList.add('on'); }
function toggleQPicker(e) { e.stopPropagation(); document.getElementById('q-picker').classList.toggle('show'); showControls(); }
function closePicker() { document.getElementById('q-picker').classList.remove('show'); }
function syncQLabel() { if (shakaPlayer && shakaPlayer.getConfiguration().abr.enabled) document.getElementById('q-btn').textContent = 'AUTO'; }

function closePlayer() {
    document.getElementById('view-player').classList.remove('open');
    clearTimeout(hideTimer);
    const v = document.getElementById('video-player');
    v.pause(); v.src = ''; v.classList.remove('ready');
    if (shakaPlayer) { shakaPlayer.destroy(); shakaPlayer = null; }
    document.getElementById('q-picker').innerHTML = '';
    showControls(); exitNativeFullscreen();
}

function setLoading(on, txt) { const el = document.getElementById('p-loading'); el.classList.toggle('hide', !on); if (txt) document.getElementById('p-loading-txt').textContent = txt; }
function setError(on, msg) { const el = document.getElementById('p-error'); el.classList.toggle('show', on); if (msg) document.getElementById('p-err-msg').textContent = msg; }
function showError(msg) { setLoading(false); setError(true, msg); showControls(); }

function openModal() { document.getElementById('lic-input').value = gLic; document.getElementById('mpd-input').value = gMpd; document.getElementById('stream-modal').classList.add('show'); }
function closeModal() { document.getElementById('stream-modal').classList.remove('show'); }
function copyField(inputId, btnId) {
    const inp = document.getElementById(inputId);
    inp.select(); inp.setSelectionRange(0, 99999);
    navigator.clipboard.writeText(inp.value).then(() => {
        const btn = document.getElementById(btnId);
        btn.textContent = 'Copied!'; btn.classList.add('done');
        setTimeout(() => { btn.textContent = 'Copy'; btn.classList.remove('done'); }, 1500);
    });
}
function esc(s) { return String(s).replace(/'/g, "\\'").replace(/"/g, '&quot;'); }

loadHome();
</script>
</body>
</html>"""

if __name__ == '__main__':
    print("Server: http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
