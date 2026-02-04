#include <BleCombo.h>
#include <LittleFS.h>
#include <queue>

// --- Global Variables ---
volatile bool isPlaying = false;    // Status for macro playback
volatile bool isWriting = false;    // Status for file recording
std::queue<String> commandQueue;    // Queue for live control commands
File macroFile;                     // Local storage file for macros
SemaphoreHandle_t queueMutex;       // Mutex to protect commandQueue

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
        // Safely clear the command queue using the mutex
        if (xSemaphoreTake(queueMutex, portMAX_DELAY) == pdTRUE) {
          while(!commandQueue.empty()) commandQueue.pop(); // Clear queue
          xSemaphoreGive(queueMutex);
        }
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
          // Safely push to the command queue using the mutex
          if (xSemaphoreTake(queueMutex, portMAX_DELAY) == pdTRUE) {
            if(commandQueue.size() < 150) commandQueue.push(cmd);
            xSemaphoreGive(queueMutex);
          }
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
  // 2. Mouse Buttons
  else if (cmd.startsWith("ML:")) {
    if (cmd.substring(3) == "1") Mouse.press(MOUSE_LEFT);
    else Mouse.release(MOUSE_LEFT);
  }
  else if (cmd.startsWith("MR:")) {
    if (cmd.substring(3) == "1") Mouse.press(MOUSE_RIGHT);
    else Mouse.release(MOUSE_RIGHT);
  }
  // 3. Keyboard Actions (
  else if (cmd.startsWith("KP:") || cmd.startsWith("KR:")) {
    bool isPress = cmd.startsWith("KP:");
    int val = cmd.substring(3).toInt();

    // Numpad 
    if (val >= 225 && val <= 234) {
      /* * if (!Keyboard.numLock())
       */
      if (Keyboard.numLock()) { 
        // NumLock ASCII dönüşümü transformation
        int targetChar = (val == 234) ? 48 : (val - 176);
        if (isPress) Keyboard.press((uint8_t)targetChar);
        else Keyboard.release((uint8_t)targetChar);
      } 
      else {
        // NumLock close
        if (isPress) Keyboard.press((uint8_t)val);
        else Keyboard.release((uint8_t)val);
      }
    } 
    else {
      if (isPress) Keyboard.press((uint8_t)val);
      else Keyboard.release((uint8_t)val);
    }
  }
}

void setup() {
  Serial.begin(115200);
  Keyboard.begin();
  Mouse.begin();

  // Create the mutex to protect the queue
  queueMutex = xSemaphoreCreateMutex();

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

  // Process Live Commands from the queue
  if (!isPlaying) {
    String cmdToRun = "";
    bool hasCmd = false;

    // Safely check and retrieve a command from the queue
    if (xSemaphoreTake(queueMutex, (TickType_t)10) == pdTRUE) {
        if (!commandQueue.empty()) {
            cmdToRun = commandQueue.front();
            commandQueue.pop();
            hasCmd = true;
        }
        xSemaphoreGive(queueMutex);
    }
    
    // Run the action outside of the lock to minimize blocking time
    if(hasCmd){
        runAction(cmdToRun);
    }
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
