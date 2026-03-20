import os
import time
import requests
import subprocess
from datetime import datetime

# =======================================================================
# CONFIGURAZIONE
# =======================================================================
# Sostituisci questo IP con l'IP locale del Mac (quello che vedi su 'ifconfig', es. 192.168.1.xxx)
BACKEND_IP = "192.168.1.10"
BACKEND_PORT = "8000"
UPLOAD_URL = f"http://{BACKEND_IP}:{BACKEND_PORT}/vision/upload_frame"

# Ogni quanti secondi scattare una foto in background
CAPTURE_INTERVAL_SECONDS = 30 


def capture_frame(output_path="/dev/shm/latest_frame.jpg"):
    """
    Usa \`libcamera-still\` (lo standard nativo del Raspberry Pi OS per Pi Zero 2W e Camera Mod 3).
    Salviamo l'immagine direttamente nella RAM disk (/dev/shm) per non consumare i cicli di 
    scrittura della povera microSD.
    
    Tuning estremo per Pi Zero 2W + Camera Mod 3:
    --nopreview : Disabilita l'interfaccia grafica per non sprecare RAM.
    --width 512 --height 512 : La risoluzione "Low Detail" esatta richiesta da OpenAI. Inviare un 12MP (4k)
                             sarebbe uno spreco folle di Wi-Fi e tempo di elaborazione sull'LLM.
    --quality 90 : Ottima qualità di sintesi JPEG.
    --timeout 200 : Tempo di autoesposizione flash del sensore.
    """
    try:
        cmd = [
            "libcamera-still",
            "--nopreview",
            "-t", "200",
            "--width", "512",
            "--height", "512",
            "--quality", "90",
            "-o", output_path
        ]
        
        # Esegue ignorando i continui log del sensore Sony
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    
    except subprocess.CalledProcessError as e:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ Errore hardware: impossibile accedere alla Camera Module 3. È collegata bene al Pi Zero?")
        return False
    except FileNotFoundError:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ Comando 'libcamera-still' non trovato. Assicurati di usare l'OS Raspberry aggiornato (Bullseye/Bookworm).")
        return False


def upload_to_backend(image_path="/dev/shm/latest_frame.jpg"):
    if not os.path.exists(image_path):
        return

    try:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ⏳ Invio frame al cervello centrale ({BACKEND_IP})...")
        with open(image_path, "rb") as f:
            files = {"frame": ("latest_frame.jpg", f, "image/jpeg")}
            response = requests.post(UPLOAD_URL, files=files, timeout=4)
            
        if response.status_code == 200:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Frame aggiornato! Il robot ci vede.")
        else:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ Errore backend {response.status_code}: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔌 Errore di Rete: Il Mac all'indirizzo {BACKEND_IP} non risponde. (Controlla IP e Wi-Fi)")


def main_loop():
    print(f"===========================================================")
    print(f"🚀 Avvio Vision Client Edge per Raspberry Pi Zero 2W")
    print(f"📷 Telecamera: Camera Module 3 Wide")
    print(f"🌐 Backend Target: {UPLOAD_URL}")
    print(f"⏳ Intervallo Streaming Passivo: 1 cattura ogni {CAPTURE_INTERVAL_SECONDS} secondi")
    print(f"===========================================================\n")
    
    if BACKEND_IP == "MO_INSERISCI_IP_QUI":
        print("ATTENZIONE: Devi inserire l'indirizzo IP del tuo Mac nel codice prima di eseguirlo!")
        return

    while True:
        start_time = time.time()
        
        # 1. Scatta la foto in RAM
        success = capture_frame()
        
        # 2. Invia al server Mac
        if success:
            upload_to_backend()
            
        # 3. Attendi rigorosamente per non surriscaldare la povera CPU quad-core 1.0 GHz del Pi Zero 2W
        elapsed = time.time() - start_time
        sleep_time = max(0, CAPTURE_INTERVAL_SECONDS - elapsed)
        if sleep_time > 0:
            time.sleep(sleep_time)


if __name__ == "__main__":
    main_loop()
