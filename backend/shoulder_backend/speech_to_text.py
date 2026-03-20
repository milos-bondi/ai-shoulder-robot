from openai import OpenAI
from fastapi import UploadFile
import tempfile
import os

client = OpenAI()

TRANSCRIPTION_MODEL = "gpt-4o-mini-transcribe"


def transcribe_audio_file(upload_file: UploadFile) -> str:
    suffix = os.path.splitext(upload_file.filename or "audio.wav")[1] or ".wav"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(upload_file.file.read())
        tmp_path = tmp.name

    try:
        with open(tmp_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model=TRANSCRIPTION_MODEL,
                file=audio_file
            )

        text = getattr(transcript, "text", None)
        return text or ""
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)