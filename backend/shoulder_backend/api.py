from fastapi import FastAPI, APIRouter, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import pathlib

from .conversation import (
    ConversationRequest,
    ConversationResponse,
    handle_conversation
)

from .speech_to_text import transcribe_audio_file
from .text_to_speech import synthesize_speech
from .voice_pipeline import handle_voice_conversation


app = FastAPI()
router = APIRouter()


# --------------------------------------------------
# Resolve absolute path to generated_audio directory
# --------------------------------------------------

from .config import settings
AUDIO_DIR = settings.audio_dir
VISION_DIR = settings.vision_dir

AUDIO_DIR.mkdir(exist_ok=True)
VISION_DIR.mkdir(exist_ok=True)


# --------------------------------------------------
# Schemas
# --------------------------------------------------

class TranscriptionResponse(BaseModel):
    text: str


class SpeakRequest(BaseModel):
    text: str
    voice: str | None = None


class VoiceConversationResponse(BaseModel):
    transcript: str
    response: str
    audio_path: str


class VisionUploadResponse(BaseModel):
    status: str
    message: str


# --------------------------------------------------
# Health
# --------------------------------------------------

@router.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "ai-shoulder-robot-backend"
    }


# --------------------------------------------------
# Notifications Polling
# --------------------------------------------------

from .notifications import pop_notifications

@router.get("/notifications")
def get_notifications():
    notifs = pop_notifications()
    return {"notifications": notifs}


# --------------------------------------------------
# Text conversation
# --------------------------------------------------

@router.post("/conversation", response_model=ConversationResponse)
def conversation(request: ConversationRequest, background_tasks: BackgroundTasks):

    reply = handle_conversation(
        request.session_id,
        request.message,
        background_tasks
    )

    return ConversationResponse(response=reply)


# --------------------------------------------------
# Speech → Text
# --------------------------------------------------

@router.post("/transcribe", response_model=TranscriptionResponse)
def transcribe(audio: UploadFile = File(...)):

    text = transcribe_audio_file(audio)

    return TranscriptionResponse(text=text)


# --------------------------------------------------
# Text → Speech
# --------------------------------------------------

@router.post("/speak")
def speak(request: SpeakRequest):

    audio_path = synthesize_speech(
        text=request.text,
        voice=request.voice or "alloy"
    )

    return FileResponse(
        path=audio_path,
        media_type="audio/mpeg",
        filename="response.mp3"
    )


# --------------------------------------------------
# Voice pipeline
# --------------------------------------------------

@router.post("/voice_conversation", response_model=VoiceConversationResponse)
def voice_conversation(
    background_tasks: BackgroundTasks,
    session_id: str = Form(...),
    audio: UploadFile = File(...)
):

    result = handle_voice_conversation(session_id, audio, background_tasks)

    return VoiceConversationResponse(**result)


# --------------------------------------------------
# Sensor Manager Endpoint
# --------------------------------------------------

from .state_estimator import sensor_manager

class SensorPayload(BaseModel):
    imu_activity: str | None = None
    tof_distance_m: float | None = None
    co2_ppm: int | None = None
    voc_index: int | None = None
    temperature_c: float | None = None
    humidity: float | None = None

@router.post("/sensors/update")
def update_sensors(payload: SensorPayload):
    # In pydantic v2 model_dump è preferito, dict() è il fallback
    data = payload.dict(exclude_unset=True) if hasattr(payload, 'dict') else vars(payload)
    sensor_manager.update_state(data)
    return {"status": "success", "message": "Sensor state updated"}

# --------------------------------------------------
# Vision Upload Endpoint
# --------------------------------------------------

@router.post("/vision/upload_frame", response_model=VisionUploadResponse)
async def upload_frame(frame: UploadFile = File(...)):
    frame_path = VISION_DIR / "latest_frame.jpg"
    contents = await frame.read()
    with open(frame_path, "wb") as f:
        f.write(contents)
    return VisionUploadResponse(status="success", message="Frame received and saved.")


# --------------------------------------------------
# Register router
# --------------------------------------------------

app.include_router(router)


# --------------------------------------------------
# Serve generated audio files
# --------------------------------------------------

app.mount(
    "/generated_audio",
    StaticFiles(directory=str(AUDIO_DIR)),
    name="generated_audio"
)