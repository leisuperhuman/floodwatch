import os
import requests

username = os.environ.get("AT_USERNAME")
api_key = os.environ.get("AT_API_KEY")

print(f"🔑 Username loaded: {bool(username)}")
print(f"🔑 API Key loaded: {bool(api_key)}")
print(f"🔑 key prefix: {api_key[:6] if api_key else 'NONE'}... length: {len(api_key) if api_key else 0}")

# >>> SANDBOX URL (matches your 'sandbox' username + sandbox key) <<<
url = "https://api.sandbox.africastalking.com/version1/messaging"

headers = {
    "ApiKey": api_key,
    "Content-Type": "application/x-www-form-urlencoded",
    "Accept": "application/json"
}
data = {
    "username": username,
    "to": "+265990252025",
    "message": "Flood Watch Test: System working! 🌊"
}

print("📡 Sending request to SANDBOX...")
response = requests.post(url, headers=headers, data=data)

print(f"Status Code: {response.status_code}")
print(f"Server Response: {response.text}")