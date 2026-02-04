import sys
import serial
import threading
import os
import time
from PyQt6 import QtWidgets, uic, QtCore, QtGui
from evdev import InputDevice, ecodes, list_devices

# Add this mapping table inside or outside the class
EVDEV_TO_HID = {
    # --- Letters (Lowercase ASCII) ---
    30: 97,  48: 98,  46: 99,  32: 100, 18: 101, 33: 102, 34: 103, 
    35: 104, 36: 106, 37: 107, 38: 108, 50: 109, 49: 110, 24: 111, 
    25: 112, 16: 113, 19: 114, 31: 115, 20: 116, 22: 117, 47: 118, 
    17: 119, 45: 120, 21: 121, 44: 122, 23: 105,

    # --- Numbers (Top Row) ---
    2: 49, 3: 50, 4: 51, 5: 52, 6: 53, 7: 54, 8: 55, 9: 56, 10: 57, 11: 48,

    # --- Punctuation and Symbols (Standard US Layout) ---
    41: 96,  12: 45,  13: 61,  26: 91,  27: 93,  43: 92, 
    39: 59,  40: 39,  51: 44,  52: 46,  53: 47,

    # --- Function & Control Keys ---
    28: 10, 1: 27, 14: 8, 15: 9, 57: 32, 29: 128, 42: 129, 
    56: 130, 125: 131, 54: 133, 97: 132, 100: 134, 58: 193,

    # --- Navigation ---
    105: 216, 106: 215, 103: 218, 108: 217,
    111: 212, 110: 210, 102: 211, 107: 214, 104: 213, 109: 214,

    # --- F Keys ---
    59: 194, 60: 195, 61: 196, 62: 197, 63: 198, 64: 199,
    65: 200, 66: 201, 67: 202, 68: 203, 87: 204, 88: 205,

    # --- Numpad ---
    71: 231, 72: 232, 73: 233, 74: 222, 75: 228, 76: 229, 
    77: 230, 78: 223, 79: 225, 80: 226, 81: 227, 82: 234, 
    83: 235, 98: 220, 55: 221, 69: 219, 96: 224,

    # --- Multimedia Keys (Added) ---
    113: 236, # Mute (KEY_MUTE)
    114: 237, # Volume Down (KEY_VOLUMEDOWN)
    115: 238, # Volume Up (KEY_VOLUMEUP)
    164: 239, # Play/Pause (KEY_PLAYPAUSE)
    163: 240, # Next Song (KEY_NEXTSONG)
    165: 241, # Previous Song (KEY_PREVIOUSSONG)
    166: 242, # Stop (KEY_STOPCD)
}

def ensure_root():
    """Check for root privileges for evdev access."""
    if os.geteuid() != 0:
        args = ["pkexec", sys.executable] + sys.argv
        try:
            os.execvp("pkexec", args)
        except Exception:
            os.execvp("sudo", ["sudo", sys.executable] + sys.argv)

ensure_root()


# --- GLOBAL LANGUAGE MAP ---
# Dictionary containing translations for all UI elements
LANG_MAP = {
    "English": {
        "rec": "RECORD MACRO", "live": "LIVE CONTROL", "up": "UPLOAD", "del": "DELETE",
        "start": "START", "stop": "STOP", "status": "HARDWARE STATUS", "usb": "USB SERIAL LINK",
        "info_rec": "SHORTCUT: CTRL + MINUS (-)", "info_live": "SHORTCUT: CTRL + PLUS (+)",
        "tab_macro": "MACRO ENGINE", "tab_live": "LIVE BRIDGE",
        "esp_info": "ALL ESP32 CODES ARE LOCATED IN THE PROGRAM DIRECTORY."
    },
    "Türkçe": {
        "rec": "MAKRO KAYDET", "live": "CANLI KONTROL", "up": "YÜKLE", "del": "SİL",
        "start": "BAŞLAT", "stop": "DURDUR", "status": "DONANIM DURUMU", "usb": "USB BAĞLANTISI",
        "info_rec": "KISAYOL: CTRL + EKSİ (-)", "info_live": "KISAYOL: CTRL + ARTI (+)",
        "tab_macro": "MAKRO MOTORU", "tab_live": "CANLI KÖPRÜ",
        "esp_info": "TÜM ESP32 KODLARI PROGRAM DİZİNİNDE BULUNUR."
    },
    "中文 (Chinese)": {
        "rec": "录制宏", "live": "实时控制", "up": "上传", "del": "删除",
        "start": "开始", "stop": "停止", "status": "硬件状态", "usb": "USB 串口连接",
        "info_rec": "快捷键: CTRL + 减号 (-)", "info_live": "快捷键: CTRL + 加号 (+)",
        "tab_macro": "宏引擎", "tab_live": "实时桥接",
        "esp_info": "所有 ESP32 代码都位于程序目录中。"
    },
    "Español": {
        "rec": "GRABAR MACRO", "live": "CONTROL EN VIVO", "up": "SUBIR", "del": "ELIMINAR",
        "start": "INICIAR", "stop": "PARAR", "status": "ESTADO", "usb": "ENLACE USB",
        "info_rec": "ACCESO DIRECTO: CTRL + MENOS (-)", "info_live": "ACCESO DIRECTO: CTRL + MÁS (+)",
        "tab_macro": "MOTOR DE MACROS", "tab_live": "PUENTE EN VIVO",
        "esp_info": "TODOS LOS CÓDIGOS DE ESP32 ESTÁN EN EL DIRECTORIO DEL PROGRAMA."
    },
    "日本語 (Japanese)": {
        "rec": "マクロ記録", "live": "ライブ制御", "up": "アップロード", "del": "削除",
        "start": "開始", "stop": "停止", "status": "ステータス", "usb": "USBシリアル",
        "info_rec": "ショートカット: CTRL + マイナス (-)", "info_live": "ショートカット: CTRL + プラス (+)",
        "tab_macro": "マクロエンジン", "tab_live": "ライブブリッジ",
        "esp_info": "すべての ESP32 コードはプログラムディレクトリにあります。"
    },
    "한국어 (Korean)": {
        "rec": "매크로 기록", "live": "실시간 제어", "up": "업로드", "del": "삭제",
        "start": "시작", "stop": "중지", "status": "하드웨어 상태", "usb": "USB 직렬 링크",
        "info_rec": "단축키: CTRL + 마이너스 (-)", "info_live": "단축키: CTRL + 플러스 (+)",
        "tab_macro": "매크로 엔진", "tab_live": "라이브 브리지",
        "esp_info": "모든 ESP32 코드는 프로그램 디렉토리에 있습니다."
    },
    "العربية (Arabic)": {
        "rec": "تسجيل ماكرو", "live": "تحكم مباشر", "up": "رفع", "del": "حذف",
        "start": "بدء", "stop": "إيقاف", "status": "حالة الأجهزة", "usb": "رابط USB",
        "info_rec": "اختصار: CTRL + ناقص (-)", "info_live": "اختصار: CTRL + زائد (+)",
        "tab_macro": "محرك الماكرو", "tab_live": "جسر مباشر",
        "esp_info": "توجد جميع أكواد ESP32 في دليل البرنامج."
    }
}


class ExperimentalOverlay(QtWidgets.QWidget):
    """
    Overlay shield that traps the mouse cursor in the center 
    to prevent local computer interaction during remote control.
    """
    def __init__(self, parent=None):
        super().__init__()
        self.parent = parent
        self.setWindowFlags(QtCore.Qt.WindowType.WindowStaysOnTopHint | QtCore.Qt.WindowType.FramelessWindowHint)
        self.setFixedSize(600, 450)
        self.setStyleSheet("background-color: rgba(0, 0, 0, 220); border: 4px solid #e74c3c; border-radius: 20px;")

        qr = self.frameGeometry()
        cp = QtGui.QGuiApplication.primaryScreen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

        layout = QtWidgets.QVBoxLayout()
        # Instruction text for the user
        self.label = QtWidgets.QLabel("MOUSE TRAPPED\n\nCtrl + Quote TO EXIT")
        self.label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: #e74c3c; font-weight: bold; font-size: 26px; border: none;")
        layout.addWidget(self.label)
        self.setLayout(layout)

        self.setCursor(QtCore.Qt.CursorShape.BlankCursor)

        self.lock_timer = QtCore.QTimer()
        self.lock_timer.timeout.connect(self.keep_mouse_centered)
        self.lock_timer.start(10)

    def keep_mouse_centered(self):
        """Teleports mouse to the center of the window every 10ms."""
        if self.isVisible():
            center = self.mapToGlobal(self.rect().center())
            QtGui.QCursor.setPos(center)

    def keyPressEvent(self, event):
        """Ignore individual key events; escape logic is handled by evdev bridge."""
        event.ignore()

class Esp32Controller(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_dir = os.path.dirname(os.path.abspath(__file__))
        os.chdir(self.current_dir)

        ui_path = os.path.join(self.current_dir, 'Esp32 Makro keyuse.ui')
        if os.path.exists(ui_path):
            uic.loadUi(ui_path, self)

        self.ser = None
        self.is_active = False
        self.pc_macro_recording = False
        self.local_macro_file = os.path.join(self.current_dir, "pc_macro.txt")
        self.overlay_window = None
        self.sensitivity = 0.6

        # --- INITIALIZE LANGUAGE SELECTOR ---
        if hasattr(self, 'langCombo'):
            self.langCombo.addItems(LANG_MAP.keys())
            self.langCombo.currentTextChanged.connect(self.change_language)
            # Apply default language on startup
            self.change_language(self.langCombo.currentText())


        # Initialize UI connections
        self.init_ui_connections()
        
        # Setup Serial check timer
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.check_connection)
        self.timer.start(2000)

    def init_ui_connections(self):
        """Connect UI elements to their respective functions."""
        self.pushButton_3.clicked.connect(self.toggle_live_control)
        self.pushButton.clicked.connect(self.toggle_pc_macro_record)
        self.pushButton_2.clicked.connect(self.upload_macro_to_esp)
        self.pushButton_6.clicked.connect(lambda: self.send_command("CMD:DEL"))
        self.pushButton_4.clicked.connect(lambda: self.send_command("R:PLAY"))
        self.pushButton_5.clicked.connect(lambda: self.send_command("R:STOP"))

        # Setup language selector if exists in UI
        if hasattr(self, 'langCombo'):
            self.langCombo.currentTextChanged.connect(self.change_language)

        self.setup_shortcuts()

    def change_language(self, lang_name):
        """Dynamic language switching logic."""
        if lang_name not in LANG_MAP:
            return

        lang = LANG_MAP[lang_name]

        # Update Tab Widgets
        if hasattr(self, 'tabWidget'):
            self.tabWidget.setTabText(0, lang.get("tab_macro", "Macro"))
            self.tabWidget.setTabText(1, lang.get("tab_live", "Live"))

        # Update PushButtons
        mapping = {
            'pushButton': "rec",
            'pushButton_3': "live",
            'pushButton_2': "up",
            'pushButton_6': "del",
            'pushButton_4': "start",
            'pushButton_5': "stop"
        }
        
        for btn_name, key in mapping.items():
            if hasattr(self, btn_name):
                getattr(self, btn_name).setText(lang.get(key, ""))

        # Update Labels and Checkboxes
        if hasattr(self, 'label_info_1'): self.label_info_1.setText(lang.get("info_rec", ""))
        if hasattr(self, 'label_info_2'): self.label_info_2.setText(lang.get("info_live", ""))
        if hasattr(self, 'checkBox'): self.checkBox.setText(lang.get("usb", "Connected"))
        
        # Adjust layout direction for RTL languages
        if "Arabic" in lang_name:
            self.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
        else:
            self.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)

    def setup_shortcuts(self):
        """Hotkey shortcuts for application control."""
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl++"), self).activated.connect(self.toggle_live_control)
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+-"), self).activated.connect(self.toggle_pc_macro_record)

    def check_connection(self):
        """Poll serial ports to verify ESP32 connection status."""
        if not self.ser or not self.ser.is_open:
            for port in ['/dev/ttyUSB0', '/dev/ttyACM0', '/dev/ttyUSB1']:
                try:
                    self.ser = serial.Serial(port, 115200, timeout=0)
                    if hasattr(self, 'checkBox'): self.checkBox.setChecked(True)
                    return
                except: continue
            if hasattr(self, 'checkBox'): self.checkBox.setChecked(False)

    def send_command(self, cmd):
        """Encodes and sends string commands to ESP32 via Serial."""
        if self.ser and self.ser.is_open:
            try: self.ser.write(f"{cmd}\n".encode())
            except: pass

    def toggle_live_control(self):
        """Starts/Stops the live HID bridge."""
        if not self.is_active:
            self.send_command("R:STOP")
            time.sleep(0.05)
            self.is_active = True
            self.overlay_window = ExperimentalOverlay(self)
            self.overlay_window.show()
            threading.Thread(target=self.input_bridge, daemon=True).start()
        else: 
            self.stop_control()

    def toggle_pc_macro_record(self):
        """Enables macro recording by capturing HID events locally."""
        if not self.pc_macro_recording:
            self.send_command("R:STOP")
            time.sleep(0.05)
            self.pc_macro_recording = True
            self.is_active = True
            self.overlay_window = ExperimentalOverlay(self)
            self.overlay_window.show()
            with open(self.local_macro_file, "w") as f: f.write("")
            threading.Thread(target=self.input_bridge, daemon=True).start()
        else: 
            self.stop_control()

    @QtCore.pyqtSlot()
    def stop_control(self):
        """Central function to terminate live control and cleanup UI."""
        self.is_active = False
        self.pc_macro_recording = False
        self.send_command("KALLR")
        if self.overlay_window:
            if hasattr(self.overlay_window, 'lock_timer'):
                self.overlay_window.lock_timer.stop()
            self.overlay_window.close()
            self.overlay_window = None

    def input_bridge(self):
        """Core engine that bridges physical HID devices to Serial commands."""
        try:
            devices = [InputDevice(path) for path in list_devices()]
            mouse = next((d for d in devices if "mouse" in d.name.lower() and "syna" not in d.name.lower()), None)
            keyboard = next((d for d in devices if "keyboard" in d.name.lower() or "kbd" in d.name.lower()), None)
            
            if not mouse or not keyboard: 
                print("Critical: Input devices not found.")
                return

            self.acc_x, self.acc_y = 0.0, 0.0
            self.mouse_lock = threading.Lock()

            def send_mouse_batch():
                """Aggregates mouse movements into timed batches to reduce Serial overhead."""
                while self.is_active:
                    with self.mouse_lock:
                        ix, iy = int(self.acc_x), int(self.acc_y)
                        if ix != 0 or iy != 0:
                            cmd = f"A:{ix},{iy}"
                            self.send_command(cmd)
                            if self.pc_macro_recording:
                                with open(self.local_macro_file, "a") as f: f.write(cmd + "\n")
                            self.acc_x -= ix
                            self.acc_y -= iy
                    time.sleep(0.008)

            def listen_mouse(dev):
                """Captures physical mouse events (movement and clicks)."""
                try:
                    for event in dev.read_loop():
                        if not self.is_active: break
                        if event.type == ecodes.EV_REL:
                            with self.mouse_lock:
                                if event.code == ecodes.REL_X: self.acc_x += event.value * self.sensitivity
                                elif event.code == ecodes.REL_Y: self.acc_y += event.value * self.sensitivity
                        elif event.type == ecodes.EV_KEY:
                            state = "1" if event.value > 0 else "0"
                            prefix = "ML" if event.code == ecodes.BTN_LEFT else "MR" if event.code == ecodes.BTN_RIGHT else None
                            if prefix:
                                cmd = f"{prefix}:{state}"
                                self.send_command(cmd)
                                if self.pc_macro_recording:
                                    with open(self.local_macro_file, "a") as f: f.write(cmd + "\n")
                except: pass

            def listen_keyboard(dev):
                """Captures physical keyboard events with Exit-Combination check."""
                ctrl_pressed = False 
                try:
                    for event in dev.read_loop():
                        if not self.is_active: break
                        if event.type == ecodes.EV_KEY:
                            # Tracking Ctrl state
                            if event.code in [29, 97]:
                                ctrl_pressed = (event.value > 0)
                            
                            # Exit Condition: Ctrl + Quote (Code 41)
                            if event.code == 41 and event.value == 1 and ctrl_pressed:
                                self.is_active = False
                                break

                            hid_code = EVDEV_TO_HID.get(event.code)
                            if hid_code is not None:
                                if event.value == 1: cmd = f"KP:{hid_code}"
                                elif event.value == 0: cmd = f"KR:{hid_code}"
                                else: continue
                                self.send_command(cmd)
                                if self.pc_macro_recording:
                                    with open(self.local_macro_file, "a") as f: f.write(cmd + "\n")
                except: pass

            # Launching worker threads
            t_mouse = threading.Thread(target=listen_mouse, args=(mouse,), daemon=True)
            t_batch = threading.Thread(target=send_mouse_batch, daemon=True)
            t_kbd = threading.Thread(target=listen_keyboard, args=(keyboard,), daemon=True)

            t_mouse.start(); t_batch.start(); t_kbd.start()
            
            while self.is_active:
                time.sleep(0.1)

            # Safeguard: Ensure UI update happens on the main thread
            QtCore.QMetaObject.invokeMethod(self, "stop_control", QtCore.Qt.ConnectionType.QueuedConnection)
        except Exception as e:
            print(f"Bridge Thread Error: {e}")

    def upload_macro_to_esp(self):
        """Asynchronously uploads the local macro file to ESP32 filesystem."""
        if not os.path.exists(self.local_macro_file): return
        threading.Thread(target=self._upload_worker, daemon=True).start()

    def _upload_worker(self):
        self.send_command("W:START")
        time.sleep(0.5)
        with open(self.local_macro_file, "r") as f:
            for line in f:
                if line.strip():
                    self.send_command(line.strip())
                    time.sleep(0.01)
        self.send_command("W:END")

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Esp32Controller()
    window.show()
    sys.exit(app.exec())
