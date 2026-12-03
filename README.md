# Real-Time Behavioral Security Detection

**Multi-platform embedded system that detects behavioral states from sequences of facial expressions** — Raspberry Pi 5 + Arduino Uno + PIC16F877A + ESP32.

*Microcontrollers course project, Prince Sattam Bin Abdulaziz University.*

## Results

Tested with **5 subjects × 10 trials (50 detections)**:

| Metric | Result |
| --- | --- |
| Behavioral-state classification accuracy | **88 %** |
| Detection latency | **2–3 s** |
| UART link reliability (after optimization) | **100 %** |

## How it works

1. **Raspberry Pi 5 (Python 3.11)** captures video (IP Webcam stream), detects the face (OpenCV Haar cascade) and classifies the expression with **LibreFace**.
2. A **two-emotion sequence algorithm** compares two captures taken within 10 s (e.g. happiness → anger) and maps the transition to a behavioral state.
3. The Pi sends a hex code over **UART (9600 baud)** to an **Arduino Uno bridge**.
4. The Arduino forwards it to a **PIC16F877A**, which drives four status LEDs and echoes the code back as confirmation.
5. The Arduino sends the state name to an **ESP32**, which pushes a **Bluetooth (SPP) notification** to a phone.

```
Camera → Raspberry Pi 5 (LibreFace) ──UART──► Arduino Uno ──UART──► PIC16F877A (LEDs)
                                                   │
                                                   └──UART──► ESP32 ──Bluetooth──► Phone
```

## Repository

| Folder | Platform | Language |
| --- | --- | --- |
| `raspberry_pi/` | Raspberry Pi 5 | Python (OpenCV, LibreFace, PySerial, threading) |
| `arduino/` | Arduino Uno | C++ (SoftwareSerial bridge) |
| `pic16f877a/` | PIC16F877A | C (MPLAB XC8) |
| `esp32/` | ESP32 | C++ (BluetoothSerial) |

## Engineering challenges solved

- Python 3.13 incompatibility → downgraded to 3.11 for LibreFace
- TensorFlow unavailable on Pi 5 (ARM64) → switched to LibreFace
- UART pins on Pi 5 → used `rpicam-still` and freed the UART by disabling Bluetooth
- Corrupted UART frames → character-by-character transmission with delays
- Power faults → PIC supply corrected from 3.3 V to 5 V, separate ESP32 supply

## Limitations

Low-light face detection drops below 70 %, one face at a time, possible false positives, and expression meaning can vary across cultures. This is a course prototype, not a validated security tool.

## Setup

- Set `IP_WEBCAM_URL` in `raspberry_pi/emotion_detector.py` to your phone's IP Webcam address.
- Wire the boards as described in the header comment of each source file and connect all grounds.
