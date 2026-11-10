import os
import re
import time
import requests
from flask import Flask, jsonify, render_template_string, request
from urllib.parse import quote
import json

app = Flask(__name__)

# ---------------------------------------------------------
# 1. ZEE5 COLLECTION & HOMEPAGE URL BUILDERS
# ---------------------------------------------------------
def build_api_url(rail_id, page=1):
    variables = {
        "id": rail_id, "page": page, "limit": 20, "itemLimit": 20, "country": "IN", 
        "translation": "en", "languages": "en,hi,pa", "appVersion": "39.63.7", 
        "isMicroDramaEnabled": False, "userType": "guest", "platformType": "android_app", 
        "collectionQueryVersion": "14"
    }
    extensions = {
        "persistedQuery": {"version": 1, "sha256Hash": "a16a6debed8158fdef7c3e19aa5bd03b5df88ae8d59c62847d23251cbdf403e2"},
        "clientLibrary": {"name": "apollo-kotlin", "version": "5.0.1"}
    }
    v_quote = quote(json.dumps(variables, separators=(',', ':')))
    e_quote = quote(json.dumps(extensions, separators=(',', ':')))
    return f"https://artemis.zee5.com/artemis/apq/android_app/IN/GetCollections/{rail_id}/page/{page}?operationName=GetCollections&variables={v_quote}&extensions={e_quote}"

ACCESS_TOKEN = os.getenv(
    "ZEE5_TOKEN",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJwbGF0Zm9ybV9jb2RlIjoiQG5kcm9pZEBwcEAxMjMiLCJpc3N1ZWRBdCI6IjIwMjYtMTEtMTBUMDI6NTA6MjQuNTcyWiIsInByb2R1Y3RfY29kZSI6InplZTVAOTc1IiwidHRsIjo4NjQwMDAwMCwiaWF0IjoxNzk0Mjc5MDI0fQ.tYUKxBs2fSSBesuADqRMvtf_QPYbnih9w0zeG4-Y4xU",
)

HEADERS = {
    "host": "artemis.zee5.com",
    "apollo-require-preflight": "true",
    "x-z5-dd-info": "eyJzY2hlbWFfdmVyc2lvbiI6IjEiLCJvc19uYW1lIjoiQW5kcm9pZCBPUyIsIm9zX3ZlcnNpb24iOiIxMyIsInBsYXRmb3JtX25hbWUiOiJhbmRyb2lkIiwicGxhdGZvcm1fdmVyc2lvbiI6IjMzIiwiZGV2aWNlX25hbWUiOiJPUFBPQ1BIMjIyMyIsImFwcF9kZXZpY2VfaWQiOiI0MDU2MGJjMy02MWI4LTRmMzQtOGEwZi00YThkZDljYzA5OWYiLCJhcHBfbmFtZSI6ImFuZHJvaWRfYXBwIiwiYXBwX3ZlcnNpb24iOiIzOS42My43IiwicGxheWVyX2NhcGFiaWxpdGllcyI6eyJhdWRpb19jaGFubmVsIjpbIlNURVJFTyJdLCJ2aWRlb19jb2RlYyI6WyJIMjY0Il0sImNvbnRhaW5lciI6WyJGTVA0IiwiTUFUUk9TS0EiLCJUUyIsIldFQk0iXSwicGFja2FnZSI6WyJEQVNIIiwiSExTIiwiTVNTIl0sInJlc29sdXRpb24iOlsiU0QiLCJIRCIsIkZIRCJdLCJkeW5hbWljX3JhbmdlIjpbIlNEUiJdfSwic2VjdXJpdHlfY2FwYWJpbGl0aWVzIjp7ImVuY3J5cHRpb24iOlsiV0lERVZJTkVfQUVTX0NCQ1MiLCJXSURFVklORV9BRVNfQ1RSIl0sIndpZGV2aW5lX3NlY3VyaXR5X2xldmVsIjpbIkwxIl0sImhkY3BfdmVyc2lvbiI6WyJIRENQLTIuMyJdfX0=",
    "x-gql-meta": "j",
    "x-apollo-operation-name": "GetSearchResultsRail",
    "service-family": "search",
    "accept": "multipart/mixed;deferSpec=20220824, application/graphql-response+json, application/json",
    "x-access-token": ACCESS_TOKEN,
    "app-name": "ZEE5",
    "app-version": "39.63.7",
    "app-version-code": "204312670",
    "app-build-type": "release",
    "app-signature-sha1": "5D:08:26:4B:44:E0:E5:3F:BC:CC:70:B4:F0:16:47:4C:C6:C5:AB:5C",
    "app-identifier": "com.graymatrix.did",
    "device-name": "OP4F11L1",
    "device-model": "CPH2223",
    "device-manufacturer": "OPPO",
    "device-brand": "OPPO",
    "device-os-version": "13",
    "device-platform": "android_mobile",
    "device-rooted": "false",
    "device-identifier": "5d4ea872-7d2b-40b4-9835-cc2d5cfd37c3",
    "x-z5-appplatform": "mobile_android",
    "x-z5-appversion": "39.63.7",
    "g_id": "c3b8efeb-9e2a-4826-a6f7-9e3b3d380b53",
    "accept-encoding": "gzip",
    "user-agent": "okhttp/5.4.0",
}

# ---------------------------------------------------------
# 2. NEW SEARCH LOGIC (Watcho + Kaltura) - Landscape Fixed
# ---------------------------------------------------------
def search_watcho_zee5(query_text):
    search_url = f"https://sara-search.dish.watcho.com/v1/getESearchResults?searchQuery={quote(query_text)}&page=1&userId=16021855&parental_ratings=U,U%2FA+7%2B,U%2FA+13%2B,U%2FA+16%2B,A&geoLanguageCode=pa&languagePreferences=en,hi&t_id=f180ee7e-5309-4901-a89f-7002e4f66b33&p_id=ffc3178dccc24e05a5dee82b278c8c2a&user_subscription_pack=&ispCp=&user_info=%7B%22UserLanguagePreference%22:%22en%7Chi%22,%22isKids%22:false,%22WhoIsWatching%22:%22me%22,%22ParentalRating%22:%22A%22,%22ProfilePicUrl%22:%22https:%2F%2Fclient.vivre.dish.watcho.com%2Fassets%2FprofileImages%2FFace1.webp%22,%22SubscriptionLanguages%22:%220%22,%22IsSubscribedUser%22:false,%22UserCategory%22:%227%22%7D&size=20&platform=WEB_MOB"
    
    search_headers = {
        "host": "sara-search.dish.watcho.com",
        "accept": "application/json, text/plain, */*",
        "user-agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Mobile Safari/537.36",
        "origin": "https://www.vzy.one",
        "x-requested-with": "mark.via.gp",
        "referer": "https://www.vzy.one/"
    }

    try:
        search_resp = requests.get(search_url, headers=search_headers, timeout=10)
        search_data = search_resp.json()
    except:
        return []

    results = search_data.get("data", {}).get("result", [])
    zee5_items = [item for item in results if item.get("content_partner", "").lower() == "zee5"]
    
    if not zee5_items:
        return []

    media_ids = [str(item.get("id")) for item in zee5_items]
    media_ids_str = ",".join(media_ids)

    kaltura_url = "https://5093.dsp1.ott.kaltura.com/api_v3/service/asset/action/list"
    kaltura_headers = {
        "host": "5093.dsp1.ott.kaltura.com",
        "accept": "application/json, text/plain, */*",
        "user-agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Mobile Safari/537.36",
        "content-type": "application/json",
        "origin": "https://www.vzy.one",
        "x-requested-with": "mark.via.gp",
        "referer": "https://www.vzy.one/"
    }

    kSql = f"(and (or media_id:'{media_ids_str}') (and ContentPartnerName !='ultra_jhakaas') (and ContentPartnerName !='mxplayer' ContentPartnerName !='ultra_jhakaas' ContentPartnerName !='stage') (and (and SupportedUserCategory != '1' SupportedUserCategory != '2' SupportedUserCategory != '5' SupportedUserCategory != '6') (or ContentPartnerName != 'amazon_prime')))"

    payload = {
        "filter": {"objectType": "KalturaSearchAssetFilter", "kSql": kSql},
        "apiVersion": "11.0.2.1",
        "ks": "djJ8NTA5M3wavibAGwOektgkCbxJbhwId7sF4y9PgLBTiHQq_9eUM1Ky-fKrxc6_iei1sTQQ_QMYAts_99SN19PlU52SHwErIbSXVepgrewGEuSQMrEQSxO8zIxp8YqsFXeC8QlVJCyErK8_n9_YdU2979Wp_AIpc-lJuz9-qHu2Bt8lI-Es-XtS59se7XMtRYBBskDf2E2pTp2lRzs0PKqcCHlhIQu1BSXqWZKIn1Dl4HRaVEZyqkN0KF0LZaU8B1286ijEDMR7RXAK-0xBiq11G-fj8YqZOlIcelqYXe_rYJUdh-GpMTJjUIqyDpRV7Wwzy20g8qANIsu3C42mXRCPbYo_RGCRcryOfuyDT7evNnove_t9kg==",
        "ClientTag": "KSPWeb-v0.0.133",
        "language": "en",
        "pager": {"objectType": "KalturaFilterPager", "pageSize": 50, "pageIndex": 1}
    }

    try:
        k_resp = requests.post(kaltura_url, headers=kaltura_headers, json=payload, timeout=10)
        k_data = k_resp.json()
    except:
        return []

    objects = k_data.get("result", {}).get("objects", [])
    items = []

    for obj in objects:
        landscape_url = ""
        
        # Force Landscape 16x9 image with high quality
        for img in obj.get("images", []):
            if img.get("imageTypeName") == "16x9":
                landscape_url = f"{img.get('url')}/width/1920/height/1080/quality/100"
                break
                
        if not landscape_url:
            for img in obj.get("images", []):
                if img.get("imageTypeName") == "16x9_fallback":
                    landscape_url = f"{img.get('url')}/width/1920/height/1080/quality/100"
                    break
                    
        if not landscape_url and obj.get("images"):
            landscape_url = f"{obj['images'][0].get('url')}/width/1920/height/1080/quality/100"

        title = obj.get("name", "Untitled")
        entry_id = obj.get("entryId", "")
        
        type_str = "movies" if obj.get("typeDescription") == "Movie" else "web-series"
        slug_title = quote(title.replace(" ", "-").lower())
        slug = f"{type_str}/details/{slug_title}/{entry_id}"

        metas = obj.get("metas", {})
        year = str(int(metas.get("Year", {}).get("value", 0))) if metas.get("Year") and metas["Year"].get("value") else ""
        
        tags = obj.get("tags", {})
        genres = [g.get("value") for g in tags.get("Genre", {}).get("objects", [])] if tags.get("Genre") else []
        langs = [l.get("value") for l in tags.get("AudioLanguage", {}).get("objects", [])] if tags.get("AudioLanguage") else []
        rating = [r.get("value") for r in tags.get("ParentalRating", {}).get("objects", [])] if tags.get("ParentalRating") else ["U/A"]

        items.append({
            "id": entry_id,
            "title": title,
            "image_url": landscape_url, # Now everything is Landscape
            "title_logo_url": None,
            "genre": " • ".join(genres[:2]) if genres else "Entertainment",
            "language": ", ".join(langs[:2]) if langs else "Hindi",
            "slug": slug,
            "rating": rating[0] if rating else "U/A",
            "duration": "", 
            "year": year
        })

    return items

# ---------------------------------------------------------
# 3. ZEE5 HOMEPAGE PARSING
# ---------------------------------------------------------
def camel_to_snake(name: str) -> str:
    s1 = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return s1.lower()

FIELD_PATH_MAP = {
    "homeHeroBanner": "home_hero_banner",
    "verticalBanner": "vertical_banner",
    "twoXThreeHdPortrait": "two_x_three_hd_portrait",
    "titleLogo": "title_logo"
}

def build_image_url(item, is_hero=False):
    image = item.get("image") or {}
    content_id = item.get("id")
    if not content_id: return None

    if is_hero:
        fields = ["homeHeroBanner", "portrait", "cover"]
        for field in fields:
            value = image.get(field)
            if value:
                field_path = FIELD_PATH_MAP.get(field) or camel_to_snake(field)
                return f"https://akamaividz2.zee5.com/image/upload/w_800,h_1200,f_webp,q_auto:eco,c_fit/resources/{content_id}/{field_path}/{value}"
    else:
        portrait_val = image.get("portrait")
        if portrait_val:
            return f"https://akamaividz.zee5.com/image/upload/resources/{content_id}/portrait/{portrait_val}.jpg"
        
        cover_val = image.get("cover")
        if cover_val:
            return f"https://akamaividz.zee5.com/image/upload/resources/{content_id}/portrait/{cover_val}.jpg"
            
        list_val = image.get("list")
        if list_val:
            return f"https://akamaividz.zee5.com/image/upload/resources/{content_id}/portrait/{list_val}.jpg"
            
    return None

def build_title_logo(item):
    image = item.get("image") or {}
    content_id = item.get("id")
    value = image.get("titleLogo")
    if not content_id or not value: return None
    return f"https://akamaividz2.zee5.com/image/upload/w_800,f_webp,q_auto:eco,c_fit/resources/{content_id}/title_logo/{value}"

def format_duration(seconds):
    if not seconds: return ""
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}h {m}m"
    return f"{m}m"

def make_card(content, is_hero=False):
    title = content.get("title") or content.get("originalTitle") or "Untitled"
    image_url = build_image_url(content, is_hero)
    if not image_url and not title: return None

    genres = content.get("genres") or []
    genre_str = " • ".join([g.get("value", "") for g in genres[:2]]) if genres else "Entertainment"
    
    langs = content.get("languages") or []
    lang_map = {"hi": "Hindi", "ta": "Tamil", "te": "Telugu", "en": "English", "kn": "Kannada", "ml": "Malayalam", "pa": "Punjabi"}
    lang_str = ", ".join([lang_map.get(l, l.capitalize()) for l in langs[:2]]) if langs else "Hindi"

    year = ""
    rel_date = content.get("releaseDate")
    if rel_date and len(rel_date) >= 4:
        year = rel_date[:4]

    return {
        "id": content.get("id"), 
        "title": title, 
        "type": content.get("__typename"),
        "image_url": image_url, 
        "title_logo_url": build_title_logo(content) if is_hero else None,
        "genre": genre_str, 
        "language": lang_str, 
        "slug": content.get("slug") or "#",
        "rating": content.get("ageRating") or "U/A",
        "duration": format_duration(content.get("duration", 0)),
        "year": year,
    }

def fetch_api(url, timeout=10):
    headers = dict(HEADERS)
    headers.pop("if-none-match", None) 
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"API Error: {e}")
        return {}

def get_parsed_data(force=False):
    now = time.time()
    if not force and CACHE["parsed"] and (now - CACHE["ts"] < CACHE_TTL):
        return CACHE["parsed"]

    raw = fetch_api(build_api_url("0-8-homepage", page=1))
    if not raw:
        return {"collection_title": "ZEE5", "top_chips": [], "categories": []}

    data_obj = raw.get("data") or {}
    collection_obj = data_obj.get("collection") or {}
    rails = collection_obj.get("rails") or []

    categories, top_chips = [], []

    for rail in rails:
        rail_id = rail.get("id", "")
        rail_style = rail.get("railStyle", "")
        rail_title = rail.get("title") or ""
        
        is_nested = (rail_style in ["nestedtop10", "nested"] or rail_title == "What India is Watching")
        
        if is_nested:
            sub_collections = []
            nested_contents = rail.get("contents") or []

            for content in nested_contents:
                sub_title = content.get("title") or "All"
                sub_id = content.get("id")
                sub_cards = []

                if sub_id:
                    sub_raw = fetch_api(build_api_url(sub_id, page=1), timeout=3)
                    if sub_raw:
                        s_data = sub_raw.get("data") or {}
                        s_coll = s_data.get("collection") or {}
                        s_rails = s_coll.get("rails") or []
                        if s_rails:
                            for s_content in s_rails[0].get("contents") or []:
                                card = make_card(s_content)
                                if card: sub_cards.append(card)
                
                if not sub_cards:
                    for chip in content.get("chipItems") or []:
                        card = make_card(chip)
                        if card: sub_cards.append(card)

                if sub_cards:
                    sub_collections.append({"id": sub_id, "title": sub_title, "cards": sub_cards})

            if sub_collections:
                categories.append({
                    "id": rail_id, 
                    "title": rail_title, 
                    "railStyle": rail_style, 
                    "is_nested": True,
                    "sub_collections": sub_collections
                })
        else:
            cards = []
            for content in rail.get("contents") or []:
                chip_items = content.get("chipItems") or []
                if chip_items:
                    for chip in chip_items:
                        card = make_card(chip)
                        if card: cards.append(card)
                else:
                    is_hero = (rail_style == "premiumbanner" or rail_title == "Spotlight")
                    card = make_card(content, is_hero)
                    if card: cards.append(card)

            if cards:
                if rail_style == "freepagechip": top_chips = cards
                else:
                    categories.append({"id": rail_id, "title": rail_title, "railStyle": rail_style, "cards": cards})

    parsed = {"collection_title": "ZEE5", "top_chips": top_chips, "categories": categories}
    CACHE.update({"ts": now, "parsed": parsed, "raw": raw})
    return parsed

CACHE = {"ts": 0, "parsed": None, "raw": None}
CACHE_TTL = 60 

# ---------------------------------------------------------
# 4. HTML TEMPLATES
# ---------------------------------------------------------
SHARED_CSS = """
  * { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
  body { background-color: #000000; color: #ffffff; font-family: 'Roboto', sans-serif; padding-bottom: 100px; }
  ::-webkit-scrollbar { display: none; }
  body { -ms-overflow-style: none; scrollbar-width: none; }
  a { text-decoration: none !important; color: #fff; }
  
  .bottom-nav {
    position: fixed; bottom: 15px; left: 50%; transform: translateX(-50%);
    width: 92%; max-width: 400px; background: rgba(20, 20, 20, 0.95);
    backdrop-filter: blur(10px); border-radius: 30px; display: flex;
    justify-content: space-around; align-items: center; padding: 10px 0;
    box-shadow: 0 4px 20px rgba(0,0,0,0.8); border: 1px solid rgba(255,255,255,0.1);
    z-index: 1000;
  }
  .nav-item { display: flex; flex-direction: column; align-items: center; color: #888; font-size: 11px; gap: 4px; }
  .nav-item.active { color: #fff; font-weight: 500;}
  .nav-icon { font-size: 20px; line-height: 1; }

  .grid-container { 
    display: grid; 
    grid-template-columns: repeat(2, minmax(0, 1fr)); 
    gap: 12px; padding: 12px; width: 100%; 
  }
  .grid-card { display: flex; flex-direction: column; width: 100%; min-width: 0; }
  .grid-img-wrapper { width: 100%; padding-top: 150%; position: relative; border-radius: 8px; overflow: hidden; background: #1a1a1a; }
  .grid-img-wrapper img { position: absolute; top: 0; left: 0; width: 100% !important; height: 100% !important; object-fit: cover !important; display: block; }
  .grid-title { font-size: 13px; font-weight: 500; color: #fff; margin-top: 8px; text-align: left; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; width: 100%; }
"""

HOME_HTML = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no"/>
<title>ZEE5 Clone</title>
<link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap" rel="stylesheet">
<style>
  """ + SHARED_CSS + """
  .top-header { background: linear-gradient(180deg, #c50813 0%, #6f0309 40%, #000000 100%); padding: 20px 16px 10px 16px; position: sticky; top: 0; z-index: 100; }
  .header-top-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
  .logo { font-size: 26px; font-weight: 700; letter-spacing: 1px; }
  .subscribe-btn { background: rgba(255, 255, 255, 0.15); border: 1px solid rgba(255, 255, 255, 0.3); color: #fff; padding: 6px 16px; border-radius: 6px; font-size: 14px; font-weight: 500;}
  .chips-container { display: flex; gap: 10px; overflow-x: auto; padding-bottom: 5px; }
  .chip { background: rgba(255, 255, 255, 0.1); border: 1px solid rgba(255, 255, 255, 0.2); padding: 8px 16px; border-radius: 8px; font-size: 14px; font-weight: 500; white-space: nowrap; color: #fff;}
  
  main { padding-top: 10px; }
  .rail { margin-bottom: 24px; }
  .rail-header { display: flex; justify-content: space-between; align-items: center; padding: 0 16px; margin-bottom: 12px; }
  .rail-title { font-size: 18px; font-weight: 700; }
  .rail-more { font-size: 13px; color: #aaa; display: flex; align-items: center; font-weight: 500; }
  .rail-more::after { content: '›'; font-size: 20px; margin-left: 4px; line-height: 1; }
  
  .rail-scroll { 
    display: flex; 
    flex-wrap: nowrap !important; 
    gap: 12px; 
    overflow-x: auto; 
    overflow-y: hidden; 
    padding: 0 16px 10px 16px; 
    scroll-snap-type: x mandatory; 
    scroll-behavior: smooth; 
    -webkit-overflow-scrolling: touch;
  }

  .hero-card { flex: 0 0 auto; scroll-snap-align: start; position: relative; width: 85vw; max-width: 340px; height: 440px; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.5); background: #111; }
  .hero-img { width: 100%; height: 100%; object-fit: cover; }
  .hero-gradient { position: absolute; bottom: 0; left: 0; width: 100%; height: 65%; background: linear-gradient(to top, rgba(0,0,0,1) 0%, rgba(0,0,0,0.8) 40%, rgba(0,0,0,0) 100%); z-index: 1; }
  .hero-content { position: absolute; bottom: 20px; left: 16px; right: 16px; display: flex; justify-content: space-between; align-items: flex-end; z-index: 2; }
  .hero-text-wrap { display: flex; flex-direction: column; gap: 6px; max-width: 85%; padding-bottom: 5px; }
  .hero-title-logo { width: 100%; max-width: 260px; height: auto; max-height: 120px; object-fit: contain; object-position: left; margin-bottom: 4px; filter: drop-shadow(0px 4px 10px rgba(0,0,0,0.8)); }
  .hero-title-text { font-size: 36px; font-weight: 700; line-height: 1.1; text-shadow: 2px 2px 4px rgba(0,0,0,0.8); }
  .hero-meta { font-size: 14px; font-weight: 500; }
  .hero-lang { font-size: 13px; color: #ccc; }
  .hero-actions { display: flex; flex-direction: column; gap: 12px; align-items: center; }
  .action-btn { background: rgba(255, 255, 255, 0.15); border: 1px solid rgba(255, 255, 255, 0.3); border-radius: 10px; display: flex; justify-content: center; align-items: center; backdrop-filter: blur(5px); }
  .action-btn.small { width: 40px; height: 40px; font-size: 18px; }
  .action-btn.play { width: 55px; height: 55px; background: #fff; color: #000; font-size: 24px; border: none; border-radius: 14px; box-shadow: 0 4px 10px rgba(0,0,0,0.4); }

  .card.standard { flex: 0 0 auto; width: 120px; display: flex; flex-direction: column; }
  .card.standard img { width: 120px; height: 180px; object-fit: cover; border-radius: 6px; background: #222; }
  .card-title { font-size: 13px; font-weight: 500; color: #e0e0e0; margin-top: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; width: 100%; }

  .card.top10 { flex: 0 0 auto; display: flex; align-items: flex-end; width: 170px; }
  .top10-number { font-size: 110px; font-weight: 900; color: #000; -webkit-text-stroke: 2px #fff; line-height: 0.8; margin-right: -20px; z-index: 1; letter-spacing: -5px; }
  .card.top10 img { width: 120px; height: 180px; object-fit: cover; border-radius: 6px; z-index: 2; background: #222; }

  .lang-tabs { display: flex; gap: 8px; overflow-x: auto; padding: 0 16px 10px 16px; scrollbar-width: none; }
  .lang-tab { background: transparent; border: 1px solid #444; color: #ccc; padding: 6px 14px; border-radius: 6px; font-size: 13px; font-weight: 500; white-space: nowrap; cursor: pointer; transition: 0.2s; }
  .lang-tab.active { background: #e0e0e0; color: #000; border-color: #e0e0e0; font-weight: 600; }
</style>
</head>
<body>
<div class="top-header">
  <div class="header-top-row">
    <div class="logo">ZEE5</div>
    <div class="subscribe-btn">Subscribe</div>
  </div>
  <div class="chips-container">
    {% for chip in data.top_chips %}
      <a href="{{ chip.slug }}" class="chip">{{ chip.title }}</a>
    {% else %}
      <a href="#" class="chip">TV Shows</a>
    {% endfor %}
  </div>
</div>

<main>
  {% for category in data.categories %}
    <div class="rail">
      <div class="rail-header">
        <h2 class="rail-title">{{ category.title }}</h2>
        
        {% if category.title not in ['Spotlight', 'Trending Near You'] and not category.is_nested %}
          <a href="/more/{{ category.id }}" class="rail-more">More</a>
        {% endif %}
      </div>

      {% if category.is_nested %}
        <div class="lang-tabs">
          {% for sub in category.sub_collections %}
            <button class="lang-tab {% if loop.first %}active{% endif %}" 
                    data-cat="{{ category.id }}" 
                    data-index="{{ loop.index0 }}"
                    onclick="switchTab('{{ category.id }}', '{{ loop.index0 }}')">
              {{ sub.title }}
            </button>
          {% endfor %}
        </div>

        {% for sub in category.sub_collections %}
          <div class="rail-scroll nested-scroll" 
               data-cat="{{ category.id }}" 
               id="tab-{{ category.id }}-{{ loop.index0 }}" 
               style="display: {% if loop.first %}flex{% else %}none{% endif %};">
            {% for item in sub.cards %}
              {% set is_top10 = 'top10' in category.railStyle %}
              {% if is_top10 %}
                <a href="{{ item.slug }}" class="card top10">
                  <div class="top10-number">{{ loop.index }}</div>
                  <img src="{{ item.image_url }}" loading="lazy">
                </a>
              {% else %}
                <a href="{{ item.slug }}" class="card standard">
                  <img src="{{ item.image_url }}" loading="lazy">
                  <div class="card-title">{{ item.title }}</div>
                </a>
              {% endif %}
            {% endfor %}
          </div>
        {% endfor %}

      {% else %}
        <div class="rail-scroll" {% if category.title == 'Spotlight' %}id="spotlight-scroll"{% endif %}>
          {% set is_hero = category.railStyle == 'premiumbanner' %}
          {% set is_top10 = 'top10' in category.railStyle %}
          {% for item in category.cards %}
            {% if is_hero %}
              <a href="{{ item.slug }}" class="hero-card">
                <img src="{{ item.image_url }}" class="hero-img">
                <div class="hero-gradient"></div>
                <div class="hero-content">
                  <div class="hero-text-wrap">
                    {% if item.title_logo_url %}<img src="{{ item.title_logo_url }}" class="hero-title-logo">
                    {% else %}<div class="hero-title-text">{{ item.title }}</div>{% endif %}
                    <div class="hero-meta">Movie • {{ item.genre }}</div>
                    <div class="hero-lang">Available in {{ item.language }}</div>
                  </div>
                  <div class="hero-actions">
                    <div class="action-btn small">↗</div>
                    <div class="action-btn play">▶</div>
                  </div>
                </div>
              </a>
            {% elif is_top10 %}
              <a href="{{ item.slug }}" class="card top10">
                <div class="top10-number">{{ loop.index }}</div>
                <img src="{{ item.image_url }}" loading="lazy">
              </a>
            {% else %}
              <a href="{{ item.slug }}" class="card standard">
                <img src="{{ item.image_url }}" loading="lazy">
                <div class="card-title">{{ item.title }}</div>
              </a>
            {% endif %}
          {% endfor %}
        </div>
      {% endif %}
    </div>
  {% endfor %}
</main>

<div class="bottom-nav">
  <a href="/" class="nav-item active"><span class="nav-icon">🏠</span><span>Home</span></a>
  <a href="#" class="nav-item"><span class="nav-icon">▶️</span><span>Clips</span></a>
  <a href="/search" class="nav-item"><span class="nav-icon">🔍</span><span>Search</span></a>
  <a href="#" class="nav-item"><span class="nav-icon">👤</span><span>Profile</span></a>
</div>

<script>
  function switchTab(catId, index) {
    document.querySelectorAll(`.nested-scroll[data-cat="${catId}"]`).forEach(el => {
      el.style.display = 'none';
    });
    const target = document.getElementById(`tab-${catId}-${index}`);
    if (target) target.style.display = 'flex';

    document.querySelectorAll(`.lang-tab[data-cat="${catId}"]`).forEach(el => {
      el.classList.remove('active');
    });
    const activeTab = document.querySelector(`.lang-tab[data-cat="${catId}"][data-index="${index}"]`);
    if (activeTab) activeTab.classList.add('active');
  }

  document.addEventListener("DOMContentLoaded", function() {
    const spotlightScroll = document.getElementById('spotlight-scroll');
    if (spotlightScroll) {
        let isHovered = false;
        spotlightScroll.addEventListener('mouseenter', () => isHovered = true);
        spotlightScroll.addEventListener('mouseleave', () => isHovered = false);
        spotlightScroll.addEventListener('touchstart', () => isHovered = true);
        spotlightScroll.addEventListener('touchend', () => isHovered = false);

        setInterval(() => {
            if (isHovered) return;
            const maxScrollLeft = spotlightScroll.scrollWidth - spotlightScroll.clientWidth;
            
            if (spotlightScroll.scrollLeft >= maxScrollLeft - 10) {
                spotlightScroll.scrollTo({ left: 0, behavior: 'smooth' });
            } else {
                spotlightScroll.scrollBy({ left: 350, behavior: 'smooth' });
            }
        }, 5000);
    }
  });
</script>
</body>
</html>
"""

MORE_HTML = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no"/>
<title>{{ title }} - ZEE5</title>
<link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap" rel="stylesheet">
<style>
  """ + SHARED_CSS + """
  .top-bar { display: flex; align-items: center; justify-content: space-between; padding: 16px; background: #000; position: sticky; top: 0; z-index: 100; }
  .back-btn { font-size: 24px; color: #fff; cursor: pointer; }
  .top-icons { display: flex; gap: 16px; font-size: 20px; }
  .empty-state { text-align: center; color: #888; padding: 40px 20px; font-size: 15px; }
</style>
</head>
<body>
<div class="top-bar">
  <a href="javascript:history.back()" class="back-btn">←</a>
  <div class="top-icons"><span>🔍</span><span>👤</span></div>
</div>
<main>
  {% if not items %}
    <div class="empty-state">No data found for this category.</div>
  {% else %}
    <div class="grid-container">
      {% for item in items %}
        <a href="{{ item.slug }}" class="grid-card">
          <div class="grid-img-wrapper"><img src="{{ item.image_url }}" loading="lazy" alt="{{ item.title }}"></div>
          <div class="grid-title">{{ item.title }}</div>
        </a>
      {% endfor %}
    </div>
  {% endif %}
</main>
<div class="bottom-nav">
  <a href="/" class="nav-item"><span class="nav-icon">🏠</span><span>Home</span></a>
  <a href="#" class="nav-item"><span class="nav-icon">▶️</span><span>Clips</span></a>
  <a href="/search" class="nav-item"><span class="nav-icon">🔍</span><span>Search</span></a>
  <a href="#" class="nav-item"><span class="nav-icon">👤</span><span>Profile</span></a>
</div>
</body>
</html>
"""

SEARCH_HTML = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no"/>
<title>Search - ZEE5</title>
<link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap" rel="stylesheet">
<style>
  """ + SHARED_CSS + """
  .search-header { padding: 16px; position: sticky; top: 0; background: #000; z-index: 100; display: flex; gap: 10px; align-items: center; }
  .back-btn-top { font-size: 24px; color: #fff; cursor: pointer; margin-right: 5px; }
  .search-form { flex: 1; display: flex; gap: 10px; }
  .search-input { flex: 1; background: #111; border: 1px solid #444; color: #fff; padding: 10px 14px; border-radius: 8px; font-size: 15px; outline: none; }
  .search-input:focus { border-color: #e50914; }
  .search-btn { background: #e50914; color: #fff; border: none; padding: 0 16px; border-radius: 8px; font-size: 15px; font-weight: 500; cursor: pointer; }

  /* UNIFORM LANDSCAPE GRID */
  .search-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
    padding: 16px;
    width: 100%;
  }
  
  .search-card {
    display: flex;
    flex-direction: column;
    width: 100%;
    min-width: 0;
  }

  .search-img-wrapper {
    width: 100%;
    padding-top: 56.25%; /* 16:9 Landscape Ratio */
    position: relative;
    border-radius: 6px;
    overflow: hidden;
    background: #1a1a1a;
  }

  .search-img-wrapper img {
    position: absolute;
    top: 0;
    left: 0;
    width: 100% !important;
    height: 100% !important;
    object-fit: cover !important;
    display: block;
  }

  .search-title {
    font-size: 14px;
    font-weight: 500;
    color: #fff;
    margin-top: 8px;
    text-align: left;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    width: 100%;
  }

  .empty-state { text-align: center; color: #888; padding: 40px 20px; font-size: 15px; }
</style>
</head>
<body>
<div class="search-header">
  <a href="javascript:history.back()" class="back-btn-top">←</a>
  <form method="GET" action="/search" class="search-form">
    <input type="text" name="q" class="search-input" placeholder="Search..." value="{{ query }}" autocomplete="off" autofocus required>
    <button type="submit" class="search-btn">Go</button>
  </form>
</div>

<main>
  {% if not query %}
    <div class="empty-state">Type something to search...</div>
  {% elif not items %}
    <div class="empty-state">No results found for "{{ query }}"</div>
  {% else %}
    
    <div class="search-grid">
      {% for item in items %}
        <a href="{{ item.slug }}" class="search-card">
          <div class="search-img-wrapper">
            <img src="{{ item.image_url }}" loading="lazy" alt="{{ item.title }}">
          </div>
          <div class="search-title">{{ item.title }}</div>
        </a>
      {% endfor %}
    </div>

  {% endif %}
</main>

<div class="bottom-nav">
  <a href="/" class="nav-item"><span class="nav-icon">🏠</span><span>Home</span></a>
  <a href="#" class="nav-item"><span class="nav-icon">▶️</span><span>Clips</span></a>
  <a href="/search" class="nav-item active"><span class="nav-icon">🔍</span><span>Search</span></a>
  <a href="#" class="nav-item"><span class="nav-icon">👤</span><span>Profile</span></a>
</div>
</body>
</html>
"""

# ---------------------------------------------------------
# 5. ROUTES
# ---------------------------------------------------------
@app.route("/")
def home():
    data = get_parsed_data()
    return render_template_string(HOME_HTML, data=data)

@app.route("/more/<rail_id>")
def more_page(rail_id):
    all_items, seen_ids, title = [], set(), "Category"
    
    for page_num in range(1, 6):
        raw = fetch_api(build_api_url(rail_id, page=page_num))
        if raw:
            data_obj = raw.get("data") or {}
            collection_obj = data_obj.get("collection") or {}
            rails = collection_obj.get("rails") or []
            
            if rails:
                rail = rails[0]
                if page_num == 1: title = rail.get("title") or "Category"
                contents = rail.get("contents") or []
                
                if not contents: 
                    break
                    
                for content in contents:
                    chip_items = content.get("chipItems") or []
                    if chip_items:
                        for chip in chip_items:
                            card = make_card(chip)
                            if card and card["id"] not in seen_ids:
                                all_items.append(card)
                                seen_ids.add(card["id"])
                    else:
                        card = make_card(content)
                        if card and card["id"] not in seen_ids:
                            all_items.append(card)
                            seen_ids.add(card["id"])

    if not all_items:
        home_data = get_parsed_data()
        for cat in home_data.get("categories", []):
            if cat.get("id") == rail_id:
                title = cat.get("title") or "Category"
                all_items = cat.get("cards", [])
                break
            if cat.get("is_nested"):
                for sub in cat.get("sub_collections", []):
                    if sub.get("id") == rail_id:
                        title = sub.get("title") or "Category"
                        all_items = sub.get("cards", [])
                        break

    return render_template_string(MORE_HTML, items=all_items, title=title)

@app.route("/search")
def search_page():
    query = request.args.get("q", "").strip()
    items = []
    
    if query:
        items = search_watcho_zee5(query)
                    
    return render_template_string(SEARCH_HTML, items=items, query=query)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
