# 🤖 AI Shoulder Robot: Edge-to-Cloud Wearable Companion

![Architecture: Edge-to-Cloud](https://img.shields.io/badge/Architecture-Edge%20to%20Cloud-blue)
![Language: Python](https://img.shields.io/badge/Language-Python%203.11-green)
![Framework: FastAPI](https://img.shields.io/badge/Framework-FastAPI-teal)
![Hardware: Raspberry Pi](https://img.shields.io/badge/Hardware-Raspberry%20Pi%20Zero%202W-red)

## 📌 Project Overview
The **AI Shoulder Robot** is a wearable, context-aware AI companion designed to sit on the user's shoulder. It actively perceives the environment through computer vision, a hardware microphone array, and an I2C sensory suite (IMU, ToF, CO2). 
The architecture leverages **Edge Computing** on a Raspberry Pi for low-latency physical interactions (Wake Word, sensory streaming) while offloading heavy cognitive tasks (LLM Tool Calling, STT, TTS) to a local **FastAPI Cloud Node**.

This project demonstrates complex system design, hardware-software integration, asynchronous API development, and advanced Prompt Engineering.

---

## 🏗️ System Architecture

### 1. Edge Node (Raspberry Pi Zero 2W)
Operates under strict CPU and RAM constraints, performing local tasks to save bandwidth and compute:
- **Local Wake-Word Engine:** Uses *Picovoice Porcupine* for 100% passive, offline listening (<1% CPU footprint).
- **Vision Streaming:** Captures and buffers images continually without saturating the network.
- **Telemetry Streaming:** Interrogates an I2C sensor array (Adafruit libraries) and streams a JSON payload to the backend via `POST /sensors/update`.

### 2. Cognitive Node (Python FastAPI Backend)
The "Brain" of the operation, receiving streams from the Edge Node:
- **State Estimator & Context Engine:** Caches the robot's physical state (e.g. `Walking`, `Obstacle at 1.2m`, `CO2: 1500ppm`) and **silently injects** it into the LLM's System Prompt. The AI intrinsically "feels" the environment without the user having to explain it.
- **Autonomous Tool Calling:** Integrated with OpenAI's function calling. The AI dynamically uses tools to:
  - Fetch and rank news from authoritative sources (NYT, Nature, MIT Tech).
  - Control music playback across remote devices (Spotify Connect API).
  - Perform real-time OCR and translate text from the camera.
  - Analyze meal calories and macronutrients on the fly.
- **Memory Manager:** A robust SQLite database that handles short-term context windowing and long-term user facts extraction.

---

## 🛠️ Tech Stack & Hardware
- **Software:** Python 3, FastAPI, Pydantic, OpenAI APIs (GPT-4o, Whisper STT, TTS), BeautifulSoup.
- **Hardware Controller:** Raspberry Pi Zero 2W.
- **Sensory Suite:**
  - **Camera:** Raspberry Pi Camera Module 3 Wide.
  - **Audio:** Custom I2S MEMS Microphone & MAX98357A I2S Amplifier.
  - **I2C Bus:** BNO085 (9-DoF IMU & Activity Classifier), VL53L1X (Time-of-Flight lidar), SCD41 (True CO2), ENS160 (Air Quality).

---

## 🚀 Setup & Execution (For Developers)

### Backend (Mac/PC)
1. Clone the repository.
2. Install dependencies: `pip install -r requirements.txt`.
3. Set your `.env` file with `OPENAI_API_KEY`.
4. Run the API: `uvicorn backend.shoulder_backend.main:app --host 0.0.0.0 --port 8000`.

### Edge Client (Raspberry Pi)
1. Install standard system libraries: `sudo apt install python3-pyaudio mpg123`.
2. Update the `BACKEND_IP` in the client scripts.
3. Run the listeners:
   ```bash
   python3 rpi_client/wakeword_client.py
   python3 rpi_client/vision_client.py
   python3 rpi_client/sensors_client.py
   ```

---
*Created by Milos.* 
*This project focuses on bridging the gap between digital Large Language Models and physical, real-world context awareness.*
