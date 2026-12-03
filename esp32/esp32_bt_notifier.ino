/*
 * ESP32: Receives ASCII state name lines over UART2 and notifies phone over BT SPP
 *
 * Valid states aligned to RPi mapping:
 *   "Under Drug", "Thief", "Liar", "Suspicious", "Fear", "Angry", "Neutral",
 *   "Crazy", "All OFF", "Undefined emotions"
 */

#include <BluetoothSerial.h>
#if !defined(CONFIG_BT_ENABLED) || !defined(CONFIG_BLUEDROID_ENABLED)
#error Bluetooth is not enabled!
#endif

BluetoothSerial SerialBT;

#define RXD2 16
#define TXD2 17
#define LED_PIN 2

String deviceName = "EmotionDetector_ESP32";
String lastMsg = "";
int detectionCount = 0;

const char* validStates[] = {
  "Under Drug", "Thief", "Liar", "Suspicious",
  "Fear", "Angry", "Neutral", "Crazy",
  "All OFF", "Undefined emotions"
};
const int numValid = sizeof(validStates)/sizeof(validStates[0]);

// Emoji for phone UI
String stateEmoji(const String &s) {
  if (s == "Under Drug")        return "💊";
  if (s == "Thief")             return "🕵️";
  if (s == "Liar")              return "🤥";
  if (s == "Suspicious")        return "🧐";
  if (s == "Fear")              return "😨";
  if (s == "Angry")             return "😠";
  if (s == "Neutral")           return "😐";
  if (s == "Crazy")             return "🤪";
  if (s == "All OFF")           return "⏹️";
  if (s == "Undefined emotions")return "❓";
  return "❓";
}

bool isValidState(const String &s) {
  for (int i = 0; i < numValid; i++) {
    if (s.equals(validStates[i])) return true;
  }
  return false;
}

String hhmmss() {
  unsigned long sec = millis()/1000;
  unsigned long mm  = sec/60;
  unsigned long hh  = mm/60;
  sec %= 60; mm %= 60; hh %= 24;
  char buf[16];
  snprintf(buf, sizeof(buf), "%02lu:%02lu:%02lu", hh, mm, sec);
  return String(buf);
}

void setup() {
  Serial.begin(115200);
  Serial2.begin(9600, SERIAL_8N1, RXD2, TXD2);
  pinMode(LED_PIN, OUTPUT); digitalWrite(LED_PIN, LOW);

  SerialBT.begin(deviceName);
  Serial.println("\nESP32 ready. BT device: " + deviceName);
  Serial.println("Waiting for state lines on UART2…");
}

void loop() {
  static bool prevConnected = false;
  bool connected = SerialBT.hasClient();

  if (connected && !prevConnected) {
    SerialBT.println("=== EMOTION/STATE NOTIFIER ===");
    SerialBT.println("Send STATUS / HELP / CLEAR / RESET");
    prevConnected = true;
    digitalWrite(LED_PIN, HIGH);
  } else if (!connected && prevConnected) {
    prevConnected = false;
    digitalWrite(LED_PIN, LOW);
  }

  // Incoming from Arduino on UART2 as a single line ending with '\n'
  if (Serial2.available() > 0) {
    String line = Serial2.readStringUntil('\n');
    line.trim();

    if (line.length() > 0) {
      Serial.print("UART2: ["); Serial.print(line); Serial.println("]");
      lastMsg = line;

      String shown = line;
      if (!isValidState(shown)) {
        // Safety: if Arduino sends something unexpected
        shown = "Undefined emotions";
      }

      detectionCount++;
      String payload = stateEmoji(shown) + String(" ") + shown;
      String t = hhmmss();

      if (connected) {
        SerialBT.println("──────── Notification ────────");
        SerialBT.println("Time: " + t);
        SerialBT.println("State: " + payload);
        SerialBT.println("Count: " + String(detectionCount));
        SerialBT.println();
      }
      // Blink
      for (int i = 0; i < 2; i++) { digitalWrite(LED_PIN, !digitalRead(LED_PIN)); delay(120); }
    }
  }

  // Simple BT console commands
  if (SerialBT.available()) {
    String cmd = SerialBT.readStringUntil('\n'); cmd.trim(); cmd.toUpperCase();
    if (cmd == "STATUS") {
      SerialBT.println("=== STATUS ===");
      SerialBT.println("Connected: YES");
      SerialBT.println("Last: " + (lastMsg.length()? lastMsg : String("None")));
      SerialBT.println("Count: " + String(detectionCount));
      SerialBT.println();
    } else if (cmd == "HELP") {
      SerialBT.println("Commands: STATUS, HELP, CLEAR, RESET");
      SerialBT.println();
    } else if (cmd == "CLEAR") {
      for (int i = 0; i < 20; i++) SerialBT.println();
      SerialBT.println("Cleared.");
    } else if (cmd == "RESET") {
      detectionCount = 0; lastMsg = "";
      SerialBT.println("Counters reset.");
    }
  }

  // Heartbeat while connected
  static unsigned long lastBlink = 0;
  if (connected && millis() - lastBlink > 2000) {
    digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    lastBlink = millis();
  }
}
