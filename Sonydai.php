#!/usr/bin/env php
<?php
/**
 * sonyliv.php — Live events lister (Android app API) + per-event stream-link fetcher (Safari web API)
 *   php sonyliv.php                 # interactive
 *   php sonyliv.php <ASSET_ID>      # direct
 *   php sonyliv.php <ASSET_ID> HIN
 *   php sonyliv.php --debug         # verbose HTTP logging
 *
 * Requirements: PHP 7.4+ with ext-curl, ext-json (both enabled by default)
 */

// ═══════════════════════════════════════════════════════════════════════════
//  CONFIG
// ═══════════════════════════════════════════════════════════════════════════
const APIV2  = "https://apiv2.sonyliv.com";
const APIV3  = "https://apiv3.sonyliv.com";
const ORIGIN = "https://www.sonyliv.com";

const DEFAULT_PROBE_LANG = "HIN";
const REQUEST_DELAY      = 0.8;
const DAI_URL_TEMPLATE   = "https://dai.google.com/ssai/event/%s/master.m3u8";

// ── Android-app identity (for TRAY / LIVELISTING / GETTOKEN) ──
const APP_VERSION_A = "6.12.35";
const BUILD_A       = "10491";
const UA_ANDROID    = "com.onemainstream.sonyliv.android/8.95 (Android 7.1.2; en_IN; AFTMM; Build/NS6281 )";

// ── Safari identity (ONLY for VIDEOURL/VOD stream fetch) ──
const UA_SAFARI     = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15";

const NON_LIVE_RE = '/(highlights?|interview|preview|recap|top\s*moments?|best\s*of|press\s*conference|magazine|promo|trailer|shorts?|taarak|mehta|crime\s*patrol|kbc|kaun\s*banega|episode|web\s*series|it\'?s\s*always|privilege\s*to\s*play)/i';

// ── Runtime globals ──
$REGION        = getenv("SONYLIV_REGION") ?: "MH";
$TRAY_SPORTS   = APIV3 . "/AGL/4.9/R/ENG/WEB/IN/{$REGION}/TRAY/EXTCOLLECTION/3937924064";
$TRAY_TRENDING = APIV3 . "/AGL/4.9/R/ENG/WEB/IN/{$REGION}/TRAY/EXTCOLLECTION/9014016";
$LIVELISTING   = APIV2 . "/AGL/1.4/R/ENG/WEB/IN/{$REGION}/LIVE/LIVELISTING";
$DEBUG         = false;

// ═══════════════════════════════════════════════════════════════════════════
//  UTIL
// ═══════════════════════════════════════════════════════════════════════════
function gen_device_id(): string {
    return bin2hex(random_bytes(16)) . '-' . (int)(microtime(true) * 1000);
}

function decode_body(string $data): string {
    if ($data === '') return '';

    // Brotli (if extension is installed)
    if (function_exists('brotli_uncompress')) {
        $d = @brotli_uncompress($data);
        if ($d !== false && $d !== '') return $d;
    }
    // gzip
    $d = @gzdecode($data);
    if ($d !== false && $d !== '') return $d;
    // raw deflate (zlib -15)
    $d = @gzinflate($data);
    if ($d !== false && $d !== '') return $d;

    return $data;
}

function dbg(string $msg): void {
    global $DEBUG;
    if ($DEBUG) echo "    [dbg] $msg\n";
}

function save_dbg(string $name, string $text): void {
    global $DEBUG;
    if ($DEBUG) @file_put_contents($name, $text);
}

// ═══════════════════════════════════════════════════════════════════════════
//  HTTP helpers (cURL)
// ═══════════════════════════════════════════════════════════════════════════
function http_get(string $url, array $headers, int $timeout = 25): array {
    $ch = curl_init($url);
    $hdr = [];
    foreach ($headers as $k => $v) $hdr[] = "$k: $v";

    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_HTTPHEADER     => $hdr,
        CURLOPT_TIMEOUT        => $timeout,
        CURLOPT_CONNECTTIMEOUT => 15,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_SSL_VERIFYPEER => true,
        CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_USERAGENT      => '', // individual UA set via header
    ]);

    $body = curl_exec($ch);
    $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $err  = curl_error($ch);
    curl_close($ch);

    if ($body === false) {
        return ['ok' => false, 'code' => 0, 'body' => '', 'error' => $err];
    }
    return ['ok' => true, 'code' => $code, 'body' => $body, 'error' => ''];
}

function http_post(string $url, array $headers, string $body, int $timeout = 60): array {
    $ch = curl_init($url);
    $hdr = [];
    foreach ($headers as $k => $v) $hdr[] = "$k: $v";

    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_HTTPHEADER     => $hdr,
        CURLOPT_TIMEOUT        => $timeout,
        CURLOPT_CONNECTTIMEOUT => 15,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_SSL_VERIFYPEER => true,
        CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => $body,
        CURLOPT_USERAGENT      => '',
    ]);

    $resp = curl_exec($ch);
    $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $err  = curl_error($ch);
    curl_close($ch);

    if ($resp === false) {
        return ['ok' => false, 'code' => 0, 'body' => '', 'error' => $err];
    }
    return ['ok' => true, 'code' => $code, 'body' => $resp, 'error' => ''];
}

// ═══════════════════════════════════════════════════════════════════════════
//  EVENT FETCH (Android-app headers)
// ═══════════════════════════════════════════════════════════════════════════
function android_headers(string $device_id, string $sec_tok = ''): array {
    $h = [
        'User-Agent'      => UA_ANDROID,
        'Accept'          => 'application/json, text/plain, */*',
        'Accept-Encoding' => 'gzip, deflate',
        'Accept-Language' => 'en-IN,en-US;q=0.9',
        'Origin'          => ORIGIN,
        'Referer'         => ORIGIN . '/',
        'x-via-device'    => 'true',
        'app_version'     => APP_VERSION_A,
        'build_number'    => BUILD_A,
        'device_id'       => $device_id,
        'session_id'      => bin2hex(random_bytes(16)) . '-' . (int)(microtime(true) * 1000),
    ];
    if ($sec_tok !== '') $h['security_token'] = $sec_tok;
    return $h;
}

function http_get_json(string $url, string $sec_tok = '', ?string $device_id = null, string $tag = ''): ?array {
    $device_id = $device_id ?? gen_device_id();
    $h   = android_headers($device_id, $sec_tok);
    $res = http_get($url, $h, 25);

    dbg("$tag: HTTP {$res['code']} len=" . strlen($res['body']) . " url=" . substr($url, 0, 110));

    if (!$res['ok']) {
        echo "    [!] $tag: cURL error: {$res['error']}\n";
        return null;
    }
    if ($res['code'] !== 200) {
        echo "    [!] $tag: HTTP {$res['code']}\n";
        save_dbg("dbg_{$tag}_err.txt", substr($res['body'], 0, 2000));
        return null;
    }

    $txt = decode_body($res['body']);
    save_dbg("dbg_{$tag}.json", $txt);

    $j = json_decode($txt, true);
    return is_array($j) ? $j : null;
}

function get_sec_tok(): string {
    $url = APIV2 . "/AGL/1.5/A/ENG/FIRE_TV/IN/GETTOKEN";
    try {
        $res = http_get($url, [
            'Host'       => 'apiv2.sonyliv.com',
            'User-Agent' => 'okhttp/3.14.9',
        ], 15);
        dbg("GETTOKEN: HTTP {$res['code']}");
        if (!$res['ok']) {
            echo "    [!] GETTOKEN: cURL error: {$res['error']}\n";
            return '';
        }
        $txt = decode_body($res['body']);
        $j   = json_decode($txt, true);
        $tok = (string)($j['resultObj'] ?? '');
        dbg("GETTOKEN result: " . substr($tok, 0, 40) . "...");
        return $tok;
    } catch (Throwable $e) {
        echo "    [!] GETTOKEN: " . get_class($e) . ": " . $e->getMessage() . "\n";
        return '';
    }
}

function pick_logo(array $m): string {
    $emf = $m['emfAttributes'] ?? [];
    $cands = [
        $m['portrait_thumb']   ?? null, $emf['portrait_thumb']   ?? null,
        $m['poster_portrait']  ?? null, $emf['poster_portrait']  ?? null,
        $m['thumbnail']        ?? null, $emf['thumbnail']        ?? null,
        $m['masthead_logo']    ?? null, $emf['masthead_logo']    ?? null,
        $m['landscape_thumb']  ?? null, $emf['landscape_thumb']  ?? null,
        $m['imageUrl']         ?? null, $m['image']              ?? null,
    ];
    foreach (($m['pictures'] ?? []) as $pic) {
        if (is_array($pic)) {
            $cands[] = $pic['url']             ?? null;
            $cands[] = $pic['imageUrl']        ?? null;
            $cands[] = $pic['portrait_thumb']  ?? null;
            $cands[] = $pic['landscape_thumb'] ?? null;
        }
    }
    foreach ($cands as $c) {
        if (is_string($c) && strncmp(trim($c), 'http', 4) === 0) {
            return trim($c);
        }
    }
    return '';
}

function walk_containers(array $containers, array &$out, bool $live_only = true): void {
    foreach ($containers as $c) {
        if (!is_array($c)) continue;
        if (!empty($c['containers'])) {
            walk_containers($c['containers'], $out, $live_only);
        }

        $m   = $c['metadata'] ?? [];
        $cid = trim((string)($c['id'] ?? ($m['contentId'] ?? '')));
        if ($cid === '') continue;

        $league = trim((string)($m['title'] ?? ($m['seriesTitle'] ?? '')));
        $match  = trim((string)($m['episodeTitle'] ?? ''));
        $title  = $match !== '' ? $match : $league;
        if ($title === '') continue;

        $is_live = !empty($m['isLive']) || !empty($m['isOnAir']) || !empty($m['isLiveEvent']);
        if ($live_only && !$is_live) continue;

        $ctype   = $m['contentSubtype'] ?? ($m['objectSubtype'] ?? '');
        $is_show = in_array(strtoupper((string)$ctype), ['SHOW','SERIES','TVSHOW','TVSERIES','EPISODE'], true);

        $out[] = [
            'id'       => $cid,
            'title'    => $title,
            'league'   => $league !== $title ? $league : '',
            'live'     => $is_live,
            'ctype'    => (string)$ctype,
            'genres'   => $m['genres'] ?? [],
            'is_show'  => $is_show,
            'duration' => $m['duration'] ?? '',
            'logo'     => pick_logo($m),
            'start'    => $m['startDate'] ?? ($m['broadcastDate'] ?? ''),
            'end'      => $m['endDate'] ?? '',
        ];
    }
}

function fetch_tray(string $base_url, string $sec_tok, string $device_id, string $tag, bool $live_only = true): array {
    $url  = $base_url . "?layout=portrait_layout&SSR=false&from=0&to=30&kids_safe=false";
    $data = http_get_json($url, $sec_tok, $device_id, $tag);
    if (!$data) return [];
    if (($data['resultCode'] ?? '') !== 'OK') {
        echo "    [!] $tag: resultCode=" . ($data['resultCode'] ?? 'null') . "\n";
        return [];
    }
    $out = [];
    walk_containers($data['resultObj']['containers'] ?? [], $out, $live_only);
    echo "    [+] $tag: " . count($out) . " item(s)\n";
    return $out;
}

function fetch_livelisting(string $sec_tok, string $device_id): array {
    global $LIVELISTING;
    $url  = $LIVELISTING . "?SSR=false&from=0&to=30&kids_safe=false";
    $data = http_get_json($url, $sec_tok, $device_id, "livelisting");
    if (!$data) return [];
    if (($data['resultCode'] ?? '') !== 'OK') {
        echo "    [!] livelisting: resultCode=" . ($data['resultCode'] ?? 'null') . "\n";
        return [];
    }
    $out = [];
    walk_containers($data['resultObj']['containers'] ?? [], $out, true);
    echo "    [+] livelisting: " . count($out) . " item(s)\n";
    return $out;
}

function is_real_live_match(array $item): bool {
    $title = trim((string)($item['title'] ?? ''));
    if ($title === '' || preg_match(NON_LIVE_RE, $title)) return false;
    if (empty($item['live']) || !empty($item['is_show'])) return false;

    $ctype = strtoupper((string)($item['ctype'] ?? ''));
    if (in_array($ctype, ['SHOW','SERIES','TVSHOW','TVSERIES','EPISODE',
                          'CLIP','SHORT','SPORTS_CLIPS','VOD','HIGHLIGHT','HIGHLIGHTS'], true)) {
        return false;
    }

    $tl = strtolower($title);
    if (in_array($ctype, ['LIVE_SPORT','LIVE','EVENT','MATCH','FULL_MATCH'], true)) return true;
    foreach ([' vs ', ' v ', ' vs. ', ' v/s '] as $needle) {
        if (strpos($tl, $needle) !== false) return true;
    }
    return false;
}

function get_live_events(string $device_id): array {
    global $REGION, $TRAY_SPORTS, $TRAY_TRENDING;

    echo "[*] Region: $REGION\n";
    $sec_tok = get_sec_tok();
    echo "[*] Security token: " . ($sec_tok !== '' ? 'OK' : 'MISSING') . "\n\n";

    $items = [];
    echo "[*] Fetching sources...\n";
    $items = array_merge($items, fetch_tray($TRAY_SPORTS,   $sec_tok, $device_id, "sports",   true));
    $items = array_merge($items, fetch_tray($TRAY_TRENDING, $sec_tok, $device_id, "trending", true));
    $items = array_merge($items, fetch_livelisting($sec_tok, $device_id));

    if (empty($items)) {
        echo "\n[*] Strict-live empty → retrying without live filter...\n";
        $items = array_merge($items, fetch_tray($TRAY_SPORTS,   $sec_tok, $device_id, "sports_rlx",   false));
        $items = array_merge($items, fetch_tray($TRAY_TRENDING, $sec_tok, $device_id, "trending_rlx", false));
    }

    // Dedupe
    $seen = [];
    $uniq = [];
    foreach ($items as $it) {
        if (isset($seen[$it['id']])) continue;
        $seen[$it['id']] = true;
        $uniq[] = $it;
    }

    echo "\n[*] Total unique items: " . count($uniq) . "\n";

    $live = array_values(array_filter($uniq, 'is_real_live_match'));
    echo "[*] Strict live matches  : " . count($live) . "\n";

    if (empty($live)) {
        $live = array_values(array_filter($uniq, function ($it) {
            return !empty($it['live'])
                && !preg_match(NON_LIVE_RE, (string)($it['title'] ?? ''));
        }));
        echo "[*] Relaxed live events : " . count($live) . "\n";
    }

    return $live;
}

// ═══════════════════════════════════════════════════════════════════════════
//  STREAM FETCH (Safari + WEB/IN)
// ═══════════════════════════════════════════════════════════════════════════
function safari_headers(string $device_id): array {
    return [
        'accept'          => '*/*',
        'accept-language' => 'en-IN,en;q=0.9',
        'accept-encoding' => 'gzip, deflate, br',
        'user-agent'      => UA_SAFARI,
        'referer'         => ORIGIN . '/',
        'origin'          => ORIGIN,
        'connection'      => 'keep-alive',
        'sec-fetch-site'  => 'same-site',
        'sec-fetch-mode'  => 'cors',
        'sec-fetch-dest'  => 'empty',
        'device_id'       => $device_id,
        'advertiserid'    => $device_id,
        'app_version'     => '3.8.14',
        'x-via-device'    => 'true',
        'content-type'    => 'application/json',
    ];
}

function build_query(string $asset_id, string $audio, string $device_id): array {
    return [
        'audio'    => $audio,
        'deviceId' => $device_id,
        'assetId'  => $asset_id,
        'platform' => 'web',
    ];
}

function build_post_body(string $asset_id, string $device_id): array {
    return [
        'adsParams' => [
            'Idtype'  => 'uuid',
            'rdid'    => $device_id,
            'Is_lat'  => '0',
            'appV'    => '3.8.14',
            'VID'     => $asset_id,
            'spty'    => 'guest',
            'preroll' => false,
            'ppid'    => $device_id,
        ],
        'gId'              => '',
        'hasLAURLEnabled'  => true,
        'platform'         => 'web',
        'deviceId'         => $device_id,
        'actionType'       => 'play',
        'browser'          => 'safari',
        'assetId'          => (int)$asset_id,
        'os'               => 'macos',
    ];
}

function call_api(string $asset_id, string $audio, string $device_id, ?string $save_path = null): ?array {
    global $REGION;
    $url     = APIV2 . "/AGL/5.0/A/ENG/WEB/IN/{$REGION}/CONTENT/VIDEOURL/VOD/{$asset_id}/freepreview";
    $headers = safari_headers($device_id);
    $params  = build_query($asset_id, $audio, $device_id);
    $full    = $url . '?' . http_build_query($params);

    $res = http_get($full, $headers, 60);
    if (!$res['ok']) {
        echo "    [!] Network error (GET): {$res['error']}\n";
        return null;
    }

    $body_text = decode_body($res['body']);

    if ($res['code'] !== 200) {
        echo "    [!] GET {$res['code']}, retrying as POST ...\n";
        $body = json_encode(build_post_body($asset_id, $device_id), JSON_UNESCAPED_SLASHES);
        $post_url = $url . '?audio=' . urlencode($audio);
        $res2 = http_post($post_url, $headers, $body, 60);
        if (!$res2['ok']) {
            echo "    [!] Network error (POST): {$res2['error']}\n";
            return null;
        }
        $body_text = decode_body($res2['body']);
    }

    if ($save_path !== null) {
        @file_put_contents($save_path, $body_text);
    }

    $j = json_decode($body_text, true);
    return is_array($j) ? $j : null;
}

function dai_url(string $key): string {
    return $key !== '' ? sprintf(DAI_URL_TEMPLATE, $key) : '';
}

function fetch_streams(string $asset_id, string $probe_lang, string $device_id): ?array {
    echo "\n[*] Asset ID   : $asset_id\n";
    echo "[*] Probe Lang : $probe_lang\n\n";

    echo "[*] Step 1: probing with $probe_lang ...\n";
    $first = call_api($asset_id, $probe_lang, $device_id, "raw_{$asset_id}_{$probe_lang}.json");

    if (!$first || empty($first['resultObj'])) {
        echo "[!] No resultObj. Response preview:\n";
        echo $first ? substr(json_encode($first, JSON_PRETTY_PRINT), 0, 1200) : "(none)";
        echo "\n";
        return null;
    }

    $langs_raw  = $first['resultObj']['audioLanguages'] ?? [];
    $lang_codes = [];
    foreach ($langs_raw as $x) {
        if (!empty($x['audioLanguageName'])) $lang_codes[] = $x['audioLanguageName'];
    }

    if (empty($lang_codes)) {
        $lang_codes = [$probe_lang];
        echo "[!] No audioLanguages — using probe only: $probe_lang\n";
    } else {
        echo "[*] Found " . count($lang_codes) . " languages: " . implode(', ', $lang_codes) . "\n\n";
    }

    $results = [];
    $total   = count($lang_codes);

    foreach ($lang_codes as $idx => $code) {
        $n = $idx + 1;
        echo "[$n/$total] Requesting $code ...\n";

        if ($code === $probe_lang && !empty($first['resultObj'])) {
            $r = $first;
        } else {
            usleep((int)(REQUEST_DELAY * 1000000));
            $r = call_api($asset_id, $code, $device_id, "raw_{$asset_id}_{$code}.json");
        }

        if (!$r || empty($r['resultObj'])) {
            echo "    [!] No resultObj for $code\n";
            $results[$code] = ['dai_url' => '', 'dai_asset_key' => '', 'video_url' => ''];
            continue;
        }

        $obj = $r['resultObj'];
        $key = (string)($obj['dai_asset_key'] ?? '');
        $url = (string)($obj['videoURL'] ?? '');
        $dai = dai_url($key);

        $results[$code] = [
            'dai_asset_key' => $key,
            'dai_url'       => $dai,
            'video_url'     => $url,
        ];

        echo "    DAI URL   : " . ($dai !== '' ? $dai : '(no dai_asset_key)') . "\n";
        echo "    Video URL : " . ($url !== '' ? $url : '(empty)') . "\n\n";
    }

    echo str_repeat("=", 70) . "\n";
    echo "SUMMARY  (per language)\n";
    echo str_repeat("=", 70) . "\n";
    foreach ($lang_codes as $code) {
        $r = $results[$code] ?? [];
        $d = $r['dai_url']   ?? '';
        $v = $r['video_url'] ?? '';
        echo "\n[$code]\n";
        echo "  DAI   : " . ($d !== '' ? $d : '-') . "\n";
        echo "  Video : " . ($v !== '' ? $v : '-') . "\n";
    }

    echo "\n" . str_repeat("=", 70) . "\n";
    echo "DAI URLs  (LANG=dai_url)\n";
    echo str_repeat("=", 70) . "\n";
    foreach ($lang_codes as $code) {
        $d = $results[$code]['dai_url'] ?? '';
        echo "$code=" . $d . "\n";
    }

    $summary = [
        'asset_id'  => $asset_id,
        'device_id' => $device_id,
        'languages' => $lang_codes,
        'results'   => $results,
    ];
    @file_put_contents("summary_{$asset_id}.json",
        json_encode($summary, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES));

    echo "\n[+] Saved: summary_{$asset_id}.json\n";
    return $results;
}

// ═══════════════════════════════════════════════════════════════════════════
//  UI
// ═══════════════════════════════════════════════════════════════════════════
function print_events(array $items): void {
    if (empty($items)) {
        echo "❌ Koi live event nahi mila.\n";
        return;
    }
    echo "╔" . str_repeat("═", 70) . "╗\n";
    echo "║  🔴 " . count($items) . " LIVE EVENT(S) FOUND\n";
    echo "╚" . str_repeat("═", 70) . "╝\n\n";

    foreach ($items as $i => $it) {
        $n    = $i + 1;
        $mark = !empty($it['live']) ? '🔴 LIVE' : '⏳ UPCOMING';
        printf("[%2d] %s   [%s]\n", $n, $it['title'], $mark);
        if (!empty($it['league']) && $it['league'] !== $it['title']) {
            echo "     League   : {$it['league']}\n";
        }
        echo "     ID       : {$it['id']}\n";
        if (!empty($it['ctype'])) {
            echo "     Type     : {$it['ctype']}\n";
        }
        if (!empty($it['start'])) {
            echo "     Start    : {$it['start']}\n";
        }
        $logo = $it['logo'] ?? '';
        echo "     Image    : " . ($logo !== '' ? $logo : '(no image)') . "\n";
        echo "\n";
    }
}

function choose_event(array $items): ?array {
    if (empty($items)) return null;
    $n_items = count($items);

    while (true) {
        echo "Event number daalein (1-$n_items, 0 to exit): ";
        $raw = fgets(STDIN);
        if ($raw === false) {
            echo "\n[!] Exiting.\n";
            return null;
        }
        $raw = trim($raw);

        if ($raw === '0') return null;
        if (!ctype_digit($raw)) {
            echo "  [!] Sirf number daalein.\n";
            continue;
        }
        $n = (int)$raw;
        if ($n >= 1 && $n <= $n_items) return $items[$n - 1];
        echo "  [!] 1 se $n_items ke beech choose karein.\n";
    }
}

// ═══════════════════════════════════════════════════════════════════════════
//  MAIN
// ═══════════════════════════════════════════════════════════════════════════
function parse_cli(array $argv): array {
    global $DEBUG;

    $args  = [];
    $flags = [];
    foreach (array_slice($argv, 1) as $a) {
        if ($a !== '' && $a[0] === '-') $flags[] = $a;
        else $args[] = $a;
    }

    if (in_array('-v', $flags, true) || in_array('--debug', $flags, true)) {
        $DEBUG = true;
        echo "[*] Debug mode ON\n\n";
    }

    if (count($args) >= 1) {
        $aid = trim($args[0]);
        if (!ctype_digit($aid)) {
            echo "[!] ASSET_ID must be numeric. Got: " . var_export($aid, true) . "\n";
            exit(1);
        }
        $probe = count($args) >= 2 ? strtoupper(trim($args[1])) : DEFAULT_PROBE_LANG;
        return [$aid, $probe];
    }

    return [null, DEFAULT_PROBE_LANG];
}

function main(): void {
    global $argv;

    [$asset_id, $probe_lang] = parse_cli($argv);
    $device_id = gen_device_id();

    if ($asset_id === null) {
        echo "[*] Fetching SonyLIV live events...\n\n";
        $events = get_live_events($device_id);

        if (empty($events)) {
            echo "\n❌ Koi live event nahi mila.\n";
            echo "   Try karo:\n";
            echo "     SONYLIV_REGION=DL php sonyliv.php\n";
            echo "     SONYLIV_REGION=KA php sonyliv.php\n";
            echo "     php sonyliv.php --debug       (HTTP details)\n";
            echo "   Ya direct ID do: php sonyliv.php <ASSET_ID> [LANG]\n";
            exit(1);
        }

        print_events($events);
        $chosen = choose_event($events);
        if (!$chosen) {
            echo "[!] Exit.\n";
            return;
        }
        $asset_id = $chosen['id'];
        echo "\n[+] Selected: {$chosen['title']}  (ID: $asset_id)\n";
    }

    fetch_streams($asset_id, $probe_lang, $device_id);
}

main();
