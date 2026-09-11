import re

# File Path
FILE_PATH = "Zio_1122_Fallback_m3u8_with_hdnea.m3u"

# 1. New Authentication & Key Credentials
NEW_AUTH_TOKEN = "eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCJ9.eyJkYXRhIjp7ImF1dGhUb2tlbklkIjoiNDlkYWZjZDAtNDI4ZC00Zjk0LTliZGEtNTM4OWMzNzI0Zjc3IiwidXNlcklkIjoiZmM1NjRhYzgtN2JlNC00MjkzLThjYTAtMzdmNWJkMjBiZTNiIiwidXNlclR5cGUiOiJKSU8iLCJvcyI6ImFuZHJvaWQiLCJkZXZpY2VUeXBlIjoicGhvbmUiLCJhY2Nlc3NMZXZlbCI6IjkiLCJkZXZpY2VJZCI6Ijg6NmI4NWFmOGQwZWU4NDRjMjQ3OWU4NWNmZmI2ZDBkIiwiZXh0cmEiOiJ7XCJudW1iZXJcIjpcIlo2SjhWMnNTNUQwVGNVazFiMGJIaDZmUXlLa2NiK2U2ZXdBRWVXMnVNMDJSa2ptdXZGSmRVbHM9XCIsXCJwbGFuZGV0YWlsc1wiOntcIlBhY2thZ2VJbmZvXCI6W3tcInBsYW5pZFwiOlwiMVwiLFwic3Vic2NyaXB0aW9uc3RhcnRcIjoxNzQ0MjQxOTAxLFwic3Vic2NyaXB0aW9uZW5kXCI6MTgyMDYzMjIyMCxcInBsYW50eXBlXCI6XCJcIixcImJ1c2luZXNzVHlwZVwiOlwiamlvXCIsXCJub3Rlc1wiOlwiXCJ9LHtcInBsYW5pZFwiOlwiMTAzMjQ3OVwiLFwic3Vic2NyaXB0aW9uc3RhcnRcIjoxNzg4MDAyMTkwLFwic3Vic2NyaXB0aW9uZW5kXCI6MTc5MDU5NDE5MCxcInBsYW50eXBlXCI6XCJsaXZlXCIsXCJidXNpbmVzc1R5cGVcIjpcInByZW1pdW1cIixcIm5vdGVzXCI6XCJcIn1dfSxcImpUb2tlblwiOlwiMmY4YjVjNGE2YTk2NzYyMjM0NjUxMzIyNTBlMTRhNTguYjEyOThmYTYyZTI0NmE3MzA3OGVhMjRiYjZiMjMyMTVmMzFmNGIyM2Y0YmU0OWIwMTU4NGI4NjBiOTkwOWZjMGE3YzU0ZjgxNzYzM2E1NWNkNWY1NWViMzdmZjg0YmU3ZTJhYjI4NmVkOWNjOTBlODhmNjQ5ZTBmODU2ZmQyOWZiZTY2YzRjMjE5ZGM1ZWU1ZmRkZTJjNmNhYmVjZTViMjM5ZDA5MmMzY2ViN2VlYzI0MzE3ZWM2NzE1ZjI2ZDUzYjU1MTYyNTgyN2FmZTI2Y2RlMjQ3YzYzMDVkMDZhZWNkZWYwY2FkZTdiZmIzMzM1OWYyZjgyZjNhOWQ0NTUwYmZjYjAyOGI2N2YwZjQ2NjUwNDc5OWUwYTViN2E5MDQwMjVhNWFjMzA4YjMwYWFiNjM4ZGZlZTFiNTViN2RlOGY0YWI1YTRlOWZkOTVkOWNiMWQ5ZDk5MGJkMDk0Yjk2MTdjZjc5MjRkMDAzZWExM2Q4Yzg2NjFkNzdkNDFlYjA5MmNjOTY3ODFkOTI0NWY4ZDdjNGM5YTdjMjI2YTNhNTljYmEwOGYwYWFkZjYxY2MzN2VjNGQ0YTU1MjdkZDhhNGNhMmEwOTZiMzhjMzgzMDNlMjcwNGFiNjljZTVmNTYxYzdlOTc5YjNlNTMyY2QzNzRjZTE0MDg4MGQ2NmMwY2UzMTAxN2RlZDY1NWMzZDFjOTc1NGMwMzJkYzQzOTE5YTgxN2Y0ODhhOTJhZDI0ZGZmMDQ2MWYxZjRiZWM3Y2IxOTI5ZWUyZjBhYWM0NzEwMWEzNjY3M2NhMjYyMDk4MThhY2MxNzk0ODk2ODVlNzBkY2Q0MmY4YzE0YjA2YjFjYjE0ZTI5ZjY4ZjlkZGU4Zjc4MWYwMzEzOWJiNTQ1MzUwYmViZDg0ZjMyZWQ4NzMxYjJjM2M2Y2VlZjk5MzQzNzhcIixcInVzZXJEZXRhaWxzXCI6XCJIazdrS0VlQyt5MU0xalRyRkZ5UGJzYVBTYWVjOGorVDFaRElsUlJsbE9xV0VHV2xnVU1OcTRjYlpCLzdDcTRlVnN6YTFuaEFLblJ3U1E0Vlo0Vk1BdEhPT3dWajhYUDVEQmZvOTl5RklZanJnVFpPaDZqcy9tMVZWOUYxUmJGT2MxYTZKRk0vZE1RellrUmp4YTFHckt6NHlYdWlOU3lmUzZSb2tBL3ZOVlg2Y2E2M3J0cSthNWE3Mm9PcGZ4alBZMjNCSWN0SnNuVWJjUHU2OXFoUGlZSWxEbzEyZXR3bkNkb080d1I3Tnk3VmJrNGZNTi9KUU1RR1E4Vjd3TVNkQ3BSRWtqN1ZwV2JuV2ovRW9mVElVcUlEc1BUYXlpTU9PY1QzZWVPTnFXK1JDR2VKXCJ9Iiwic3Vic2NyaWJlcklkIjoiMzUwNDE4ODM2MiIsImFwcE5hbWUiOiJSSklMX0ppb1RWIiwidmVyc2lvbiI6InYxLjEiLCJwbGF0Zm9ybSI6IiJ9LCJleHAiOjE3ODkxMzk0MjAsImlhdCI6MTc4OTA5NjIyMH0.-7ZV0zkLQxN4LY5zDDM8Um0m0Pe82Q_XM346njyFIrZ3tP58HNa6rgk4OMwHRR7cEZlmLUO9Xzp2D4ZPtZuJ1Q"
NEW_SSO_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJjcmVhdGVkRm9yIjoiSmlvVFYiLCJkZXZpY2VJZCI6Ijg2NmI4NWFmOGQwZWU4NDRjMjQ3OWU4NWNmZmI2ZDBkIiwiaWF0IjoxNzg4MzI4MzI0LCJzSWQiOiJVMkZzZEdWa1gxOTY3KzRJUWt4VXNDQ09lWE1rR01NdlFIZVlwWnJwL21BPSIsInVuaXF1ZSI6ImZjNTY0YWM4LTdiZTQtNDI5My04Y2EwLTM3ZjViZDIwYmUzYiIsInVzZXJUeXBlIjoiSklPIn0.2nZksP8GuTcU3e5tesgl6Osxvh9uz7X85vvkjeRpJ94"
NEW_COOKIE = "__hdnea__=st=1789096248~exp=1789182648~acl=/*~hmac=c2d87f7b2c9aa1992533679fe41dc897d9229da0f6207c58f5ee9ebfa5d0ea91"

# 2. Working Headers payload for Pkey request
NEW_EXTHTTP_JSON = (
    f'{{"accesstoken":"{NEW_AUTH_TOKEN}",'
    f'"ssotoken":"{NEW_SSO_TOKEN}",'
    f'"deviceid":"866b85af8d0ee444c2479e85cffb6d0d",'
    f'"usergroup":"tvYR7NSNn7rymo3F",'
    f'"usertype":"JIO",'
    f'"os":"android",'
    f'"x-platform":"iosmobile",'
    f'"subscriberId":"3504188362",'
    f'"appName":"RJIL_JioTV",'
    f'"devicetype":"phone",'
    f'"isott":"false"}}'
)

# 3. Matching Working User-Agent
NEW_USER_AGENT = "#EXTVLCOPT:http-user-agent=jiotv/363 CFNetwork/1390 Darwin/22.0.0"


def update_m3u_playlist():
    # Read original file
    with open(FILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    # Step 1: Fix line syntax (Ensure #EXTINF)
    content = re.sub(r'(?m)^EXTINF', '#EXTINF', content)

    # Step 2: Update User-Agent line
    content = re.sub(r'#EXTVLCOPT:http-user-agent=.*', NEW_USER_AGENT, content)

    # Step 3: Update full #EXTHTTP Json Headers
    content = re.sub(r'#EXTHTTP:\{.*\}', f'#EXTHTTP:{NEW_EXTHTTP_JSON}', content)

    # Step 4: Update URL CDN Cookie Tokens
    content = re.sub(r'__hdnea__=[^\s&"]+', NEW_COOKIE, content)

    # Save modified file
    with open(FILE_PATH, "w", encoding="utf-8") as f:
        f.write(content)

    print("SUCCESS: Playlist updated with all required Pkey headers!")


if __name__ == "__main__":
    update_m3u_playlist()
