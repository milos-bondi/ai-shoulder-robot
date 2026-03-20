from world import World
from robot import Robot

# =========================
# CONTEXT BUILDING
# =========================
def build_contextualized_message(user_text: str, world: World, robot: Robot) -> str:

    snapshot = world.snapshot()

    people = ", ".join(snapshot["people"]) if snapshot["people"] else "none"
    objects_ = ", ".join(snapshot["objects"]) if snapshot["objects"] else "none"
    
    # world is now storing events as lists, snaphost['events']
    events = snapshot.get("events", [])
    last_event = events[-1] if events else "none"
    
    focus = robot.state.current_focus or "none"

    return f"""
SIMULATION CONTEXT
room: {snapshot["room"]}
people: {people}
objects: {objects_}
noise: {snapshot["noise"]}
internet: {snapshot["internet"]}
last_event: {last_event}
current_focus: {focus}

USER REQUEST
{user_text}

Use the simulation context only if it is relevant to the user's request.
Do not invent people, objects, or events that are not listed.
""".strip()


def build_event_prompt(world: World, event_text: str) -> str:
    snapshot = world.snapshot()

    people = ", ".join(snapshot["people"]) if snapshot["people"] else "none"

    return f"""
WORLD CONTEXT
room: {snapshot["room"]}
people: {people}
event: {event_text}

TASK
React briefly to the new event in the world context.
Comportati come un robot da spalla intelligente. Sii conciso e naturale.
""".strip()


def should_use_simulated_context(user_text: str) -> bool:
    text = user_text.lower().strip()

    world_keywords = [
        "cosa vedi", "che cosa vedi", "chi c'è", "chi e", "chi è",
        "cosa c'è", "cosa ce", "dov'è", "dove è", "dove si trova",
        "vicino a me", "attorno a me", "intorno a me", "nella stanza",
        "nel mondo", "qui", "lì", "li", "lei", "lui",
        "what do you see", "who is here", "where is", "around me",
    ]

    return any(k in text for k in world_keywords)


def prepare_backend_message(user_text: str, world: World, robot: Robot) -> str:
    if should_use_simulated_context(user_text):
        return build_contextualized_message(user_text, world, robot)
    return user_text