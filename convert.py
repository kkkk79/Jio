import requests

url = "https://pubads.g.doubleclick.net/ssai/event/LUMV7wj4SkmISKqpzrJJVA/streams"

headers = {
    "host": "pubads.g.doubleclick.net",
    "sec-ch-ua-platform": '"Android"',
    "user-agent": "Mozilla/5.0 (Linux; Android 13; CPH2223 Build/TP1A.220905.001; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/155.0.8059.43 Mobile Safari/537.36",
    "sec-ch-ua": '"Android WebView";v="155", "Chromium";v="155", "Not(A:Brand";v="24"',
    "content-type": "application/x-www-form-urlencoded;charset=utf-8",
    "sec-ch-ua-mobile": "?1",
    "accept": "*/*",
    "origin": "https://imasdk.googleapis.com",
    "x-requested-with": "com.graymatrix.did",
    "sec-fetch-site": "cross-site",
    "sec-fetch-mode": "cors",
    "sec-fetch-dest": "empty",
    "sec-fetch-storage-access": "active",
    "referer": "https://imasdk.googleapis.com/",
    "accept-encoding": "gzip, deflate, br, zstd",
    "accept-language": "en-GB,en-US;q=0.9,en;q=0.8",
    "priority": "u=1, i",
}

body = "vid=0-9-zeebusiness&cust_params=platform_name%3Dandroid_app%26app_version%3D204312616%26user_display_language%3Den%26user_content_language%3Den%2Chi%2Cpa%26brand%3DOPPO%26model%3DCPH2223%26user_type%3Dpremium%26age%3D27%26gender%3DMale%26uid%3D4a0d43fb-ce63-4b7e-ba65-32c87d758a56%26zid%3D4a0d43fb-ce63-4b7e-ba65-32c87d758a56%26audio_language%3Dhi&dai-ah=0&tfcd=0&ppid=Z5X_0da74e0e3a506e1f8b51f993d9f1b8ca7a0a921ae0171d7994a9656816901435&auth-token=event%3DLUMV7wj4SkmISKqpzrJJVA~exp%3D1792814157~hmac%3D963c7e8fb9ba42ef21217792e4214ca38064f813bcc4d104fb653a231e74d6b3&ctv=0&mv=366.com.daemon.shelper&ms=Co0FmsA_ATEaOgGm2QX7cWWdeMg_CDqW-RmBev8zOVwMRhzIPfk0B2nR0NN7XWiF0cSjq_IZN-b58b8C-Cc8m3Sx1qMSyQRnBp9VnQEfdKBwuDqryuXBfTwisp_O8s3yKMTnE7SbYzEZpNb_9Oucj9Ui0NALeuJCQf1bClxy3p6-JvIdSeuB_vUInF0N7yzRGIJnHT5Eptfvq_2ReE3PHXnwDZ358QRiyFl1ZaTApM4_wez5hhNEOGt9iDJjxqSCChH_lUMaIWo_vP7B1cCSYRBRnnE8S-D8e1DVv9Z6X9dbttDhryrdntmrN87FsilPgUR7WPUv4MhH9QzHHw3HysQeVDpBU2zYQX-1G99ORYox3lxsGZR_hkQtaMFv24OL8az_BJoXlDIkw-iZx8cU2JbW96Ec6Acr9fiXvjyZpXAnATHfShJ7I9viBC-uNsEOjj-3CStECbRBDmVZ9OusVBXuLBqI0CFgll6dse8LWWD8u-PPutKNPwjovsXAuLg4ckVjjUfczNCX2nlwtKI6OuIJjdFTjb9QzND-xFuXdIQmBpboE79WWMSCyrqaBrtXm4aLf6qPbUK-z_DmlRSdLcA9mLCC3dBZcn2O9JvIFi9k2_wPwzPF7fAM15pNO0C3IfUyCQDQUf81ipJoFiz3rVLTIkY-BeDSrrO0-7dpF7J68-lSP_3-Y5bJpnhgi6OcWAs4i2Tnp6SZTyMQD4abPQPm5ioP9gtXcUba6jOTBnaGRF7UDzQXag1dFJxhK5XaEseFn3usxapO64Py2gCukxK3l6dQrNQ9ZZii7dMZ1CiSfQJHyljw8QwJNbr1__6-XWjQvUv3a-hhOGVXqaKT1rAvIAwOm2UWd8eC-AWyX_8gBA&js=ima-android.3.38.0&correlator=141258942404848&ptt=20&osd=2&sdki=445&sdkv=h.3.538.0%2Fn.android.3.38.0%2Fcom.graymatrix.did&uach=WyJBbmRyb2lkIiwiMTMuMC4wIiwiIiwiQ1BIMjIyMyIsIjE1NS4wLjgwNTkuNDMiLG51bGwsMSxudWxsLCIiLFtbIkFuZHJvaWQgV2ViVmlldyIsIjE1NS4wLjgwNTkuNDMiXSxbIkNocm9taXVtIiwiMTU1LjAuODA1OS40MyJdLFsiTm90KEE6QnJhbmQiLCIyNC4wLjAuMCJdXSwwXQ..&ua=Mozilla%2F5.0%20(Linux%3B%20Android%2013%3B%20CPH2223%20Build%2FTP1A.220905.001%3B%20wv)%20AppleWebKit%2F537.36%20(KHTML%2C%20like%20Gecko)%20Version%2F4.0%20Chrome%2F155.0.8059.43%20Mobile%20Safari%2F537.36&an=com.graymatrix.did&msid=com.graymatrix.did&eid=95331589%2C95332046&frm=-1&omid_p=Google1%2Fandroid.3.38.0&sdk_apis=7%2C8&sid=A3B54FD6-9024-465D-819F-8DD239748A11&ssss=gima&url=com.graymatrix.did.adsenseformobileapps.com%2F&is_lat=0&idtype=adid&rdid=5d4ea872-7d2b-40b4-9835-cc2d5cfd37c3&eo_id=FEA1512F-0FA3-42C9-8D0A-C648B3D41245&eo_id_ts=1790934322"

headers["content-length"] = str(len(body.encode("utf-8")))

r = requests.post(url, headers=headers, data=body, timeout=30)

print(r.status_code)
print(r.text)
