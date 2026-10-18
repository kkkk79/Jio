import requests
import json
import urllib3

urllib3.disable_warnings()

BASE_URL   = "http://fwlivetvapp.netplus.co.in:8080"
AUTH_TOKEN = "auth=L293ENi8GS0P+9V2pa6kvSP6jEe+YUsHFVlSup1OrZ7dxHnXL+cR/DavMIujFLOSf7KYZzlvQUy0yuYNFA3pGQEA/VfSdUOvJAbmCORcME2hw1pwxXcF9pTTsOnOrwYqcrGpzWXk0p23eGJglLFQTQK1TQJQDo02TX4QOH5UwRvO3EpaBVs916u7sDNWMByJ2PbXIgMGeTViBkExIub47Gj8ejvC3TgiaUhxre8UdZDe4klI9b8bvWUG44kpPtsYK46fy2/4rHeTjfqVoXRyzA=="

HEADERS = {
    "auth":            AUTH_TOKEN,
    "User-Agent":      "okhttp/4.9.2",
    "Connection":      "Keep-Alive",
    "Accept-Encoding": "gzip",
}

def fetch(method, path, **kwargs):
    url = f"{BASE_URL}{path}"
    r = requests.request(method, url, headers=HEADERS,
                         timeout=15, verify=False, **kwargs)
    return r.json()

def main():
    # Step 1: Genres
    print("[*] Genres fetch kar rahe hain...")
    g_data = fetch("GET", "/apiv2/channels/genre")
    genres = {g["id"]: g["name"] for g in g_data.get("response_object", [])}
    print(f"[+] {len(genres)} genres mile: {genres}")

    # Step 2: Subgenres
    print("[*] Subgenres fetch kar rahe hain...")
    sg_data = fetch("GET", "/apiv2/channels/subgenre")
    subgenres = {s["id"]: s["name"] for s in sg_data.get("response_object", [])}
    print(f"[+] {len(subgenres)} subgenres mile: {subgenres}")

    # Step 3: Channels
    print("[*] Channel list fetch kar rahe hain...")
    ch_data = fetch("POST", "/apiv2/channels/list",
                    headers={**HEADERS, "Content-Length": "0"})
    channels = ch_data.get("response_object", [])
    print(f"[+] {len(channels)} channels mile")

    # Step 4: Genre wise group karo
    result = {}
    for ch in channels:
        g_id  = ch.get("genre_id")
        sg_id = ch.get("subgenre_id")
        g_name  = genres.get(g_id, f"Genre_{g_id}")
        sg_name = subgenres.get(sg_id, f"Subgenre_{sg_id}")

        if g_name not in result:
            result[g_name] = {}
        if sg_name not in result[g_name]:
            result[g_name][sg_name] = []

        result[g_name][sg_name].append({
            "id":             ch.get("id"),
            "channel_number": ch.get("channel_number"),
            "title":          ch.get("title"),
            "icon_url":       ch.get("icon_url"),
            "stream_url":     ch.get("stream_url"),
            "encryption_url": ch.get("encryption_url"),
            "drm_platform":   ch.get("drm_platform"),
            "encryption":     ch.get("encryption"),
            "price":          ch.get("price"),
        })

    # Channel number se sort
    for g in result:
        for sg in result[g]:
            result[g][sg].sort(key=lambda x: x.get("channel_number", 9999))

    # Save JSON
    with open("channels_genre.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("[+] Saved: channels_genre.json")

    # Summary print
    print("\n[*] Genre Summary:")
    for g, sgs in result.items():
        total = sum(len(v) for v in sgs.values())
        print(f"  {g} → {total} channels")
        for sg, chs in sgs.items():
            print(f"    └─ {sg} → {len(chs)} channels")

if __name__ == "__main__":
    main()
