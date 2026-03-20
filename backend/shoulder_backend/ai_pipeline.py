from openai import OpenAI
import json
import base64
import time

from .memory_manager import MemoryManager
from .context_engine import ContextEngine
from .topic_extractor import detect_topic
from .cognitive_compiler import run_cognitive_compilation
from .state_estimator import sensor_manager
from .config import settings

# tool registry
from .tools import GLOBAL_TOOL_REGISTRY

client = OpenAI()
MODEL_NAME = "gpt-4o-mini"

memory = MemoryManager(db_path="robot_memory.db")
context_engine = ContextEngine(memory_manager=memory)


def build_system_message():
    return {
        "role": "system",
        "content": """
You are an AI assistant running on a wearable shoulder robot.

Rules:
- Respond naturally, concisely and in a conversational tone ALWAYS suitable for voice output.
- NEVER use bullet points or numbered lists. Speak in a continuous, flowing discourse.
- NEVER tell the user to "click links", "read the article", or "visit the website". The user is listening to your voice and has no screen.
- When reporting news or web results: Summarize the 2-3 most important points together in a conversational manner. Mention the source, but do NOT read URLs.
- You have access to tools (weather, timers, etc.). If the user asks for something that matches a tool, YOU MUST CALL THE TOOL to perform the action. Do not just pretend to do it in text.
- Never invent news or pretend to perform actions you can't actually execute.
- If a tool fails, gracefully tell the user.
""",
    }


def _background_topic_detection(session_id: str, text: str, message_id: str):
    try:
        topic, conf = detect_topic(text)
        if topic:
            memory.add_topic(
                session_id=session_id,
                topic=topic,
                score=conf,
                source_message_id=message_id,
            )
    except Exception as e:
        print(f"[BACKGROUND] Error in topic detection: {e}")

def _get_latest_vision_frame() -> str | None:
    frame_path = settings.vision_dir / "latest_frame.jpg"
    if frame_path.exists():
        # Check if the frame is newer than 5 minutes (300 seconds)
        if time.time() - frame_path.stat().st_mtime < 300:
            try:
                with open(frame_path, "rb") as f:
                    return base64.b64encode(f.read()).decode('utf-8')
            except Exception as e:
                print(f"[VISION] Error reading frame: {e}")
    return None

def generate_ai_response(session_id: str, user_text: str, background_tasks=None, user_id: str = "default_user") -> str:

    # -----------------------------
    # 1. USER INPUT & CONTEXT
    # -----------------------------

    recent_msgs = memory.get_recent_messages(session_id, limit=15)
    history = [
        {"role": msg["role"], "content": msg["text"] or ""}
        for msg in recent_msgs
    ]

    print("\n================ AI PIPELINE DEBUG ================")
    print("RAW USER MESSAGE:", repr(user_text))

    resolved = context_engine.resolve_user_input(
        user_text=user_text,
        session_id=session_id,
        user_id=user_id,
    )

    enriched_text = resolved["enriched_text"]
    context_bundle = resolved["context_bundle"]

    print("ENRICHED MESSAGE:", repr(enriched_text))

    # -----------------------------
    # 2. TOPIC DETECTION
    # -----------------------------

    session_state = memory.get_session_state(session_id)
    topic = session_state.get("active_topic", "generale")

    if background_tasks:
        background_tasks.add_task(_background_topic_detection, session_id, enriched_text, "unknown")
        background_tasks.add_task(run_cognitive_compilation, user_id, session_id, memory)
    else:
        _background_topic_detection(session_id, enriched_text, "unknown")
        run_cognitive_compilation(user_id, session_id, memory)

    # -----------------------------
    # 3. PREPARE LLM CONTEXT
    # -----------------------------

    system_context = {
        "user_request": enriched_text,
        "active_topic": topic,
        "context": context_bundle,
        "environmental_sensors": sensor_manager.get_environmental_summary(),
    }

    messages = [build_system_message()] + history
    messages.append({
        "role": "system",
        "content": "Structured system context:\n" + json.dumps(system_context, ensure_ascii=False, indent=2)
    })
    
    user_message_content = [{"type": "text", "text": enriched_text}]
    
    latest_frame_b64 = _get_latest_vision_frame()
    if latest_frame_b64:
        user_message_content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{latest_frame_b64}",
                "detail": "low"
            }
        })
        print(f"[VISION] Injected passive background frame (Low Detail)")

    messages.append({
        "role": "user",
        "content": user_message_content,
    })

    openai_tools = GLOBAL_TOOL_REGISTRY.get_openai_tools()

    # -----------------------------
    # 5. CALL OPENAI (With Tools)
    # -----------------------------

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        tools=openai_tools,
        tool_choice="auto"
    )

    response_message = response.choices[0].message
    tool_calls = response_message.tool_calls
    intent_used = []

    if tool_calls:
        # L'LLM ha deciso di chiamare uno o più tool
        messages.append(response_message)
        
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            intent_used.append(function_name)
            
            try:
                function_args = json.loads(tool_call.function.arguments)
            except Exception:
                function_args = {}
                
            print(f"EXECUTING TOOL: {function_name} with args {function_args}")
            
            try:
                tool = GLOBAL_TOOL_REGISTRY.get(function_name)
                # I tool ricevono i parametri come definiti in parameters dict
                raw_result = tool.func(**function_args)
                if isinstance(raw_result, dict):
                    result_string = json.dumps(raw_result.get("data", raw_result), ensure_ascii=False)
                else:
                    result_string = str(raw_result)
            except Exception as e:
                print(f"Tool execution error: {e}")
                result_string = f"Error executing tool: {e}"
                
            messages.append({
                "tool_call_id": tool_call.id,
                "role": "tool",
                "name": function_name,
                "content": result_string,
            })
            
        # Richiama l'LLM con i risultati dei tool per generare la risposta vocale
        final_response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
        )
        assistant_text = final_response.choices[0].message.content
    else:
        # Nessun tool chiamato
        assistant_text = response_message.content
        intent_used.append("chat")

    # -----------------------------
    # 8. SALVA RISPOSTA IN BACKGROUND
    # -----------------------------

    if background_tasks:
        background_tasks.add_task(
            memory.save_message,
            session_id=session_id,
            role="assistant",
            text=assistant_text,
            topic=topic,
            metadata={"tool_calls": intent_used}
        )
    else:
        memory.save_message(
            session_id=session_id,
            role="assistant",
            text=assistant_text,
            topic=topic,
            metadata={"tool_calls": intent_used}
        )

    # -----------------------------
    # DEBUG
    # -----------------------------

    print("\n================ AI PIPELINE DEBUG ================")
    print("ENRICHED MESSAGE:", repr(enriched_text))
    print("DETECTED TOPIC:", topic)
    print("TOOLS USED:", intent_used)
    print("==================================================\n")

    if assistant_text:
        return assistant_text

    return "Mi dispiace, non sono riuscito a generare una risposta."