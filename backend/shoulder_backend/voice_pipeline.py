from fastapi import UploadFile, BackgroundTasks
from .speech_to_text import transcribe_audio_file
from .text_to_speech import synthesize_speech
from .conversation import handle_conversation


def handle_voice_conversation(session_id: str, audio_file: UploadFile, background_tasks: BackgroundTasks = None) -> dict:
    transcript = transcribe_audio_file(audio_file)

    if not transcript.strip():
        return {
            "transcript": "",
            "response": "Non ho sentito nulla di chiaro.",
            "audio_path": ""
        }

    reply_text = handle_conversation(session_id, transcript, background_tasks)
    audio_path = synthesize_speech(reply_text)

    return {
        "transcript": transcript,
        "response": reply_text,
        "audio_path": audio_path
    }