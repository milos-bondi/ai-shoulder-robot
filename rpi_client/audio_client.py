import os
import time
import requests
import subprocess
from gpiozero import Button

# =======================================================================
# CONFIGURAZIONE CENTRALE
# =======================================================================
BACKEND_IP = "192.168.1.10"
BACKEND_PORT = "8000"
UPLOAD_URL = f"http://{BACKEND_IP}:{BACKEND_PORT}/voice_conversation"
BASE_URL = f"http://{BACKEND_IP}:{BACKEND_PORT}"

# =======================================================================
# PINOUT (Dal documento hardwareFINALE.docx)
# =======================================================================
PTT_PIN = 17      # Push-to-Talk button
PRIVACY_PIN = 27  # Mute/Privacy Hardware switch

# =======================================================================
# INIZIALIZZAZIONE HARDWARE
# =======================================================================
# `pull_up=True` perché usiamo switch collegati a GND (come da doc)
ptt_button = Button(PTT_PIN, pull_up=True, bounce_time=0.1)
privacy_switch = Button(PRIVACY_PIN, pull_up=True)

# Salvataggio file nella RAM /dev/shm per non usurare la SD card
VOICE_FILE = "/dev/shm/user_voice.wav"
REPLY_FILE = "/dev/shm/reply.mp3"

recording_process = None

def start_recording():
    """Inizia a registrare audio dal Microfono USB usando i tool nativi ALSA."""
    global recording_process
    
    # Se l'interruttore privacy è attivo, blocca il microfono hardware-level
    if not privacy_switch.is_pressed: # Assumendo che non premuto = privacy ON (da calibrare)
        print("🔇 Modalità Privacy ATTIVA. Microfono disabilitato.")
        return
        
    print("\n🎙️ Sto Ascoltando! Parla ora...")
    
    # arecord usa pochissima RAM rispetto alle lib Python. 
    # Formato: 16-bit, Mono, 16kHz (Perfetto per l'API Whisper e velocissimo da inviare Wi-Fi)
    cmd = ["arecord", "-f", "S16_LE", "-c", "1", "-r", "16000", "-q", VOICE_FILE]
    recording_process = subprocess.Popen(cmd)

def stop_recording():
    """Ferma la registrazione quando si rilascia il bottone e invia al Backend."""
    global recording_process
    
    if recording_process:
        print("🛑 Registrazione conclusa. Elaborazione...")
        recording_process.terminate()
        recording_process.wait()
        recording_process = None
        
        send_to_backend()

def send_to_backend():
    """Invia l'audio registrato all'AI sul Mac e attende la risposta mp3."""
    if not os.path.exists(VOICE_FILE):
        return
        
    print("⏳ Uploading della voce al Cervello Centrale...")
    try:
        with open(VOICE_FILE, "rb") as f:
            files = {"audio": ("user_voice.wav", f, "audio/wav")}
            data = {"session_id": "rpi_hardware_session"} # Sessione fissa per il robot Edge
            
            # Timeout alto, l'AI potrebbe dover "pensare", usare tool, etc.
            response = requests.post(UPLOAD_URL, files=files, data=data, timeout=45)
            
        if response.status_code == 200:
            result = response.json()
            
            # Mostriamo a log cosa ha pensato l'AI (utile per debug)
            print(f"🤷‍♂️ Tu: {result['transcript']}")
            print(f"🤖 AI: {result['response']}")
            
            audio_path = result.get("audio_path")
            if audio_path:
                # audio_path di solito è "generated_audio/id.mp3"
                download_url = f"{BASE_URL}/{audio_path}"
                play_backend_response(download_url)
        else:
            print(f"⚠️ Errore dal Backend {response.status_code}: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"🔌 Errore di Rete: non riesco a raggiungere il Mac ({e})")

def play_backend_response(url):
    """Scarica il file MP3 e lo suona via I2S (MAX98357A)."""
    print("⬇️ Ricezione file audio vocale...")
    try:
        r = requests.get(url, timeout=10)
        with open(REPLY_FILE, "wb") as f:
            f.write(r.content)
        
        print("🔊 Riproduzione in corso (I2S MAX98357A)...")
        # mpg123 è un player leggerissimo a riga di comando preinstallato spesso nei linux, super efficiente.
        subprocess.run(["mpg123", "-q", REPLY_FILE])
        print("✅ Completato. Attendo input.")
    except Exception as e:
        print(f"❌ Errore durante la riproduzione: {e}")

# =======================================================================
# EVENTI E MAIN LOOP
# =======================================================================
# Associa le funzioni fisiche al bottone GPIO 17
ptt_button.when_pressed = start_recording
ptt_button.when_released = stop_recording

print("===========================================================")
print("🎧 Shoulder Robot AUDIO Edge Client (Pi Zero 2W)")
print(f"🌐 Target Backend: {BASE_URL}")
print(f"🔘 Bottone PTT (Push-To-Talk) collegato al GPIO {PTT_PIN}")
print(f"🔒 Interruttore Mute/Privacy collegato al GPIO {PRIVACY_PIN}")
print("===========================================================\n")
print("🟢 Sistema Pronto! Tieni premuto il bottone per parlargli.")

try:
    # Il ciclo dorme all'infinito perché gli eventi GPIO (when_pressed) sono gestiti asincronamente
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\nSpegnimento del client audio...")
