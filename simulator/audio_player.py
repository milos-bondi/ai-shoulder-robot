import requests
import sounddevice as sd
import soundfile as sf
import tempfile
import os


def play_audio(audio_path, backend_url="http://127.0.0.1:8000"):

    if os.path.exists(audio_path):

        data, samplerate = sf.read(audio_path)
        sd.play(data, samplerate)
        sd.wait()
        return

    url = f"{backend_url}/{audio_path}"

    r = requests.get(url)

    if r.status_code != 200:
        print("Could not download audio")
        return

    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
        f.write(r.content)
        temp_path = f.name

    data, samplerate = sf.read(temp_path)

    sd.play(data, samplerate)
    sd.wait()