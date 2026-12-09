import os
import requests

username = os.environ.get("AT_USERNAME")
api_key = os.environ.get("AT_API_KEY")

# DEBUG: Print the EXACT username with quotes to reveal hidden spaces
print(f"🔑 Username is: '{username}'")
print(f"🔑 Key length: {len(api_key)}")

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