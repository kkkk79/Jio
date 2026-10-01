<?php
/**
 * Plusbox TV — Full Stream Engine
 * Endpoints:
 *   ?action=channels           → JSON list of all channels
 *   ?action=token&ch=BTV       → JSON with fresh token + stream URL
 *   ?action=playlist           → Download full .m3u8 playlist (all channels)
 *   ?action=proxy&ch=BTV       → Transparent HLS proxy (eliminates Referer issues)
 *   ?action=health             → System health check
 */

set_time_limit(60);
error_reporting(0);
ini_set('display_errors', 0);

// ─── CONFIG ──────────────────────────────────────────────────────────────────
define('BASE_URL',      'https://plusbox.tv');
define('BACKEND_URL',   'https://backend.plusbox.tv');
define('TOKEN_TTL',     300);   // seconds to cache a token before re-fetching
define('CACHE_DIR',     __DIR__ . '/cache');
define('CURL_TIMEOUT',  10);
define('USER_AGENT',    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36');

// ─── CACHE SETUP ─────────────────────────────────────────────────────────────
if (!is_dir(CACHE_DIR)) {
    mkdir(CACHE_DIR, 0755, true);
}

// ─── CHANNEL BLACKLIST (403 / CDN-locked channels) ────────────────────────────
// A channel is blacklisted when the CDN returns 403 on its stream URL even with
// a valid token — meaning it is geo-locked or plan-restricted at the CDN edge.
// Blacklist entries expire after BLACKLIST_TTL seconds so a future plan change
// or geo unlock is picked up automatically.
define('BLACKLIST_TTL', 3600);   // 1 hour

function blacklistChannel(string $channel, string $reason = '403'): void {
    $file = CACHE_DIR . '/bl_' . preg_replace('/[^a-zA-Z0-9_]/', '', $channel) . '.json';
    file_put_contents($file, json_encode([
        'channel' => $channel,
        'reason'  => $reason,
        'ts'      => time(),
    ]));
}

function isBlacklisted(string $channel): bool {
    $file = CACHE_DIR . '/bl_' . preg_replace('/[^a-zA-Z0-9_]/', '', $channel) . '.json';
    if (!file_exists($file)) return false;
    $data = json_decode(file_get_contents($file), true);
    return (time() - ($data['ts'] ?? 0)) < BLACKLIST_TTL;
}

function clearBlacklist(string $channel): void {
    $file = CACHE_DIR . '/bl_' . preg_replace('/[^a-zA-Z0-9_]/', '', $channel) . '.json';
    @unlink($file);
}

function getAllBlacklisted(): array {
    $files  = glob(CACHE_DIR . '/bl_*.json') ?: [];
    $result = [];
    foreach ($files as $f) {
        $data = json_decode(file_get_contents($f), true);
        if (!empty($data['channel']) && (time() - ($data['ts'] ?? 0)) < BLACKLIST_TTL) {
            $result[] = $data['channel'];
        }
    }
    return $result;
}

// ─── ROUTER ──────────────────────────────────────────────────────────────────
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(204);
    exit;
}

$action  = strtolower(trim($_GET['action'] ?? 'channels'));
$channel = trim($_GET['ch'] ?? $_GET['channel'] ?? '');

switch ($action) {
    case 'channels':
        actionChannels();
        break;
    case 'token':
        if (empty($channel)) jsonError('Missing ?ch= parameter', 400);
        actionToken($channel);
        break;
    case 'playlist':
    case 'm3u':
        actionPlaylist();
        break;
    case 'proxy':
        if (empty($channel)) jsonError('Missing ?ch= parameter', 400);
        actionProxy($channel);
        break;
    case 'health':
        actionHealth();
        break;
    case 'scan':
        // Probe all channels and return which are locked vs live
        actionScan();
        break;
    case 'clearlock':
        // Clear blacklist for one channel (?ch=Pogo) or all (?ch=all)
        if ($channel === 'all') {
            foreach (glob(CACHE_DIR . '/bl_*.json') ?: [] as $f) @unlink($f);
            header('Content-Type: application/json');
            echo json_encode(['status' => 'ok', 'cleared' => 'all']);
        } else {
            clearBlacklist($channel);
            header('Content-Type: application/json');
            echo json_encode(['status' => 'ok', 'cleared' => $channel]);
        }
        break;
    default:
        jsonError("Unknown action: $action", 404);
}

// ─── ACTION: CHANNELS ────────────────────────────────────────────────────────
function actionChannels(): void {
    header('Content-Type: application/json; charset=utf-8');
    $channels = fetchChannels();
    echo json_encode([
        'status'   => 'ok',
        'count'    => count($channels),
        'channels' => $channels,
    ], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
}

// ─── ACTION: TOKEN (single channel) ──────────────────────────────────────────
function actionToken(string $channel): void {
    header('Content-Type: application/json; charset=utf-8');

    // If this channel was previously confirmed 403 at stream level, say so immediately
    if (isBlacklisted($channel)) {
        echo json_encode([
            'status'  => 'locked',
            'channel' => $channel,
            'reason'  => 'Channel is geo-locked or plan-restricted (CDN 403). Not available on this account.',
            'retry_after' => BLACKLIST_TTL . 's',
        ], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES);
        return;
    }

    $token = getToken($channel);
    if (!$token) {
        jsonError("Token fetch failed for channel: $channel — token endpoint returned no valid token", 502);
    }

    $streamUrl = buildStreamUrl($channel, $token);
    $proxyUrl  = buildProxyUrl($channel);

    // Probe the stream URL with a HEAD request to detect CDN-level 403 before
    // handing the URL to the client — catches plan-locked channels up front.
    $probeHeaders = buildUpstreamHeaders();
    [, $probeCode] = curlHead($streamUrl, $probeHeaders);

    if ($probeCode === 403) {
        blacklistChannel($channel, 'CDN 403 on stream probe');
        echo json_encode([
            'status'  => 'locked',
            'channel' => $channel,
            'reason'  => 'Channel is geo-locked or plan-restricted (CDN returned 403). Token was valid but stream access denied.',
            'token'   => $token,            // include for debugging
            'stream_url' => $streamUrl,     // include for debugging
            'retry_after' => BLACKLIST_TTL . 's',
        ], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES);
        return;
    }

    echo json_encode([
        'status'      => 'ok',
        'channel'     => $channel,
        'token'       => $token,
        'stream_url'  => $streamUrl,
        'proxy_url'   => $proxyUrl,
        'expires_in'  => TOKEN_TTL . 's',
        'probe_code'  => $probeCode,        // 200 = confirmed live
        'generated'   => date('Y-m-d H:i:s T'),
    ], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES);
}

// ─── ACTION: FULL M3U PLAYLIST ───────────────────────────────────────────────
function actionPlaylist(): void {
    $mode = strtolower(trim($_GET['mode'] ?? 'proxy'));  // proxy | direct
    $channels = fetchChannels();

    if (empty($channels)) {
        jsonError('Channel list is empty — upstream API may be down', 502);
    }

    // Parallel token fetch for all channels
    $tokens = fetchAllTokensParallel($channels);

    header('Content-Type: application/vnd.apple.mpegurl; charset=utf-8');
    header('Content-Disposition: attachment; filename="plusbox_' . date('Ymd_His') . '.m3u"');

    echo "#EXTM3U x-tvg-url=\"\" url-tvg=\"\"\n\n";

    $count = 0;
    foreach ($channels as $idx => $ch) {
        $id    = trim($ch['data_name'] ?? $ch['id'] ?? '');
        $name  = trim($ch['name']      ?? $id);
        $logo  = trim($ch['icon']      ?? $ch['logo'] ?? '');
        $group = trim($ch['category']  ?? $ch['group'] ?? 'General');

        if (!preg_match('/^https?:\/\//', $logo) && !empty($logo)) {
            $logo = BASE_URL . '/' . ltrim($logo, '/');
        }

        $token = $tokens[$idx] ?? '';
        if (empty($token) || empty($id)) continue;

        if ($mode === 'proxy') {
            $url = buildProxyUrl($id);
        } else {
            $url = buildStreamUrl($id, $token);
        }

        echo "#EXTINF:-1 tvg-id=\"{$id}\" tvg-logo=\"{$logo}\" group-title=\"{$group}\", {$name}\n";

        if ($mode === 'direct') {
            // Pass Referer so players that support custom headers can use it
            echo "#EXTVLCOPT:http-referrer=https://plusbox.tv/\n";
            echo "#EXTVLCOPT:http-user-agent=" . USER_AGENT . "\n";
        }

        echo "{$url}\n\n";
        $count++;
    }

    // Trailer comment so the M3U isn't empty on total failure
    if ($count === 0) {
        echo "# No streams could be resolved — check token endpoint\n";
    }
}

// ─── ACTION: SCAN ALL CHANNELS ───────────────────────────────────────────────
/**
 * Probes every channel with HEAD requests in parallel.
 * Returns { live: [...], locked: [...], error: [...] }
 * Locked channels are automatically blacklisted.
 * Expensive — call once, cache the result client-side.
 */
function actionScan(): void {
    header('Content-Type: application/json; charset=utf-8');

    $channels = fetchChannels();
    if (empty($channels)) {
        jsonError('Channel list empty', 502);
    }

    // Fetch tokens for all channels in parallel first
    $tokens = fetchAllTokensParallel($channels);

    // Now probe every stream URL with HEAD — parallel again
    $mh      = curl_multi_init();
    $handles = [];
    $upHeaders = buildUpstreamHeaders();

    foreach ($channels as $idx => $ch) {
        $id    = trim($ch['data_name'] ?? '');
        $token = $tokens[$idx] ?? '';
        if (empty($id) || empty($token)) continue;

        $url = buildStreamUrl($id, $token);
        $c   = curl_init();
        curl_setopt_array($c, [
            CURLOPT_URL            => $url,
            CURLOPT_NOBODY         => true,       // HEAD only
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_SSL_VERIFYPEER => false,
            CURLOPT_TIMEOUT        => 8,
            CURLOPT_FOLLOWLOCATION => true,
            CURLOPT_HTTPHEADER     => $upHeaders,
        ]);
        $handles[$idx] = ['handle' => $c, 'id' => $id, 'name' => $ch['name'] ?? $id];
        curl_multi_add_handle($mh, $c);
    }

    $running = null;
    do {
        curl_multi_exec($mh, $running);
        if ($running) curl_multi_select($mh, 0.5);
    } while ($running > 0);

    $live   = [];
    $locked = [];
    $errors = [];

    foreach ($handles as $idx => $entry) {
        $code = (int) curl_getinfo($entry['handle'], CURLINFO_HTTP_CODE);
        $err  = curl_error($entry['handle']);
        curl_multi_remove_handle($mh, $entry['handle']);

        if ($code === 200 || $code === 206) {
            clearBlacklist($entry['id']);
            $live[] = ['id' => $entry['id'], 'name' => $entry['name'], 'code' => $code];
        } elseif ($code === 403) {
            blacklistChannel($entry['id'], 'scan:403');
            $locked[] = ['id' => $entry['id'], 'name' => $entry['name'], 'code' => 403, 'reason' => 'CDN 403 — geo or plan locked'];
        } else {
            $errors[] = ['id' => $entry['id'], 'name' => $entry['name'], 'code' => $code, 'curl_error' => $err ?: null];
        }
    }

    curl_multi_close($mh);

    echo json_encode([
        'status'       => 'ok',
        'scanned'      => count($handles),
        'live_count'   => count($live),
        'locked_count' => count($locked),
        'error_count'  => count($errors),
        'live'         => $live,
        'locked'       => $locked,
        'errors'       => $errors,
        'scanned_at'   => date('Y-m-d H:i:s T'),
    ], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
}
/**
 * Proxies the master .m3u8 transparently.
 * - Threads x-sid session cookie forward
 * - Forwards Range header for seek support
 * - Auto-busts cached token and retries once on upstream 403
 * - Rewrites all segment/sub-playlist URLs through ?action=seg
 */
function actionProxy(string $channel): void {
    $token = getToken($channel);
    if (!$token) {
        http_response_code(502);
        header('Content-Type: text/plain');
        echo "# Token unavailable for channel: $channel\n# Check token endpoint and channel ID.";
        exit;
    }

    $streamUrl = buildStreamUrl($channel, $token);
    $reqHeaders = buildUpstreamHeaders();

    [$m3u8, $httpCode, $upHeaders] = curlGetWithMeta($streamUrl, $reqHeaders);

    // 403 = token expired mid-cache window — bust cache, fetch fresh, retry once
    if ($httpCode === 403 || ($httpCode === 200 && str_contains($m3u8, 'Access denied'))) {
        $cacheFile = CACHE_DIR . '/token_' . preg_replace('/[^a-zA-Z0-9_]/', '', $channel) . '.json';
        @unlink($cacheFile);

        $token = getToken($channel);
        if ($token) {
            $streamUrl = buildStreamUrl($channel, $token);
            [$m3u8, $httpCode, $upHeaders] = curlGetWithMeta($streamUrl, $reqHeaders);
        }
    }

    if ($httpCode !== 200 || empty($m3u8)) {
        http_response_code(502);
        header('Content-Type: text/plain');
        echo "# Upstream returned HTTP $httpCode for $channel\n# Stream URL: $streamUrl";
        exit;
    }

    // Thread the x-sid session header downstream for sticky session support
    if (!empty($upHeaders['x-sid'])) {
        header('X-Upstream-Sid: ' . $upHeaders['x-sid']);
    }

    // Build self-referencing proxy base for segment rewrites
    $streamBase = preg_replace('/\/[^\/]*$/', '/', $streamUrl);
    $selfUrl    = (isset($_SERVER['HTTPS']) ? 'https' : 'http')
                . '://' . $_SERVER['HTTP_HOST']
                . strtok($_SERVER['REQUEST_URI'], '?');

    // Encode the x-sid into segment proxy calls so the CDN gets sticky session
    $sidParam = !empty($upHeaders['x-sid']) ? '&sid=' . urlencode($upHeaders['x-sid']) : '';

    // Rewrite sub-playlists (relative)
    $m3u8 = preg_replace_callback(
        '/^((?!#)(?!https?:\/\/).+\.m3u8[^\s]*)$/m',
        fn($m) => $selfUrl . '?action=seg&url=' . urlencode($streamBase . $m[1]) . $sidParam,
        $m3u8
    );

    // Rewrite media segments (relative) — fMP4, TS, AAC, MP4, M4S
    $m3u8 = preg_replace_callback(
        '/^((?!#)(?!https?:\/\/).+\.(ts|aac|mp4|fmp4|cmfv|cmfa|m4s|cmft)(\?[^\s]*)?)$/m',
        fn($m) => $selfUrl . '?action=seg&url=' . urlencode($streamBase . $m[1]) . $sidParam,
        $m3u8
    );

    // Rewrite media segments (absolute URLs already in the manifest)
    $m3u8 = preg_replace_callback(
        '/^(https?:\/\/.+\.(ts|aac|mp4|fmp4|cmfv|cmfa|m4s|cmft)(\?[^\s]*)?)$/m',
        fn($m) => $selfUrl . '?action=seg&url=' . urlencode($m[1]) . $sidParam,
        $m3u8
    );

    // Rewrite absolute sub-playlist URLs
    $m3u8 = preg_replace_callback(
        '/^(https?:\/\/.+\.m3u8[^\s]*)$/m',
        fn($m) => $selfUrl . '?action=seg&url=' . urlencode($m[1]) . $sidParam,
        $m3u8
    );

    header('Content-Type: application/vnd.apple.mpegurl');
    header('Cache-Control: no-cache, no-store, must-revalidate');
    header('Pragma: no-cache');
    header('Access-Control-Allow-Origin: *');
    header('Access-Control-Expose-Headers: X-Upstream-Sid');
    echo $m3u8;
}

// ─── ACTION: SEGMENT PROXY ───────────────────────────────────────────────────
// Streams TS/fMP4/M4S segments and sub-playlists — handles Range, x-sid, 206
if (($action ?? '') === 'seg') {
    $segUrl = urldecode($_GET['url'] ?? '');
    $sid    = urldecode($_GET['sid'] ?? '');

    if (empty($segUrl) || !preg_match('/^https?:\/\//', $segUrl)) {
        http_response_code(400);
        header('Content-Type: text/plain');
        echo 'Bad segment URL';
        exit;
    }

    // Whitelist: only proxy to known backends — prevents open-proxy abuse
    $allowedHosts = [
        parse_url(BACKEND_URL, PHP_URL_HOST),
        parse_url(BASE_URL,    PHP_URL_HOST),
    ];
    $segHost = parse_url($segUrl, PHP_URL_HOST);
    if (!in_array($segHost, $allowedHosts, true) && !str_ends_with($segHost, '.plusbox.tv')) {
        http_response_code(403);
        header('Content-Type: text/plain');
        echo 'Host not allowed: ' . $segHost;
        exit;
    }

    $upstreamHeaders = [
        'Referer: '    . BACKEND_URL . '/',
        'Origin: '     . BACKEND_URL,
        'User-Agent: ' . USER_AGENT,
    ];

    // Thread x-sid for sticky CDN sessions
    if (!empty($sid)) {
        $upstreamHeaders[] = 'X-Vsaas-Session: ' . $sid;
        $upstreamHeaders[] = 'X-Sid: ' . $sid;
    }

    // Forward Range header so seeking works in players (HLS byte-range segments)
    $rangeHeader = $_SERVER['HTTP_RANGE'] ?? '';
    if (!empty($rangeHeader)) {
        $upstreamHeaders[] = 'Range: ' . $rangeHeader;
    }

    $ch = curl_init($segUrl);
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_SSL_VERIFYPEER => false,
        CURLOPT_TIMEOUT        => 30,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_ENCODING       => '',          // Accept gzip/br from CDN
        CURLOPT_HTTPHEADER     => $upstreamHeaders,
        CURLOPT_HEADERFUNCTION => function($curl, $header) use ($rangeHeader) {
            $raw   = trim($header);
            $lower = strtolower($raw);

            // Forward relevant upstream headers to the player
            foreach (['content-type', 'content-length', 'content-range', 'accept-ranges'] as $h) {
                if (str_starts_with($lower, $h . ':')) {
                    header($raw, true);
                }
            }
            return strlen($header);
        },
    ]);

    $body     = curl_exec($ch);
    $httpCode = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    // Pass 206 Partial Content status through for byte-range requests
    if ($httpCode === 206 || (!empty($rangeHeader) && $httpCode === 200)) {
        http_response_code($httpCode === 206 ? 206 : 200);
    } elseif ($httpCode >= 400) {
        http_response_code($httpCode);
        echo "# Upstream segment error: HTTP $httpCode";
        exit;
    }

    header('Cache-Control: public, max-age=10');
    header('Access-Control-Allow-Origin: *');
    header('Access-Control-Allow-Headers: Range');
    header('Access-Control-Expose-Headers: Content-Length, Content-Range, Accept-Ranges');
    echo $body;
    exit;
}

// ─── ACTION: HEALTH ──────────────────────────────────────────────────────────
function actionHealth(): void {
    header('Content-Type: application/json; charset=utf-8');

    $channelCount = count(fetchChannels());
    $testChannel  = 'BTV';
    $token        = getToken($testChannel);
    $cacheFiles   = glob(CACHE_DIR . '/*.json') ?: [];

    echo json_encode([
        'status'         => $token ? 'healthy' : 'degraded',
        'channel_count'  => $channelCount,
        'token_endpoint' => $token ? 'ok' : 'FAILED',
        'cache_entries'  => count($cacheFiles),
        'php_version'    => PHP_VERSION,
        'server_time'    => date('Y-m-d H:i:s T'),
    ], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES);
}

// ─── CORE: CHANNEL FETCHER ───────────────────────────────────────────────────
function fetchChannels(): array {
    $cacheFile = CACHE_DIR . '/channels.json';

    // Cache channel list for 10 minutes — it rarely changes
    if (file_exists($cacheFile) && (time() - filemtime($cacheFile)) < 600) {
        $cached = json_decode(file_get_contents($cacheFile), true);
        if (!empty($cached)) return $cached;
    }

    $raw = curlGet(BASE_URL . '/channels.php', [
        'User-Agent: ' . USER_AGENT,
        'Referer: '    . BASE_URL . '/',
    ]);

    $decoded = json_decode($raw, true);

    // Handle both { "channels": [...] } and flat array responses
    $channels = $decoded['channels']
             ?? $decoded['data']
             ?? (is_array($decoded) ? $decoded : []);

    // Normalize field names — different API versions use different keys
    $channels = array_map(function($ch) {
        return [
            'id'        => $ch['data_name'] ?? $ch['id']      ?? '',
            'data_name' => $ch['data_name'] ?? $ch['id']      ?? '',
            'name'      => $ch['name']      ?? $ch['title']   ?? 'Unknown',
            'icon'      => $ch['icon']      ?? $ch['logo']    ?? '',
            'category'  => $ch['category']  ?? $ch['group']   ?? 'General',
        ];
    }, $channels);

    // Filter out empties
    $channels = array_values(array_filter($channels, fn($c) => !empty($c['data_name'])));

    if (!empty($channels)) {
        file_put_contents($cacheFile, json_encode($channels));
    }

    return $channels;
}

// ─── CORE: SINGLE TOKEN (with disk cache) ────────────────────────────────────
function getToken(string $channel): string {
    $cacheFile = CACHE_DIR . '/token_' . preg_replace('/[^a-zA-Z0-9_]/', '', $channel) . '.json';

    // Return cached token if still fresh
    if (file_exists($cacheFile)) {
        $cached = json_decode(file_get_contents($cacheFile), true);
        if (!empty($cached['token']) && (time() - ($cached['ts'] ?? 0)) < TOKEN_TTL) {
            return $cached['token'];
        }
    }

    [$raw, $httpCode] = curlPostWithCode(BASE_URL . '/token.php', ['ch_name' => $channel], [
        'Origin: '   . BASE_URL,
        'Referer: '  . BASE_URL . '/',
        'User-Agent: ' . USER_AGENT,
        'X-Requested-With: XMLHttpRequest',
        'Accept: application/json, text/plain, */*',
    ]);

    $token = trim($raw);

    // Guard: HTML error page returned instead of token
    if (
        empty($token)
        || $httpCode >= 400
        || stripos($token, '<!DOCTYPE') !== false
        || stripos($token, '<html')     !== false
        || stripos($token, '<head')     !== false
    ) {
        return '';
    }

    // Some endpoints wrap in JSON: {"token":"abc..."} or {"data":"..."}
    if (str_starts_with($token, '{') || str_starts_with($token, '[')) {
        $dec   = json_decode($token, true);
        $token = trim($dec['token'] ?? $dec['data'] ?? $dec['key'] ?? $dec['access_token'] ?? '');
    }

    // Strip any surrounding quotes a plain-text endpoint might add
    $token = trim($token, '"\'');

    // Sanity check: a valid token should be hex/alphanumeric, 20–200 chars
    if (empty($token) || !preg_match('/^[a-zA-Z0-9\-_.]+$/', $token) || strlen($token) < 20) {
        return '';
    }

    file_put_contents($cacheFile, json_encode(['token' => $token, 'ts' => time()]));
    return $token;
}

// ─── CORE: PARALLEL TOKEN FETCHER ────────────────────────────────────────────
function fetchAllTokensParallel(array $channels): array {
    $mh      = curl_multi_init();
    $handles = [];

    foreach ($channels as $idx => $ch) {
        $id = trim($ch['data_name'] ?? '');
        if (empty($id)) continue;

        // Check disk cache first — skip the HTTP call if still valid
        $cacheFile = CACHE_DIR . '/token_' . preg_replace('/[^a-zA-Z0-9_]/', '', $id) . '.json';
        if (file_exists($cacheFile)) {
            $cached = json_decode(file_get_contents($cacheFile), true);
            if (!empty($cached['token']) && (time() - ($cached['ts'] ?? 0)) < TOKEN_TTL) {
                $handles[$idx] = ['type' => 'cached', 'token' => $cached['token']];
                continue;
            }
        }

        $c = curl_init();
        curl_setopt_array($c, [
            CURLOPT_URL            => BASE_URL . '/token.php',
            CURLOPT_POST           => true,
            CURLOPT_POSTFIELDS     => http_build_query(['ch_name' => $id]),
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_SSL_VERIFYPEER => false,
            CURLOPT_TIMEOUT        => CURL_TIMEOUT,
            CURLOPT_HTTPHEADER     => [
                'Origin: '     . BASE_URL,
                'Referer: '    . BASE_URL . '/',
                'User-Agent: ' . USER_AGENT,
                'Content-Type: application/x-www-form-urlencoded',
            ],
        ]);

        $handles[$idx] = ['type' => 'curl', 'handle' => $c, 'id' => $id];
        curl_multi_add_handle($mh, $c);
    }

    // Execute all pending HTTP requests in parallel
    $running = null;
    do {
        $status = curl_multi_exec($mh, $running);
        if ($running) curl_multi_select($mh, 0.5);
    } while ($running > 0 && $status === CURLM_OK);

    // Collect results
    $tokens = [];
    foreach ($handles as $idx => $entry) {
        if ($entry['type'] === 'cached') {
            $tokens[$idx] = $entry['token'];
            continue;
        }

        $raw      = curl_multi_getcontent($entry['handle']) ?? '';
        $httpCode = (int) curl_getinfo($entry['handle'], CURLINFO_HTTP_CODE);
        $token    = trim($raw);

        // Reject HTML error pages, non-200 responses, empty bodies
        if (
            empty($token)
            || $httpCode >= 400
            || stripos($token, '<!DOCTYPE') !== false
            || stripos($token, '<html')     !== false
        ) {
            $tokens[$idx] = '';
            curl_multi_remove_handle($mh, $entry['handle']);
            continue;
        }

        // Unwrap JSON envelope if present
        if (str_starts_with($token, '{') || str_starts_with($token, '[')) {
            $dec   = json_decode($token, true);
            $token = trim($dec['token'] ?? $dec['data'] ?? $dec['key'] ?? $dec['access_token'] ?? '');
        }

        $token = trim($token, '"\'');

        // Validate token shape before caching
        if (!empty($token) && preg_match('/^[a-zA-Z0-9\-_.]+$/', $token) && strlen($token) >= 20) {
            if (!empty($entry['id'])) {
                $cacheFile = CACHE_DIR . '/token_' . preg_replace('/[^a-zA-Z0-9_]/', '', $entry['id']) . '.json';
                file_put_contents($cacheFile, json_encode(['token' => $token, 'ts' => time()]));
            }
        } else {
            $token = '';
        }

        $tokens[$idx] = $token;
        curl_multi_remove_handle($mh, $entry['handle']);
    }

    curl_multi_close($mh);
    return $tokens;
}

// ─── HELPERS: URL BUILDERS ───────────────────────────────────────────────────
function buildStreamUrl(string $channel, string $token): string {
    return BACKEND_URL . "/{$channel}/tracks-v1/index.fmp4.m3u8?token={$token}";
}

function buildProxyUrl(string $channel): string {
    $self = (isset($_SERVER['HTTPS']) ? 'https' : 'http')
          . '://' . ($_SERVER['HTTP_HOST'] ?? 'localhost')
          . strtok($_SERVER['REQUEST_URI'] ?? '/stream.php', '?');
    return $self . '?action=proxy&ch=' . urlencode($channel);
}

// ─── HELPERS: cURL WRAPPERS ──────────────────────────────────────────────────

/**
 * Simple GET — returns body string. Used by fetchChannels.
 */
function curlGet(string $url, array $headers = []): string {
    $ch = curl_init();
    curl_setopt_array($ch, [
        CURLOPT_URL            => $url,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_SSL_VERIFYPEER => false,
        CURLOPT_TIMEOUT        => CURL_TIMEOUT,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_HTTPHEADER     => $headers,
    ]);
    $result = curl_exec($ch);
    curl_close($ch);
    return $result ?: '';
}

/**
 * GET that returns [body, httpCode, responseHeaders[]].
 * Used by the proxy so it can inspect upstream status and x-sid.
 */
function curlGetWithMeta(string $url, array $headers = []): array {
    $responseHeaders = [];

    $ch = curl_init();
    curl_setopt_array($ch, [
        CURLOPT_URL            => $url,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_SSL_VERIFYPEER => false,
        CURLOPT_TIMEOUT        => CURL_TIMEOUT,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_ENCODING       => '',
        CURLOPT_HTTPHEADER     => $headers,
        CURLOPT_HEADERFUNCTION => function($curl, $header) use (&$responseHeaders) {
            $parts = explode(':', $header, 2);
            if (count($parts) === 2) {
                $key = strtolower(trim($parts[0]));
                $responseHeaders[$key] = trim($parts[1]);
            }
            return strlen($header);
        },
    ]);

    $body     = curl_exec($ch);
    $httpCode = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    return [$body ?: '', $httpCode, $responseHeaders];
}

/**
 * POST that returns [body, httpCode]. Used by getToken.
 */
function curlPostWithCode(string $url, array $fields, array $headers = []): array {
    $ch = curl_init();
    curl_setopt_array($ch, [
        CURLOPT_URL            => $url,
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => http_build_query($fields),
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_SSL_VERIFYPEER => false,
        CURLOPT_TIMEOUT        => CURL_TIMEOUT,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_HTTPHEADER     => array_merge([
            'Content-Type: application/x-www-form-urlencoded',
        ], $headers),
    ]);
    $result   = curl_exec($ch);
    $httpCode = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    return [$result ?: '', $httpCode];
}

/**
 * Legacy POST — body only. Used by health check and anywhere HTTP code is irrelevant.
 */
function curlPost(string $url, array $fields, array $headers = []): string {
    [$body] = curlPostWithCode($url, $fields, $headers);
    return $body;
}

/**
 * Standard upstream headers for all proxy requests to backend.plusbox.tv.
 */
function buildUpstreamHeaders(): array {
    return [
        'Referer: '    . BASE_URL . '/',
        'Origin: '     . BASE_URL,
        'User-Agent: ' . USER_AGENT,
        'Accept: '     . 'application/vnd.apple.mpegurl,application/x-mpegURL,*/*',
        'Accept-Language: en-US,en;q=0.9',
        'Connection: keep-alive',
    ];
}

// ─── HELPERS: JSON ERROR ─────────────────────────────────────────────────────
function jsonError(string $msg, int $code = 500): never {
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['status' => 'error', 'message' => $msg], JSON_PRETTY_PRINT);
    exit;
}
