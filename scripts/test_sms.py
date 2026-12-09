import os
import africastalking

username = os.environ.get("AT_USERNAME")
api_key = os.environ.get("AT_API_KEY")

africastalking.initialize(username, api_key)
sms = africastalking.SMS

# Your registered number from the screenshot
recipients = ["+265990252025"]
message = "Flood Watch Test: Your SMS alert system is working perfectly! 🌊🛡️"

response = sms.send(message, recipients)
print(f"Response: {response}")