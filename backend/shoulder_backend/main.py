from fastapi import FastAPI
from shoulder_backend.api import router

app = FastAPI(
    title="AI Shoulder Robot Backend",
    description="Backend API for the wearable AI shoulder robot",
    version="0.1.0",
)

app.include_router(router)