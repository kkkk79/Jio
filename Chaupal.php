<?php
// Disable errors so they don't break JSON output
error_reporting(0);
ini_set('display_errors', 0);
ob_start();

// ─── NEW: File-based Session Logic (Chaupal.json) ─────────────────────────
$SESSION_FILE = __DIR__ . '/Chaupal.json';
$SESSION = [
    'logged_in' => false,
    'hz' => '',
    'ks' => '',
    'user_id' => '',
    'udid' => ''
];

function load_session() {
    global $SESSION_FILE, $SESSION;
    if (file_exists($SESSION_FILE)) {
        $data = json_decode(file_get_contents($SESSION_FILE), true);
        if (is_array($data)) {
            $SESSION = array_merge($SESSION, $data);
        }
    }
}

function save_session() {
    global $SESSION_FILE, $SESSION;
    file_put_contents($SESSION_FILE, json_encode($SESSION, JSON_PRETTY_PRINT));
}

load_session(); // Script start hote hi file se login load karega
// ──────────────────────────────────────────────────────────────────────────

define('GENERATE_URL', 'https://sms-prod.dish.watcho.com/v1/generate-otp');
define('VERIFY_URL', 'https://sms-prod.dish.watcho.com/v1/login');
define('WATCHO_API_KEY', 'xHQ3Gdzbqp57D6Smu1a1fnJwEfo190H5oHTUHy43');
define('URL_HOME', 'https://chaupalapi.revlet.net/service/api/v1/page/content');
define('URL_CHAUPAL_SEARCH', 'https://chaupalapi.revlet.net/service/api/v3/get/search/query');
define('URL_PAGE_CONTENT', 'https://chaupalapi.revlet.net/service/api/v1/page/content');
define('URL_TOKEN', 'https://chaupalapi.revlet.net/service/api/v1/get/token');
define('URL_STREAM', 'https://vzy-sso.dish.watcho.com/v1/stream');

$HEADERS_WATCHO = [
    "Host: sms-prod.dish.watcho.com",
    "x-api-key: " . WATCHO_API_KEY,
    "Content-Type: application/json; charset=UTF-8",
    "User-Agent: okhttp/4.12.0"
];

$HEADERS_CHAUPAL = [
    "accept: application/json, text/plain, */*",
    "tenant-code: chaupal",
    "box-id: 70c8d518-4f65-a369-0645-a2117728e559",
    "user-agent: Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Mobile Safari/537.36",
    "origin: https://www.chaupal.com",
    "x-requested-with: mark.via.gp",
    "sec-fetch-site: cross-site",
    "sec-fetch-mode: cors",
    "sec-fetch-dest: empty",
    "referer: https://www.chaupal.com/",
    "accept-language: en-IN,en-US;q=0.9,en;q=0.8"
];

$HEADERS_STREAM = [
    "host: vzy-sso.dish.watcho.com",
    "accept: application/json, text/plain, */*",
    "user-agent: Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Mobile Safari/537.36",
    "origin: https://www.vzy.one",
    "x-requested-with: mark.via.gp",
    "referer: https://www.vzy.one/",
    "accept-language: en-IN,en-US;q=0.9,en;q=0.8"
];

function makeRequest($url, $method = 'GET', $headers = [], $payload = null) {
    $ch = curl_init();
    curl_setopt($ch, CURLOPT_URL, $url);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_ENCODING, ""); 
    curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
    curl_setopt($ch, CURLOPT_TIMEOUT, 20);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    curl_setopt($ch, CURLOPT_SSL_VERIFYHOST, false);
    curl_setopt($ch, CURLOPT_IPRESOLVE, CURL_IPRESOLVE_V4);
    
    if ($method === 'POST') {
        curl_setopt($ch, CURLOPT_POST, true);
        if ($payload) {
            curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($payload));
        }
    }
    
    $response = curl_exec($ch);
    $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $curlError = curl_error($ch);
    curl_close($ch);
    
    if ($response === false) {
        return ['code' => 500, 'body' => ['error' => 'cURL Error: ' . $curlError], 'raw' => ''];
    }
    
    $decoded = json_decode($response, true);
    if ($decoded === null) {
        return ['code' => $httpCode, 'body' => ['error' => 'Invalid JSON: ' . substr(strip_tags($response), 0, 100)], 'raw' => $response];
    }
    
    return ['code' => $httpCode, 'body' => $decoded, 'raw' => $response];
}

function refresh_chaupal_session() {
    global $HEADERS_CHAUPAL;
    $url = URL_TOKEN . "?tenant_code=chaupal&box_id=70c8d518-4f65-a369-0645-a2117728e559&product=chaupal&device_id=61&display_lang_code=ENG&device_sub_type=Chrome,148.0.0.0,Linux&timezone=Asia/Calcutta";
    
    $req_headers = array_filter($HEADERS_CHAUPAL, function($h) {
        return strpos($h, 'session-id:') !== 0;
    });
    
    $res = makeRequest($url, 'GET', array_values($req_headers));
    if ($res['code'] == 200 && isset($res['body']['response']['sessionId'])) {
        $new_session = $res['body']['response']['sessionId'];
        $HEADERS_CHAUPAL[] = "session-id: " . $new_session;
        return true;
    }
    return false;
}

function get_chaupal_data($url, $params = []) {
    global $HEADERS_CHAUPAL;
    
    $has_session = false;
    foreach ($HEADERS_CHAUPAL as $h) {
        if (strpos($h, 'session-id:') === 0) $has_session = true;
    }
    
    if (!$has_session) refresh_chaupal_session();
    
    $full_url = $url . '?' . http_build_query($params);
    $res = makeRequest($full_url, 'GET', $HEADERS_CHAUPAL);
    
    if (in_array($res['code'], [401, 403])) {
        if (refresh_chaupal_session()) {
            $res = makeRequest($full_url, 'GET', $HEADERS_CHAUPAL);
        }
    }
    
    if ($res['code'] !== 200) {
        return ['error' => 'API failed with code ' . $res['code'] . '. ' . ($res['body']['error'] ?? '')];
    }
    
    return $res['body'];
}

function fix_image_url($img_url) {
    if (!$img_url) return "https://via.placeholder.com/300x450?text=No+Image";
    if (strpos($img_url, 'http') === 0) return $img_url;
    $base_url = "https://d229kpbsb5jevy.cloudfront.net/chaupal/500/750/content/common/";
    if (strpos($img_url, ',') !== false) {
        $parts = explode(',', $img_url);
        $img_url = $parts[0] . '/' . $parts[1];
    }
    return $base_url . $img_url;
}

function get_slug($path) {
    if (!$path) return "";
    $parts = explode('/', $path);
    return end($parts);
}

function fetch_home_movies() {
    $data = get_chaupal_data(URL_HOME, ["path" => "home", "count" => 24]);
    if (isset($data['error'])) return ["error" => $data['error']];
    
    $panes = $data['response']['data'] ?? [];
    $all_movies = [];
    $seen_ids = [];
    
    foreach ($panes as $pane) {
        if (($pane['contentCode'] ?? '') === 'banner-sections') {
            $items = $pane['section']['sectionData']['data'] ?? [];
            foreach ($items as $item) {
                $attrs = $item['target']['pageAttributes'] ?? [];
                $content_id = $attrs['contentId'] ?? null;
                if (!$content_id || in_array($content_id, $seen_ids)) continue;
                $seen_ids[] = $content_id;
                
                $genres_arr = isset($attrs['genre']) ? explode(',', $attrs['genre']) : ['Drama'];
                $genres = array_map(function($g) { return ucwords(trim($g)); }, $genres_arr);
                
                $all_movies[] = [
                    "id" => $content_id,
                    "name" => $item['display']['title'] ?? 'Unknown',
                    "image" => fix_image_url($item['display']['imageUrl'] ?? ''),
                    "genres" => $genres,
                    "type" => $attrs['contentType'] ?? 'movie',
                    "slug" => get_slug($attrs['detailPagePath'] ?? '')
                ];
            }
        }
    }
    
    if (empty($all_movies)) return ["error" => "API returned no content in banner-sections"];
    
    $top10 = array_slice($all_movies, 0, 10);
    $categories = [];
    $rest = array_slice($all_movies, 10);
    
    foreach ($rest as $movie) {
        foreach ($movie['genres'] as $genre) {
            if (!isset($categories[$genre])) $categories[$genre] = [];
            $categories[$genre][] = $movie;
        }
    }
    
    $categories = array_filter($categories, function($v) { return count($v) >= 3; });
    return ["top10" => $top10, "categories" => $categories];
}

function fetch_search_movies($query) {
    $params = ["query" => $query, "page_size" => 24, "bucket" => "all", "sort_criteria" => "releaseDate:desc"];
    $data = get_chaupal_data(URL_CHAUPAL_SEARCH, $params);
    
    if (isset($data['error'])) return ["error" => $data['error']];
    
    $results = $data['response']['searchResults']['data'] ?? [];
    $formatted = [];
    
    foreach ($results as $item) {
        $attrs = $item['target']['pageAttributes'] ?? [];
        if (!isset($attrs['contentId'])) continue;
        
        $formatted[] = [
            "id" => $attrs['contentId'],
            "name" => $item['display']['title'] ?? 'Unknown',
            "image" => fix_image_url($item['display']['imageUrl'] ?? ''),
            "type" => $attrs['contentType'] ?? 'movie',
            "slug" => get_slug($attrs['detailPagePath'] ?? '')
        ];
    }
    return $formatted;
}

function fetch_episodes($slug) {
    $params = ["path" => "tvshow/{$slug}", "count" => 24];
    $data = get_chaupal_data(URL_PAGE_CONTENT, $params);
    
    if (isset($data['error'])) return ["error" => $data['error']];
    
    $panes = $data['response']['data'] ?? [];
    $episodes = [];
    
    foreach ($panes as $pane) {
        if (($pane['paneType'] ?? '') === 'section' && strpos($pane['contentCode'] ?? '', 'season_') === 0) {
            $season_name = $pane['section']['sectionInfo']['name'] ?? 'Season';
            $items = $pane['section']['sectionData']['data'] ?? [];
            
            foreach ($items as $item) {
                $attrs = $item['target']['pageAttributes'] ?? [];
                $cid = $attrs['contentId'] ?? null;
                if (!$cid) continue;
                
                $ep_title = $item['display']['title'] ?? 'Unknown';
                $ep_seq = (string)($attrs['episodeSeqNo'] ?? '0');
                $season_seq = (string)($attrs['seasonSeqNo'] ?? '0');
                
                $episodes[] = [
                    "id" => $cid,
                    "name" => "{$season_name} - Ep {$ep_seq}: {$ep_title}",
                    "season_num" => is_numeric($season_seq) ? (int)$season_seq : 0,
                    "ep_num" => is_numeric($ep_seq) ? (int)$ep_seq : 0,
                    "image" => fix_image_url($item['display']['imageUrl'] ?? '')
                ];
            }
        }
    }
    
    usort($episodes, function($a, $b) {
        if ($a['season_num'] === $b['season_num']) {
            return $a['ep_num'] - $b['ep_num'];
        }
        return $a['season_num'] - $b['season_num'];
    });
    
    return $episodes;
}

$api = $_GET['api'] ?? '';

if ($api) {
    ob_clean();
    header('Content-Type: application/json');
    
    if ($api === 'home') {
        echo json_encode(fetch_home_movies());
        exit;
    }
    if ($api === 'search') {
        $q = $_GET['q'] ?? '';
        echo json_encode($q ? fetch_search_movies($q) : []);
        exit;
    }
    if ($api === 'episodes') {
        $slug = $_GET['slug'] ?? '';
        echo json_encode(fetch_episodes($slug));
        exit;
    }
    
    // ─── UPDATED AUTH APIS ───
    if ($api === 'login/status') {
        echo json_encode(["logged_in" => $SESSION['logged_in'], "user_id" => $SESSION['user_id']]);
        exit;
    }
    
    if ($api === 'login/send-otp' && $_SERVER['REQUEST_METHOD'] === 'POST') {
        $data = json_decode(file_get_contents('php://input'), true);
        $phone = $data['phone'] ?? '';
        
        if (strlen($phone) !== 10) {
            echo json_encode(["error" => "Invalid phone number"]);
            exit;
        }
        
        $device_id = "Android_" . bin2hex(random_bytes(16));
        $payload = [
            "City" => "Ludhiana", "DeviceID" => $device_id, "Source" => "Android",
            "countryCode" => 91, "phoneNumber" => $phone
        ];
        
        global $HEADERS_WATCHO;
        $res = makeRequest(GENERATE_URL, 'POST', $HEADERS_WATCHO, $payload);
        
        if ($res['code'] == 200) {
            $SESSION['udid'] = $device_id;
            save_session(); // UDID save karo
            echo json_encode(["success" => true, "message" => "OTP Sent"]);
        } else {
            echo json_encode(["error" => "Failed to send OTP. Code: " . $res['code']]);
        }
        exit;
    }
    
    if ($api === 'login/verify-otp' && $_SERVER['REQUEST_METHOD'] === 'POST') {
        $data = json_decode(file_get_contents('php://input'), true);
        $phone = $data['phone'] ?? '';
        $otp = $data['otp'] ?? '';
        $device_id = $SESSION['udid'] ?? '';
        
        if (!$device_id) {
            echo json_encode(["error" => "Please request OTP first"]);
            exit;
        }
        
        $payload = [
            "City" => "Ludhiana", "Source" => "Android", "apiVersion" => "11.2.0.1",
            "ClientTag" => "KSPAND-1.0.3(100)", "countryCode" => 91, "otp" => $otp,
            "partnerId" => "5093", "phoneNumber" => $phone, "udid" => $device_id
        ];
        
        global $HEADERS_WATCHO;
        $res = makeRequest(VERIFY_URL, 'POST', $HEADERS_WATCHO, $payload);
        
        if ($res['code'] == 200 && isset($res['body']['hzStatus']) && $res['body']['hzStatus'] == 200) {
            $inner = $res['body']['data'] ?? [];
            $SESSION['hz'] = $inner['hz'] ?? "";
            $SESSION['ks'] = $inner['result']['loginSession']['ks'] ?? "";
            $SESSION['user_id'] = $inner['result']['user']['username'] ?? $phone;
            $SESSION['logged_in'] = true;
            save_session(); // Final tokens save karo
            echo json_encode(["success" => true, "message" => "Logged in successfully"]);
        } else {
            echo json_encode(["error" => "Invalid OTP or login failed"]);
        }
        exit;
    }
    
    if ($api === 'logout' && $_SERVER['REQUEST_METHOD'] === 'POST') {
        // Session clear karo aur file delete karo
        $SESSION = ['logged_in' => false, 'hz' => '', 'ks' => '', 'user_id' => '', 'udid' => ''];
        if (file_exists($SESSION_FILE)) unlink($SESSION_FILE);
        echo json_encode(["success" => true]);
        exit;
    }
    
    if ($api === 'stream') {
        if (!$SESSION['logged_in']) {
            echo json_encode(["error" => "Not logged in. Please login first."]);
            exit;
        }
        
        $content_id = $_GET['id'] ?? '';
        $content_type = $_GET['type'] ?? 'movie';
        $pid = (strpos($content_type, 'episode') !== false || strpos($content_type, 'tvshow') !== false) ? "episode_{$content_id}" : "movie_{$content_id}";
        
        $params = [
            "userId" => $SESSION['user_id'], "pid" => $pid, "contentPartner" => "chaupal",
            "scheme" => "widevine", "deviceType" => "web", "deviceId" => "123445",
            "isDrm" => "true", "entitlementId" => "", "isLinear" => "false", "refrenceId" => "chaupal18"
        ];
        
        global $HEADERS_STREAM;
        $req_headers = $HEADERS_STREAM;
        $req_headers[] = "authorization: " . $SESSION['hz'];
        
        $url = URL_STREAM . '?' . http_build_query($params);
        $res = makeRequest($url, 'GET', $req_headers);
        
        if ($res['code'] == 401) {
            echo json_encode(["error" => "Token Expired. Please logout and login again."]);
            exit;
        }
        
        if ($res['code'] == 200) {
            $license_key = $res['body']['streams']['keys']['licenseKey'] ?? "Not Found";
            $raw_mpd = $res['body']['streams']['streamData']['stream_url'] ?? "";
            $clean_mpd = "Not Found";
            
            if ($raw_mpd) {
                $base_mpd = explode('?', $raw_mpd)[0];
                $parts = explode('/', $base_mpd);
                $filename = end($parts);
                if (strpos($filename, 'master') !== false) $parts[count($parts)-1] = 'master.mpd';
                elseif (strpos($filename, 'manifest') !== false) $parts[count($parts)-1] = 'manifest.mpd';
                $clean_mpd = implode('/', $parts);
            }
            echo json_encode(["license_url" => $license_key, "mpd_url" => $clean_mpd]);
        } else {
            echo json_encode(["error" => "Failed to fetch stream data"]);
        }
        exit;
    }
    
    echo json_encode(["error" => "Invalid API endpoint"]);
    exit;
}
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Chaupal</title>
<script src="https://ajax.googleapis.com/ajax/libs/shaka-player/4.7.11/shaka-player.compiled.js"></script>
<style>
/* CSS SAME AS BEFORE */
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
.hero-card{position:relative;border-radius:14px;overflow:hidden;cursor:pointer;background:var(--card);border:2px solid var(--gold);}
.hero-card img{width:100%;height:440px;object-fit:cover;object-position:top center;display:block;}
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
.search-wrap{padding:16px 16px 8px;width:100%;overflow:hidden;}
.search-bar{display:flex;align-items:center;gap:10px;background:#1c1c1e;border:1px solid #2c2c2e;border-radius:12px;padding:0 14px;margin-bottom:16px;}
.search-bar:focus-within{border-color:#3a3a3c}
.search-bar svg{width:18px;height:18px;fill:none;stroke:#8e8e93;stroke-width:2;flex-shrink:0}
.search-bar input{flex:1;background:none;border:none;color:#f5f5f7;font-size:16px;padding:13px 0;outline:none; width: 100%;}
.search-bar input::placeholder{color:#636366}
.search-clear{background:none;border:none;color:#8e8e93;font-size:20px;cursor:pointer;padding:0 4px;line-height:1;display:none}
.search-clear.show{display:block}
.results-header{font-size:15px;color:#aeaeb2;margin-bottom:14px;padding:0 2px}
.content-grid{display:grid;grid-template-columns:repeat(2, minmax(0, 1fr));gap:14px;width: 100%;}
.g-card{cursor:pointer;position:relative; min-width: 0;}
.g-card-img{width:100%;height:220px;object-fit:cover;border-radius:10px;display:block;background:#1c1c1e}
.g-card-title{font-size:13px;color:#f5f5f7;margin-top:8px;text-align:center;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;font-weight:500}
.search-grid{display:grid;grid-template-columns: repeat(2, minmax(0, 1fr));gap:16px 12px;padding-bottom: 20px;width: 100%;}
.s-card{cursor:pointer;position:relative;display: flex;flex-direction: column;min-width: 0;width: 100%;}
.s-card-img{width:100%;aspect-ratio: 16 / 9;object-fit:cover;border-radius:6px;display:block;background:#1c1c1e;}
.s-card-title{font-size:13px;color:#f5f5f7;margin-top:8px;text-align:left;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;font-weight: 500;line-height:1.3;width: 100%;}
.sub-header{display:flex;align-items:center;gap:12px;padding:16px;border-bottom:1px solid var(--border);position:sticky;top:0;background:var(--bg);z-index:10}
.back-btn{background:var(--card);border:1px solid var(--border);color:var(--text);width:34px;height:34px;border-radius:8px;display:flex;align-items:center;justify-content:center;cursor:pointer;flex-shrink:0}
.back-btn svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:2.5}
.sub-title{font-size:16px;font-weight:600;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.ep-grid{display:grid;grid-template-columns:repeat(2, minmax(0, 1fr));gap:12px;padding:16px}
.ep-card{background:var(--card);border-radius:10px;overflow:hidden;cursor:pointer;border:1px solid var(--border); min-width: 0;}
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
.acct-meta span{font-size:12px;color:var(--muted)}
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
.form-msg{font-size:13px;color:#f87171;margin-top:10px;text-align:center;min-height:18px; word-break: break-all;}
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
.time-lbl:last-child{text-align:right}
input[type=range].seek-bar{flex:1;-webkit-appearance:none;height:3px;border-radius:2px;outline:none;cursor:pointer;background:linear-gradient(to right,var(--gold) 0%,rgba(255,255,255,.2) 0%)}
input[type=range].seek-bar::-webkit-slider-thumb{-webkit-appearance:none;width:14px;height:14px;border-radius:50%;background:var(--gold);cursor:pointer}
.ctrl-row{display:flex;align-items:center;gap:10px}
.c-btn{background:none;border:none;color:#fff;cursor:pointer;padding:4px;line-height:1;display:flex;align-items:center;justify-content:center;transition:transform .1s,opacity .1s}
.c-btn:active{transform:scale(.84);opacity:.6}
.c-btn svg{width:22px;height:22px;stroke:#fff;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.c-btn.play-btn svg{width:30px;height:30px}
.spacer{flex:1}
.vol-wrap{display:flex;align-items:center;gap:6px}
.vol-wrap svg{width:18px;height:18px;stroke:#fff;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;cursor:pointer;flex-shrink:0}
input[type=range].vol-bar{width:60px;-webkit-appearance:none;height:3px;border-radius:2px;outline:none;cursor:pointer;background:linear-gradient(to right,#fff 100%,rgba(255,255,255,.2) 100%)}
input[type=range].vol-bar::-webkit-slider-thumb{-webkit-appearance:none;width:12px;height:12px;border-radius:50%;background:#fff;cursor:pointer}
.q-pill{background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.2);border-radius:5px;padding:3px 9px;font-size:11px;font-weight:700;cursor:pointer;letter-spacing:.3px}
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
.modal-close-btn{background:none;border:none;color:var(--muted);font-size:24px;cursor:pointer;line-height:1}
.modal-body{padding:0 20px 4px}
.field-block{margin-bottom:16px}
.field-block label{display:block;font-size:11px;color:var(--dim);margin-bottom:6px;text-transform:uppercase;letter-spacing:.5px}
.copy-row{display:flex;gap:8px}
.copy-row input{flex:1;padding:9px 11px;border-radius:7px;border:1px solid var(--border);background:#0a0a0a;color:#3ef;font-size:11px;font-family:monospace;outline:none;user-select:text;-webkit-user-select:text}
.copy-row button{background:var(--gold);color:#000;border:none;border-radius:7px;padding:0 14px;font-size:12px;font-weight:700;cursor:pointer;white-space:nowrap}
.copy-row button.copied{background:#4ade80;color:#000}
.skeleton{background:var(--card);border-radius:8px;overflow:hidden;position:relative}
.skeleton::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,rgba(255,255,255,.04),transparent);animation:shimmer 1.4s infinite}
@keyframes shimmer{0%{transform:translateX(-100%)}100%{transform:translateX(100%)}}
.empty-state{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:60px 20px;text-align:center;color:var(--muted)}
.empty-state svg{width:48px;height:48px;stroke:var(--dim);fill:none;stroke-width:1.5;margin-bottom:14px}
.empty-state p{font-size:14px;line-height:1.6}
.error-text{color:#f87171; text-align:center; padding:20px; font-size:14px;}
.toast{position:fixed;bottom:calc(var(--nav-h)+12px);left:50%;transform:translateX(-50%) translateY(20px);background:#1e1e1e;border:1px solid var(--border);color:var(--text);font-size:13px;padding:9px 16px;border-radius:8px;white-space:nowrap;opacity:0;transition:all .25s;z-index:9998;pointer-events:none}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
</style>
</head>
<body>

<!-- HTML SAME AS BEFORE -->
<div id="view-home" class="view active">
  <div class="page-header">
    <div class="app-brand"><span class="brand-main">CHAUPAL</span><span class="brand-sub">BY PHOENIX</span></div>
    <div class="user-pill" id="user-pill" onclick="switchTab('account')">
      <div class="dot" id="login-dot"></div>
      <span id="pill-text">Sign in</span>
    </div>
  </div>

  <div class="hero-wrap">
    <div class="hero-card" id="hero-card">
      <div class="skeleton" style="width:100%;height:440px"></div>
    </div>
    <div class="hero-dots" id="hero-dots"></div>
  </div>

  <div id="home-sections"></div>
</div>

<div id="view-search" class="view">
  <div class="search-wrap">
    <div class="search-bar">
      <svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input type="text" id="search-input" placeholder="Search Punjabi content…" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" oninput="onSearchInput(this)" onkeydown="onSearchKey(event)">
      <button class="search-clear" id="search-clear" onclick="clearSearch()">×</button>
    </div>
    <div id="search-body"></div>
  </div>
</div>

<div id="view-episodes" class="view">
  <div class="sub-header">
    <button class="back-btn" onclick="closeEpisodes()">
      <svg viewBox="0 0 24 24"><polyline points="15 18 9 12 15 6"/></svg>
    </button>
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
        <div class="form-group">
          <label>Mobile number</label>
          <input type="tel" id="phone-in" class="form-input" placeholder="10-digit number" maxlength="10" inputmode="numeric">
        </div>
        <button class="btn-primary" id="btn-otp" onclick="sendOTP()">Send OTP</button>
      </div>

      <div id="login-step2" style="display:none">
        <div class="form-group">
          <label>OTP sent to <span id="otp-num" style="color:var(--text)"></span></label>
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
  <div class="nav-btn active" id="nav-home" onclick="switchTab('home')">
    <svg viewBox="0 0 24 24"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>
    Home
  </div>
  <div class="nav-btn" id="nav-search" onclick="switchTab('search')">
    <svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
    Search
  </div>
  <div class="nav-btn" id="nav-account" onclick="switchTab('account')">
    <svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
    Account
  </div>
</nav>

<div id="player-view">
  <div class="pl-topbar" id="pl-topbar">
    <button class="pl-back" onclick="closePlayer()">
      <svg viewBox="0 0 24 24"><polyline points="15 18 9 12 15 6"/></svg>
    </button>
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
      <button class="c-btn" onclick="skip(-10)" title="-10s">
        <svg viewBox="0 0 24 24"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 .49-6"/><text x="11" y="15" font-size="6" fill="white" stroke="none">10</text></svg>
      </button>
      <button class="c-btn play-btn" id="play-btn" onclick="togglePlay()">
        <svg id="play-icon" viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3" fill="white" stroke="none"/></svg>
      </button>
      <button class="c-btn" onclick="skip(10)" title="+10s">
        <svg viewBox="0 0 24 24"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-.49-6"/><text x="11" y="15" font-size="6" fill="white" stroke="none">10</text></svg>
      </button>
      <div class="spacer"></div>
      <div class="vol-wrap">
        <svg id="vol-icon" onclick="toggleMute()" viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path id="vol-wave" d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"/></svg>
        <input type="range" class="vol-bar" id="vol-bar" min="0" max="1" step="0.05" value="1">
      </div>
      <button class="q-pill" id="q-pill" onclick="toggleQMenu(event)">AUTO</button>
      <button class="c-btn fs-btn" onclick="toggleFS()">
        <svg viewBox="0 0 24 24"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg>
      </button>
    </div>
  </div>
</div>

<div class="modal-overlay" id="stream-modal">
  <div class="modal-sheet">
    <div class="modal-drag"></div>
    <div class="modal-head">
      <h3>Stream links</h3>
      <button class="modal-close-btn" onclick="closeModal()">×</button>
    </div>
    <div class="modal-body">
      <div class="field-block">
        <label>License URL (Widevine)</label>
        <div class="copy-row">
          <input type="text" id="lic-in" readonly onclick="this.select()">
          <button id="lic-btn" onclick="copyVal('lic-in','lic-btn')">Copy</button>
        </div>
      </div>
      <div class="field-block">
        <label>MPD URL</label>
        <div class="copy-row">
          <input type="text" id="mpd-in" readonly onclick="this.select()">
          <button id="mpd-btn" onclick="copyVal('mpd-in','mpd-btn')">Copy</button>
        </div>
      </div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
let isLoggedIn = false;
let homeData = null;
let gContentId = '', gContentType = 'movie', gMovieName = '';
let gLic = '', gMpd = '';
let shakaPlayer = null, hideTimer = null, ctrlVisible = true, isSeeking = false;
let heroItems = [], heroIdx = 0, heroTimer = null;

function showToast(msg){
  const t = document.getElementById('toast');
  t.textContent = msg; t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2200);
}

function switchTab(tab){
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(n => n.classList.remove('active'));
  document.getElementById('view-'+tab).classList.add('active');
  document.getElementById('nav-'+tab).classList.add('active');
  if(tab === 'search' && !document.getElementById('search-body').children.length) renderTrending();
}

async function checkAuth(){
  try{
    const res = await fetch('?api=login/status');
    const text = await res.text();
    try {
        const d = JSON.parse(text);
        isLoggedIn = d.logged_in;
        updateAuthUI(d.user_id);
    } catch(e) {
        console.error("Auth JSON Error:", text);
    }
  }catch(e){}
}

function updateAuthUI(userId=''){
  const dot = document.getElementById('login-dot');
  const pill = document.getElementById('pill-text');
  if(isLoggedIn){
    dot.classList.add('on'); pill.textContent = userId.slice(0,10);
    document.getElementById('acct-login-state').style.display = 'none';
    document.getElementById('acct-logged-state').style.display = 'block';
    document.getElementById('acct-name').textContent = userId;
    document.getElementById('acct-avatar').textContent = (userId[0]||'U').toUpperCase();
  } else {
    dot.classList.remove('on'); pill.textContent = 'Sign in';
    document.getElementById('acct-login-state').style.display = 'block';
    document.getElementById('acct-logged-state').style.display = 'none';
  }
}

async function sendOTP(){
  const ph = document.getElementById('phone-in').value.trim();
  if(ph.length !== 10){ setLoginMsg('Enter a valid 10-digit number'); return; }
  const btn = document.getElementById('btn-otp');
  btn.disabled = true; btn.textContent = 'Sending…'; setLoginMsg('');
  try{
    const res = await fetch('?api=login/send-otp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:ph})});
    const text = await res.text();
    let r = JSON.parse(text);
    
    if(r.success){
      document.getElementById('login-step1').style.display = 'none';
      document.getElementById('login-step2').style.display = 'block';
      document.getElementById('otp-num').textContent = ph;
    } else {
        setLoginMsg(r.error || 'Failed to send OTP');
    }
  }catch(e){ setLoginMsg('Network Error: Server not returning valid JSON.'); }
  btn.disabled = false; btn.textContent = 'Send OTP';
}

async function verifyOTP(){
  const ph = document.getElementById('phone-in').value.trim();
  const otp = document.getElementById('otp-in').value.trim();
  if(!otp){ setLoginMsg('Enter OTP'); return; }
  const btn = document.getElementById('btn-verify');
  btn.disabled = true; btn.textContent = 'Verifying…'; setLoginMsg('');
  try{
    const res = await fetch('?api=login/verify-otp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:ph,otp:otp})});
    const text = await res.text();
    let r = JSON.parse(text);
    
    if(r.success){ isLoggedIn = true; checkAuth(); showToast('Logged in!'); }
    else setLoginMsg(r.error || 'Login failed');
  }catch(e){ setLoginMsg('Network Error: Invalid response from server.'); }
  btn.disabled = false; btn.textContent = 'Verify & Login';
}

function resetLoginForm(){
  document.getElementById('login-step1').style.display = 'block';
  document.getElementById('login-step2').style.display = 'none';
  document.getElementById('otp-in').value = '';
  setLoginMsg('');
}
async function doLogout(){
  await fetch('?api=logout',{method:'POST'});
  location.reload();
}
function setLoginMsg(m,ok=false){
  const el = document.getElementById('login-msg');
  el.textContent = m; el.className = 'form-msg'+(ok?' ok':'');
}

async function loadHome(){
  try{
    const res = await fetch('?api=home');
    const text = await res.text();
    let data = JSON.parse(text);
    
    if(data.error) {
      document.getElementById('home-sections').innerHTML = `<div class="error-text">API Error: ${data.error}</div>`;
      return;
    }
    
    if(!data.top10 || data.top10.length === 0) {
      document.getElementById('home-sections').innerHTML = `<div class="error-text">No content found.</div>`;
      return;
    }

    homeData = data;
    renderHero();
    renderSections();
    renderTrending();
  }catch(e){ 
    document.getElementById('home-sections').innerHTML = `<div class="error-text">Fetch Error: JSON invalid.</div>`;
  }
}

function renderHero(){
  heroItems = homeData.top10.slice(0,5);
  heroIdx = 0;
  buildHeroCard();
  buildHeroDots();
  clearInterval(heroTimer);
  heroTimer = setInterval(() => { heroIdx = (heroIdx+1)%heroItems.length; buildHeroCard(); buildHeroDots(); }, 4000);
}

function buildHeroCard(){
  const m = heroItems[heroIdx];
  if(!m) return;
  document.getElementById('hero-card').innerHTML =
    `<img src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
     <div class="hero-grad"></div>
     <div class="hero-info">
       <div class="hero-genres">${m.genres.slice(0,3).map(g=>`<span class="genre-tag">${g}</span>`).join('')}</div>
       <div class="hero-title">${m.name}</div>
       <div class="hero-actions">
         <button class="btn-play" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">
           <svg viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3"/></svg>Play
         </button>
         <button class="btn-info" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">Info</button>
       </div>
     </div>`;
}

function buildHeroDots(){
  document.getElementById('hero-dots').innerHTML = heroItems.map((_,i) =>
    `<div class="hero-dot${i===heroIdx?' active':''}" onclick="heroGo(${i})"></div>`).join('');
}

function heroGo(i){ heroIdx=i; buildHeroCard(); buildHeroDots(); clearInterval(heroTimer); heroTimer=setInterval(()=>{heroIdx=(heroIdx+1)%heroItems.length;buildHeroCard();buildHeroDots();},4000); }

function renderSections(){
  const wrap = document.getElementById('home-sections');
  wrap.innerHTML = '';
  for(const [genre, movies] of Object.entries(homeData.categories)){
    let html = `<div class="section"><div class="section-label">${genre}</div><div class="row-scroll">`;
    movies.forEach((m,i) => {
      html += `<div class="poster" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">
        ${i<3?`<div class="poster-badge">#${i+1}</div>`:''}
        <img src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
        <div class="poster-title">${m.name}</div>
      </div>`;
    });
    html += '</div></div>';
    wrap.innerHTML += html;
  }
}

function renderTrending(){
  if(!homeData || !homeData.top10) return;
  const all = [...homeData.top10].sort(()=>Math.random()-.5).slice(0,12);
  document.getElementById('search-body').innerHTML =
    `<div class="results-header">Trending</div>
     <div class="content-grid">${all.map(m => trendingCard(m)).join('')}</div>`;
}

function trendingCard(m){
  return `<div class="g-card" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">
    <img class="g-card-img" src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
    <div class="g-card-title">${m.name}</div>
  </div>`;
}

function searchCard(m){
  return `<div class="s-card" onclick="playContent('${esc(m.id)}','${esc(m.name)}','${m.type}','${esc(m.slug)}')">
    <img class="s-card-img" src="${m.image}" referrerpolicy="no-referrer" loading="lazy">
    <div class="s-card-title">${m.name}</div>
  </div>`;
}

let searchDebounce = null;
function onSearchInput(el){
  const clearBtn = document.getElementById('search-clear');
  clearBtn.classList.toggle('show', el.value.length > 0);
  clearTimeout(searchDebounce);
  if(!el.value.trim()){ renderTrending(); return; }
  searchDebounce = setTimeout(() => doSearch(), 450);
}
function onSearchKey(e){ if(e.key==='Enter'){e.preventDefault(); clearTimeout(searchDebounce); doSearch();} }

function clearSearch(){
  const inp = document.getElementById('search-input');
  inp.value = '';
  document.getElementById('search-clear').classList.remove('show');
  renderTrending();
  inp.focus();
}

async function doSearch(){
  const q = document.getElementById('search-input').value.trim();
  if(!q){ renderTrending(); return; }
  const body = document.getElementById('search-body');
  body.innerHTML = `<div class="empty-state"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><p>Searching…</p></div>`;
  try{
    const res = await fetch('?api=search&q='+encodeURIComponent(q));
    const text = await res.text();
    let data = JSON.parse(text);
    
    if(data.error) {
       body.innerHTML = `<div class="error-text">Error: ${data.error}</div>`;
       return;
    }

    if(!data.length){
      body.innerHTML = `<div class="empty-state"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><p>No results for ‘${q}’</p></div>`;
      return;
    }
    
    body.innerHTML = `
      <div class="results-header" style="margin-bottom:12px; font-size:15px; color:#aeaeb2;">${data.length} Results for '${q}'</div>
      <div class="search-grid">${data.map(m => searchCard(m)).join('')}</div>
    `;
  }catch(e){
    body.innerHTML = '<div class="empty-state"><p>Search failed.</p></div>';
  }
}

async function playContent(id, name, type, slug){
  if(!isLoggedIn){ showToast('Sign in to watch'); switchTab('account'); return; }
  if(type==='tvshowdetails'||type==='tvshow'){
    document.querySelectorAll('.view').forEach(v=>v.classList.remove('active'));
    document.getElementById('view-episodes').classList.add('active');
    document.getElementById('ep-show-title').textContent = name;
    const grid = document.getElementById('ep-grid');
    grid.innerHTML = `<div style="grid-column:span 2;padding:40px 0;text-align:center;color:var(--muted);font-size:13px">Loading episodes…</div>`;
    try{
      const eps = await (await fetch(`?api=episodes&slug=${slug}`)).json();
      if(eps.error) { grid.innerHTML = `<div class="error-text" style="grid-column:span 2">${eps.error}</div>`; return; }
      if(!eps.length){ grid.innerHTML=`<div style="grid-column:span 2;padding:40px 0;text-align:center;color:#f87171;font-size:13px">No episodes found.</div>`; return; }
      grid.innerHTML = eps.map(ep =>
        `<div class="ep-card" onclick="startPlayer('${ep.id}','${esc(ep.name)}','episode')">
          <img src="${ep.image}" referrerpolicy="no-referrer" loading="lazy">
          <div class="ep-info"><div class="ep-name">${ep.name}</div></div>
        </div>`).join('');
    }catch(e){ grid.innerHTML=`<div style="grid-column:span 2;text-align:center;color:#f87171;font-size:13px;padding:40px 0">Failed to load episodes.</div>`; }
  } else {
    startPlayer(id, name, 'movie');
  }
}

function closeEpisodes(){
  document.getElementById('view-episodes').classList.remove('active');
  document.getElementById('view-home').classList.add('active');
  document.getElementById('nav-home').classList.add('active');
}

async function startPlayer(contentId, movieName, type){
  gContentId = contentId; gMovieName = movieName; gContentType = type;
  document.getElementById('player-view').classList.add('open');
  document.getElementById('pl-title').textContent = movieName;
  setSpinner(true,'Fetching stream…');
  setErr(false);
  const vid = document.getElementById('video-el');
  vid.classList.remove('ready');
  showCtrls();
  if(shakaPlayer){ await shakaPlayer.destroy(); shakaPlayer=null; }
  try{
    const data = await (await fetch(`?api=stream&id=${contentId}&type=${type}`)).json();
    if(data.error){
      showErr(data.error);
      if(data.error.includes('Not logged in')||data.error.includes('Unauthorized')){ isLoggedIn=false; updateAuthUI(); }
      return;
    }
    gLic = data.license_url; gMpd = data.mpd_url;
    setSpinner(true,'Initializing player…');
    await initShaka();
  }catch(e){ showErr('Network error'); console.error(e); }
}

async function retryPlay(){ if(gContentId) await startPlayer(gContentId,gMovieName,gContentType); }

async function initShaka(){
  const vid = document.getElementById('video-el');
  if(!shaka.Player.isBrowserSupported()){ showErr('Widevine not supported in this browser.'); return; }
  
  if(window.location.protocol === 'http:' && window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1') {
      showErr('DRM Error: Widevine requires HTTPS or Localhost. You are accessing via ' + window.location.hostname + '. Please use localhost or HTTPS.');
      return;
  }

  shakaPlayer = new shaka.Player(vid);
  shakaPlayer.configure({ drm:{ servers:{'com.widevine.alpha':gLic} }, streaming:{ bufferingGoal:30, rebufferingGoal:2, bufferBehind:30 } });
  shakaPlayer.addEventListener('error', e => showErr('Shaka '+e.detail.code+': '+e.detail.message));
  shakaPlayer.addEventListener('adaptation', syncQLabel);

  vid.addEventListener('timeupdate', onTimeUpdate);
  vid.addEventListener('waiting', () => setSpinner(true,'Buffering…'));
  vid.addEventListener('playing', () => { setSpinner(false); schedHide(); });
  vid.addEventListener('pause', showCtrls);
  vid.addEventListener('ended', () => { showCtrls(); setPlayIcon(false); });
  vid.addEventListener('canplay', () => setSpinner(false));

  const sb = document.getElementById('seek-bar');
  sb.addEventListener('mousedown', ()=>isSeeking=true);
  sb.addEventListener('touchstart', ()=>isSeeking=true,{passive:true});
  sb.addEventListener('input', onSeekInput);
  sb.addEventListener('change', onSeekCommit);
  sb.addEventListener('mouseup', ()=>isSeeking=false);
  sb.addEventListener('touchend', ()=>isSeeking=false);
  document.getElementById('vol-bar').addEventListener('input', onVolInput);

  try{
    await shakaPlayer.load(gMpd);
    vid.classList.add('ready');
    setSpinner(false); showCtrls();
    await vid.play();
    setPlayIcon(true); buildQMenu(); schedHide();
  }catch(err){ 
      if(err.code == 6001) {
          showErr('DRM Blocked: Browser needs Localhost or HTTPS. Change your URL from 192.168.x.x to localhost.');
      } else {
          showErr('Load failed — code: '+(err.code||err.message)); 
      }
  }
}

function togglePlay(){
  const v = document.getElementById('video-el');
  if(v.paused){ v.play(); setPlayIcon(true); } else { v.pause(); setPlayIcon(false); }
  showCtrls();
}
function setPlayIcon(playing){
  document.getElementById('play-icon').innerHTML = playing
    ? '<rect x="6" y="4" width="4" height="16" fill="white" stroke="none"/><rect x="14" y="4" width="4" height="16" fill="white" stroke="none"/>'
    : '<polygon points="5 3 19 12 5 21 5 3" fill="white" stroke="none"/>';
}
function skip(s){ const v=document.getElementById('video-el'); v.currentTime=Math.max(0,Math.min(v.duration||0,v.currentTime+s)); showCtrls(); }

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
function updateVolGrad(val){ document.getElementById('vol-bar').style.background=`linear-gradient(to right,#fff ${val*100}%,rgba(255,255,255,.2) ${val*100}%)`; }

function onSeekInput(e){
  const v=document.getElementById('video-el');
  if(!v.duration) return;
  document.getElementById('t-cur').textContent=fmt(parseInt(e.target.value)/1000*v.duration);
  updateSeekGrad(parseInt(e.target.value)/10);
  showCtrls();
}
function onSeekCommit(e){
  const v=document.getElementById('video-el');
  if(!v.duration) return;
  v.currentTime=parseInt(e.target.value)/1000*v.duration;
}
function onTimeUpdate(){
  const v=document.getElementById('video-el');
  if(!v.duration||isSeeking) return;
  const pct=v.currentTime/v.duration;
  document.getElementById('seek-bar').value=Math.round(pct*1000);
  document.getElementById('t-cur').textContent=fmt(v.currentTime);
  document.getElementById('t-tot').textContent=fmt(v.duration);
  updateSeekGrad(pct*100);
}
function updateSeekGrad(pct){ document.getElementById('seek-bar').style.background=`linear-gradient(to right,var(--gold) ${pct}%,rgba(255,255,255,.2) ${pct}%)`; }
function fmt(s){ if(!s||isNaN(s)) return '0:00'; const m=Math.floor(s/60),sc=Math.floor(s%60); return m+':'+String(sc).padStart(2,'0'); }

function toggleFS(){
  const wrap=document.getElementById('player-view');
  if(!(document.fullscreenElement||document.webkitFullscreenElement)){
    const req=wrap.requestFullscreen||wrap.webkitRequestFullscreen;
    if(req){ req.call(wrap).then(()=>{ if(screen.orientation&&screen.orientation.lock) screen.orientation.lock('landscape').catch(()=>{}); }).catch(()=>{}); }
  } else {
    const ex=document.exitFullscreen||document.webkitExitFullscreen;
    if(ex&&(document.fullscreenElement||document.webkitFullscreenElement)) ex.call(document);
    if(screen.orientation&&screen.orientation.unlock) screen.orientation.unlock();
  }
}

function showCtrls(){ ctrlVisible=true; clearTimeout(hideTimer); document.getElementById('pl-controls').classList.remove('hidden'); document.getElementById('pl-topbar').classList.remove('hidden'); }
function hideCtrls(){ const v=document.getElementById('video-el'); if(!v||v.paused) return; ctrlVisible=false; document.getElementById('pl-controls').classList.add('hidden'); document.getElementById('pl-topbar').classList.add('hidden'); document.getElementById('q-menu').classList.remove('show'); }
function schedHide(){ clearTimeout(hideTimer); const v=document.getElementById('video-el'); if(v&&!v.paused) hideTimer=setTimeout(hideCtrls,4000); }
function tapToggle(){ if(ctrlVisible) hideCtrls(); else { showCtrls(); schedHide(); } }

function buildQMenu(){
  if(!shakaPlayer) return;
  const tracks=shakaPlayer.getVariantTracks().filter(t=>t.type==='variant').sort((a,b)=>b.height-a.height);
  const menu=document.getElementById('q-menu');
  menu.innerHTML='';
  const autoEl=mkQItem('Auto',true,()=>{ shakaPlayer.configure({abr:{enabled:true}}); document.getElementById('q-pill').textContent='AUTO'; setQActive(autoEl); menu.classList.remove('show'); });
  menu.appendChild(autoEl);
  const seen=new Set();
  tracks.forEach(t=>{
    const lbl=t.height?t.height+'p':Math.round(t.bandwidth/1000)+'k';
    if(seen.has(lbl)) return; seen.add(lbl);
    const el=mkQItem(lbl,false,()=>{ shakaPlayer.configure({abr:{enabled:false}}); shakaPlayer.selectVariantTrack(t,true); document.getElementById('q-pill').textContent=lbl; setQActive(el); menu.classList.remove('show'); });
    menu.appendChild(el);
  });
}
function mkQItem(label,active,cb){ const el=document.createElement('div'); el.className='q-item'+(active?' on':''); el.innerHTML=`<span class="q-dot"></span>${label}`; el.onclick=cb; return el; }
function setQActive(el){ document.querySelectorAll('.q-item').forEach(i=>i.classList.remove('on')); el.classList.add('on'); }
function toggleQMenu(e){ e.stopPropagation(); document.getElementById('q-menu').classList.toggle('show'); showCtrls(); }
function syncQLabel(){ if(shakaPlayer&&shakaPlayer.getConfiguration().abr.enabled) document.getElementById('q-pill').textContent='AUTO'; }

function closePlayer(){
  document.getElementById('player-view').classList.remove('open');
  clearTimeout(hideTimer);
  const v=document.getElementById('video-el');
  v.pause(); v.src=''; v.classList.remove('ready');
  if(shakaPlayer){ shakaPlayer.destroy(); shakaPlayer=null; }
  document.getElementById('q-menu').innerHTML='';
  showCtrls();
  if(document.fullscreenElement||document.webkitFullscreenElement){
    const ex=document.exitFullscreen||document.webkitExitFullscreen;
    if(ex) ex.call(document);
  }
  if(screen.orientation&&screen.orientation.unlock) screen.orientation.unlock();
}

function setSpinner(on,txt){ const el=document.getElementById('pl-spinner'); el.classList.toggle('hidden',!on); if(txt) document.getElementById('pl-spin-txt').textContent=txt; }
function setErr(on,msg){ const el=document.getElementById('pl-err'); el.classList.toggle('show',on); if(msg) document.getElementById('pl-err-msg').textContent=msg; }
function showErr(msg){ setSpinner(false); setErr(true,msg); showCtrls(); }

function openModal(){ document.getElementById('lic-in').value=gLic; document.getElementById('mpd-in').value=gMpd; document.getElementById('stream-modal').classList.add('show'); }
function closeModal(){ document.getElementById('stream-modal').classList.remove('show'); }
function copyVal(inputId,btnId){
  const inp=document.getElementById(inputId); inp.select(); inp.setSelectionRange(0,99999);
  navigator.clipboard.writeText(inp.value).then(()=>{
    const btn=document.getElementById(btnId); btn.textContent='Copied!'; btn.classList.add('copied');
    setTimeout(()=>{ btn.textContent='Copy'; btn.classList.remove('copied'); },1500);
  });
}

function esc(s){ return String(s).replace(/'/g,"\\'").replace(/"/g,'&quot;'); }

checkAuth();
loadHome();
</script>
</body>
</html>
