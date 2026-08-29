import urllib.request
import json

url = "https://raw.githubusercontent.com/vijay-iptv/JSON/refs/heads/main/jiotvplus.json"

req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req) as response:
    data = json.loads(response.read().decode("utf-8"))

m3u_content = "#EXTM3U\n"

for channel in data:
    name = channel.get("channel_name", "Unknown")
    logo = channel.get("channel_logo", "")
    genre = channel.get("channel_genre", "")
    lang = channel.get("language", "")
    ch_id = channel.get("content_id", "") or channel.get("channel_id", "")
    stream_url = channel.get("channel_url", "")
    license_key = channel.get("license_key", "")

    # M3U Metadata Header
    m3u_content += f'\n#EXTINF:-1 tvg-id="{ch_id}" tvg-name="{name}" tvg-logo="{logo}" group-title="{genre}",{name}\n'
    
    # DRM / License Key Handling
    if license_key:
        m3u_content += f'#KODIPROP:inputstream.adaptive.license_type=clearkey\n'
        m3u_content += f'#KODIPROP:inputstream.adaptive.license_key={license_key}\n'

    # Stream URL
    m3u_content += f'{stream_url}\n'

with open("playlist.m3u", "w", encoding="utf-8") as f:
    f.write(m3u_content)

print("Playlist updated successfully!")
