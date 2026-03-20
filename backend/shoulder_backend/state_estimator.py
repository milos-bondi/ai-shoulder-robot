# backend/shoulder_backend/state_estimator.py

from typing import Dict, Any
import datetime

class SensorManager:
    def __init__(self):
        self.last_update = None
        self.state = {
            "imu_activity": "Sconosciuta",
            "tof_distance_m": -1.0,
            "co2_ppm": 400,
            "voc_index": 0,
            "temperature_c": 22.0,
            "humidity": 50.0
        }

    def update_state(self, payload: Dict[str, Any]):
        """Aggiorna lo stato corrente con i dati ricevuti dal Pi."""
        self.last_update = datetime.datetime.now()
        
        # Aggiornamento condizionale per non sovrascrivere con None se un sensore del Pi è offline
        if "imu_activity" in payload: self.state["imu_activity"] = payload["imu_activity"]
        if "tof_distance_m" in payload: self.state["tof_distance_m"] = payload["tof_distance_m"]
        if "co2_ppm" in payload: self.state["co2_ppm"] = payload["co2_ppm"]
        if "voc_index" in payload: self.state["voc_index"] = payload["voc_index"]
        if "temperature_c" in payload: self.state["temperature_c"] = payload["temperature_c"]
        if "humidity" in payload: self.state["humidity"] = payload["humidity"]

    def get_environmental_summary(self) -> str:
        """Formatta i dati in una stringa di contesto silente per l'LLM."""
        if not self.last_update:
            return "Dati ambientali: Nessun sensore hardware collegato attualmente."
            
        # Calcolo aria viziata
        aria_status = "Aria Pulita"
        if self.state["co2_ppm"] > 1000 or self.state["voc_index"] > 150:
            aria_status = "Aria Viziata/Inquinata (Aprire finestra consigliato)"
            
        # Calcolo ostacolo frontale
        dist = self.state["tof_distance_m"]
        ostacolo = "Nessuno nell'immediato" if dist < 0 or dist > 2.0 else f"Ostacolo a {dist:.1f} metri"
        
        summary = (
            f"[DATI SENSORIALI REAL-TIME DEL ROBOT]\n"
            f"- Postura/Attività Utente: {self.state['imu_activity']}\n"
            f"- Spazio Frontale: {ostacolo}\n"
            f"- Qualità dell'Aria: {aria_status} (CO2: {self.state['co2_ppm']} ppm)\n"
            f"- Meteo Locale Sensori: {self.state['temperature_c']}°C, {self.state['humidity']}% Umidità\n"
        )
        return summary

# Singleton globale
sensor_manager = SensorManager()
