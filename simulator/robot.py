import time
import random
from logger import Logger


IDLE_REASON_COOLDOWN = 8.0
SPEAK_COOLDOWN = 15.0


class Robot:

    def __init__(self, state):
        self.state = state

        # --- heartbeat state ---
        self.last_idle_reason_at = 0.0
        self.last_spoken_at = 0.0
        self.last_world_version_seen = -1
        self.last_spontaneous_text = ""
        
        

    # =========================
    # CORE BEHAVIOR
    # =========================
    def speak(self, text: str):

        self.state.mode = "speaking"

        print(f"\nROBOT > {text}")

        self.state.last_robot_response = text

        self.state.mode = "idle"

    def think(self):

        self.state.mode = "thinking"

        print("\n[Robot thinking...]")

    # =========================
    # HEARTBEAT
    # =========================
    def heartbeat(self, world, backend):
        now = time.time()

        # 1. check world change
        world_changed = world.version != self.last_world_version_seen
        if not world_changed:
            return

        self.last_world_version_seen = world.version

        # 2. cooldown reasoning
        if now - self.last_idle_reason_at < IDLE_REASON_COOLDOWN:
            return

        self.last_idle_reason_at = now

        # 3. generate context prompt
        prompt = self.build_idle_prompt(world)
        if not prompt:
            return

        # 4. cooldown speaking
        if now - self.last_spoken_at < SPEAK_COOLDOWN:
            return

        # 5. anti-duplicate (we compare the prompt so we don't spam the LLM for the exact same state)
        if prompt == self.last_spontaneous_text:
            return

        self.last_spoken_at = now
        self.last_spontaneous_text = prompt

        # 6. Call backend to get a natural thought
        self.think()
        try:
            result = backend.send_text(prompt)
            thought = result.get("response", "")
            if thought:
                self.speak(thought)
        except Exception as e:
            Logger.info(f"Robot heartbeat LLM error: {e}")

    # =========================
    # SIMPLE IDLE REASONING
    # =========================
    def build_idle_prompt(self, world) -> str | None:
        snapshot = world.snapshot()

        people = snapshot.get("people", [])
        objects_ = snapshot.get("objects", [])
        noise = snapshot.get("noise", 0)

        # =========================
        # FOCUS DETERMINATION
        # =========================
        focus_reason = None
        
        event = world.pop_next_event()
        if event:
            focus_reason = f"Un evento è appena accaduto: {event}"
        elif people:
            focus_reason = f"Ci sono queste persone nella stanza: {', '.join(people)}"
        elif objects_:
            focus_reason = f"Vedi questi oggetti: {', '.join(objects_)}"
        elif noise and noise > 0.7:
            focus_reason = "L'ambiente è molto rumoroso."

        if not focus_reason:
            return None

        # Build prompt for LLM
        prompt = f"""
CONTESTO AMBIENTALE (SPONTANEO)
room: {snapshot.get("room")}
motivo_attenzione: {focus_reason}

TASK
Fai un breve commento spontaneo e naturale (max 1 o 2 frasi) su ciò che hai notato.
Comportati come un robot da spalla intelligente. 
Non salutare, non presentarti e non fare domande aperte se non strettamente necessarie. Fai solo un'osservazione naturale come se stessi pensando ad alta voce.
""".strip()

        return prompt

        