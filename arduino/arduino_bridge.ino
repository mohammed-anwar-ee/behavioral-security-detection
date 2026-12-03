/*
 * Arduino Bridge: RPi <-> PIC16F877A <-> ESP32
 *
 * Maps RPi hex codes to final states and forwards the
 * state name (ASCII + '\n') to the ESP32 for phone notification.
 *
 * Connections:
 * - Raspberry Pi TX -> Arduino Pin 0 (RX)
 * - Raspberry Pi RX <- Arduino Pin 1 (TX)
 * - Arduino Pin 2  -> PIC Pin 26 (RC7/RX)
 * - Arduino Pin 3  <- PIC Pin 25 (RC6/TX)
 * - Arduino Pin 10 -> ESP32 GPIO 16 (RX2)  [use level shifter]
 * - Arduino Pin 11 <- ESP32 GPIO 17 (TX2)
 */

#include <SoftwareSerial.h>

// Software Serial for PIC
SoftwareSerial picSerial(3, 2);   // RX=3, TX=2

// Software Serial for ESP32
SoftwareSerial espSerial(11, 10); // RX=11, TX=10

// ---- Helpers ----
String getStateName(byte hexCode) {
  switch (hexCode) {
    case 0x01: return "Under Drug";
    case 0x02: return "Thief";
    case 0x04: return "Liar";
    case 0x08: return "Suspicious";
    case 0x05: return "Fear";
    case 0x0A: return "Angry";
    case 0x0F: return "Neutral";
    case 0x00: return "All OFF";
    default:   return "Undefined emotions";
  }
}

void sendLineToESP32(const String &line) {
  // Clear garbage
  while (espSerial.available() > 0) espSerial.read();
  delay(40);

  // Stream the line with small gaps for reliability
  for (int i = 0; i < (int)line.length(); i++) {
    espSerial.write(line.charAt(i));
    delay(8);
  }
  espSerial.write('\n');
  delay(20);
}

void setup() {
  Serial.begin(9600);     // RPi
  picSerial.begin(9600);  // PIC
  espSerial.begin(9600);  // ESP32

  pinMode(LED_BUILTIN, OUTPUT);
  for (int i = 0; i < 3; i++) {
    digitalWrite(LED_BUILTIN, HIGH);
    delay(150);
    digitalWrite(LED_BUILTIN, LOW);
    delay(150);
  }

  Serial.println("╔════════════════════════════════════════╗");
  Serial.println("║  Arduino Bridge Ready (RPi<->PIC<->ESP32)  ║");
  Serial.println("╚════════════════════════════════════════╝\n");
}

void loop() {
  // 1) Receive a single byte from RPi (final state hex)
  if (Serial.available() > 0) {
    byte stateHex = Serial.read();

    Serial.println("────────────────────────────────────────");
    Serial.print("From RPi: 0x");
    if (stateHex < 0x10) Serial.print('0');
    Serial.print(stateHex, HEX);
    Serial.print("  (");
    Serial.print(stateHex);
    Serial.println(")");

    String stateName = getStateName(stateHex);
    Serial.print("State: ");
    Serial.println(stateName);

    // 2) Forward to PIC
    picSerial.write(stateHex);
    Serial.println("-> Sent to PIC");

    delay(180); // give PIC time

    bool confirmed = false;
    if (picSerial.available() > 0) {
      byte echoByte = picSerial.read();
      Serial.print("<- PIC echo: 0x");
      if (echoByte < 0x10) Serial.print('0');
      Serial.println(echoByte, HEX);
      confirmed = (echoByte == stateHex);
    } else {
      Serial.println("⚠ No PIC echo");
    }

    if (confirmed) {
      Serial.println("✓ PIC confirmed");
    } else {
      Serial.println("… Proceeding without PIC confirmation");
    }

    // 3) Send state name to ESP32 (always; so phone is notified)
    Serial.print("-> ESP32 notify: ");
    Serial.println(stateName);
    sendLineToESP32(stateName);

    // Blink feedback
    digitalWrite(LED_BUILTIN, HIGH);
    delay(200);
    digitalWrite(LED_BUILTIN, LOW);

    Serial.println("────────────────────────────────────────\n");
  }

  delay(5);
}
