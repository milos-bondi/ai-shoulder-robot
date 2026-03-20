from api_client import BackendClient
from robot_state import RobotState
from robot import Robot
from world import World
from logger import Logger

from events import EventBus, create_event, should_react_to_event, extract_focus_from_event, sync_world_with_event
from context_bridge import prepare_backend_message, build_event_prompt

from audio_recorder import record_audio, VADListener
from audio_player import play_audio
from scenario_runner import ScenarioRunner

import time
import sys
import select


# =========================
# COMMAND HANDLER
# =========================
def handle_simulator_command(command: str, world: World, robot: Robot, backend: BackendClient, event_bus: EventBus) -> bool:
    parts = command.strip().split()

    if not parts:
        return True

    if parts[0] == "/state":
        print("\nROBOT STATE >", robot.state)
        print("WORLD STATE >", world)
        return True

    if parts[0] == "/world":
        if len(parts) < 3:
            print("Usage: /world <action> <value>")
            return True

        action = parts[1]
        value = parts[2].strip()

        if action == "room":
            world.set_room(value)
        elif action == "add_object":
            world.add_object(value)
        elif action == "remove_object":
            world.remove_object(value)
        elif action == "add_person":
            world.add_person(value)
        elif action == "remove_person":
            world.remove_person(value)
        elif action == "noise":
            try:
                world.set_noise(float(value))
            except ValueError:
                print("Noise must be 0-1")
                return True
        elif action == "internet":
            world.set_internet(value.lower() in {"on", "true", "1"})
        else:
            print("Unknown /world action")
            return True

        print("\nWORLD UPDATED >", world)
        return True

    if parts[0] == "/event":
        if len(parts) < 2:
            print("Usage: /event <description>")
            return True

        text = " ".join(parts[1:])
        event_bus.emit(create_event("USER_EVENT", "cli", {"text": text}))

        return True

    return False


# =========================
# MAIN LOOP
# =========================
def main():
    Logger.info("Starting simulator")

    backend = BackendClient()
    robot = Robot(RobotState())
    world = World()
    event_bus = EventBus()
    vad = VADListener(event_bus)
    scenario_runner = ScenarioRunner(event_bus)

    mode = "text"

    print("\nAI Shoulder Robot Simulator")

    HEARTBEAT_INTERVAL = 1.0
    next_heartbeat = time.time() + HEARTBEAT_INTERVAL

    while True:
        try:
            timeout = max(0.0, next_heartbeat - time.time())

            ready, _, _ = select.select([sys.stdin], [], [], timeout)

            # =========================
            # USER INPUT AVAILABLE
            # =========================
            if ready:
                user_text = sys.stdin.readline().strip()

                if user_text == "/quit":
                    break

                if user_text == "/voice":
                    if mode != "voice":
                        mode = "voice"
                        print("\n[Switched to VOICE mode. The microphone is permanently listening. Type /text to stop.]")
                        vad.start()
                    continue

                if user_text == "/text":
                    if mode != "text":
                        mode = "text"
                        print("\n[Switched to TEXT mode.]")
                        vad.stop()
                    continue

                if user_text.startswith("/play "):
                    filepath = user_text.split(" ", 1)[1]
                    scenario_runner.play(filepath)
                    continue

                if not user_text:
                    continue

                if handle_simulator_command(user_text, world, robot, backend, event_bus):
                    pass
                else:
                    robot.state.last_user_input = user_text

                    message_for_backend = prepare_backend_message(user_text, world, robot)

                    robot.think()

                    result = backend.send_text(message_for_backend)

                    robot.speak(result.get("response", ""))

            # =========================
            # EVENT PROCESSING
            # =========================
            # Process any events emitted during this tick (e.g. from the command handler)
            for event in event_bus.drain():
                if event.type == "USER_EVENT":
                    text = event.payload["text"]
                    
                    world.emit_event(text)

                    # focus
                    focus = extract_focus_from_event(text)
                    if focus:
                        robot.state.current_focus = focus

                    # sync world
                    sync_world_with_event(world, text)

                    print(f"\nEVENT RECORDED > {text}")

                    # auto reaction
                    if should_react_to_event(text):
                        print("\n[Robot reacting...]")
                        try:
                            prompt = build_event_prompt(world, text)
                            result = backend.send_text(prompt)
                            robot.speak(result.get("response", ""))
                        except Exception as e:
                            Logger.info(f"Event error: {e}")
                            
                    robot.last_event_seen = text

                elif event.type == "VOICE_INPUT":
                    audio_path = event.payload["audio_path"]
                    robot.state.mode = "listening"
                    
                    try:
                        print("🤖 [Robot thinking about your voice...]")
                        result = backend.send_voice(audio_path)
                        
                        transcript = result.get("transcript", "")
                        response_text = result.get("response", "")
                        out_audio_path = result.get("audio_path", "")
                        
                        print(f"🎤 Hai detto: {transcript}")
                        
                        if response_text:
                            robot.speak(response_text)
                            if out_audio_path:
                                # Stop listening before playing to avoid self-echoing
                                vad.pause()
                                play_audio(out_audio_path)
                                vad.resume()
                                
                    except Exception as e:
                        Logger.info(f"Voice pipeline error: {e}")

                elif event.type == "SCENARIO_COMMAND":
                    command = event.payload["command"]
                    print(f"\n[SCENARIO PLAY] {command}")
                    
                    try:
                        if not handle_simulator_command(command, world, robot, backend, event_bus):
                            # Treat it as standard text input
                            robot.state.last_user_input = command
                            message_for_backend = prepare_backend_message(command, world, robot)
                            robot.think()
                            try:
                                result = backend.send_text(message_for_backend)
                                robot.speak(result.get("response", ""))
                            except Exception as e:
                                Logger.info(f"Scenario backend error: {e}")
                    except Exception as e:
                        Logger.info(f"Command execution error: {e}")

            # =========================
            # ASYNC PUSH EVENTS (Timers, etc)
            # =========================
            if not ready:
                try:
                    notifs = backend.get_notifications()
                    for notif in notifs:
                        print("\n[NOTIFICATION] Il backend ha pushato un evento asincrono!")
                        robot.speak(notif)
                except Exception as e:
                    pass

            # =========================
            # HEARTBEAT (idle loop)
            # =========================
            if not ready:
                robot.heartbeat(world, backend)

            # =========================
            # TIMER UPDATE
            # =========================
            now = time.time()
            if now >= next_heartbeat:
                next_heartbeat = now + HEARTBEAT_INTERVAL

        except Exception as e:
            Logger.info(f"Error: {e}")

if __name__ == "__main__":
    main()