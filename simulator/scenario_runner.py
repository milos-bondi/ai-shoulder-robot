import json
import time
import threading

class ScenarioRunner:
    """
    Riproduce sequenze di comandi (eventi, modifiche del mondo, input testuali)
    a istanti di tempo programmati, per testare autonomamente il robot.
    """
    def __init__(self, event_bus):
        self.event_bus = event_bus
        self.running = False
        
    def play(self, filepath):
        if self.running:
            print("[SCENARIO] Un altro scenario è già in esecuzione.")
            return
            
        try:
            with open(filepath, 'r') as f:
                scenario = json.load(f)
        except Exception as e:
            print(f"[SCENARIO] Errore nel caricamento di {filepath}: {e}")
            return
            
        self.running = True
        threading.Thread(target=self._run, args=(scenario,), daemon=True).start()
        
    def _run(self, scenario):
        from events import create_event
        print(f"\n▶️ [SCENARIO] Avvio riproduzione di {len(scenario)} step.")
        start_time = time.time()
        
        for step in scenario:
            if not self.running:
                break
                
            target_time = start_time + step.get("time", 0.0)
            now = time.time()
            if target_time > now:
                time.sleep(target_time - now)
                
            command = step.get("command")
            if command:
                self.event_bus.emit(create_event("SCENARIO_COMMAND", "scenario", {"command": command}))
                
        time.sleep(1.0) # wait a tiny bit to make sure last commands are processed
        print("\n⏹️ [SCENARIO] Riproduzione completata.")
        self.running = False
