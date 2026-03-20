from openai import OpenAI
from pathlib import Path
import uuid
import os
import time

from .config import settings

client = OpenAI()

TTS_MODEL = "gpt-4o-mini-tts"
TTS_VOICE = "alloy"

AUDIO_DIR = settings.audio_dir
AUDIO_DIR.mkdir(exist_ok=True)


def cleanup_old_audio_files(max_age_hours=1.0):
    try:
        now = time.time()
        for f in AUDIO_DIR.glob("*.mp3"):
            if f.is_file():
                if now - f.stat().st_mtime > max_age_hours * 3600:
                    f.unlink()
    except Exception as e:
        print(f"Error cleaning up audio files: {e}")


def synthesize_speech(text: str, voice: str = TTS_VOICE) -> str:
    cleanup_old_audio_files()
    filename = f"{uuid.uuid4()}.mp3"
    output_path = AUDIO_DIR / filename

    with client.audio.speech.with_streaming_response.create(
        model=TTS_MODEL,
        voice=voice,
        input=text
    ) as response:
        response.stream_to_file(output_path)

    return str(output_path)