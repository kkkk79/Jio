import json
import shutil
from pathlib import Path

FW_FILE  = Path(__file__).parent / "fw.json"    # source (category map)
FW1_FILE = Path(__file__).parent / "fw1.json"   # target (jisme add karna hai)

# ---------- 1. fw.json se id -> category map banao ----------
with open(FW_FILE, "r", encoding="utf-8") as f:
    fw = json.load(f)

id_to_category = {}

for category, channels in fw.items():
    # Agar array hai to wahi, warna single object ko list me wrap karo
    arr = channels if isinstance(channels, list) else [channels]

    for ch in arr:
        if isinstance(ch, dict) and ch.get("id") is not None:
            id_to_category[ch["id"]] = category

print(f"📚 fw.json se {len(id_to_category)} channel IDs load hue")
print(f"   Categories: {', '.join(fw.keys())}")

# ---------- 2. fw1.json ko walk karke category daalo ----------
updated = 0
skipped = []

def walk(node):
    """Recursively har object me jao aur channel mile to category daalo."""
    global updated
    if isinstance(node, list):
        for item in node:
            walk(item)
    elif isinstance(node, dict):
        # Channel jaisa dikhta hai? (id + title)
        if node.get("id") is not None and node.get("title"):
            cat = id_to_category.get(node["id"])
            if cat:
                node["category"] = cat
                updated += 1
            else:
                skipped.append(f'{node["id"]} - {node["title"]}')
        # Nested objects me bhi jao (jaise wrapped "ENTERTAINMENT": {...})
        for value in node.values():
            walk(value)

# ---------- 3. Backup + write ----------
shutil.copy(FW1_FILE, str(FW1_FILE) + ".bak")

with open(FW1_FILE, "r", encoding="utf-8") as f:
    fw1 = json.load(f)

walk(fw1)

with open(FW1_FILE, "w", encoding="utf-8") as f:
    json.dump(fw1, f, indent=2, ensure_ascii=False)

# ---------- 4. Report ----------
print(f"\n✅ {updated} channel(s) me 'category' field add ho gaya")

if skipped:
    print(f"\n⚠️  {len(skipped)} channel(s) ki category fw.json me nahi mili:")
    for s in skipped:
        print(f"   - {s}")

print(f"\n📁 Backup: fw1.json.bak")
