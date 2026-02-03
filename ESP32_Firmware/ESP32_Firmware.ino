#include <BleCombo.h>
#include <LittleFS.h>
#include <queue>

// --- Global Variables ---
volatile bool isPlaying = false;    // Status for macro playback
volatile bool isWriting = false;    // Status for file recording
std::queue<String> commandQueue;    // Queue for live control commands
File macroFile;                     // Local storage file for macros

TaskHandle_t TaskCommunication;     // Dual-core task handle

/**
 * Task: CommunicationLoop
 * Runs on Core 0 to handle Serial commands without blocking the main loop.
 */
void CommunicationLoop(void * pvParameters) {
  for (;;) {
    if (Serial.available()) {
      String cmd = Serial.readStringUntil('\n');
      cmd.trim();
      if (cmd.length() == 0) continue;

      // Handle Control Commands
      if (cmd == "R:PLAY") { 
        isPlaying = true; 
      }
      else if (cmd == "R:STOP") {
        isPlaying = false;
        while(!commandQueue.empty()) commandQueue.pop(); // Clear queue
        Keyboard.releaseAll();
      }
      else if (cmd == "W:START") {
        isWriting = true;
        isPlaying = false;
        macroFile = LittleFS.open("/macro.txt", "w");
      }
      else if (cmd == "W:END") {
        isWriting = false;
        if(macroFile) macroFile.close();
      }
      else if (cmd == "CMD:DEL") {
        LittleFS.remove("/macro.txt");
      }
      else if (cmd == "KALLR") {
        Keyboard.releaseAll();
      }
      // Handle HID Actions or Recording
      else {
        if (isWriting) {
          macroFile.println(cmd);
        } else if (!isPlaying) {
          // Limit queue size to prevent memory overflow
          if(commandQueue.size() < 150) commandQueue.push(cmd);
        }
      }
    }
    vTaskDelay(pdMS_TO_TICKS(1)); // Yield to OS
  }
}

/**
 * Function: runAction
 * Parses and executes HID commands (Mouse/Keyboard)
 */
void runAction(String cmd) {
  // 1. Mouse Movement (A:x,y)
  if (cmd.startsWith("A:")) {
    int comma = cmd.indexOf(',');
    if (comma != -1) {
      int x = cmd.substring(2, comma).toInt();
      int y = cmd.substring(comma + 1).toInt();
      Mouse.move(x, y);
    }
  }
  // 2. Mouse Buttons (ML:1 Press, ML:0 Release)
  else if (cmd.startsWith("ML:")) {
    if (cmd.substring(3) == "1") Mouse.press(MOUSE_LEFT);
    else Mouse.release(MOUSE_LEFT);
  }
  else if (cmd.startsWith("MR:")) {
    if (cmd.substring(3) == "1") Mouse.press(MOUSE_RIGHT);
    else Mouse.release(MOUSE_RIGHT);
  }
  // 3. Raw Keyboard HID Codes (KP: Press, KR: Release)
  else if (cmd.startsWith("KP:")) {
    int scancode = cmd.substring(3).toInt();
    Keyboard.press((uint8_t)scancode);
  }
  else if (cmd.startsWith("KR:")) {
    int scancode = cmd.substring(3).toInt();
    Keyboard.release((uint8_t)scancode);
  }
}

void setup() {
  Serial.begin(115200);
  Keyboard.begin();
  Mouse.begin();

  // Initialize Filesystem
  if(!LittleFS.begin(true)) {
    Serial.println("LittleFS Mount Failed");
    return;
  }

  // Create Communication Task on Core 0
  xTaskCreatePinnedToCore(
    CommunicationLoop,   /* Task function */
    "Communication",     /* Name */
    10000,               /* Stack size */
    NULL,                /* Parameter */
    1,                   /* Priority */
    &TaskCommunication,  /* Handle */
    0                    /* Core 0 */
  );
}

void loop() {
  // Wait until Bluetooth is connected
  if (!Keyboard.isConnected()) {
    vTaskDelay(pdMS_TO_TICKS(500));
    return;
  }

  // Process Live Commands
  if (!isPlaying && !commandQueue.empty()) {
    runAction(commandQueue.front());
    commandQueue.pop();
  }

  // Process Saved Macro Playback
  if (isPlaying) {
    File f = LittleFS.open("/macro.txt", "r");
    if (f) {
      while (f.available() && isPlaying) {
        String line = f.readStringUntil('\n');
        line.trim();
        if (line.length() > 0) {
          runAction(line);
          delay(10); // Standard playback delay
        }
      }
      f.close();
      delay(500); // Loop wait
    }
  }
  vTaskDelay(pdMS_TO_TICKS(1));
}
