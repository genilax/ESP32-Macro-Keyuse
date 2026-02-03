import sys
import serial
import threading
import os
import time
from PyQt6 import QtWidgets, uic, QtCore, QtGui
from evdev import InputDevice, ecodes, list_devices

def ensure_root():
    """evdev erişimi için root yetkisi kontrolü."""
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
    Fareyi merkeze hapseden ve bilgisayarda işlem yapılmasını engelleyen kalkan.
    """
    def __init__(self, parent=None):
        super().__init__()
        self.parent = parent
        # Pencereyi en üstte tut ve çerçevesiz yap
        self.setWindowFlags(QtCore.Qt.WindowType.WindowStaysOnTopHint | QtCore.Qt.WindowType.FramelessWindowHint)
        self.setFixedSize(600, 450)
        self.setStyleSheet("background-color: rgba(0, 0, 0, 200); border: 4px solid #e74c3c; border-radius: 20px;")

        # Ekranın ortasına yerleştir
        qr = self.frameGeometry()
        cp = QtGui.QGuiApplication.primaryScreen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

        layout = QtWidgets.QVBoxLayout()
        self.label = QtWidgets.QLabel("MOUSE TRAPPED\n\nESC TO EXIT")
        self.label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: #e74c3c; font-weight: bold; font-size: 26px; border: none;")
        layout.addWidget(self.label)
        self.setLayout(layout)

        # İmleci gizle
        self.setCursor(QtCore.Qt.CursorShape.BlankCursor)

        # Fareyi hapseden timer (En önemli kısım burası)
        self.lock_timer = QtCore.QTimer()
        self.lock_timer.timeout.connect(self.keep_mouse_centered)
        self.lock_timer.start(10) # 10ms'de bir merkeze çek

    def keep_mouse_centered(self):
        """Fareyi sürekli overlay penceresinin ortasına ışınlar."""
        if self.isVisible():
            center = self.mapToGlobal(self.rect().center())
            QtGui.QCursor.setPos(center)

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key.Key_Escape:
            self.lock_timer.stop()
            if self.parent: self.parent.stop_control()
            self.close()

class Esp32Controller(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_dir = os.path.dirname(os.path.abspath(__file__))
        os.chdir(self.current_dir)

        ui_path = os.path.join(self.current_dir, 'Esp32 Makro keyuse.ui')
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


        self.pushButton_3.clicked.connect(self.toggle_live_control)
        self.pushButton.clicked.connect(self.toggle_pc_macro_record)
        self.pushButton_2.clicked.connect(self.upload_macro_to_esp)
        self.pushButton_6.clicked.connect(lambda: self.send_command("CMD:DEL"))
        self.pushButton_4.clicked.connect(lambda: self.send_command("R:PLAY"))
        self.pushButton_5.clicked.connect(lambda: self.send_command("R:STOP"))

        self.setup_shortcuts()
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.check_connection)
        self.timer.start(2000)


    def change_language(self, lang_name):
        if lang_name not in LANG_MAP:
            return

        lang = LANG_MAP[lang_name]

        # Sekme Başlıklarını Güncelle
        self.tabWidget.setTabText(0, lang.get("tab_macro", "MACRO"))
        self.tabWidget.setTabText(1, lang.get("tab_live", "LIVE"))

        # Buton Metinlerini Güncelle
        self.pushButton.setText(lang["rec"])
        self.pushButton_3.setText(lang["live"])
        self.pushButton_2.setText(lang["up"])
        self.pushButton_6.setText(lang["del"])
        self.pushButton_4.setText(lang["start"])
        self.pushButton_5.setText(lang["stop"])

        # Etiket ve Grupları Güncelle
        self.label_info_1.setText(lang["info_rec"])
        self.label_info_2.setText(lang["info_live"])
        self.status_group_1.setTitle(lang["status"])
        self.checkBox.setText(lang["usb"])

        # ESP Bilgi Etiketi (varsa)
        if hasattr(self, 'label_esp_path'):
            self.label_esp_path.setText(lang["esp_info"])

        # Arapça için sağdan sola (RTL) desteği
        if "Arabic" in lang_name:
            self.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
        else:
            self.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)

    def setup_shortcuts(self):
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl++"), self).activated.connect(self.toggle_live_control)
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+-"), self).activated.connect(self.toggle_pc_macro_record)

    def check_connection(self):
        if not self.ser or not self.ser.is_open:
            for port in ['/dev/ttyUSB0', '/dev/ttyACM0', '/dev/ttyUSB1']:
                try:
                    self.ser = serial.Serial(port, 115200, timeout=0)
                    self.checkBox.setChecked(True)
                    return
                except: continue
            self.checkBox.setChecked(False)

    def send_command(self, cmd):
        if self.ser and self.ser.is_open:
            try: self.ser.write(f"{cmd}\n".encode())
            except: pass

    def toggle_live_control(self):
        if not self.is_active:
            self.send_command("R:STOP")
            time.sleep(0.05)
            self.is_active = True
            self.overlay_window = ExperimentalOverlay(self)
            self.overlay_window.show()
            threading.Thread(target=self.input_bridge, daemon=True).start()
        else: self.stop_control()

    def toggle_pc_macro_record(self):
        if not self.pc_macro_recording:
            self.send_command("R:STOP")
            time.sleep(0.05)
            self.pc_macro_recording = True
            self.is_active = True
            self.overlay_window = ExperimentalOverlay(self)
            self.overlay_window.show()
            with open(self.local_macro_file, "w") as f: f.write("")
            threading.Thread(target=self.input_bridge, daemon=True).start()
        else: self.stop_control()

    @QtCore.pyqtSlot()
    def stop_control(self):
        self.is_active = False
        self.pc_macro_recording = False
        self.send_command("KALLR")
        if self.overlay_window:
            self.overlay_window.close()
            self.overlay_window = None

    def input_bridge(self):
        """Ham veriyi okuyan ve ESP32'ye hızla gönderen motor."""
        try:
            devices = [InputDevice(path) for path in list_devices()]
            mouse = next((d for d in devices if "mouse" in d.name.lower() and "syna" not in d.name.lower()), None)
            keyboard = next((d for d in devices if "keyboard" in d.name.lower() or "kbd" in d.name.lower()), None)

            if not mouse or not keyboard:
                QtCore.QMetaObject.invokeMethod(self, "stop_control", QtCore.Qt.ConnectionType.QueuedConnection)
                return

            self.acc_x, self.acc_y = 0.0, 0.0
            self.mouse_lock = threading.Lock()

            def send_mouse_batch():
                while self.is_active:
                    with self.mouse_lock:
                        ix, iy = int(self.acc_x), int(self.acc_y)
                        if ix != 0 or iy != 0:
                            cmd = f"A:{ix},{iy}"
                            self.send_command(cmd)
                            if self.pc_macro_recording:
                                try:
                                    with open(self.local_macro_file, "a") as f: f.write(cmd + "\n")
                                except: pass
                            self.acc_x -= ix
                            self.acc_y -= iy
                    time.sleep(0.008) # 125Hz - Daha akıcı gönderim

            def listen_mouse(dev):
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
                try:
                    for event in dev.read_loop():
                        if not self.is_active: break
                        if event.type == ecodes.EV_KEY:
                            if event.code == ecodes.KEY_ESC:
                                self.is_active = False
                                break
                            hid_code = event.code + 8
                            cmd = f"KP:{hid_code}" if event.value in [1, 2] else f"KR:{hid_code}"
                            self.send_command(cmd)
                            if self.pc_macro_recording:
                                with open(self.local_macro_file, "a") as f: f.write(cmd + "\n")
                except: pass

            t_mouse = threading.Thread(target=listen_mouse, args=(mouse,), daemon=True)
            t_batch = threading.Thread(target=send_mouse_batch, daemon=True)
            t_kbd = threading.Thread(target=listen_keyboard, args=(keyboard,), daemon=True)

            t_mouse.start(); t_batch.start(); t_kbd.start()
            t_mouse.join(); t_kbd.join()
            QtCore.QMetaObject.invokeMethod(self, "stop_control", QtCore.Qt.ConnectionType.QueuedConnection)

        except Exception as e:
            print(f"Bridge Hata: {e}")

    def upload_macro_to_esp(self):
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
