import os
import requests

username = os.environ.get("AT_USERNAME")
api_key = os.environ.get("AT_API_KEY")

# We are using the Sandbox URL
url = "https://api.sandbox.africastalking.com/version1/messaging"

headers = {
    "ApiKey": api_key,
    "Content-Type": "application/x-www-form-urlencoded",
    "Accept": "application/json"
}

data = {
    "username": username,
    "to": "+265885312389",  # Your new test number
    "message": "FLOOD WATCH TEST: This is a test alert from the Flood Watch system. Your phone is successfully registered for emergency flood warnings. 🌊🛡️"
}

print("📡 Sending request to SANDBOX...")
response = requests.post(url, headers=headers, data=data)

print(f"Status Code: {response.status_code}")
print(f"Server Response: {response.text}")