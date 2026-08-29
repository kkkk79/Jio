import json
import re
import requests

# Files aur URLs
M3U_URL = "https://raw.githubusercontent.com/Sflex0719/STBPLUS/main/Zio.m3u"
JSON_FILE_PATH = "po.json"
OUTPUT_M3U_FILE = "updated_playlist.m3u"


def update_m3u_from_json():
    # 1. po.json file ko load karein aur {id: new_url} mapping banayein
    try:
        with open(JSON_FILE_PATH, "r", encoding="utf-8") as f:
            po_data = json.load(f)
    except Exception as e:
        print(f"Error reading {JSON_FILE_PATH}: {e}")
        return

    url_map = {}
    for item in po_data:
        item_id = str(item.get("id", "")).strip()
        new_url = item.get("url", "").strip()
        if item_id and new_url:
            url_map[item_id] = new_url

    print(f"Loaded {len(url_map)} channel URLs from {JSON_FILE_PATH}.")

    # 2. Raw GitHub M3U download karein
    print("Downloading base M3U playlist from GitHub...")
    try:
        response = requests.get(M3U_URL, timeout=15)
        response.raise_for_status()
        m3u_lines = response.text.splitlines()
    except Exception as e:
        print(f"Error fetching M3U playlist: {e}")
        return

    # 3. Playlist lines ko traverse karke target URLs update karein
    updated_m3u_lines = []
    current_tvg_id = None
    replaced_count = 0

    for line in m3u_lines:
        line_str = line.strip()

        # #EXTINF header se tvg-id extract karein
        if line_str.startswith("#EXTINF:"):
            match = re.search(r'tvg-id="([^"]+)"', line_str)
            if match:
                current_tvg_id = match.group(1).strip()
            else:
                current_tvg_id = None
            updated_m3u_lines.append(line)

        # Stream URL line ko update karein agar tvg-id match hoti hai
        elif line_str.startswith("http://") or line_str.startswith("https://"):
            if current_tvg_id and current_tvg_id in url_map:
                # po.json wale fresh URL se replace karein
                updated_m3u_lines.append(url_map[current_tvg_id])
                replaced_count += 1
                current_tvg_id = None
            else:
                updated_m3u_lines.append(line)
                current_tvg_id = None

        # Baaki metadata lines (#KODIPROP, #EXTVLCOPT, #EXTHTTP etc.) ko exact copy karein
        else:
            updated_m3u_lines.append(line)

    # 4. Updated M3U file save karein
    with open(OUTPUT_M3U_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(updated_m3u_lines))

    print(f"Done! Updated {replaced_count} URLs and saved to '{OUTPUT_M3U_FILE}'.")


if __name__ == "__main__":
    update_m3u_from_json()
