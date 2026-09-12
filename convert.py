import json

# Input file (apki purani file)
input_file = "hot"
# Output file (convert hone ke baad)
output_file = "converted_hot.json"

with open(input_file, "r", encoding="utf-8") as f:
  data = json.load(f)

new_data = []
for index, item in enumerate(data, start=1):
  converted_item = {
      "language": item.get("group", "General"),
      "channel_id": str(index + 142),  # 143 se start karne ke liye
      "channel_url": item.get("url", ""),
      "channel_logo": item.get("logo", ""),
      "channel_name": item.get("name", ""),
      "channel_genre": item.get("group", "General"),
      "license_key": item.get("license_key", ""),
      "key": "yes" if item.get("license_key") else "no",
  }
  new_data.append(converted_item)

with open(output_file, "w", encoding="utf-8") as f:
  json.dump(new_data, f, indent=2)

print("Conversion complete!")
