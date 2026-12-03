#!/usr/bin/env python3
"""
Live Camera Stream with On-Demand Facial Expression Analysis
Uses IP Webcam (Android app) for video feed
Integrated with Arduino/PIC LED Control

Emotions mapped to LEDs:
- Under Drug -> LED1 (0x01)
- Thief -> LED2 (0x02)
- Liar -> LED3 (0x04)
- Suspicious -> LED4 (0x08)
- Fear -> LED1 + LED3 (0x05)
- Angry -> LED2 + LED4 (0x0A)
- Neutral -> ALL LEDs (0x0F)

Press SPACE to analyze, results stay on screen
Press Q to quit
"""

import cv2
import time
import libreface
import os
import tempfile
import shutil
import threading
import serial
import numpy as np
from queue import Queue

# ============= CONFIGURATION =============
IP_WEBCAM_URL = "http://<PHONE_IP>:8080/video"

# Emotion to hex code mapping
EMOTION_TO_HEX = {
    'under drug': 0x01,
    'thief': 0x02,
    'liar': 0x04,
    'suspicious': 0x08,
    'fear': 0x05,
    'angry': 0x0A,
    'neutral': 0x0F
}

# Emotion to LED description
EMOTION_TO_LED = {
    'under drug': 'LED1',
    'thief': 'LED2',
    'liar': 'LED3',
    'suspicious': 'LED4',
    'fear': 'LED1 + LED3',
    'angry': 'LED2 + LED4',
    'neutral': 'ALL LEDs'
}

# Mapping from LibreFace emotions to custom states
LIBREFACE_TO_CUSTOM = {
    'Happiness': 'neutral',
    'Sadness': 'under drug',
    'Anger': 'angry',
    'Surprise': 'suspicious',
    'Fear': 'fear',
    'Disgust': 'liar',
    'Neutral': 'neutral'
}

# Two-emotion sequence mapping
EMOTION_SEQUENCE_MAP = {
    ('Happiness', 'Anger'): 'under drug',
    ('Disgust', 'Happiness'): 'crazy',
    ('Fear', 'Surprise'): 'thief',
    ('Surprise', 'Happiness'): 'suspicious'
}

class EmotionLEDController:
    def __init__(self, serial_port='/dev/serial0', baud_rate=9600):
        self.serial_port = serial_port
        self.baud_rate = baud_rate
        self.ser = None
        self.connected = False

        try:
            self.ser = serial.Serial(self.serial_port, self.baud_rate, timeout=1)
            time.sleep(2)
            self.connected = True
            print(f"Serial connection to Arduino established on {self.serial_port}")
        except Exception as e:
            print(f"Failed to connect to Arduino: {e}")
            print("  LED control will be disabled")

    def send_emotion(self, emotion):
        if not self.connected:
            return False

        emotion_lower = emotion.lower()
        if emotion_lower not in EMOTION_TO_HEX:
            print(f"Unknown emotion: {emotion}")
            return False

        hex_code = EMOTION_TO_HEX[emotion_lower]
        led_info = EMOTION_TO_LED[emotion_lower]

        try:
            self.ser.write(bytes([hex_code]))
            print(f"State: {emotion} -> Hex Code: 0x{hex_code:02X} -> {led_info}")

            time.sleep(0.1)
            if self.ser.in_waiting > 0:
                response = self.ser.read(self.ser.in_waiting).decode('utf-8', errors='ignore')
                print(f"  Arduino: {response.strip()}")

            return True
        except Exception as e:
            print(f"Failed to send to Arduino: {e}")
            return False

    def turn_off_all(self):
        if not self.connected:
            return

        try:
            self.ser.write(bytes([0x00]))
            print("All LEDs turned OFF")
        except Exception as e:
            print(f"Failed to turn off LEDs: {e}")

    def close(self):
        if self.ser:
            self.turn_off_all()
            time.sleep(0.5)
            self.ser.close()
            print("Serial connection closed")

class LiveStreamEmotionDetector:
    def __init__(self, led_controller, ip_webcam_url):
        print("="*60)
        print("Live Stream with IP Webcam & Emotion Analysis")
        print("="*60)

        self.led_controller = led_controller
        self.ip_webcam_url = ip_webcam_url

        self.cleanup_old_results()
        self.temp_dir = tempfile.mkdtemp()

        self.current_emotion = None
        self.current_confidence = 0.0
        self.all_emotions = {}
        self.face_box = None
        self.analyzing = False
        self.capture_time = None

        self.first_emotion = None
        self.second_emotion = None
        self.first_emotion_time = None
        self.waiting_for_second = False
        self.sequence_timeout = 10

        self.running = True
        self.latest_frame = None
        self.frame_lock = threading.Lock()

        self.cap = None

        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )

        print("Initialization complete")

    def cleanup_old_results(self):
        import glob
        for pattern in ['sample_results*.csv', '*_results.csv']:
            for file in glob.glob(pattern):
                try:
                    os.remove(file)
                except:
                    pass

    def connect_to_ip_webcam(self):
        print(f"Connecting to IP Webcam: {self.ip_webcam_url}")

        try:
            self.cap = cv2.VideoCapture(self.ip_webcam_url)

            if not self.cap.isOpened():
                print("Failed to connect to IP Webcam")
                return False

            ret, test_frame = self.cap.read()
            if not ret or test_frame is None:
                print("Connected but cannot read frames")
                return False

            print(f"Connected to IP Webcam successfully!")
            print(f"Frame size: {test_frame.shape[1]}x{test_frame.shape[0]}")
            return True

        except Exception as e:
            print(f"Error connecting to IP Webcam: {e}")
            return False

    def stream_camera(self):
        print("Starting IP Webcam stream...")

        while self.running:
            try:
                if self.cap is not None and self.cap.isOpened():
                    ret, frame = self.cap.read()

                    if ret and frame is not None:
                        with self.frame_lock:
                            self.latest_frame = frame
                    else:
                        print("Failed to read frame from IP Webcam")
                        time.sleep(0.5)
                        self.cap.release()
                        time.sleep(1)
                        self.connect_to_ip_webcam()
                else:
                    time.sleep(0.5)

            except Exception as e:
                print(f"Stream error: {e}")
                time.sleep(0.5)

        print("Camera stream stopped")

    def map_emotion_to_custom(self, libreface_emotion):
        return LIBREFACE_TO_CUSTOM.get(libreface_emotion, 'neutral')

    def check_emotion_sequence(self, first, second):
        sequence = (first, second)
        return EMOTION_SEQUENCE_MAP.get(sequence, None)

    def reset_sequence(self):
        self.first_emotion = None
        self.second_emotion = None
        self.first_emotion_time = None
        self.waiting_for_second = False
        print("Emotion sequence reset")

    def analyze_current_frame(self):
        with self.frame_lock:
            if self.latest_frame is None:
                print("No frame available to analyze")
                return
            frame = self.latest_frame.copy()

        print("\n" + "="*60)
        print("ANALYZING FRAME...")
        print("="*60)

        self.analyzing = True

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
        )

        if len(faces) > 0:
            self.face_box = max(faces, key=lambda rect: rect[2] * rect[3])
            print(f"Face detected at position: {self.face_box}")
        else:
            self.face_box = None
            print("No face detected")
            self.analyzing = False
            return

        analyze_path = os.path.join(self.temp_dir, "analyze_frame.jpg")
        cv2.imwrite(analyze_path, frame)

        try:
            print("Running LibreFace analysis...")
            result = libreface.get_facial_attributes(
                analyze_path,
                device="cpu",
                temp_dir=self.temp_dir
            )

            if result is not None:
                if isinstance(result, dict):
                    libreface_emotion = result.get('facial_expression', 'Unknown')
                    print(f"LibreFace detected: {libreface_emotion}")

                    if self.waiting_for_second:
                        time_elapsed = time.time() - self.first_emotion_time
                        if time_elapsed > self.sequence_timeout:
                            print(f"Sequence timed out ({time_elapsed:.1f}s)")
                            self.reset_sequence()

                    if not self.waiting_for_second:
                        self.first_emotion = libreface_emotion
                        self.first_emotion_time = time.time()
                        self.waiting_for_second = True

                        print(f"First emotion captured: {self.first_emotion}")
                        print(f"Waiting for second emotion...")

                        custom_state = self.map_emotion_to_custom(libreface_emotion)
                        self.current_emotion = f"{self.first_emotion} (1/2)"
                        self.current_confidence = 1.0

                        all_emotions_list = ['Under Drug', 'Thief', 'Liar', 'Suspicious', 'Fear', 'Angry', 'Neutral', 'Crazy']
                        self.all_emotions = {emo: 0.5 for emo in all_emotions_list}
                        self.all_emotions[custom_state.title()] = 1.0

                        self.capture_time = time.strftime("%H:%M:%S")

                    else:
                        self.second_emotion = libreface_emotion

                        print(f"Second emotion captured: {self.second_emotion}")
                        print(f"Sequence: {self.first_emotion} -> {self.second_emotion}")

                        sequence_result = self.check_emotion_sequence(self.first_emotion, self.second_emotion)

                        if sequence_result:
                            print(f"SEQUENCE MATCH! Result: {sequence_result.upper()}")
                            custom_state = sequence_result
                        else:
                            print(f"No sequence match, using second emotion")
                            custom_state = self.map_emotion_to_custom(self.second_emotion)

                        print(f"Final state: {custom_state}")

                        self.current_emotion = custom_state.title()
                        self.current_confidence = 1.0

                        all_emotions_list = ['Under Drug', 'Thief', 'Liar', 'Suspicious', 'Fear', 'Angry', 'Neutral', 'Crazy']
                        self.all_emotions = {emo: (1.0 if emo == self.current_emotion else 0.0) for emo in all_emotions_list}

                        self.capture_time = time.strftime("%H:%M:%S")

                        if self.led_controller.connected:
                            print("\nSending to LED controller...")
                            self.led_controller.send_emotion(custom_state)

                        print("\n" + "="*60)
                        print("SEQUENCE ANALYSIS COMPLETE!")
                        print("="*60)

                        self.reset_sequence()

        except Exception as e:
            print(f"Analysis error: {e}")

        self.analyzing = False

    def draw_overlay(self, frame):
        color_map = {
            'Under Drug': (255, 0, 255),
            'Thief': (0, 0, 255),
            'Liar': (0, 128, 255),
            'Suspicious': (0, 255, 255),
            'Fear': (128, 0, 128),
            'Angry': (0, 0, 200),
            'Neutral': (200, 200, 200),
            'Crazy': (255, 0, 128)
        }

        font = cv2.FONT_HERSHEY_SIMPLEX

        if self.current_emotion is not None and self.face_box is not None:
            x, y, w, h = self.face_box
            color = color_map.get(self.current_emotion, (255, 255, 255))

            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 3)

            label = f"{self.current_emotion}"
            text_y = y - 20 if y > 80 else y + h + 30
            cv2.rectangle(frame, (x, text_y - 50), (x + 300, text_y + 10), (0, 0, 0), -1)
            cv2.putText(frame, label, (x + 5, text_y - 25), font, 1, color, 2)

            if self.led_controller.connected:
                led_text = f"LED: {EMOTION_TO_LED.get(self.current_emotion.lower(), 'N/A')}"
                cv2.putText(frame, led_text, (x + 5, text_y - 5), font, 0.6, (0, 255, 255), 2)

        if self.analyzing:
            cv2.rectangle(frame, (frame.shape[1] - 150, 10),
                         (frame.shape[1] - 10, 50), (0, 0, 0), -1)
            cv2.putText(frame, "ANALYZING...", (frame.shape[1] - 145, 35),
                       font, 0.6, (0, 255, 255), 2)

        return frame

    def run(self):
        print("\n" + "="*60)
        print("LIVE STREAM STARTED")
        print("="*60)

        if not self.connect_to_ip_webcam():
            print("\nCannot connect to IP Webcam. Exiting...")
            return

        stream_thread = threading.Thread(target=self.stream_camera, daemon=True)
        stream_thread.start()

        time.sleep(2)

        if self.latest_frame is None:
            print("ERROR: Cannot get video feed")
            return

        cv2.namedWindow('Live Emotion Detection', cv2.WINDOW_NORMAL)

        try:
            while self.running:
                with self.frame_lock:
                    if self.latest_frame is not None:
                        display_frame = self.draw_overlay(self.latest_frame.copy())
                        cv2.imshow('Live Emotion Detection', display_frame)

                key = cv2.waitKey(30)

                if key & 0xFF == ord(' '):
                    if not self.analyzing:
                        analysis_thread = threading.Thread(target=self.analyze_current_frame)
                        analysis_thread.start()

                elif key & 0xFF == ord('r') or key & 0xFF == ord('R'):
                    self.reset_sequence()

                elif key & 0xFF == ord('q') or key & 0xFF == ord('Q'):
                    break

        except KeyboardInterrupt:
            print("\n\nStopped by user")

        finally:
            self.cleanup()

    def cleanup(self):
        self.running = False
        time.sleep(0.5)

        if self.cap is not None:
            self.cap.release()

        cv2.destroyAllWindows()

        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

def main():
    try:
        led_controller = EmotionLEDController()
        detector = LiveStreamEmotionDetector(led_controller, IP_WEBCAM_URL)
        detector.run()
        led_controller.close()

    except Exception as e:
        print(f"\nError: {e}")

if __name__ == "__main__":
    main()
