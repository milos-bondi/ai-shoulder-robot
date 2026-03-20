#!/usr/bin/env python3
"""
Sensors Client per Raspberry Pi Zero 2W.
Questo script legge continuamente i dati dai sensori MUX/I2C e li trasmette
in background al Mac (Streaming Telemetrico). 

Requisiti:
pip3 install requests RPi.GPIO adafruit-blinka
pip3 install adafruit-circuitpython-bno08x adafruit-circuitpython-vl53l1x
pip3 install adafruit-circuitpython-scd4x adafruit-circuitpython-ens160 adafruit-circuitpython-bme280
"""

import time
import requests
import json
import socket

# Configurazione Rete
BACKEND_IP = "192.168.1.100" # DA CAMBIARE CON L'IP DEL TUO MAC
BACKEND_PORT = 8000
API_URL = f"http://{BACKEND_IP}:{BACKEND_PORT}/sensors/update"
UPDATE_INTERVAL_SEC = 5.0 # Frequenza di aggiornamento

# ==== SETUP I2C ====
try:
    import board
    import busio
    i2c = busio.I2C(board.SCL, board.SDA)
    hardware_available = True
except Exception as e:
    print(f"[ERROR] Impossibile inizializzare bus I2C: {e}")
    hardware_available = False

# ==== INIT SENSORI (Tolleranza ai guasti) ====
bno = None
vl53 = None
scd = None
ens = None
bme = None

if hardware_available:
    try:
        from adafruit_bno08x.i2c import BNO08X_I2C
        from adafruit_bno08x import PACER_ACTIVITY_CLASSIFIER
        bno = BNO08X_I2C(i2c)
        bno.enable_feature(PACER_ACTIVITY_CLASSIFIER)
        print("[OK] BNO085 (IMU) inizializzato.")
    except Exception as e: print(f"[WARN] BNO085 mancante: {e}")

    try:
        import adafruit_vl53l1x
        vl53 = adafruit_vl53l1x.VL53L1X(i2c)
        vl53.start_ranging()
        print("[OK] VL53L1X (ToF) inizializzato.")
    except Exception as e: print(f"[WARN] VL53L1X mancante: {e}")

    try:
        import adafruit_scd4x
        scd = adafruit_scd4x.SCD4X(i2c)
        scd.start_periodic_measurement()
        print("[OK] SCD41 (CO2) inizializzato.")
    except Exception as e: print(f"[WARN] SCD41 mancante: {e}")

    try:
        import adafruit_ens160
        ens = adafruit_ens160.ENS160(i2c)
        print("[OK] ENS160 (Aria) inizializzato.")
    except Exception as e: print(f"[WARN] ENS160 mancante: {e}")

    try:
        from adafruit_bme280 import basic as adafruit_bme280
        bme = adafruit_bme280.Adafruit_BME280_I2C(i2c)
        print("[OK] BME280 (Meteo) inizializzato.")
    except Exception as e: print(f"[WARN] BME280 mancante: {e}")


def read_sensors():
    """Legge lo stato attuale di tutti i sensori disponibili."""
    payload = {}

    # 1. Postura / Attività (IMU BNO08x)
    if bno:
        try:
            activity = bno.pacer_activity_classifier
            # activity_modes: 0: Unknown, 1: In-Vehicle, 2: On-Bicycle, 3: On-Foot, 4: Still, 5: Tilting, 6: Walking, 7: Running, 8: On-Stairs
            activities = {4: "Fermo in piedi/Seduto", 6: "Camminata in corso", 7: "Corsa in corso", 3: "In movimento", 0: "Sconosciuta"}
            payload["imu_activity"] = activities.get(activity, "Sconosciuta")
        except: pass

    # 2. Distanza ostacolo frontale (ToF VL53L1X)
    if vl53:
        try:
            if vl53.data_ready:
                dist_cm = vl53.distance
                vl53.clear_interrupt()
                if dist_cm is not None:
                    payload["tof_distance_m"] = round(dist_cm / 100.0, 2)
        except: pass

    # 3. Qualità Aria, Clima e CO2 (SCD41, ENS160, BME280)
    if scd:
        try:
            if scd.data_ready:
                payload["co2_ppm"] = scd.CO2
        except: pass

    if ens:
        try:
            payload["voc_index"] = ens.TVOC
        except: pass

    if bme:
        try:
            payload["temperature_c"] = round(bme.temperature, 1)
            payload["humidity"] = round(bme.relative_humidity, 1)
        except: pass

    return payload


def main():
    print(f"🌍 Avvio Telemetry Streaming verso {API_URL}...")
    
    # Mock data temporaneo se non c'è hardware I2C
    mock_toggle = False

    while True:
        try:
            if hardware_available:
                payload = read_sensors()
            else:
                # Mock mode per test software (alternativa fittizia)
                payload = {
                    "imu_activity": "Fermo in piedi/Seduto" if not mock_toggle else "Camminata in corso",
                    "tof_distance_m": 3.5 if not mock_toggle else 0.8,
                    "co2_ppm": 450,
                    "voc_index": 10,
                    "temperature_c": 21.5,
                    "humidity": 45.0
                }
                mock_toggle = not mock_toggle

            if payload:
                # Ignoriamo i timeout lunghi, vogliamo fire-and-forget
                requests.post(API_URL, json=payload, timeout=2.0)
                print(f"[STREAM] Inviato: {payload}")
                
        except requests.exceptions.RequestException as e:
            print(f"[NET ERROR] Server backend non raggiungibile: {e}")
        except Exception as e:
            print(f"[LOOP ERROR] {e}")

        time.sleep(UPDATE_INTERVAL_SEC)


if __name__ == "__main__":
    main()
