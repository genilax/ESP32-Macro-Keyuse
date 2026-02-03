import sys
import serial
import threading
import os
import time
from PyQt6 import QtWidgets, uic, QtCore, QtGui
from evdev import InputDevice, ecodes, list_devices

def ensure_root():
    """
    Checks for root privileges. Required for 'evdev' to access raw input
    devices (/dev/input/). If not root, it attempts to re-launch using pkexec (GUI)
    or sudo (Terminal).
    """
    if os.geteuid() != 0:
        print("Root privileges required. Requesting authentication...")
        # Attempt to launch with PolicyKit (GUI password prompt)
        args = ["pkexec", sys.executable] + sys.argv
        try:
            os.execvp("pkexec", args)
        except Exception:
            # Fallback to sudo if pkexec is not available
            os.execvp("sudo", ["sudo", sys.executable] + sys.argv)

# Check for root privileges before initializing the application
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
        "start": "시작", "stop": Korean_STOP := "중지", "status": "하드웨어 상태", "usb": "USB 직렬 링크",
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
    Full-screen overlay that traps the mouse cursor within the window
    to prevent accidental interactions while controlling the ESP32.
    """
    def __init__(self, parent=None):
        super().__init__()
        self.parent = parent
        self.setWindowFlags(QtCore.Qt.WindowType.WindowStaysOnTopHint | QtCore.Qt.WindowType.FramelessWindowHint)
        self.setFixedSize(600, 450)
        self.setStyleSheet("background-color: rgba(0, 0, 0, 230); border: 4px solid #e74c3c; border-radius: 10px;")

        # Center the window on the primary screen
        qr = self.frameGeometry()
        cp = QtGui.QGuiApplication.primaryScreen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

        layout = QtWidgets.QVBoxLayout()
        self.label = QtWidgets.QLabel("MOUSE TRAPPED\n\nESC TO EXIT")
        self.label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: #e74c3c; font-weight: bold; font-size: 24px; border: none;")
        layout.addWidget(self.label)
        self.setLayout(layout)
        self.setCursor(QtCore.Qt.CursorShape.BlankCursor)

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key.Key_Escape:
            if self.parent: self.parent.stop_control()
            self.close()

class Esp32Controller(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()

        # --- PATH CONFIGURATION ---
        # Ensure the script uses its own directory as the working directory.
        # This is critical when running as root via pkexec.
        self.current_dir = os.path.dirname(os.path.abspath(__file__))
        os.chdir(self.current_dir)

        # Load the User Interface (.ui) file
        ui_path = os.path.join(self.current_dir, 'Esp32 Makro keyuse.ui')
        if os.path.exists(ui_path):
            uic.loadUi(ui_path, self)
        else:
            QtWidgets.QMessageBox.critical(None, "Error", f"UI File not found:\n{ui_path}")
            sys.exit(1)

        # --- APP STATE & SETTINGS ---
        self.ser = None
        self.is_active = False
        self.pc_macro_recording = False
        self.local_macro_file = os.path.join(self.current_dir, "pc_macro.txt")
        self.overlay_window = None

        # --- INITIALIZE LANGUAGE SELECTOR ---
        if hasattr(self, 'langCombo'):
            self.langCombo.addItems(LANG_MAP.keys())
            self.langCombo.currentTextChanged.connect(self.change_language)
            # Apply default language on startup
            self.change_language(self.langCombo.currentText())

        # --- UI SIGNAL CONNECTIONS ---
        self.pushButton_3.clicked.connect(self.toggle_live_control)
        self.pushButton.clicked.connect(self.toggle_pc_macro_record)
        self.pushButton_2.clicked.connect(self.upload_macro_to_esp)
        self.pushButton_6.clicked.connect(lambda: self.send_command("CMD:DEL"))
        self.pushButton_4.clicked.connect(lambda: self.send_command("R:PLAY"))
        self.pushButton_5.clicked.connect(lambda: self.send_command("R:STOP"))

        self.setup_shortcuts()

        # Connection polling timer (runs every 2 seconds)
        self.conn_timer = QtCore.QTimer()
        self.conn_timer.timeout.connect(self.check_connection)
        self.conn_timer.start(2000)

    def change_language(self, lang_name):
        """Updates all UI text based on the selected language."""
        if lang_name not in LANG_MAP: return
        lang = LANG_MAP[lang_name]

        # Update Tab Titles
        self.tabWidget.setTabText(0, lang.get("tab_macro", "MACRO"))
        self.tabWidget.setTabText(1, lang.get("tab_live", "LIVE"))

        # Update Buttons
        self.pushButton.setText(lang["rec"])
        self.pushButton_3.setText(lang["live"])
        self.pushButton_2.setText(lang["up"])
        self.pushButton_6.setText(lang["del"])
        self.pushButton_4.setText(lang["start"])
        self.pushButton_5.setText(lang["stop"])

        # Update Labels & Groupboxes
        self.label_info_1.setText(lang["info_rec"])
        self.label_info_2.setText(lang["info_live"])
        self.status_group_1.setTitle(lang["status"])
        self.checkBox.setText(lang["usb"])

        # Update Info Label (ESP Path Info)
        if hasattr(self, 'label_esp_path'):
            self.label_esp_path.setText(lang["esp_info"])

        # RTL Support for Arabic
        if "Arabic" in lang_name:
            self.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
        else:
            self.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)

    def setup_shortcuts(self):
        """Initializes global hotkeys."""
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl++"), self).activated.connect(self.toggle_live_control)
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+-"), self).activated.connect(self.toggle_pc_macro_record)

    @QtCore.pyqtSlot()
    def lock_mouse_to_window(self):
        """Locks the system cursor to the center of the overlay window."""
        if self.is_active and self.overlay_window:
            center = self.overlay_window.mapToGlobal(self.overlay_window.rect().center())
            QtGui.QCursor.setPos(center)

    def check_connection(self):
        """Scans serial ports to find the ESP32 device."""
        if not self.ser or not self.ser.is_open:
            for port in ['/dev/ttyUSB0', '/dev/ttyACM0', '/dev/ttyUSB1']:
                try:
                    self.ser = serial.Serial(port, 115200, timeout=0)
                    self.checkBox.setChecked(True)
                    return
                except: continue
            self.checkBox.setChecked(False)

    def send_command(self, cmd):
        """Sends a string command to the ESP32 over Serial."""
        if self.ser and self.ser.is_open:
            try: self.ser.write(f"{cmd}\n".encode())
            except: pass

    def toggle_live_control(self):
        """Enables/Disables the real-time mouse/keyboard bridge."""
        if not self.is_active:
            self.send_command("R:STOP")
            self.is_active = True
            self.overlay_window = ExperimentalOverlay(self)
            self.overlay_window.show()
            QtCore.QTimer.singleShot(100, self.lock_mouse_to_window)
            threading.Thread(target=self.input_bridge_thread, daemon=True).start()
        else: self.stop_control()

    def toggle_pc_macro_record(self):
        """Starts recording local inputs to a file while sending them to ESP32."""
        if not self.pc_macro_recording:
            self.send_command("R:STOP")
            self.pc_macro_recording = True
            self.is_active = True
            self.overlay_window = ExperimentalOverlay(self)
            self.overlay_window.show()
            QtCore.QTimer.singleShot(100, self.lock_mouse_to_window)
            with open(self.local_macro_file, "w") as f: f.write("")
            threading.Thread(target=self.input_bridge_thread, daemon=True).start()
        else: self.stop_control()

    @QtCore.pyqtSlot()
    def stop_control(self):
        """Stops all active bridge or recording sessions."""
        self.is_active = False
        self.pc_macro_recording = False
        self.send_command("KALLR") # Command to release all keys on ESP32
        if self.overlay_window:
            self.overlay_window.close()
            self.overlay_window = None
        QtWidgets.QApplication.restoreOverrideCursor()

    def input_bridge_thread(self):
        """
        Main loop for reading mouse and keyboard data via evdev and
        forwarding it to the ESP32.
        """
        try:
            devices = [InputDevice(path) for path in list_devices()]
            mouse = next((d for d in devices if "mouse" in d.name.lower() and "syna" not in d.name.lower()), None)
            keyboard = next((d for d in devices if "keyboard" in d.name.lower() or "kbd" in d.name.lower()), None)

            if not mouse or not keyboard: return

            self.acc_x, self.acc_y = 0.0, 0.0
            self.mouse_lock = threading.Lock()

            def send_mouse_batch():
                """Aggregates mouse movements into batches to optimize serial bandwidth."""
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
                    time.sleep(0.01)

            t_batch = threading.Thread(target=send_mouse_batch, daemon=True)
            t_batch.start()

            # Evdev listeners would continue here...

        except Exception as e:
            print(f"Bridge Error: {e}")

    def upload_macro_to_esp(self):
        """Initiates the macro upload thread."""
        if not os.path.exists(self.local_macro_file): return
        threading.Thread(target=self._upload_worker, daemon=True).start()

    def _upload_worker(self):
        """Reads the local macro file and sends it line-by-line to the hardware."""
        self.send_command("W:START")
        time.sleep(0.5)
        with open(self.local_macro_file, "r") as f:
            for line in f:
                if line.strip():
                    self.send_command(line.strip())
                    time.sleep(0.01) # Small delay to prevent serial buffer overflow
        self.send_command("W:END")

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion") # Dark theme compatible style
    window = Esp32Controller()
    window.show()
    sys.exit(app.exec())
