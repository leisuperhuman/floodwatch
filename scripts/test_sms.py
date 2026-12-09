import os
import requests

username = os.environ.get("AT_USERNAME")
api_key = os.environ.get("AT_API_KEY")

# Debug: Check if secrets are actually loaded (prints length, not the key)
print(f"🔑 Username loaded: {len(username) > 0 if username else False}")
print(f"🔑 API Key loaded: {len(api_key) > 0 if api_key else False}")

url = "https://api.africastalking.com/version1/messaging"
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

print("📡 Sending request...")
response = requests.post(url, headers=headers, data=data)

print(f"Status Code: {response.status_code}")
print(f"Server Response: {response.text}")