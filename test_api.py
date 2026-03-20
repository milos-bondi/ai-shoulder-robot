import requests
import time

url_conv = "http://127.0.0.1:8000/conversation"
url_notifs = "http://127.0.0.1:8000/notifications"

print("Triggering...")
res = requests.post(url_conv, json={
    "session_id": "test",
    "message": "Imposta un timer usando il tool set_timer con minutes=0.08 e reason='test'."
})
print("AI Response:", res.json().get("response"))
time.sleep(6)
print("Notifications:", requests.get(url_notifs).json())
