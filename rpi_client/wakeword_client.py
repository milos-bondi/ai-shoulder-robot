import os
import struct
import time
import subprocess
import requests
import pyaudio
import pvporcupine
from gpiozero import Button

# =======================================================================
# CONFIGURAZIONE CENTRALE E CHIAVI API
# =======================================================================
BACKEND_IP = "192.168.1.10"
BACKEND_PORT = "8000"
UPLOAD_URL = f"http://{BACKEND_IP}:{BACKEND_PORT}/voice_conversation"
BASE_URL = f"http://{BACKEND_IP}:{BACKEND_PORT}"

# Ottieni la tua AccessKey gratuita registrandoti su: https://console.picovoice.ai/
PORCUPINE_ACCESS_KEY = "MO_INSERISCI_CHIAVE_QUI"

# Scegliamo una parola magica predefinita gratuita. 
# "jarvis" e "porcupine" sono incluse gratis in Picovoice.
WAKE_WORD = "Hey Mili"

# Mute/Privacy Switch (uguale al client PTT)
PRIVACY_PIN = 27  
privacy_switch = Button(PRIVACY_PIN, pull_up=True)

VOICE_FILE = "/dev/shm/user_voice.wav"
REPLY_FILE = "/dev/shm/reply.mp3"

# =======================================================================
# MOTORE AUDIO
# =======================================================================

def play_beep():
    """Emette un breve feedback sonoro per avvisare che il robot sta ascoltando."""
    # Usiamo un beep di sistema o un file audio minuscolo. 
    # Per semplicità su Pi usiamo il comando verbale echo -> aplay se disponibile, 
    # oppure stampiamo solo a log per questo MVP se non hai un file wav "beep.wav" pronto.
    print("🔔 BEEP! (Sono in ascolto...)")

def record_user_request(duration_seconds=5):
    """
    Quando il wake word scatta, usiamo le utility C native di ALSA per registrare 
    risparmiando RAM e cicli CPU su Python.
    """
    print(f"🎙️ Registrazione per {duration_seconds} secondi...")
    cmd = ["arecord", "-d", str(duration_seconds), "-f", "S16_LE", "-c", "1", "-r", "16000", "-q", VOICE_FILE]
    subprocess.run(cmd, check=True)
    print("🛑 Registrazione conclusa. Invio al Mac in corso...")

def send_to_backend():
    """Invia il file WAV al Cervello Centrale (Mac) e riproduce l'MP3 di risposta."""
    if not os.path.exists(VOICE_FILE):
        return
        
    try:
        with open(VOICE_FILE, "rb") as f:
            files = {"audio": ("user_voice.wav", f, "audio/wav")}
            data = {"session_id": "rpi_hardware_session"} 
            
            response = requests.post(UPLOAD_URL, files=files, data=data, timeout=45)
            
        if response.status_code == 200:
            result = response.json()
            print(f"🤷‍♂️ Tu: {result['transcript']}")
            print(f"🤖 AI: {result['response']}")
            
            audio_path = result.get("audio_path")
            if audio_path:
                download_url = f"{BASE_URL}/{audio_path}"
                play_backend_response(download_url)
        else:
            print(f"⚠️ Errore dal Backend {response.status_code}: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"🔌 Errore di Rete: Mac irraggiungibile all'indirizzo {BACKEND_IP}")

def play_backend_response(url):
    print("⬇️ Ricezione file audio vocale...")
    try:
        r = requests.get(url, timeout=10)
        with open(REPLY_FILE, "wb") as f:
            f.write(r.content)
        
        print("🔊 Riproduzione risposta (I2S MAX98357A)...")
        subprocess.run(["mpg123", "-q", REPLY_FILE])
        
    except Exception as e:
        print(f"❌ Errore durante la riproduzione: {e}")

# =======================================================================
# L'ORECCHIO PASSIVO (WAKE-WORD ENGINE)
# =======================================================================
def main_listener():
    if PORCUPINE_ACCESS_KEY == "MO_INSERISCI_CHIAVE_QUI":
        print("ATTENZIONE: Devi inserire la PICOVOICE ACCESS KEY (riga 14) prima di avviare!")
        return

    # 1. Inizializziamo il motore Porcupine con la parola chiave scelta
    try:
        porcupine = pvporcupine.create(
            access_key=PORCUPINE_ACCESS_KEY,
            keywords=[WAKE_WORD]
        )
    except Exception as e:
        print(f"❌ Impossibile avviare il motore WakeWord. Chiave API errata o rete assente per la validazione.\n{e}")
        return

    # 2. Inizializziamo il microfono locale via PyAudio
    pa = pyaudio.PyAudio()
    audio_stream = pa.open(
        rate=porcupine.sample_rate,
        channels=1,
        format=pyaudio.paInt16,
        input=True,
        frames_per_buffer=porcupine.frame_length
    )

    print("===========================================================")
    print("🎧 Shoulder Robot Wake-Word Client (Pi Zero 2W)")
    print(f"🪄 Parola Magica attiva: '{WAKE_WORD.upper()}'")
    print(f"🔒 Interruttore Privacy collegato al GPIO {PRIVACY_PIN}")
    print("===========================================================\n")
    print("🟢 In ascolto passivo in background... Pronuncia la parola magica!")

    try:
        while True:
            # Controllo hardware salvavita: se il privacy pin è disattivato, 
            # leggiamo i dati ma li scartiamo per non gravare l'AI.
            if not privacy_switch.is_pressed:
                time.sleep(0.5)
                continue

            # Leggiamo i dati RAW dal microfono
            pcm = audio_stream.read(porcupine.frame_length, exception_on_overflow=False)
            pcm = struct.unpack_from("h" * porcupine.frame_length, pcm)

            # Eseguiamo la rete neurale leggerissima scritta in C per cercare la Wake Word
            keyword_index = porcupine.process(pcm)

            # keyword_index >= 0 significa che ha trovato la parola!
            if keyword_index >= 0:
                print(f"\n💥 [WAKE WORD RILEVATA] Hai detto '{WAKE_WORD.upper()}'!")
                
                # Sospendiamo un attimo pyaudio per non litigare con ALSA "arecord"
                audio_stream.stop_stream()
                
                play_beep()
                record_user_request(duration_seconds=6)
                send_to_backend()
                
                print("\n🟢 Ritorno in ascolto passivo... Pronuncia la parola magica!")
                # Riaccendiamo lo stream continuo
                audio_stream.start_stream()

    except KeyboardInterrupt:
        print("\nSpegnimento del sistema in corso...")
    finally:
        # Pulizia della memoria vitale per il Pi
        audio_stream.close()
        pa.terminate()
        porcupine.delete()


if __name__ == '__main__':
    main_listener()
