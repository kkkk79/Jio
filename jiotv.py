import argparse
import requests
import sys

def main():
    # Command line se token receive karein
    parser = argparse.ArgumentParser(description="Hotstar API Call with User Token")
    parser.add_argument("--token", required=True, help="x-hs-usertoken value")
    args = parser.parse_args()

    # Aapka diya gaya URL
    url = "https://apix.hotstar.com/v2/pages/watch?client_capabilities=%7B%22package%22%3A%5B%22dash%22%2C%22hls%22%5D%2C%22container%22%3A%5B%22fmp4%22%2C%22ts%22%2C%22fmp4br%22%5D%2C%22ads%22%3A%5B%22non_ssai%22%2C%22ssai%22%5D%2C%22audio_channel%22%3A%5B%22stereo%22%5D%2C%22audio_codec%22%3A%5B%22aac%22%5D%2C%22encryption%22%3A%5B%22plain%22%2C%22widevine%22%5D%2C%22video_codec%22%3A%5B%22h264%22%2C%22h265%22%2C%22vp9%22%5D%2C%22video_codec_non_secure%22%3A%5B%22h264%22%2C%22h265%22%2C%22vp9%22%5D%2C%22ladder%22%3A%5B%22phone%22%2C%22tv%22%5D%2C%22resolution%22%3A%5B%22sd%22%2C%22hd%22%2C%22fhd%22%5D%2C%22dynamic_range%22%3A%5B%22sdr%22%5D%7D&drm_parameters=%7B%22widevine_security_level%22%3A%5B%22HW_SECURE_DECODE%22%2C%22HW_SECURE_ALL%22%5D%2C%22hdcp_version%22%3A%5B%22HDCP_NO_DIGITAL_OUTPUT%22%5D%7D&content_id=1540068307&epg_id=1540068307&lang=hin&filters=journey_type%253Dembedded_player&request_features=consent_supported"

    # Aapke diye gaye headers (token command line se aa raha hai)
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
        "x-hs-usertoken": args.token,  # <-- Token yahan command line se inject ho raha hai
        "user-agent": "Hotstar;in.startv.hotstartvonly/26.03.10.1.4422 (Android/9)",
        "x-hs-is-retry": "false",
        "content-type": "application/x-protobuf",
        "accept-encoding": "gzip",
    }

    try:
        # API request bhejein
        response = requests.get(url, headers=headers, timeout=30)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {response.headers}")
        
        # Protobuf response ko binary format mein handle karein
        # response.text ke bajaye response.content use karein
        if response.ok:
            print("Success! Response received.")
            # Yahan aap response.content ko process kar sakte hain
            # Ya usse file mein save kar sakte hain:
            # with open("response.bin", "wb") as f:
            #     f.write(response.content)
        else:
            print("Request failed. Response content:")
            print(response.text)  # Error case mein text print karna theek hai

    except requests.exceptions.RequestException as e:
        print(f"Request error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
