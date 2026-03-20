import requests


class BackendClient:

    def __init__(self, base_url="http://127.0.0.1:8000"):
        self.base_url = base_url

    def send_text(self, text: str):

        url = f"{self.base_url}/conversation"

        payload = {
            "session_id": "robot_sim_session",
            "message": text
        }

        response = requests.post(url, json=payload)

        if response.status_code != 200:
            raise Exception(response.text)

        return response.json()

    def send_voice(self, audio_path: str):

        url = f"{self.base_url}/voice_conversation"

        files = {
            "audio": open(audio_path, "rb")
        }

        data = {
            "session_id": "robot_sim_session"
        }

        response = requests.post(url, files=files, data=data)

        if response.status_code != 200:
            raise Exception(response.text)

        return response.json()

    def get_notifications(self):
        url = f"{self.base_url}/notifications"
        try:
            response = requests.get(url, timeout=2.0)
            if response.status_code == 200:
                return response.json().get("notifications", [])
        except requests.RequestException:
            pass
        return []

    def speak(self, text: str):

        url = f"{self.base_url}/speak"

        response = requests.post(
            url,
            json={"text": text}
        )

        if response.status_code != 200:
            raise Exception(response.text)

        # salva audio temporaneo
        import tempfile

        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp.write(response.content)
        tmp.close()

        return tmp.name