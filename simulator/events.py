from dataclasses import dataclass
from collections import deque
import time


@dataclass
class Event:
    type: str
    source: str
    timestamp: float
    payload: dict


class EventBus:

    def __init__(self):
        self.queue = deque()

    def emit(self, event: Event):
        self.queue.append(event)

    def drain(self):
        events = list(self.queue)
        self.queue.clear()
        return events


def create_event(event_type, source, payload=None):
    return Event(
        type=event_type,
        source=source,
        timestamp=time.time(),
        payload=payload or {}
    )


def should_react_to_event(event_text: str) -> bool:
    keywords = [
        "enter", "entered", "leave", "left",
        "lost", "error", "fail",
        "noise", "loud",
        "alarm", "warning",
        "fell", "fire"
    ]
    return any(k in event_text.lower() for k in keywords)


def extract_focus_from_event(event_text: str) -> str | None:
    words = event_text.split()
    return words[0] if words else None


def sync_world_with_event(world, text: str):
    text_lower = text.lower()
    name = extract_focus_from_event(text)

    if not name:
        return

    name = name.lower()

    if "entered" in text_lower:
        world.add_person(name)

    if "left" in text_lower:
        world.remove_person(name)