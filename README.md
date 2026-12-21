# ATTENDX - IoT RFID Attendance Management System

A real-time, multi-organization RFID attendance system built with **ESP32**, **MFRC522**, **16x2 I2C LCD**, and a **Python Flask** web dashboard backed by **SQLite**.

**Live Demo:** https://rfid-attendence-sytem.onrender.com/

## System Architecture
`RFID Card Tap` -> `ESP32 (SPI)` -> `Wi-Fi HTTP POST (JSON + Device Secret)` -> `Flask REST API` -> `SQLite DB` -> `Live Web Dashboard`

## Key Features
- **Real-Time Attendance Logging:** Instant card UID verification and attendance marking over Wi-Fi.
- **Device Authentication & Heartbeat:** Secures hardware endpoints using a `DEVICE_SECRET` key and monitors live scanner status via periodic heartbeats.
- **Unregistered Card Rejection:** Automatically flags and rejects unknown RFID tags on both the 16x2 LCD and Serial Monitor.
- **Multi-Organization Web Dashboard:** Manage organizations, classes, subjects, sessions, students, and view live attendance metrics.

## Tech Stack
- **Firmware:** Embedded C / C++ (Arduino Framework for ESP32)
- **Protocols:** SPI (RC522), I2C (16x2 LCD), HTTP/REST (Wi-Fi)
- **Backend:** Python, Flask, Gunicorn, SQLite
- **Frontend:** HTML5, CSS3, JavaScript (Jinja2 Templates)

## Hardware Components & Pinout
- **Microcontroller:** ESP32 DevKit V1 (ESP-WROOM-32)
- **RFID Reader:** MFRC522 (SPI)
- **Display:** 16x2 LCD with PCF8574T I2C Backpack

| Module | Pin | ESP32 GPIO |
| :--- | :--- | :--- |
| **RC522** | SDA (SS) | GPIO 5 |
| **RC522** | SCK | GPIO 18 |
| **RC522** | MOSI | GPIO 23 |
| **RC522** | MISO | GPIO 19 |
| **RC522** | RST | GPIO 27 |
| **RC522** | 3.3V / GND | 3.3V / GND |
| **16x2 LCD (I2C)** | SDA | GPIO 21 |
| **16x2 LCD (I2C)** | SCL | GPIO 22 |
| **16x2 LCD (I2C)** | VCC / GND | VIN (5V) / GND |

## Getting Started

### 1. Run the Flask Backend Locally
```bash
git clone https://github.com/sohelalam200723-commits/RFID-attendence-sytem.git
cd RFID-attendence-sytem
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

### 2. Flash the ESP32 Firmware
1. Open `firmware/attendx_esp32.ino` in Arduino IDE 2.
2. Install the `MFRC522` and `LiquidCrystal_I2C` libraries.
3. Replace `YOUR_WIFI_SSID`, `YOUR_WIFI_PASSWORD`, `YOUR_DEVICE_UID`, and `YOUR_DEVICE_SECRET` with your own values, and update `SERVER_BASE_URL` and `ACTIVE_SESSION_ID` if needed.
4. Select **ESP32 Dev Module**, set Baud Rate to `115200`, and upload.

## Demo & Screenshots
*(Demo video and dashboard screenshots will be added shortly.)*