from dataclasses import dataclass, field


@dataclass
class WorldState:
    room: str = "bedroom"
    people: list[str] = field(default_factory=list)
    objects: list[str] = field(default_factory=lambda: ["laptop"])
    noise: float = 0.1
    internet: bool = True
    events: list[str] = field(default_factory=list)  # 🔥 nuovo

class World:
    def __init__(self):
        self.state = WorldState()

        # 🔥 NUOVO: versione del mondo
        self.version = 0

    # =========================
    # INTERNAL
    # =========================
    def _bump_version(self):
        self.version += 1

    # =========================
    # WORLD MUTATIONS
    # =========================
    def set_room(self, room: str):
        self.state.room = room
        self._bump_version()

    def add_person(self, name: str):
        if name not in self.state.people:
            self.state.people.append(name)
            self._bump_version()

    def remove_person(self, name: str):
        if name in self.state.people:
            self.state.people.remove(name)
            self._bump_version()

    def add_object(self, obj: str):
        if obj not in self.state.objects:
            self.state.objects.append(obj)
            self._bump_version()

    def remove_object(self, obj: str):
        if obj in self.state.objects:
            self.state.objects.remove(obj)
            self._bump_version()

    def set_noise(self, value: float):
        value = max(0.0, min(1.0, value))
        if value != self.state.noise:
            self.state.noise = value
            self._bump_version()

    def set_internet(self, enabled: bool):
        if enabled != self.state.internet:
            self.state.internet = enabled
            self._bump_version()

    def emit_event(self, text: str):
        self.state.events.append(text)
        self._bump_version()

    # =========================
    # READ
    # =========================
    def snapshot(self) -> dict:
        return {
            "room": self.state.room,
            "people": list(self.state.people),
            "objects": list(self.state.objects),
            "noise": self.state.noise,
            "internet": self.state.internet,
            "events": list(self.state.events),  # 🔥 nuovo
        }

    def __str__(self):
        s = self.snapshot()
        events = s.get("events", [])
        last_event = events[-1] if events else "none"
        return (
            f"WorldState(room={s['room']}, "
            f"people={s['people']}, "
            f"objects={s['objects']}, "
            f"noise={s['noise']}, "
            f"internet={s['internet']}, "
            f"last_event={last_event}, "
            f"version={self.version})"
        )
    def pop_next_event(self) -> str | None:
        if not self.state.events:
            return None
        return self.state.events.pop(0)