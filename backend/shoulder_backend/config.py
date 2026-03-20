import os
from pathlib import Path

class Settings:
    app_name: str = "AI Shoulder Robot Backend"
    debug: bool = True
    base_dir: Path = Path(__file__).resolve().parent
    audio_dir: Path = base_dir.parent / "generated_audio"
    vision_dir: Path = base_dir.parent / "vision_frames"

settings = Settings()