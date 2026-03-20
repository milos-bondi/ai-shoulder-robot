from dataclasses import dataclass


@dataclass
class RobotState:

    mode: str = "idle"

    battery_level: float = 100.0

    location: str = "desk"

    last_user_input: str | None = None
    last_robot_response: str | None = None

    # 🔥 NEW: attenzione del robot
    current_focus: str | None = None