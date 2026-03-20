import sounddevice as sd
from scipy.io.wavfile import write
import uuid


def record_audio(duration=5, samplerate=16000):

    filename = f"/tmp/{uuid.uuid4()}.wav"

    print("\n🎤 Recording...")

    audio = sd.rec(
        int(duration * samplerate),
        samplerate=samplerate,
        channels=1
    )

    sd.wait()

    write(filename, samplerate, audio)

    print("Recording finished")

    return filename


import numpy as np

class VADListener:
    """
    Simula una wake word intelligente. Invece di richiedere una parola chiave,
    ascolta costantemente e riconosce quando l'umano parla (tramite il livello RMS dell'audio).
    Quando finisce di parlare, emette un evento nel bus.
    """
    def __init__(self, event_bus, samplerate=16000):
        self.event_bus = event_bus
        self.samplerate = samplerate
        self.channels = 1
        
        self.audio_buffer = []
        self.is_recording = False
        self.silence_frames = 0
        self.paused = False
        
        self.stream = None
        
        # Le soglie di attivazione
        self.ENERGY_THRESHOLD = 0.015
        self.MAX_SILENCE_BLOCKS = 18  # circa 10-15 blocchi di silenzio equivalgono a circa 1.5 secondi
        
    def start(self):
        if self.stream is None:
            self.stream = sd.InputStream(
                samplerate=self.samplerate, 
                channels=self.channels,
                callback=self.audio_callback,
                blocksize=4096
            )
            self.stream.start()
            self.paused = False
            
    def stop(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

    def pause(self):
        self.paused = True
        self.is_recording = False
        self.audio_buffer = []

    def resume(self):
        self.paused = False

    def audio_callback(self, indata, frames, time_info, status):
        from events import create_event
        
        if self.paused:
            return

        rms = np.sqrt(np.mean(indata**2))
        
        if rms > self.ENERGY_THRESHOLD:
            if not self.is_recording:
                print("\n[VAD] Inizio ascolto...")
                self.is_recording = True
                self.audio_buffer = []
            self.silence_frames = 0
            self.audio_buffer.append(indata.copy())
            
        elif self.is_recording:
            # We are currently recording but volume dropped -> Silence check
            self.audio_buffer.append(indata.copy())
            self.silence_frames += 1
            
            if self.silence_frames > self.MAX_SILENCE_BLOCKS:
                print("[VAD] Fine vocale rilevata. Elaborazione in corso...")
                self.is_recording = False
                
                # Assemble audio array
                all_data = np.concatenate(self.audio_buffer, axis=0)
                self.audio_buffer = []
                self.silence_frames = 0
                
                # Discard if noise glitch (too short, e.g. < 0.5s)
                if len(all_data) < self.samplerate * 0.5:
                    return
                
                # Write to temp file
                filename = f"/tmp/{uuid.uuid4()}_vad.wav"
                write(filename, self.samplerate, all_data)
                
                # Emit event
                self.event_bus.emit(create_event("VOICE_INPUT", "microphone", {"audio_path": filename}))