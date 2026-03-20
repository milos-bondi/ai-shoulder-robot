from pydantic import BaseModel
from shoulder_backend.ai_pipeline import generate_ai_response, memory
from fastapi import BackgroundTasks

class ConversationRequest(BaseModel):
    session_id: str
    message: str

class ConversationResponse(BaseModel):
    response: str

def handle_conversation(session_id: str, message: str, background_tasks: BackgroundTasks = None):
    if background_tasks:
        background_tasks.add_task(memory.save_message, session_id, "user", message or "")
    else:
        memory.save_message(session_id, "user", message or "")

    ai_reply = generate_ai_response(session_id, message or "", background_tasks)

    return ai_reply or ""