import argparse
import requests
import sys

def hexdump(src, length=16):
    """
    Binary data ko image jaisa Hex format mein print karne ke liye function.
    """
    result = []
    for i in range(0, len(src), length):
        chunk = src[i:i+length]
        
        # Hex part (e.g., 74 76 2D 64 65 25 33)
        hex_part = ' '.join([f'{b:02x}' for b in chunk])
        hex_part = hex_part.ljust(length * 3 - 1) # Spacing ke liye
        
        # ASCII/Text part (e.g., tv-de%3)
        ascii_part = ''.join([chr(b) if 32 <= b <= 126 else '.' for b in chunk])
        
        # Offset (e.g., 088F)
        offset = f"{i:04X}"
        
        result.append(f"{offset} {hex_part}  {ascii_part}")
    return '\n'.join(result)

def main():
    parser = argparse.ArgumentParser(description="Hotstar Full Binary Response Hex Dump")
    parser.add_argument("--token", required=True, help="x-hs-usertoken value")
    # Default length 7 rakha hai kyunki aapki photo mein 7 bytes dikh rahe hain
    parser.add_argument("--width", type=int, default=8, help="Bytes per line (default: 8)") 
    args = parser.parse_args()

    url = "https://apix.hotstar.com/v2/pages/watch?client_capabilities=%7B%22package%22%3A%5B%22dash%22%2C%22hls%22%5D%2C%22container%22%3A%5B%22fmp4%22%2C%22ts%22%2C%22fmp4br%22%5D%2C%22ads%22%3A%5B%22non_ssai%22%2C%22ssai%22%5D%2C%22audio_channel%22%3A%5B%22stereo%22%5D%2C%22audio_codec%22%3A%5B%22aac%22%5D%2C%22encryption%22%3A%5B%22plain%22%2C%22widevine%22%5D%2C%22video_codec%22%3A%5B%22h264%22%2C%22h265%22%2C%22vp9%22%5D%2C%22video_codec_non_secure%22%3A%5B%22h264%22%2C%22h265%22%2C%22vp9%22%5D%2C%22ladder%22%3A%5B%22phone%22%2C%22tv%22%5D%2C%22resolution%22%3A%5B%22sd%22%2C%22hd%22%2C%22fhd%22%5D%2C%22dynamic_range%22%3A%5B%22sdr%22%5D%7D&drm_parameters=%7B%22widevine_security_level%22%3A%5B%22HW_SECURE_DECODE%22%2C%22HW_SECURE_ALL%22%5D%2C%22hdcp_version%22%3A%5B%22HDCP_NO_DIGITAL_OUTPUT%22%5D%7D&content_id=1540068307&epg_id=1540068307&lang=hin&filters=journey_type%253Dembedded_player&request_features=consent_supported"

    headers = {
        "host": "apix.hotstar.com",
        "x-hs-platform": "android",
        "x-hs-request-id": "2016acc5-be94-4133-8a47-b7a6ec57172e",
        "x-hs-client": "platform:android;app_id:com.ryzmedia.tatasky;app_version:502.0;os:Android;os_version:13;schema_version:0.0.1683;brand:OPPO;model:CPH2223;tenant:media-sdk;partner_id:tataplay;media_sdk_version:1.2.3",
        "x-country-code": "in",
        "x-hs-device-id": "0660abd70e5c88ae",
        "accept-language": "eng",
        "x-hs-accept-language": "eng",
        "app_name": "Android",
        "x-hs-schema-version": "0.0.1683",
        "x-hs-usertoken": args.token,
        "user-agent": "Hotstar;in.startv.hotstartvonly/26.03.10.1.4422 (Android/9)",
        "x-hs-is-retry": "false",
        "content-type": "application/x-protobuf",
        "accept-encoding": "gzip",
    }

    try:
        print("[*] Calling Hotstar API...")
        response = requests.get(url, headers=headers, timeout=30)
        
        print(f"[+] Status: {response.status_code}")
        print(f"[+] Total Size: {len(response.content)} bytes\n")

        if not response.ok:
            print("[-] Error! Response:")
            print(response.text)
            return

        # 1. POORA HEX DUMP PRINT KARNE KE LIYE
        print("=" * 70)
        print(" 🔥 FULL HEX DUMP (Jaise aapki photo mein hai)")
        print("=" * 70)
        
        # Aapke screenshot jaisa format print hoga
        print(hexdump(response.content, length=args.width))
        
        print("\n" + "=" * 70)
        print(" 📝 READABLE TEXT VIEW (Sirf text, dots hatakar)")
        print("=" * 70)
        
        # 2. READABLE TEXT PRINT KARNE KE LIYE
        # Yeh binary mein se non-printable characters hata kar sirf text dikhayega
        readable_text = ''.join([chr(b) if 32 <= b <= 126 or b in (10, 13) else ' ' for b in response.content])
        print(readable_text)
        
        print("\n" + "=" * 70)
        print(" [+] Tip: Agar text terminal mein phat raha hai, toh `--width 7` use karein.")

    except Exception as e:
        print(f"[!] Error: {e}")

if __name__ == "__main__":
    main()
