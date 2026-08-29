import json
import re
import requests

# M3U Playlist aur JSON file paths
M3U_URL = "https://raw.githubusercontent.com/Sflex0719/STBPLUS/main/Zio.m3u"
JSON_FILE_PATH = "po.json"


def parse_m3u(m3u_text):
    """M3U content ko parse karke {tvg_id: stream_url} ka map banata hai."""
    m3u_map = {}
    lines = m3u_text.splitlines()

    current_tvg_id = None

    for line in lines:
        line = line.strip()
        if not line:
            continue

        # #EXTINF line se tvg-id extract karna
        if line.startswith("#EXTINF:"):
            match = re.search(r'tvg-id="([^"]+)"', line)
            if match:
                current_tvg_id = match.group(1)
            else:
                current_tvg_id = None

        # URL line (https:// se start hone wali line)
        elif line.startswith("http://") or line.startswith("https://"):
            if current_tvg_id:
                m3u_map[current_tvg_id] = line
                current_tvg_id = None

    return m3u_map


def update_po_json():
    # 1. Fetch M3U Playlist from URL
    print("Downloading M3U playlist...")
    try:
        response = requests.get(M3U_URL, timeout=15)
        response.raise_for_status()
        m3u_data = response.text
    except Exception as e:
        print(f"Error fetching M3U playlist: {e}")
        return

    # Parse M3U
    m3u_map = parse_m3u(m3u_data)
    print(f"Parsed {len(m3u_map)} channels from M3U.")

    # 2. Read local po.json
    try:
        with open(JSON_FILE_PATH, "r", encoding="utf-8") as f:
            po_data = json.load(f)
    except Exception as e:
        print(f"Error reading {JSON_FILE_PATH}: {e}")
        return

    updated_count = 0

    # 3. Match and Update URLs
    for item in po_data:
        item_id = str(item.get("id"))
        if item_id in m3u_map:
            item["url"] = m3u_map[item_id]
            updated_count += 1

    # 4. Save updated content back to po.json
    with open(JSON_FILE_PATH, "w", encoding="utf-8") as f:
        json.dump(po_data, f, indent=4, ensure_ascii=False)

    print(f"Successfully updated {updated_count} URLs in {JSON_FILE_PATH}.")


if __name__ == "__main__":
    update_po_json()
