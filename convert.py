import base64
import json

# HAR se liya hua SSOToken
sso_token = "QwAwADAAMwA1ADIAMwA2AC0AMABFADQAMQAtADQAMwA3ADYALQBBADcANQA1AC0AOABBADcAOABCAEQAMQBEADYAMQAyADMAOQA0ADEANwA0ADAANAA1ADMAMAA2ADYANwA1ADUAMgAyADIA"

# Base64 decode
raw_bytes = base64.b64decode(sso_token)

print("=== RAW BYTES ===")
print(raw_bytes)

print("\n=== HEX ===")
print(raw_bytes.hex())

print("\n=== UTF-16-LE DECODED ===")
decoded = raw_bytes.decode('utf-16-le')
print(decoded)

print("\n=== PARTS BREAKDOWN ===")
# Format: GUID (36 chars) + MobileNo (10 chars) + OTTSMSID (8 chars)
guid     = decoded[:36]
mobile   = decoded[36:46]
ottsmsid = decoded[46:]

print(f"GUID     : {guid}")
print(f"MobileNo : {mobile}")
print(f"OTTSMSID : {ottsmsid}")

print("\n=== VERIFY REBUILD ===")
rebuilt = base64.b64encode((guid + mobile + ottsmsid).encode('utf-16-le')).decode()
print(f"Original : {sso_token}")
print(f"Rebuilt  : {rebuilt}")
print(f"Match    : {sso_token == rebuilt}")
