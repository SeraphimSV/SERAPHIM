import glob
import ipaddress
import json
import os
import posixpath
import re
import secrets
import shlex
import signal
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import customtkinter as ctk

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

APP_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
CFG_FILE = os.path.join(APP_DIR, "config.json")
DEFAULT_CUSTOM_PC = os.path.join(os.path.expanduser("~"), "SERAPHIM")
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SYS32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
TASKKILL_EXE = os.path.join(SYS32, "taskkill.exe")
IPCONFIG_EXE = os.path.join(SYS32, "ipconfig.exe")
ARP_EXE = os.path.join(SYS32, "arp.exe")
PS_EXE = os.path.join(SYS32, "WindowsPowerShell", "v1.0", "powershell.exe")

def _is_downloads_dir(d):
    dl = os.path.normcase(os.path.join(os.path.expanduser("~"), "Downloads"))
    norm = os.path.normcase(os.path.abspath(d))
    return norm == dl or norm.startswith(dl + os.sep)


def find_tools():
    app_scrcpy = os.path.join(APP_DIR, "scrcpy.exe")
    app_adb = os.path.join(APP_DIR, "adb.exe")
    if not _is_downloads_dir(APP_DIR) and os.path.exists(app_scrcpy) and os.path.exists(app_adb):
        return app_scrcpy, app_adb, APP_DIR
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        pat = os.path.join(local_app, "Microsoft", "WinGet", "Packages", "Genymobile.scrcpy_*", "**", "scrcpy.exe")
        for m in sorted(glob.glob(pat, recursive=True), reverse=True):
            d = os.path.dirname(os.path.abspath(m))
            adb_p = os.path.join(d, "adb.exe")
            if os.path.exists(adb_p):
                return os.path.abspath(m), adb_p, d
    return "", "", ""

SCRCPY_EXE, ADB_EXE, TOOLS_DIR = find_tools()

def find_stream_tools():
    res = {"ffmpeg": "", "mediamtx": ""}
    local_app = os.environ.get("LOCALAPPDATA", "")
    search_dirs = [] if _is_downloads_dir(APP_DIR) else [APP_DIR]
    if local_app:
        wg = os.path.join(local_app, "Microsoft", "WinGet", "Packages")
        search_dirs.extend(sorted(glob.glob(os.path.join(wg, "Gyan.FFmpeg_*", "**"), recursive=True), reverse=True))
        search_dirs.extend(sorted(glob.glob(os.path.join(wg, "bluenviron.mediamtx_*", "**"), recursive=True), reverse=True))
    for d in search_dirs:
        if os.path.isdir(d):
            for tool in ("ffmpeg.exe", "mediamtx.exe"):
                p = os.path.join(d, tool)
                if not res[tool[:-4]] and os.path.exists(p):
                    res[tool[:-4]] = os.path.abspath(p)
    return res["ffmpeg"], res["mediamtx"]

FFMPEG_EXE, MEDIAMTX_EXE = find_stream_tools()
EN_TEXTS = {
        "📋 IP телефона": "📋 Phone IP",
    "🌐 IP шлюза": "🌐 Gateway IP",
    "Автопоиск в локальной сети (без интернета):": "Auto-scan in local network (no internet):",
    "Связать": "Pair",
    "Коннект": "Connect",
    "Запуск экрана по Wi-Fi (после сопряжения):": "Launch screen via Wi-Fi (after pairing):",
    "🛡️ 1080p • 60 FPS • 12M • H.264 (старые)": "🛡️ 1080p • 60 FPS • 12M • H.264 (legacy)",
    "По проводу (USB):": "Wired connection (USB):",
    "🛡️ USB • 1080p • 60 FPS • 16M • H.264 (старые)": "🛡️ USB • 1080p • 60 FPS • 16M • H.264 (legacy)",
    "Точка доступа / Модем телефона (Hotspot):": "Phone Hotspot / Tethering:",
    "🛡️ Hotspot • 1080p • 60 FPS • 12M • H.264 (старые)": "🛡️ Hotspot • 1080p • 60 FPS • 12M • H.264 (legacy)",
    "Камера по проводу (USB):": "Camera via cable (USB):",
    "🛡️ USB • 1080p • 16M • H.264 (старые)": "🛡️ USB • 1080p • 16M • H.264 (legacy)",
    "Камера без провода (Wi-Fi / Hotspot):": "Wireless Camera (Wi-Fi / Hotspot):",
    "🛡️ Wi-Fi • 1080p • 12M • H.264 (старые)": "🛡️ Wi-Fi • 1080p • 12M • H.264 (legacy)",
    "Прямая запись с камеры телефона на диск ПК:": "Direct phone camera recording to PC disk:",
    "🔴 Начать запись": "🔴 Start Recording",
    "⏹ Сохранить запись": "⏹ Save Recording",
    "Поместите файлы в SeraphimDrop1 на смартфоне,\nчтобы скопировать их на ПК в SeraphimDrop2.": "Place files into SeraphimDrop1 on phone\nto copy them to SeraphimDrop2 on PC.",
    "• Смартфон: в корне общей внутренней памяти\n• Компьютер: в корне диска C:\\": "• Phone: root of internal storage\n• PC: root of C:\\ drive",
    "Папка на телефоне (создастся в общей памяти):": "Folder on phone (created in internal storage):",
    "Путь на ПК (например C:\\Users\\Имя\\SERAPHIM — создастся сам):": "PC path (e.g. C:\\Users\\Name\\SERAPHIM — auto-created):",
    "Сохранить": "Save",
    "📥 На ПК": "📥 To PC",
    "📤 На телефон": "📤 To Phone",
    "Источник звука (для экрана и записи камеры):": "Audio source (for screen & camera recording):",
    "Гасить экран телефона при старте (Alt+O)": "Turn off phone screen on start (Alt+O)",
    "Не давать телефону засыпать по USB": "Stay awake while plugged in (USB)",
    "Конфиденциальность (скрытие логов и IP)": "Privacy mode (hide logs and IP)",
    "Поиск сети и IP (для разных версий Windows):": "Network & IP scan (for different Windows versions):",
    "Язык интерфейса (Language):": "Interface Language:",
    "Журнал (Лог):": "Activity Log:",
    "Очистить": "Clear",
    "Копировать": "Copy",
    "0% • Ожидание запуска": "0% • Waiting to start",
    "Ошибка передачи (обрыв связи)": "Transfer failed (connection lost)",
    "⚠️ Используйте Wi-Fi отладку только дома! Подключение в общественных сетях (кафе, ТЦ) небезопасно.": "⚠️ Use Wi-Fi debugging on home networks only! Connecting on public Wi-Fi (cafes, malls) is unsafe.",
    "⚠️ Критическая угроза: после Hotspot порт 5555 открыт! Перезагрузите телефон перед выходом в чужой Wi-Fi.": "⚠️ Critical risk: Port 5555 stays open after Hotspot! Reboot your phone before joining public Wi-Fi.",
    "💡 Чтобы избежать потери записи при разрыве сети, надёжнее открыть вкладку «Камера» и писать через OBS.": "💡 To prevent recording loss on network drops, it's safer to use the \"Camera\" tab and record via OBS.",
    "📁 Важно: для корректной отправки файлов предварительно поместите их в папку и передавайте папкой.": "📁 Important: For proper file transfer, place your files inside a folder first and send the folder.",
    "ЭКРАН И ОКНО": "SCREEN & WINDOW",
    "Полноэкранный режим (на весь монитор и обратно)": "Fullscreen mode (toggle full screen)",
    "Вернуть оригинальный масштаб окна (1:1)": "Reset window to original size (1:1)",
    "Подогнать окно под экран (убрать чёрные полосы)": "Resize window to fit screen (remove black bars)",
    "Повернуть экран влево или вправо на 90°": "Rotate screen left or right by 90°",
    "Повернуть экран на 90° по кругу": "Rotate screen by 90° clockwise",
    "Погасить экран телефона (работает только на ПК)": "Turn phone screen off (mirrors on PC only)",
    "Включить экран телефона обратно": "Turn phone screen back on",
    "НАВИГАЦИЯ ANDROID": "ANDROID NAVIGATION",
    "Alt + H / СКМ": "Alt + H / MMB",
    "Кнопка «Домой» или средняя кнопка мыши": "Home button or Middle Mouse Button",
    "Alt + B / ПКМ": "Alt + B / RMB",
    "Кнопка «Назад» или правая кнопка мыши": "Back button or Right Mouse Button",
    "Меню запущенных приложений (Недавние)": "App switcher (Recent apps)",
    "Кнопка питания (включить / заблокировать)": "Power button (wake / lock screen)",
    "Открыть шторку уведомлений сверху": "Expand notification panel",
    "Панель быстрых настроек (Wi-Fi / фонарик)": "Expand quick settings panel (Wi-Fi / torch)",
    "Показать или скрыть экранную клавиатуру": "Show or hide on-screen keyboard",
    "ЗВУК, БУФЕР И ФАЙЛЫ": "AUDIO, CLIPBOARD & FILES",
    "Прибавить или убавить громкость на телефоне": "Volume Up or Down on phone",
    "Скопировать выделенный текст с телефона в ПК": "Copy selected text from phone to PC",
    "Вставить текст из буфера обмена ПК в телефон": "Paste PC clipboard text to phone",
    "Впечатать текст посимвольно (для паролей)": "Inject text key-by-key (for passwords)",
    "Перетащить файл": "Drag & drop file",
    "Скинуть файл с ПК в Download на телефоне": "Push file from PC to phone's Download folder",
    "Перетащить .apk": "Drag & drop .apk",
    "Мгновенно установить APK на телефон": "Instantly install APK onto phone",
    "Звук системы (Динамики):": "System Audio (Speakers):",
    "Микрофон:": "Microphone:",
    "📶 Wi-Fi • Эконом (8M • 60 FPS)": "📶 Wi-Fi • Eco (8M • 60 FPS)",
    "🚀 Wi-Fi • Макс. качество (16M • 60 FPS)": "🚀 Wi-Fi • Max Quality (16M • 60 FPS)",
    "🔌 Только по проводу (USB • 32M • 60 FPS)": "🔌 Wired Only (USB • 32M • 60 FPS)",
    "⏹ Остановить всё": "⏹ Stop All",
    "⚠️ Запускайте трансляцию экрана ПК только в домашней сети или по USB! В общественных сетях (кафе, ТЦ) используйте только USB.": "⚠️ Stream your PC screen on home networks or via USB only! On public Wi-Fi (cafes, malls), use USB mode only.",
    "💡 Подсказка: звук или микрофон с камеры телефона можно переключить или отключить во вкладке «Опции».": "💡 Tip: You can switch or mute phone camera audio/microphone in the \"Options\" tab.",
}
EN_PLACEHOLDERS = {
    "6-значный код (1-й раз)": "6-digit code (1st time)",
    "IP:Порт спаривания": "Pairing IP:Port",
    "Код (6 цифр)": "Code (6 digits)",
    "IP:Порт (основной)": "Main IP:Port",
    "Например: MyVideos": "Example: MyVideos",
}

EN_SEGMENTS = {
    "Авто": "Auto",
    "Вручную": "Manual",
    "0 • Задн.": "0 • Rear",
    "1 • Перед.": "1 • Front",
    "2 • Ширик": "2 • Wide",
    "3 • Доп.": "3 • Extra",
    "Hotspot (Модем)": "Hotspot",
    "USB Провод": "USB Cable",
    "1080p • H.264 (старые)": "1080p • H.264 (legacy)",
    "Системный": "System",
    "Настраиваемый": "Custom",
    "Звук телефона": "Device audio",
    "Микрофон телефона": "Phone mic",
    "Без звука": "No audio",
    "Классический (cp866)": "Classic (cp866)",
    "Универсальный (Все сети)": "Universal (All nets)",
    "Монитор 1": "Monitor 1",
    "Монитор 2": "Monitor 2",
}

EN_TABS = {
    "🏠 Wi-Fi": "🏠 Wi-Fi",
    "🔌 USB/Modem": "🔌 USB/Modem",
    "📷 Камера": "📷 Camera",
    "🔴 Запись": "🔴 Record",
    "📦 Drop": "📦 Drop",
    "⚙️ Опции": "⚙️ Options",
    "📖 Функции": "📖 Shortcuts",
    "🖥️ ПК → Тел": "🖥️ PC → Phone",
}

class SeraphimApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("SERAPHIM v3.8.0")
        ico = os.path.join(getattr(sys, "_MEIPASS", APP_DIR), "SeraphimAPP.ico")
        if os.path.exists(ico):
            self.iconbitmap(ico)
        self.geometry("600x720")
        self.resizable(True, True)
        self.minsize(580, 690)

        self.cfg = self.load_cfg()
        self.wifi_target = None
        self.is_busy = False
        self.rec_proc = None
        self.rec_file = None
        self._last_open = ("", 0.0)
        self._closing = False
        self._status_state = (False, None, "Wi-Fi")
        self._rec_state = ("idle", "")
        self.cam_id_var = ctk.StringVar(value="0 • Задн.")

        ctk.CTkLabel(
            self, text="SERAPHIM", font=("Segoe UI", 24, "bold"),
            text_color="#38bdf8"
        ).pack(pady=(6, 0))
        ctk.CTkLabel(
            self, text="v3.8.0 • by Seraphim",
            font=("Segoe UI", 11), text_color="gray"
        ).pack(pady=(0, 2))

        self.tabs = ctk.CTkTabview(self, width=575, height=512)
        self.tabs.pack(pady=2)
        t_wifi = self.tabs.add("🏠 Wi-Fi")
        t_usb  = self.tabs.add("🔌 USB/Modem")
        t_cam  = self.tabs.add("📷 Камера")
        t_rec  = self.tabs.add("🔴 Запись")
        t_drop = self.tabs.add("📦 Drop")
        t_opt  = self.tabs.add("⚙️ Опции")
        t_help = self.tabs.add("📖 Функции")
        t_pc = self.tabs.add("🖥️ ПК → Тел")
        self.stream_procs = []; self._stream_lock = threading.Lock(); self._stream_busy = False; self._pc_stream_url = ""
        self.pc_badge = ctk.CTkLabel(t_pc, text="⚪ Стрим ПК остановлен", font=("Segoe UI", 12, "bold"), text_color="#94a3b8", fg_color="#1e293b", corner_radius=8, height=30)
        self.pc_badge.pack(fill="x", padx=10, pady=(4, 6))
        self.mon_var = ctk.StringVar(value="Монитор 1")
        ctk.CTkSegmentedButton(t_pc, values=["Монитор 1", "Монитор 2"], variable=self.mon_var, height=28).pack(fill="x", padx=10, pady=(0, 6))
        aud_box = ctk.CTkFrame(t_pc, fg_color="#1e293b", corner_radius=8)
        aud_box.pack(fill="x", padx=10, pady=(0, 6))
        ctk.CTkLabel(aud_box, text="Звук системы (Динамики):", font=("Segoe UI", 11), text_color="#cbd5e1").pack(anchor="w", padx=10, pady=(6, 1))
        self.sys_aud_cb = ctk.CTkComboBox(aud_box, values=["Без звука системы"], height=28, state="readonly")
        self.sys_aud_cb.pack(fill="x", padx=10, pady=(0, 4))
        ctk.CTkLabel(aud_box, text="Микрофон:", font=("Segoe UI", 11), text_color="#cbd5e1").pack(anchor="w", padx=10, pady=(2, 1))
        self.mic_aud_cb = ctk.CTkComboBox(aud_box, values=["Без микрофона"], height=28, state="readonly")
        self.mic_aud_cb.pack(fill="x", padx=10, pady=(0, 8))
        self.btn(t_pc, "📶 Wi-Fi • Эконом (8M • 60 FPS)", lambda: self.start_pc_stream("wifi", "8M"), "#0284c7")
        self.btn(t_pc, "🚀 Wi-Fi • Макс. качество (16M • 60 FPS)", lambda: self.start_pc_stream("wifi", "16M"), "#4f46e5")
        self.btn(t_pc, "🔌 Только по проводу (USB • 32M • 60 FPS)", lambda: self.start_pc_stream("usb", "32M"), "#059669")
        ctk.CTkButton(t_pc, text="⏹ Остановить всё", height=36, font=("Segoe UI", 13, "bold"), fg_color="#dc2626", hover_color="#b91c1c", command=self.stop_pc_stream).pack(fill="x", padx=10, pady=(8, 6))
        pc_tip = ctk.CTkFrame(t_pc, fg_color="#451a03", corner_radius=8)
        pc_tip.pack(fill="x", padx=10, pady=(6, 4))
        ctk.CTkLabel(pc_tip, text="⚠️ Запускайте трансляцию экрана ПК только в домашней сети или по USB! В общественных сетях (кафе, ТЦ) используйте только USB.", font=("Segoe UI", 12, "bold"), text_color="#fbbf24", wraplength=510, justify="left").pack(padx=12, pady=9)
        self.after(600, self._load_audio_devices)

        # --- ВКЛАДКА 1: WI-FI ---
        self.status_badge = ctk.CTkLabel(
            t_wifi, text="⚪ Статус: Не подключено по Wi-Fi",
            font=("Segoe UI", 12, "bold"), text_color="#94a3b8",
            fg_color="#1e293b", corner_radius=8, height=30
        )
        self.status_badge.pack(fill="x", padx=10, pady=(4, 4))

        ip_bar = ctk.CTkFrame(t_wifi, fg_color="transparent")
        ip_bar.pack(fill="x", padx=10, pady=(0, 4))
        ctk.CTkButton(
            ip_bar, text="📋 IP телефона", height=24, font=("Segoe UI", 11, "bold"),
            fg_color="#1e293b", hover_color="#334155", text_color="#38bdf8",
            command=self.copy_phone_ip
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkButton(
            ip_bar, text="🌐 IP шлюза", height=24, font=("Segoe UI", 11, "bold"),
            fg_color="#1e293b", hover_color="#334155", text_color="#38bdf8",
            command=self.copy_gateway_ip
        ).pack(side="right", fill="x", expand=True, padx=(4, 0))

        self.mode_var = ctk.StringVar(value="Авто")
        ctk.CTkSegmentedButton(
            t_wifi, values=["Авто", "Вручную"],
            variable=self.mode_var, command=self.switch_wifi_mode,
            height=30
        ).pack(fill="x", padx=10, pady=(0, 6))

        self.conn_box = ctk.CTkFrame(t_wifi, fg_color="#1e293b", corner_radius=8)
        self.conn_box.pack(fill="x", padx=10, pady=(0, 8))

        self.f_auto = ctk.CTkFrame(self.conn_box, fg_color="transparent")
        ctk.CTkLabel(
            self.f_auto,
            text="Автопоиск в локальной сети (без интернета):",
            font=("Segoe UI", 11), text_color="#cbd5e1"
        ).pack(anchor="w", padx=10, pady=(6, 2))
        r_a1 = ctk.CTkFrame(self.f_auto, fg_color="transparent")
        r_a1.pack(fill="x", padx=10, pady=(2, 8))
        self.auto_code = ctk.CTkEntry(
            r_a1, placeholder_text="6-значный код (1-й раз)",
            width=225, height=32
        )
        self.auto_code.pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            r_a1, text="Связать", width=90, height=32,
            fg_color="#059669", hover_color="#047857",
            command=self.auto_pair
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            r_a1, text="Коннект", width=90, height=32,
            fg_color="#0284c7", hover_color="#0369a1",
            command=self.auto_connect
        ).pack(side="right")

        self.f_man = ctk.CTkFrame(self.conn_box, fg_color="transparent")
        r_m1 = ctk.CTkFrame(self.f_man, fg_color="transparent")
        r_m1.pack(fill="x", padx=10, pady=(8, 4))
        self.man_pair_addr = ctk.CTkEntry(
            r_m1, placeholder_text="IP:Порт спаривания",
            width=185, height=30
        )
        self.man_pair_addr.pack(side="left", padx=(0, 6))
        self.man_pair_code = ctk.CTkEntry(
            r_m1, placeholder_text="Код (6 цифр)", width=105, height=30
        )
        self.man_pair_code.pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            r_m1, text="1. Pair", width=95, height=30,
            fg_color="#059669", hover_color="#047857",
            command=self.manual_pair
        ).pack(side="right")

        r_m2 = ctk.CTkFrame(self.f_man, fg_color="transparent")
        r_m2.pack(fill="x", padx=10, pady=(2, 8))
        self.man_conn_addr = ctk.CTkEntry(
            r_m2, placeholder_text="IP:Порт (основной)",
            width=270, height=30
        )
        self.man_conn_addr.pack(side="left", padx=(0, 6))
        if self.cfg.get("last_ip"):
            lip = self.cfg["last_ip"]
            prefix = f"[{lip}]:" if ":" in lip else f"{lip}:"
            self.man_pair_addr.insert(0, prefix)
            self.man_conn_addr.insert(0, prefix)
        ctk.CTkButton(
            r_m2, text="↻", width=32, height=30,
            fg_color="#334155", hover_color="#475569",
            command=self.reset_adb
        ).pack(side="right", padx=(4, 0))
        ctk.CTkButton(
            r_m2, text="2. Connect", width=88, height=30,
            fg_color="#0284c7", hover_color="#0369a1",
            command=self.manual_connect
        ).pack(side="right")
        self.f_auto.pack(fill="x")

        ctk.CTkLabel(
            t_wifi, text="Запуск экрана по Wi-Fi (после сопряжения):",
            font=("Segoe UI", 12, "bold"), text_color="#94a3b8"
        ).pack(anchor="w", padx=10, pady=(2, 4))
        self.btn(t_wifi, "🚀 120 FPS • 32M • H.265",
                 lambda: self.run_screen("wifi", "32M", "120", "h265"),
                 "#4f46e5")
        self.btn(t_wifi, "📶 60 FPS • 16M • H.265",
                 lambda: self.run_screen("wifi", "16M", "60", "h265"),
                 "#4f46e5")
        self.btn(t_wifi, "🛡️ 1080p • 60 FPS • 12M • H.264 (старые)",
                 lambda: self.run_screen("wifi", "12M", "60", "h264", True),
                 "#334155")

        w_warn = ctk.CTkFrame(t_wifi, fg_color="#451a03", corner_radius=8)
        w_warn.pack(fill="x", padx=10, pady=(12, 4))
        ctk.CTkLabel(
            w_warn,
            text="⚠️ Используйте Wi-Fi отладку только дома! Подключение в общественных сетях (кафе, ТЦ) небезопасно.",
            font=("Segoe UI", 14, "bold"), text_color="#fbbf24",
            wraplength=425, justify="left"
        ).pack(padx=12, pady=12)


        # --- ВКЛАДКА 2: USB / MODEM ---
        ctk.CTkLabel(
            t_usb, text="По проводу (USB):",
            font=("Segoe UI", 12, "bold"), text_color="#94a3b8"
        ).pack(anchor="w", padx=10, pady=(4, 2))
        self.btn(t_usb, "⚡ USB • 120 FPS • 64M • H.265",
                 lambda: self.run_screen("usb", "64M", "120", "h265"))
        self.btn(t_usb, "🔌 USB • 60 FPS • 32M • H.265",
                 lambda: self.run_screen("usb", "32M", "60", "h265"))
        self.btn(t_usb, "🛡️ USB • 1080p • 60 FPS • 16M • H.264 (старые)",
                 lambda: self.run_screen("usb", "16M", "60", "h264", True),
                 "#334155")

        ctk.CTkLabel(
            t_usb, text="Точка доступа / Модем телефона (Hotspot):",
            font=("Segoe UI", 12, "bold"), text_color="#94a3b8"
        ).pack(anchor="w", padx=10, pady=(10, 2))
        self.btn(t_usb, "📡 Hotspot • 120 FPS • 20M • H.265",
                 lambda: self.hotspot("20M", "120", "h265"), "#0284c7")
        self.btn(t_usb, "📡 Hotspot • 60 FPS • 12M • H.265",
                 lambda: self.hotspot("12M", "60", "h265"), "#0284c7")
        self.btn(t_usb, "🛡️ Hotspot • 1080p • 60 FPS • 12M • H.264 (старые)",
                 lambda: self.hotspot("12M", "60", "h264", True),
                 "#334155")

        hs_warn = ctk.CTkFrame(t_usb, fg_color="#451a03", corner_radius=8)
        hs_warn.pack(fill="x", padx=10, pady=(14, 4))
        ctk.CTkLabel(
            hs_warn,
            text="⚠️ Критическая угроза: после Hotspot порт 5555 открыт! Перезагрузите телефон перед выходом в чужой Wi-Fi.",
            font=("Segoe UI", 14, "bold"), text_color="#fbbf24",
            wraplength=425, justify="left"
        ).pack(padx=12, pady=12)

        # --- ВКЛАДКА 3: КАМЕРА ---
        ctk.CTkSegmentedButton(
            t_cam, values=["0 • Задн.", "1 • Перед.", "2 • Ширик", "3 • Доп."],
            variable=self.cam_id_var, height=28
        ).pack(fill="x", padx=10, pady=(4, 4))

        ctk.CTkLabel(
            t_cam, text="Камера по проводу (USB):",
            font=("Segoe UI", 12, "bold"), text_color="#94a3b8"
        ).pack(anchor="w", padx=10, pady=(4, 2))
        self.btn(t_cam, "🎥 USB • 4K • 48M • H.265",
                 lambda: self.run_cam("usb", "3840x2160", "48M", "h265"))
        self.btn(t_cam, "🎥 USB • 1080p • 32M • H.265",
                 lambda: self.run_cam("usb", "1920x1080", "32M", "h265"))
        self.btn(t_cam, "🛡️ USB • 1080p • 16M • H.264 (старые)",
                 lambda: self.run_cam("usb", "1920x1080", "16M", "h264"), "#334155")

        ctk.CTkLabel(
            t_cam, text="Камера без провода (Wi-Fi / Hotspot):",
            font=("Segoe UI", 12, "bold"), text_color="#94a3b8"
        ).pack(anchor="w", padx=10, pady=(10, 2))
        self.btn(t_cam, "📡 Wi-Fi • 4K • 24M • H.265",
                 lambda: self.run_cam("wifi", "3840x2160", "24M", "h265"), "#0284c7")
        self.btn(t_cam, "📡 Wi-Fi • 1080p • 12M • H.265",
                 lambda: self.run_cam("wifi", "1920x1080", "12M", "h265"), "#0284c7")
        self.btn(t_cam, "🛡️ Wi-Fi • 1080p • 12M • H.264 (старые)",
                 lambda: self.run_cam("wifi", "1920x1080", "12M", "h264"), "#334155")
        cam_tip = ctk.CTkFrame(t_cam, fg_color="#0c4a6e", corner_radius=8)
        cam_tip.pack(fill="x", padx=10, pady=(10, 4))
        ctk.CTkLabel(
            cam_tip,
            text="💡 Подсказка: звук или микрофон с камеры телефона можно переключить или отключить во вкладке «Опции».",
            font=("Segoe UI", 12, "bold"), text_color="#7dd3fc",
            wraplength=510, justify="left"
        ).pack(padx=12, pady=9)

        # --- ВКЛАДКА 4: ЗАПИСЬ НА ПК ---
        self.rec_badge = ctk.CTkLabel(
            t_rec, text="⚪ Запись остановлена",
            font=("Segoe UI", 12, "bold"), text_color="#94a3b8",
            fg_color="#1e293b", corner_radius=8, height=32
        )
        self.rec_badge.pack(fill="x", padx=10, pady=(4, 8))

        ctk.CTkLabel(
            t_rec, text="Прямая запись с камеры телефона на диск ПК:",
            font=("Segoe UI", 12, "bold"), text_color="#38bdf8"
        ).pack(anchor="w", padx=10, pady=(0, 6))

        self.rec_conn_var = ctk.StringVar(value="Wi-Fi")
        ctk.CTkSegmentedButton(
            t_rec, values=["Wi-Fi", "Hotspot (Модем)", "USB Провод"],
            variable=self.rec_conn_var, height=30
        ).pack(fill="x", padx=10, pady=(0, 6))

        self.rec_qual_var = ctk.StringVar(value="4K • H.265")
        ctk.CTkSegmentedButton(
            t_rec,
            values=["4K • H.265", "1080p • H.265", "1080p • H.264 (старые)"],
            variable=self.rec_qual_var, height=30
        ).pack(fill="x", padx=10, pady=(0, 8))

        self.drop_mode_var = ctk.StringVar(
            value=self.cfg.get("drop_mode", "Системный")
        )
        ctk.CTkSegmentedButton(
            t_rec, values=["Системный", "Настраиваемый"],
            variable=self.drop_mode_var, command=self.sync_drop_mode,
            height=28
        ).pack(fill="x", padx=10, pady=(0, 4))

        self.rec_path_lbl = ctk.CTkLabel(
            t_rec, text="", font=("Consolas", 10), text_color="#38bdf8"
        )
        self.rec_path_lbl.pack(pady=(0, 4))

        ctk.CTkSegmentedButton(
            t_rec, values=["0 • Задн.", "1 • Перед.", "2 • Ширик", "3 • Доп."],
            variable=self.cam_id_var, height=26
        ).pack(fill="x", padx=10, pady=(0, 6))

        r_rec_btn = ctk.CTkFrame(t_rec, fg_color="transparent")
        r_rec_btn.pack(fill="x", padx=10, pady=(2, 4))
        ctk.CTkButton(
            r_rec_btn, text="🔴 Начать запись", width=215, height=44,
            font=("Segoe UI", 14, "bold"), fg_color="#dc2626",
            hover_color="#b91c1c", command=self.start_record
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            r_rec_btn, text="⏹ Сохранить запись", width=215, height=44,
            font=("Segoe UI", 14, "bold"), fg_color="#059669",
            hover_color="#047857", command=self.stop_record
        ).pack(side="right")

        rec_tip = ctk.CTkFrame(t_rec, fg_color="#0c4a6e", corner_radius=8)
        rec_tip.pack(fill="x", padx=10, pady=(12, 4))
        ctk.CTkLabel(
            rec_tip,
            text="💡 Чтобы избежать потери записи при разрыве сети, надёжнее открыть вкладку «Камера» и писать через OBS.",
            font=("Segoe UI", 14, "bold"), text_color="#7dd3fc",
            wraplength=425, justify="left"
        ).pack(padx=12, pady=12)

        # --- ВКЛАДКА 5: SERAPHIM DROP ---
        ctk.CTkSegmentedButton(
            t_drop, values=["Системный", "Настраиваемый"],
            variable=self.drop_mode_var, command=self.sync_drop_mode,
            height=30
        ).pack(fill="x", padx=12, pady=(6, 8))

        self.drop_cfg_box = ctk.CTkFrame(t_drop, fg_color="#1e293b", corner_radius=8)
        self.drop_cfg_box.pack(fill="x", padx=12, pady=(0, 8))

        self.f_drop_sys = ctk.CTkFrame(self.drop_cfg_box, fg_color="transparent")
        ctk.CTkLabel(
            self.f_drop_sys,
            text="Поместите файлы в SeraphimDrop1 на смартфоне,\n"
                 "чтобы скопировать их на ПК в SeraphimDrop2.",
            font=("Segoe UI", 11), text_color="#f8fafc",
            justify="center", wraplength=400
        ).pack(padx=10, pady=(8, 4))
        ctk.CTkLabel(
            self.f_drop_sys,
            text="• Смартфон: в корне общей внутренней памяти\n"
                 "• Компьютер: в корне диска C:\\",
            font=("Segoe UI", 10), text_color="#94a3b8", justify="left"
        ).pack(anchor="w", padx=16, pady=(0, 8))

        self.f_drop_cus = ctk.CTkFrame(self.drop_cfg_box, fg_color="transparent")
        ctk.CTkLabel(
            self.f_drop_cus,
            text="Папка на телефоне (создастся в общей памяти):",
            font=("Segoe UI", 10), text_color="#94a3b8"
        ).pack(anchor="w", padx=10, pady=(6, 1))
        self.cus_mob_in = ctk.CTkEntry(
            self.f_drop_cus, placeholder_text="Например: MyVideos", height=28
        )
        self.cus_mob_in.pack(fill="x", padx=10, pady=(0, 4))
        self.cus_mob_in.insert(0, self.cfg.get("cus_mob", "SeraphimCustom"))

        ctk.CTkLabel(
            self.f_drop_cus,
            text="Путь на ПК (например C:\\Users\\Имя\\SERAPHIM — создастся сам):",
            font=("Segoe UI", 10), text_color="#94a3b8"
        ).pack(anchor="w", padx=10, pady=(2, 1))
        r_dc = ctk.CTkFrame(self.f_drop_cus, fg_color="transparent")
        r_dc.pack(fill="x", padx=10, pady=(0, 8))
        self.cus_pc_in = ctk.CTkEntry(
            r_dc, placeholder_text="D:\\SeraphimBackup",
            width=255, height=28
        )
        self.cus_pc_in.pack(side="left", padx=(0, 6))
        self.cus_pc_in.insert(0, self.cfg.get("cus_pc", DEFAULT_CUSTOM_PC))

        ctk.CTkButton(
            r_dc, text="📁", width=36, height=28,
            fg_color="#334155", hover_color="#475569",
            command=self.browse_pc_dir
        ).pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            r_dc, text="Сохранить", width=85, height=28,
            fg_color="#0284c7", hover_color="#0369a1",
            command=self.save_custom_drop
        ).pack(side="right")

        r_dr_btn = ctk.CTkFrame(t_drop, fg_color="transparent")
        r_dr_btn.pack(fill="x", padx=12, pady=(4, 10))
        ctk.CTkButton(
            r_dr_btn, text="📥 На ПК", width=205, height=46,
            font=("Segoe UI", 16, "bold"), corner_radius=10,
            fg_color="#059669", hover_color="#047857",
            command=lambda: self.run_drop("pull")
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            r_dr_btn, text="📤 На телефон", width=205, height=46,
            font=("Segoe UI", 16, "bold"), corner_radius=10,
            fg_color="#0284c7", hover_color="#0369a1",
            command=lambda: self.run_drop("push")
        ).pack(side="right")

        self.drop_bar = ctk.CTkProgressBar(t_drop, width=400, height=12)
        self.drop_bar.set(0)
        self.drop_bar.pack(pady=(2, 4))
        self.drop_stat = ctk.CTkLabel(
            t_drop, text="0% • Ожидание запуска",
            font=("Consolas", 11), text_color="#94a3b8"
        )
        self.drop_stat.pack()

        drop_tip = ctk.CTkFrame(t_drop, fg_color="#0c4a6e", corner_radius=8)
        drop_tip.pack(fill="x", padx=12, pady=(14, 4))
        ctk.CTkLabel(
            drop_tip,
            text="📁 Важно: для корректной отправки файлов предварительно поместите их в папку и передавайте папкой.",
            font=("Segoe UI", 14, "bold"), text_color="#7dd3fc",
            wraplength=425, justify="left"
        ).pack(padx=12, pady=12)

        # --- ВКЛАДКА 6: ОПЦИИ ---
        scroll_opt = ctk.CTkScrollableFrame(
            t_opt, width=445, height=435, fg_color="transparent"
        )
        scroll_opt.pack(fill="both", expand=True, padx=2, pady=2)

        ctk.CTkLabel(
            scroll_opt, text="Источник звука (для экрана и записи камеры):",
            font=("Segoe UI", 12, "bold"), text_color="#38bdf8"
        ).pack(anchor="w", padx=10, pady=(4, 4))
        self.audio_var = ctk.StringVar(
            value=self.cfg.get("audio_mode", "Звук телефона")
        )
        ctk.CTkSegmentedButton(
            scroll_opt,
            values=["Звук телефона", "Микрофон телефона", "Без звука"],
            variable=self.audio_var, command=lambda _: self.save_opts(), height=30
        ).pack(fill="x", padx=10, pady=(0, 10))

        opt_box = ctk.CTkFrame(scroll_opt, fg_color="#1e293b", corner_radius=8)
        opt_box.pack(fill="x", padx=10, pady=(0, 10))
        self.turn_off_var = ctk.BooleanVar(
            value=self.cfg.get("turn_off", False)
        )
        ctk.CTkSwitch(
            opt_box, text="Гасить экран телефона при старте (Alt+O)",
            variable=self.turn_off_var, command=self.save_opts,
            font=("Segoe UI", 12)
        ).pack(anchor="w", padx=14, pady=(10, 6))
        self.stay_awake_var = ctk.BooleanVar(
            value=self.cfg.get("stay_awake", True)
        )
        ctk.CTkSwitch(
            opt_box, text="Не давать телефону засыпать по USB",
            variable=self.stay_awake_var, command=self.save_opts,
            font=("Segoe UI", 12)
        ).pack(anchor="w", padx=14, pady=(4, 6))

        self.privacy_var = ctk.BooleanVar(
            value=self.cfg.get("privacy_mode", True)
        )
        ctk.CTkSwitch(
            opt_box, text="Конфиденциальность (скрытие логов и IP)",
            variable=self.privacy_var, command=self.toggle_privacy,
            font=("Segoe UI", 12)
        ).pack(anchor="w", padx=14, pady=(4, 10))

        ctk.CTkLabel(
            scroll_opt, text="Поиск сети и IP (для разных версий Windows):",
            font=("Segoe UI", 12, "bold"), text_color="#38bdf8"
        ).pack(anchor="w", padx=10, pady=(2, 4))
        self.net_mode_var = ctk.StringVar(
            value=self.cfg.get("net_mode", "Классический (cp866)")
        )
        ctk.CTkSegmentedButton(
            scroll_opt,
            values=["Классический (cp866)", "Универсальный (Все сети)"],
            variable=self.net_mode_var, command=lambda _: self.save_opts(),
            height=30
        ).pack(fill="x", padx=10, pady=(0, 10))

        ctk.CTkLabel(
            scroll_opt, text="Язык интерфейса (Language):",
            font=("Segoe UI", 12, "bold"), text_color="#38bdf8"
        ).pack(anchor="w", padx=10, pady=(2, 4))
        self.lang_var = ctk.StringVar(
            value=self.cfg.get("lang", "Русский")
        )
        ctk.CTkSegmentedButton(
            scroll_opt,
            values=["Русский", "English"],
            variable=self.lang_var, command=self.switch_language,
            height=30
        ).pack(fill="x", padx=10, pady=(0, 8))

        # --- ВКЛАДКА 7: ФУНКЦИИ ---
        scroll_h = ctk.CTkScrollableFrame(
            t_help, width=435, height=435, fg_color="transparent"
        )
        scroll_h.pack(fill="both", expand=True, padx=4, pady=4)
        shortcuts = [
            ("ЭКРАН И ОКНО", None),
            ("Alt + F", "Полноэкранный режим (на весь монитор и обратно)"),
            ("Alt + G", "Вернуть оригинальный масштаб окна (1:1)"),
            ("Alt + W", "Подогнать окно под экран (убрать чёрные полосы)"),
            ("Alt + ← / →", "Повернуть экран влево или вправо на 90°"),
            ("Alt + R", "Повернуть экран на 90° по кругу"),
            ("Alt + O", "Погасить экран телефона (работает только на ПК)"),
            ("Alt + Shift + O", "Включить экран телефона обратно"),
            ("НАВИГАЦИЯ ANDROID", None),
            ("Alt + H / СКМ", "Кнопка «Домой» или средняя кнопка мыши"),
            ("Alt + B / ПКМ", "Кнопка «Назад» или правая кнопка мыши"),
            ("Alt + S", "Меню запущенных приложений (Недавние)"),
            ("Alt + P", "Кнопка питания (включить / заблокировать)"),
            ("Alt + N", "Открыть шторку уведомлений сверху"),
            ("Alt + Shift + N", "Панель быстрых настроек (Wi-Fi / фонарик)"),
            ("Alt + K", "Показать или скрыть экранную клавиатуру"),
            ("ЗВУК, БУФЕР И ФАЙЛЫ", None),
            ("Alt + ↑ / ↓", "Прибавить или убавить громкость на телефоне"),
            ("Alt + C", "Скопировать выделенный текст с телефона в ПК"),
            ("Alt + V", "Вставить текст из буфера обмена ПК в телефон"),
            ("Alt + Shift + V", "Впечатать текст посимвольно (для паролей)"),
            ("Перетащить файл", "Скинуть файл с ПК в Download на телефоне"),
            ("Перетащить .apk", "Мгновенно установить APK на телефон"),
        ]

        for key, desc in shortcuts:
            if desc is None:
                ctk.CTkLabel(
                    scroll_h, text=key, font=("Segoe UI", 11, "bold"),
                    text_color="#38bdf8"
                ).pack(anchor="w", padx=6, pady=(8, 2))
            else:
                row = ctk.CTkFrame(scroll_h, fg_color="#1e293b", corner_radius=6)
                row.pack(fill="x", padx=4, pady=2)
                ctk.CTkLabel(
                    row, text=key, width=115,
                    font=("Consolas", 11, "bold"), text_color="#4ade80"
                ).pack(side="left", padx=8, pady=5)
                ctk.CTkLabel(
                    row, text=desc, font=("Segoe UI", 11),
                    text_color="#e2e8f0", anchor="w", justify="left",
                    wraplength=285
                ).pack(side="left", padx=4, pady=5)

        # --- ЖУРНАЛ (ЛОГ) И ШТОРКА КОНФИДЕНЦИАЛЬНОСТИ ---
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(2, 2))
        ctk.CTkLabel(
            top, text="Журнал (Лог):",
            font=("Segoe UI", 11, "bold"), text_color="#94a3b8"
        ).pack(side="left")
        ctk.CTkButton(
            top, text="Очистить", width=65, height=20, fg_color="#334155",
            command=lambda: self.log_box.delete("1.0", "end")
        ).pack(side="right")
        ctk.CTkButton(
            top, text="Копировать", width=75, height=20, fg_color="#0284c7",
            hover_color="#0369a1", command=self.copy_log
        ).pack(side="right", padx=(0, 6))

        self.log_wrap = ctk.CTkFrame(self, width=475, height=126, fg_color="transparent")
        self.log_wrap.pack(pady=(2, 6))
        self.log_wrap.pack_propagate(False)

        self.log_box = ctk.CTkTextbox(
            self.log_wrap, width=475, height=126,
            font=("Consolas", 11), fg_color="#0f172a"
        )
        self.log_box.pack(fill="both", expand=True)

        self.privacy_cover = ctk.CTkFrame(
            self.log_wrap, fg_color="#0c4a6e", corner_radius=8,
            border_width=2, border_color="#0284c7"
        )
        self.privacy_lbl = ctk.CTkLabel(
            self.privacy_cover,
            text="🔒 Конфиденциальность: экран скрыт. Не копируйте и не передавайте логи посторонним!", font=("Segoe UI", 12, "bold"), text_color="#e0f2fe", wraplength=440, justify="center"
        )
        self.privacy_lbl.place(relx=0.5, rely=0.5, anchor="center")
        self._build_en_overlays()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        for ev in ("<KeyRelease>", "<FocusOut>", "<<Paste>>"):
            self.cus_pc_in.bind(
                ev,
                lambda _: self.after(10, self._update_rec_path_label)
            )
        self.sync_drop_mode(self.drop_mode_var.get())
        self.apply_privacy_ui()
        self.apply_language_ui()
        self.log(f"Готов к работе. Инструменты: {TOOLS_DIR or 'не найдены (установите WinGet или Full-версию)'}")
        self.after(400, self.check_existing_wifi)

    def _build_en_overlays(self):
        self._en_widgets = []
        def walk(w):
            for ch in w.winfo_children():
                if ch not in (self.privacy_cover, self.privacy_lbl, self.status_badge, self.rec_badge, self.rec_path_lbl, self.drop_stat) and isinstance(ch, (ctk.CTkLabel, ctk.CTkButton)) and ch.cget("text") in EN_TEXTS:
                    self._en_widgets.append((ch, ch.cget("text"), EN_TEXTS[ch.cget("text")]))
                walk(ch)
        walk(self)

    def _is_en(self):
        return self.lang_var.get() == "English"

    def switch_language(self, _=None):
        self.cfg["lang"] = self.lang_var.get()
        self.save_cfg()
        self.apply_language_ui()

    def apply_language_ui(self):
        is_en = self._is_en()
        for w, ru_txt, en_txt in getattr(self, "_en_widgets", []):
            w.configure(text=en_txt if is_en else ru_txt)

        def walk_w(w):
            for ch in w.winfo_children():
                if isinstance(ch, ctk.CTkEntry):
                    cur_ph = ch.cget("placeholder_text") or ""
                    if is_en and cur_ph in EN_PLACEHOLDERS:
                        ch.configure(placeholder_text=EN_PLACEHOLDERS[cur_ph])
                    elif not is_en:
                        for ru_p, en_p in EN_PLACEHOLDERS.items():
                            if cur_ph == en_p:
                                ch.configure(placeholder_text=ru_p)
                elif isinstance(ch, ctk.CTkSwitch):
                    cur_t = ch.cget("text")
                    if is_en and cur_t in EN_TEXTS:
                        ch.configure(text=EN_TEXTS[cur_t])
                    elif not is_en:
                        for ru_t, en_t in EN_TEXTS.items():
                            if cur_t == en_t:
                                ch.configure(text=ru_t)
                elif isinstance(ch, ctk.CTkSegmentedButton):
                    for ru_s, en_s in EN_SEGMENTS.items():
                        b = ch._buttons_dict.get(ru_s)
                        if b:
                            b.configure(text=en_s if is_en else ru_s)
                walk_w(ch)
        walk_w(self)

        rev_tabs = {v: k for k, v in EN_TABS.items()}
        for ru_tab, en_tab in EN_TABS.items():
            btn = self.tabs._segmented_button._buttons_dict.get(ru_tab)
            if btn:
                lbl = en_tab if is_en else ru_tab
                btn.configure(text=lbl, command=lambda k=ru_tab: self.tabs.set(k))

        self._update_rec_path_label()
        self._refresh_status_badge()
        if hasattr(self, "_refresh_pc_badge"): self._refresh_pc_badge()
        self._refresh_rec_badge()
        self.apply_privacy_ui()

    def toggle_privacy(self):
        self.cfg["privacy_mode"] = self.privacy_var.get()
        self.save_cfg()
        self.apply_privacy_ui()

    def apply_privacy_ui(self):
        priv = self.privacy_var.get()
        is_en = self._is_en()
        if priv:
            self.privacy_lbl.configure(
                text="🔒 Privacy mode: screen hidden. Do not copy or share logs with others!" if is_en
                else "🔒 Конфиденциальность: экран скрыт. Не копируйте и не передавайте логи посторонним!"
            )
            self.privacy_cover.place(x=0, y=0, relwidth=1, relheight=1)
            self.privacy_cover.lift()
            self.man_pair_addr.configure(show="•")
            self.man_conn_addr.configure(show="•")
        else:
            self.privacy_cover.place_forget()
            self.man_pair_addr.configure(show="")
            self.man_conn_addr.configure(show="")
        self._refresh_status_badge()
        if hasattr(self, "_refresh_pc_badge"): self._refresh_pc_badge()

    def _update_rec_path_label(self):
        _, pc_dir = self._get_active_dirs()
        prefix = "Save folder" if self._is_en() else "Папка сохранения"
        self.rec_path_lbl.configure(text=f"{prefix}: {pc_dir}")

    def _on_close(self):
        self._closing = True
        self._stop_pc_procs()
        if self.rec_proc and self.rec_proc.poll() is None:
            try:
                self.rec_proc.send_signal(signal.CTRL_BREAK_EVENT)
                self.rec_proc.wait(timeout=3)
            except Exception:
                try:
                    self.rec_proc.terminate()
                except Exception:
                    pass
        self.destroy()

    def _get_cam_id(self):
        v = self.cam_id_var.get()
        return v[0] if v and v[0] in "0123" else "0"

    def _cam_base(self, title="SERAPHIM CAM"):
        base = [
            "--video-source=camera",
            f"--camera-id={self._get_cam_id()}",
            "--camera-fps=30",
            f"--window-title={title}",
        ]
        aud = self.audio_var.get()
        if aud == "Микрофон телефона":
            base.append("--audio-source=mic")
        elif aud == "Без звука":
            base.append("--no-audio")
        return base

    def run_cam(self, mode, size, br, codec):
        if mode == "usb":
            dev_args = ["-d"]
        else:
            if not self.wifi_target:
                return self.log("[Ошибка] Сначала подключите Wi-Fi!")
            dev_args = ["-s", self.wifi_target]

        args = dev_args + [
            f"--camera-size={size}",
            f"--video-bit-rate={br}",
            f"--video-codec={codec}",
        ] + self._cam_base()
        threading.Thread(
            target=self._exec, args=([SCRCPY_EXE] + args,), daemon=True
        ).start()

    def _sanitize_mob_sub(self, raw):
        norm = posixpath.normpath("/" + (raw or "").strip().replace("\\", "/")).lstrip("/")
        if not norm or norm == "." or any(p in ("", ".", "..") or p.startswith("-") for p in norm.split("/")):
            return "SeraphimCustom"
        return norm

    def _is_safe_pc_dir(self, pc_path):
        norm = os.path.normcase(os.path.realpath(pc_path))
        if os.path.dirname(norm) == norm:
            return False
        home = os.path.expanduser("~")
        profile_roots = [os.path.join(home, d) for d in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music", "OneDrive")]
        exact_blocked = [
            os.path.normcase(home),
            os.path.normcase(os.path.dirname(home)),
            os.path.normcase(os.path.realpath(APP_DIR)),
        ] + [os.path.normcase(p) for p in profile_roots]
        if norm in exact_blocked:
            return False
        tree_blocked = [
            os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows")),
            os.path.normcase(os.environ.get("ProgramFiles", r"C:\Program Files")),
            os.path.normcase(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
            os.path.normcase(os.environ.get("ProgramData", r"C:\ProgramData")),
            os.path.normcase(os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))),
            os.path.normcase(os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))),
            os.path.normcase(os.path.join(home, ".ssh")),
            os.path.normcase(os.environ.get("USERPROFILE", home) + r"\.gnupg"),
            os.path.normcase(os.path.join(home, ".aws")),
        ]
        return not any(norm == b or norm.startswith(b + os.sep) for b in tree_blocked)

    def _get_active_dirs(self):
        if self.drop_mode_var.get() == "Настраиваемый":
            m_sub = self._sanitize_mob_sub(self.cus_mob_in.get())
            pc = os.path.abspath(self.cus_pc_in.get().strip() or DEFAULT_CUSTOM_PC)
            if not self._is_safe_pc_dir(pc):
                pc = DEFAULT_CUSTOM_PC
            if self.cfg.get("cus_mob") != m_sub or self.cfg.get("cus_pc") != pc:
                self.cfg["cus_mob"] = m_sub
                self.cfg["cus_pc"] = pc
                self.cfg["drop_mode"] = "Настраиваемый"
                self.save_cfg()
            return f"/sdcard/{m_sub}", pc
        return "/sdcard/SeraphimDrop1", r"C:\SeraphimDrop2"
    def sync_drop_mode(self, val):
        self.f_drop_sys.pack_forget()
        self.f_drop_cus.pack_forget()
        if val == "Системный":
            self.f_drop_sys.pack(fill="x")
        else:
            self.f_drop_cus.pack(fill="x")
        self._update_rec_path_label()
        self.cfg["drop_mode"] = val
        self.save_cfg()

    def start_record(self):
        if self.rec_proc and self.rec_proc.poll() is None:
            return self.log("[!] Запись уже идёт! Нажмите 'Сохранить запись'.")
        self._run_task(self._start_record_work)

    def _start_record_work(self):
        self.log("-----------------------------------")
        _, pc_dir = self._get_active_dirs()
        drive = os.path.splitdrive(pc_dir)[0]
        if drive and not os.path.exists(drive + "\\"):
            return self.log(f"[Ошибка] Диск {drive} не найден!")
        try:
            os.makedirs(pc_dir, exist_ok=True)
        except PermissionError:
            return self.log(f"[Ошибка] Нет прав на папку {pc_dir}!")

        conn = self.rec_conn_var.get()
        qual = self.rec_qual_var.get()
        is_usb = (conn == "USB Провод")

        if is_usb:
            dev_args = ["-d"]
        elif conn == "Hotspot (Модем)":
            ip = self._ensure_hotspot()
            if not ip:
                return
            dev_args = ["-s", f"{ip}:5555"]
        else:
            if not self.wifi_target:
                return self.log("[Ошибка] Сначала подключите Wi-Fi!")
            dev_args = ["-s", self.wifi_target]

        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        cam_id = self._get_cam_id()
        out_path = os.path.join(pc_dir, f"SERAPHIM_CAM{cam_id}_{ts}.mp4")

        args = [SCRCPY_EXE] + dev_args + [f"--record={out_path}"] + self._cam_base("SERAPHIM REC CAM")

        if "4K" in qual:
            br = "48M" if is_usb else "24M"
            args.extend(["--camera-size=3840x2160", f"--video-bit-rate={br}", "--video-codec=h265"])
        elif "H.265" in qual:
            br = "32M" if is_usb else "12M"
            args.extend(["--camera-size=1920x1080", f"--video-bit-rate={br}", "--video-codec=h265"])
        else:
            br = "16M" if is_usb else "12M"
            args.extend(["--camera-size=1920x1080", f"--video-bit-rate={br}", "--video-codec=h264"])

        self.log(f"> {' '.join(args)}")
        try:
            p = subprocess.Popen(
                args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                creationflags=NO_WIN | subprocess.CREATE_NEW_PROCESS_GROUP
            )
            self.rec_proc = p
            self.rec_file = out_path
            fname = os.path.basename(out_path)
            self._rec_state = ("recording", fname)
            self.after(0, self._refresh_rec_badge)
            threading.Thread(
                target=self._watch_rec, args=(p, out_path), daemon=True
            ).start()
        except FileNotFoundError:
            self.log("[Ошибка] scrcpy.exe не найден!")

    def _refresh_rec_badge(self):
        state, fname = self._rec_state
        is_en = self._is_en()
        if state == "recording":
            txt = f"🔴 Recording: {fname}" if is_en else f"🔴 Идёт запись: {fname}"
            self.rec_badge.configure(text=txt, text_color="#fca5a5", fg_color="#7f1d1d")
        elif state == "saved":
            txt = f"✅ Stopped • Saved: {fname}" if is_en else f"✅ Остановлена • Сохранено: {fname}"
            self.rec_badge.configure(text=txt, text_color="#4ade80", fg_color="#064e3b")
        else:
            txt = "⚪ Recording stopped" if is_en else "⚪ Запись остановлена"
            self.rec_badge.configure(text=txt, text_color="#94a3b8", fg_color="#1e293b")

    def _watch_rec(self, p, out_path):
        for line in p.stdout:
            if line.strip():
                self.log("  " + line.strip())
        p.wait()
        self.rec_proc = None
        fname = os.path.basename(out_path)
        self._rec_state = ("saved", fname)
        self.after(0, self._refresh_rec_badge)
        self.log(f"[OK] Запись сохранена: {out_path}\n")


    def _open_folder(self, target_path):
        clean = os.path.normpath(target_path)
        folder = os.path.dirname(clean) if os.path.isfile(clean) else clean
        if not os.path.isdir(folder):
            return
        now = time.monotonic()
        last_folder, last_ts = self._last_open
        if last_folder == folder and (now - last_ts) < 5.0:
            return
        self._last_open = (folder, now)
        subprocess.Popen([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "explorer.exe"), folder])

    def stop_record(self):
        if not self.rec_proc or self.rec_proc.poll() is not None:
            return self.log("[!] Активной записи сейчас нет.")
        self.log("[*] Завершение записи и финализация MP4...")
        try:
            self.rec_proc.send_signal(signal.CTRL_BREAK_EVENT)
        except Exception:
            subprocess.run(
                [TASKKILL_EXE, "/PID", str(self.rec_proc.pid)],
                capture_output=True, creationflags=NO_WIN
            )
        if self.rec_file:
            f_path = self.rec_file
            self.rec_file = None
            self.after(1500, lambda p=f_path: self._open_folder(p))

    def _build_screen_flags(self, br, fps, codec, legacy=False):
        flags = ["-b", br, "--max-fps", fps, f"--video-codec={codec}", "--window-title=SERAPHIM"]
        if legacy:
            flags.extend(["-m", "1920"])
        if self.turn_off_var.get():
            flags.append("--turn-screen-off")
        aud = self.audio_var.get()
        if aud == "Микрофон телефона":
            flags.append("--audio-source=mic")
        elif aud == "Без звука":
            flags.append("--no-audio")
        return flags

    def run_screen(self, mode, br, fps, codec, legacy=False):
        flags = self._build_screen_flags(br, fps, codec, legacy)
        if mode == "wifi":
            if not self.wifi_target:
                return self.log("[Ошибка] Сначала подключите Wi-Fi!")
            cmd = [SCRCPY_EXE, "-s", self.wifi_target] + flags
        else:
            if self.stay_awake_var.get():
                flags.append("--stay-awake")
            cmd = [SCRCPY_EXE, "-d"] + flags
        threading.Thread(
            target=self._exec, args=(cmd,), daemon=True
        ).start()
    def _exec(self, cmd):
        if not SCRCPY_EXE or not ADB_EXE:
            return self.log("[Error] Download scrcpy!" if self._is_en() else "[Ошибка] Скачайте scrcpy!")
        self.log(f"> {' '.join(cmd)}")
        try:
            p = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN
            )
            for line in p.stdout:
                if line.strip():
                    self.log("  " + line.strip())
            p.wait()
            self.log("[*] Сессия завершена.\n")
        except FileNotFoundError:
            self.log("[Ошибка] scrcpy.exe не найден!")

    def switch_wifi_mode(self, val):
        self.f_auto.pack_forget()
        self.f_man.pack_forget()
        (self.f_auto if val == "Авто" else self.f_man).pack(fill="x")

    def browse_pc_dir(self):
        from tkinter import filedialog
        init_d = self.cus_pc_in.get().strip()
        if not os.path.isdir(init_d):
            init_d = os.path.expanduser("~")
        chosen = filedialog.askdirectory(initialdir=init_d, title="Выберите папку на любом диске")
        if chosen:
            chosen = os.path.normpath(chosen)
            self.cus_pc_in.delete(0, "end")
            self.cus_pc_in.insert(0, chosen)
            self.save_custom_drop()

    def save_custom_drop(self):
        mob = self._sanitize_mob_sub(self.cus_mob_in.get())
        pc = self.cus_pc_in.get().strip()
        if not mob or not pc:
            return self.log("[Ошибка] Заполните оба пути!")
        if not self._is_safe_pc_dir(pc):
            return self.log("[Ошибка] Запрещено выбирать системную папку Windows!")
        self.cus_mob_in.delete(0, "end")
        self.cus_mob_in.insert(0, mob)
        self.cfg["cus_mob"] = mob
        self.cfg["cus_pc"] = pc
        self.cfg["drop_mode"] = "Настраиваемый"
        self.save_cfg()
        self.sync_drop_mode("Настраиваемый")
        self.log(f"[OK] Пути сохранены: /sdcard/{mob} -> {pc}")
    def save_opts(self):
        self.cfg["audio_mode"] = self.audio_var.get()
        self.cfg["turn_off"] = self.turn_off_var.get()
        self.cfg["stay_awake"] = self.stay_awake_var.get()
        self.cfg["net_mode"] = self.net_mode_var.get()
        self.cfg["privacy_mode"] = self.privacy_var.get()
        self.cfg["lang"] = self.lang_var.get()
        self.save_cfg()

    def _refresh_status_badge(self):
        connected, target, mode_label = self._status_state
        is_en = self._is_en()
        priv = self.privacy_var.get()
        if connected and target:
            disp_target = "•••.•••.•••.•••:•••••" if priv else target
            if is_en:
                lbl_en = "Router" if mode_label == "Роутер" else mode_label
                txt = f"🟢 Connected ({lbl_en}): {disp_target}"
            else:
                txt = f"🟢 Подключено ({mode_label}): {disp_target}"
            self.status_badge.configure(
                text=txt, text_color="#4ade80", fg_color="#064e3b"
            )
        else:
            txt = "⚪ Status: Not connected via Wi-Fi" if is_en else "⚪ Статус: Не подключено по Wi-Fi"
            self.status_badge.configure(
                text=txt, text_color="#94a3b8", fg_color="#1e293b"
            )

    def set_status(self, connected, target=None, mode_label="Wi-Fi"):
        self.wifi_target = target if (connected and target) else None
        self._status_state = (connected, target, mode_label)
        self._refresh_status_badge()
        if hasattr(self, "_refresh_pc_badge"): self._refresh_pc_badge()

    def check_existing_wifi(self):
        def _loop():
            last_state = None
            while not self._closing:
                if not os.path.exists(ADB_EXE):
                    time.sleep(3)
                    continue
                try:
                    out = subprocess.check_output(
                        [ADB_EXE, "devices"], text=True, encoding="utf-8",
                        errors="replace", timeout=4, creationflags=NO_WIN
                    )
                    devs = re.findall(
                        r"^((?:\d+\.\d+\.\d+\.\d+|\[[0-9a-fA-F:]+\]):\d+)\s+device\b", out, re.M
                    )
                    if len(devs) > 1 and self.wifi_target in devs:
                        for old_d in devs:
                            if old_d != self.wifi_target:
                                subprocess.run(
                                    [ADB_EXE, "disconnect", old_d],
                                    creationflags=NO_WIN
                                )
                        devs = [self.wifi_target]
                    if devs:
                        cur = devs[0]
                        lbl = "Hotspot" if cur.endswith(":5555") else "Роутер"
                        if last_state != cur:
                            last_state = cur
                            self.after(
                                0,
                                lambda t=cur, l=lbl: self.set_status(True, t, l)
                            )
                    elif last_state is not None:
                        last_state = None
                        self.after(0, lambda: self.set_status(False))
                except Exception:
                    pass
                time.sleep(3)
        threading.Thread(target=_loop, daemon=True).start()

    def _run_task(self, func, *args):
        if not SCRCPY_EXE or not ADB_EXE:
            return self.log("[Error] Download scrcpy!" if self._is_en() else "[Ошибка] Скачайте scrcpy!")
        if self.is_busy:
            return self.log("[!] Дождитесь завершения текущей операции...")
        self.is_busy = True
        def _wrap():
            try:
                func(*args)
            except Exception as e:
                self.log(f"[Ошибка] {e}")
            finally:
                self.is_busy = False
        threading.Thread(target=_wrap, daemon=True).start()

    def load_cfg(self):
        try:
            with open(CFG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def save_cfg(self):
        tmp_file = CFG_FILE + ".tmp"
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=2, ensure_ascii=False)
            os.replace(tmp_file, CFG_FILE)
        except Exception:
            pass
    def btn(self, parent, text, cmd, color=None):
        b = ctk.CTkButton(parent, text=text, height=34, command=cmd)
        if color:
            hc = "#1e293b" if color == "#334155" else "#0369a1"
            b.configure(fg_color=color, hover_color=hc)
        b.pack(fill="x", padx=10, pady=3)

    def copy_phone_ip(self):
        ip = self._extract_ip(self.wifi_target) if self.wifi_target else ""
        if not ip:
            ip = self._extract_ip(self.man_conn_addr.get().strip()) or self.cfg.get("last_ip", "")
        if not ip:
            return self.log("[!] Сначала подключите телефон по Wi-Fi.")
        self.clipboard_clear()
        self.clipboard_append(ip)
        self.log("[OK] IP телефона скопирован в буфер обмена (для исключений VPN).")

    def copy_gateway_ip(self):
        _, gw = self._get_wifi_net_info()
        if not gw:
            my_ip, _ = self._get_wifi_net_info()
            if my_ip and "." in my_ip:
                gw = ".".join(my_ip.split(".")[:3]) + ".1"
        if not gw:
            return self.log("[!] Не удалось определить IP шлюза Wi-Fi.")
        self.clipboard_clear()
        self.clipboard_append(gw)
        self.log("[OK] IP шлюза скопирован в буфер обмена (для исключений VPN).")

    def copy_log(self):
        txt = self.log_box.get("1.0", "end").strip()
        if txt:
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.log("[OK] Журнал скопирован в буфер обмена.")

    def log(self, txt):
        if not self._closing:
            self.after(
                0,
                lambda: (
                    self.log_box.insert("end", txt + "\n"),
                    self.log_box.see("end")
                )
            )

    def _extract_ip(self, addr):
        host, _ = self._parse_host_port(addr)
        return host or ""

    def _format_target(self, host, port):
        clean_host = host.strip("[]")
        return f"[{clean_host}]:{port}" if ":" in clean_host else f"{clean_host}:{port}"

    def _parse_host_port(self, raw):
        raw = raw.strip()
        if not raw:
            return None, None
        host, port = "", ""
        if raw.startswith("["):
            if "]:" in raw:
                host, port = raw[1:].split("]:", 1)
            elif raw.endswith("]"):
                host, port = raw[1:-1], ""
            else:
                return None, None
        elif raw.count(":") == 1:
            host, port = raw.split(":", 1)
        else:
            host, port = raw, ""
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return None, None
        if port and (not port.isdigit() or not (1 <= int(port) <= 65535)):
            return None, None
        return host, port
    def _get_universal_net_info(self):
        try:
            ps_cmd = (
                "Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Where-Object { $_.NextHop -ne '0.0.0.0' } | "
                "Sort-Object RouteMetric | Select-Object -First 1 | "
                "ForEach-Object { $gw=$_.NextHop; $ip=(Get-NetIPAddress -InterfaceIndex $_.InterfaceIndex -AddressFamily IPv4 | Select-Object -First 1).IPAddress; \"$ip|$gw\" }"
            )
            out = subprocess.check_output(
                [PS_EXE, "-NoProfile", "-Command", ps_cmd],
                text=True, encoding="utf-8", errors="replace", timeout=4, creationflags=NO_WIN
            ).strip()
            if "|" in out:
                ip_p, gw_p = out.split("|", 1)
                ip_p, gw_p = ip_p.strip(), gw_p.strip()
                if ip_p:
                    return ip_p, (gw_p if gw_p and gw_p != "0.0.0.0" else None)
        except Exception:
            pass
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                my_ip = s.getsockname()[0]
                gw_guess = ".".join(my_ip.split(".")[:3]) + ".1"
                return my_ip, gw_guess
        except Exception:
            return None, None

    def _get_wifi_net_info(self):
        if self.net_mode_var.get() == "Универсальный (Все сети)":
            return self._get_universal_net_info()
        try:
            out = subprocess.check_output(
                [IPCONFIG_EXE], text=True, encoding="cp866", errors="replace", creationflags=NO_WIN
            )
            blocks = re.split(r"\r?\n(?=\S)", out)
            for b in blocks:
                if re.search(r"Wi-Fi|Wireless|802\.11|Беспроводн", b, re.I):
                    m_ip = re.search(r"IPv4[^\d]+(\d+\.\d+\.\d+\.\d+)", b)
                    m_gw = re.search(r"(?:Gateway|шлюз)[^\d]+(\d+\.\d+\.\d+\.\d+)", b, re.I)
                    if m_ip:
                        return m_ip.group(1), (m_gw.group(1) if m_gw else None)
        except Exception:
            pass
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                return s.getsockname()[0], None
        except Exception:
            return None, None
    def _get_local_ips(self):
        my_ip, _ = self._get_wifi_net_info()
        if not my_ip:
            return []
        sub = ".".join(my_ip.split(".")[:3])
        is_univ = (self.net_mode_var.get() == "Универсальный (Все сети)")
        arp_ips = []
        try:
            enc = "utf-8" if is_univ else "cp866"
            arp_out = subprocess.check_output(
                [ARP_EXE, "-a"], text=True, encoding=enc, errors="replace", creationflags=NO_WIN
            )
            arp_ips = [
                ip for ip in re.findall(rf"({re.escape(sub)}\.\d+)", arp_out)
                if ip != my_ip and not ip.endswith(".255")
            ]
        except Exception:
            pass
        all_ips = [f"{sub}.{i}" for i in range(1, 255) if f"{sub}.{i}" != my_ip] if is_univ else []
        seen = set()
        res = []
        for ip in arp_ips + all_ips:
            if ip not in seen:
                seen.add(ip)
                res.append(ip)
        return res

    def _scan_ports(self, ip):
        clean_ip = ip.strip("[]")
        try:
            ip_obj = ipaddress.ip_address(clean_ip)
            family = socket.AF_INET6 if ip_obj.version == 6 else socket.AF_INET
        except ValueError:
            return None

        stop_evt = threading.Event()
        found = []

        def check(port):
            if stop_evt.is_set():
                return
            try:
                with socket.socket(family, socket.SOCK_STREAM) as s:
                    s.settimeout(0.015)
                    addr_tuple = (clean_ip, port, 0, 0) if family == socket.AF_INET6 else (clean_ip, port)
                    if s.connect_ex(addr_tuple) == 0:
                        found.append(port)
                        stop_evt.set()
            except OSError:
                pass
        with ThreadPoolExecutor(max_workers=100) as ex:
            ex.map(check, range(30000, 50000))
        return found[0] if found else None

    def _find_phone_in_lan(self, mdns_type):
        subprocess.run([ADB_EXE, "start-server"], creationflags=NO_WIN)
        try:
            out = subprocess.check_output(
                [ADB_EXE, "mdns", "services"], text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN
            )
            for line in out.splitlines():
                if mdns_type in line:
                    m = re.search(r"((?:\d+\.\d+\.\d+\.\d+|\[[0-9a-fA-F:]+\]):\d+)", line)
                    if m:
                        return m.group(1)
        except Exception:
            pass
        saved_ip = self.cfg.get("last_ip")
        if saved_ip:
            p = self._scan_ports(saved_ip)
            if p:
                return self._format_target(saved_ip, p)
        self.log("  Сканирование локальной подсети роутера...")
        for ip in [x for x in self._get_local_ips() if x != saved_ip]:
            p = self._scan_ports(ip)
            if p:
                return self._format_target(ip, p)
        return None

    def auto_pair(self):
        code = self.auto_code.get().strip()
        if not re.fullmatch(r"\d{6}", code):
            return self.log("[Ошибка] Введите 6-значный код с телефона!")
        self._run_task(self._auto_pair_work, code)

    def _auto_pair_work(self, code):
        self.log("-----------------------------------")
        self.log("[1/3] Автопоиск телефона с открытым кодом...")
        addr = self._find_phone_in_lan("_adb-tls-pairing._tcp")
        if not addr:
            return self.log("[Ошибка] Телефон с открытым кодом не найден.")
        self.cfg["last_ip"] = self._extract_ip(addr)
        self.save_cfg()
        self.log(f"[2/3] Найден {addr}. Спаривание...")
        r = subprocess.run(
            [ADB_EXE, "pair", addr, code], capture_output=True,
            text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN
        )
        out = (r.stdout + r.stderr).strip()
        self.log(f"  {out}")
        if "Successfully paired" not in out:
            return self.log("[Ошибка] Неверный код или окно закрылось.")
        self.after(0, lambda: self.auto_code.delete(0, "end"))
        time.sleep(1)
        self._auto_connect_work()

    def auto_connect(self):
        self._run_task(self._auto_connect_work)

    def _auto_connect_work(self):
        self.log("-----------------------------------")
        self.log("[3/3] Поиск основного порта отладки по Wi-Fi...")
        target = self._find_phone_in_lan("_adb-tls-connect._tcp")
        if not target:
            return self.log("[Ошибка] Порт отладки не найден.")
        self._finish_wifi_connect(target)

    def manual_pair(self):
        raw_addr = self.man_pair_addr.get().strip()
        code = self.man_pair_code.get().strip()
        host, port = self._parse_host_port(raw_addr)
        if not host or not port or not re.fullmatch(r"\d{6}", code):
            return self.log("[Ошибка] Укажите IP:Порт и 6 цифр кода.")
        addr = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
        self._run_task(self._man_pair_work, addr, code)

    def reset_adb(self):
        def _rst():
            self.log("[*] Аварийный перезапуск ADB-сервера...")
            subprocess.run([ADB_EXE, "kill-server"], creationflags=NO_WIN)
            time.sleep(1.2)
            subprocess.run([ADB_EXE, "start-server"], creationflags=NO_WIN)
            self.after(0, lambda: self.set_status(False))
            self.log("[OK] ADB перезапущен.")
        self._run_task(_rst)

    def _man_pair_work(self, addr, code):
        self.log("-----------------------------------")
        self.log(f"[1/2] Ручное спаривание с {addr}...")
        subprocess.run([ADB_EXE, "start-server"], creationflags=NO_WIN)
        r = subprocess.run(
            [ADB_EXE, "pair", addr, code], capture_output=True,
            text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN
        )
        out = (r.stdout + r.stderr).strip()
        self.log(f"  {out}")
        if "Successfully paired" in out:
            self.cfg["last_ip"] = self._extract_ip(addr)
            self.save_cfg()
            self.after(0, lambda: self.man_pair_code.delete(0, "end"))
            time.sleep(0.8)
            auto_t = self._find_phone_in_lan("_adb-tls-connect._tcp")
            if auto_t:
                self.after(0, lambda t=auto_t: (self.man_conn_addr.delete(0, "end"), self.man_conn_addr.insert(0, t)))
                self.log(f"[Готово] Адрес {auto_t} подставлен!")
            else:
                self.log("[Готово] Впишите основной IP:Порт и Connect.")
        else:
            self.log("[Ошибка] Проверьте IP:Порт и код.")
    def manual_connect(self):
        raw = self.man_conn_addr.get().strip()
        if not raw:
            return self.log("[Ошибка] Введите IP или IP:Порт!")
        self._run_task(self._man_conn_work, raw)

    def _man_conn_work(self, raw):
        self.log("-----------------------------------")
        ip, port = self._parse_host_port(raw)
        if not ip:
            return self.log("[Ошибка] Некорректный IP адрес!")
        if not port:
            self.log(f"[*] Ищем основной порт на {ip}...")
            p = self._scan_ports(ip)
            if not p:
                return self.log("[Ошибка] Открытый порт не найден.")
            target = self._format_target(ip, p)
            self.after(0, lambda t=target: (self.man_conn_addr.delete(0, "end"), self.man_conn_addr.insert(0, t)))
        else:
            target = self._format_target(ip, port)
        self._finish_wifi_connect(target)

    def _finish_wifi_connect(self, target):
        self.cfg["last_ip"] = self._extract_ip(target)
        self.save_cfg()
        subprocess.run([ADB_EXE, "start-server"], creationflags=NO_WIN)
        subprocess.run([ADB_EXE, "disconnect"], creationflags=NO_WIN)
        conn = subprocess.check_output(
            [ADB_EXE, "connect", target], text=True, encoding="utf-8", errors="replace", timeout=6, creationflags=NO_WIN
        ).strip()
        if "connected to" not in conn:
            self.log("  Повтор после перезапуска ADB...")
            subprocess.run([ADB_EXE, "kill-server"], creationflags=NO_WIN)
            time.sleep(1.2)
            subprocess.run([ADB_EXE, "start-server"], creationflags=NO_WIN)
            conn = subprocess.check_output(
                [ADB_EXE, "connect", target], text=True, encoding="utf-8", errors="replace", timeout=6, creationflags=NO_WIN
            ).strip()
        self.log(f"  {conn}")
        if "connected to" in conn:
            self.after(0, lambda: self.set_status(True, target, "Роутер"))
            self.log(f"[OK] Телефон {target} готов!")
        else:
            self.after(0, lambda: self.set_status(False))
            self.log("[Ошибка] Отказ. Проверьте порт отладки.")

    def _ensure_hotspot(self):
        _, ip = self._get_wifi_net_info()
        if not ip:
            self.log("[Ошибка] Wi-Fi шлюз не найден.")
            return None
        self.log(f"[1/3] Точка доступа: {ip}")

        def ping():
            try:
                with socket.create_connection((ip, 5555), timeout=0.6):
                    return True
            except OSError:
                return False

        if not ping():
            self.log("[2/3] Порт 5555 закрыт. Ищем USB...")
            subprocess.run([ADB_EXE, "start-server"], creationflags=NO_WIN)
            ok = False
            for _ in range(10):
                out = subprocess.check_output(
                    [ADB_EXE, "devices"], text=True, encoding="utf-8", errors="replace", timeout=4, creationflags=NO_WIN
                )
                if re.search(r"^[^\s:]+\s+device$", out, re.M):
                    ok = True
                    break
                time.sleep(1.2)
            if not ok:
                self.log("[Ошибка] Телефон по USB не найден.")
                return None
            subprocess.run([ADB_EXE, "-d", "tcpip", "5555"], creationflags=NO_WIN)
            time.sleep(1)
            if not any(ping() or time.sleep(1.2) for _ in range(12)):
                self.log("[Ошибка] Порт 5555 не открылся.")
                return None
        else:
            self.log("[2/3] Порт 5555 открыт.")

        subprocess.run([ADB_EXE, "disconnect"], creationflags=NO_WIN)
        conn = subprocess.check_output(
            [ADB_EXE, "connect", f"{ip}:5555"], text=True, encoding="utf-8", errors="replace", timeout=6, creationflags=NO_WIN
        )
        if "connected to" not in conn:
            subprocess.run([ADB_EXE, "kill-server"], creationflags=NO_WIN)
            subprocess.run([ADB_EXE, "start-server"], creationflags=NO_WIN)
            subprocess.run([ADB_EXE, "connect", f"{ip}:5555"], creationflags=NO_WIN)
        self.after(0, lambda: self.set_status(True, f"{ip}:5555", "Hotspot"))
        return ip

    def hotspot(self, br, fps, codec, legacy=False):
        self._run_task(self._hs_work, br, fps, codec, legacy)

    def _hs_work(self, br, fps, codec, legacy):
        self.log("-----------------------------------")
        ip = self._ensure_hotspot()
        if not ip:
            return
        self.log(f"[3/3] Запуск Hotspot ({br} / {fps} FPS / {codec})...")
        flags = self._build_screen_flags(br, fps, codec, legacy)
        self._exec([SCRCPY_EXE, "-s", f"{ip}:5555"] + flags)

    def run_drop(self, direction="pull"):
        self._run_task(self._drop_work, direction)

    def _drop_work(self, direction):
        self.log("-----------------------------------")
        mob_dir, pc_dir = self._get_active_dirs()
        drive = os.path.splitdrive(pc_dir)[0]
        if drive and not os.path.exists(drive + "\\"):
            return self.log(f"[Ошибка] Диск {drive} не найден!")
        try:
            os.makedirs(pc_dir, exist_ok=True)
        except PermissionError:
            return self.log(f"[Ошибка] Нет прав на папку {pc_dir}!")

        subprocess.run([ADB_EXE, "start-server"], creationflags=NO_WIN)
        t_args = ["-s", self.wifi_target] if self.wifi_target else None
        if not t_args:
            out = subprocess.check_output(
                [ADB_EXE, "devices"], text=True, encoding="utf-8", errors="replace", timeout=4, creationflags=NO_WIN
            )
            m_w = re.search(r"((?:\d+\.\d+\.\d+\.\d+|\[[0-9a-fA-F:]+\]):\d+)\s+device\b", out)
            if m_w:
                t_args = ["-s", m_w.group(1)]
            elif re.search(r"^([^\s:]+)\s+device$", out, re.M):
                t_args = ["-d"]
        if not t_args:
            self._open_folder(pc_dir)
            return self.log(f"[!] Папка {pc_dir} готова, телефон не подключён.")

        qm = shlex.quote(mob_dir)
        subprocess.run([ADB_EXE] + t_args + ["shell", f"mkdir -p {qm}"], creationflags=NO_WIN)

        if direction == "pull":
            ls_out = subprocess.run(
                [ADB_EXE] + t_args + ["shell", f"ls -1A {qm}"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN
            ).stdout.splitlines()
            existing = {os.path.normcase(n) for n in os.listdir(pc_dir)}
            conflicts = [f.strip() for f in ls_out if f.strip() and os.path.normcase(f.strip()) in existing]
            if conflicts:
                ans_evt, ans_res = threading.Event(), [False]
                def _ask():
                    from tkinter import messagebox
                    ans_res[0] = messagebox.askyesno("SERAPHIM", f"Перезаписать существующие файлы ({len(conflicts)} шт.) в {pc_dir}?")
                    ans_evt.set()
                self.after(0, _ask)
                ans_evt.wait()
                if not ans_res[0]:
                    return self.log("[!] Копирование отменено пользователем.")
            du = subprocess.run(
                [ADB_EXE] + t_args + ["shell", f"du -sk {qm}"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN
            ).stdout.strip()
            total_b = int(du.split()[0]) * 1024 if du and du.split()[0].isdigit() else 0
            adb_cmd = [ADB_EXE] + t_args + ["pull", f"{mob_dir}/.", pc_dir]
            self.log(f"[1/2] Копирование на ПК: {mob_dir} -> {pc_dir}...")

        else:
            real_base = os.path.normcase(os.path.realpath(pc_dir))
            items = []
            for name in os.listdir(pc_dir):
                full_p = os.path.join(pc_dir, name)
                if os.path.islink(full_p):
                    continue
                if os.path.normcase(os.path.realpath(full_p)) != os.path.join(real_base, os.path.normcase(name)):
                    continue
                items.append(full_p)
            if not items:
                self._open_folder(pc_dir)
                return self.log(f"[!] Папка {pc_dir} пуста. Положите файлы и нажмите снова.")
            total_b = sum(
                os.path.getsize(os.path.join(r, f))
                for r, _, fs in os.walk(pc_dir) for f in fs if os.path.exists(os.path.join(r, f))
            )
            adb_cmd = [ADB_EXE] + t_args + ["push"] + items + [f"{mob_dir}/"]
            self.log(f"[1/2] Отправка на телефон: {pc_dir} -> {mob_dir}...")

        def _pc_size(p):
            s = 0
            for r, _, fs in os.walk(p):
                for f in fs:
                    fp = os.path.join(r, f)
                    if os.path.exists(fp):
                        s += os.path.getsize(fp)
            return s

        def _mob_size():
            out_du = subprocess.run(
                [ADB_EXE] + t_args + ["shell", f"du -sk {qm}"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5, creationflags=NO_WIN
            ).stdout.strip().split()
            return int(out_du[0]) * 1024 if out_du and out_du[0].isdigit() else 0

        base_b = _pc_size(pc_dir) if direction == "pull" else _mob_size()
        self.after(0, lambda: (self.drop_bar.set(0), self.drop_stat.configure(text="0% • 0.0 MB/s")))
        stop_m, start_t = threading.Event(), time.monotonic()
        done_files = [0]

        def _mon():
            while not stop_m.wait(0.35):
                if total_b <= 0:
                    continue
                cur_b = _pc_size(pc_dir) if direction == "pull" else _mob_size()
                if stop_m.is_set():
                    break
                done_b = max(0, cur_b - base_b)
                elapsed = max(time.monotonic() - start_t, 0.1)
                if done_b > 0:
                    pct = min(99, int(done_b * 100 / total_b))
                    spd = (done_b / 1048576) / elapsed
                    lbl = f"{pct}% ({spd:.1f} MB/s)"
                else:
                    pct = min(95, done_files[0] * 10) if done_files[0] > 0 else min(90, int(elapsed * 4))
                    lbl = f"{pct}% ({'overwriting...' if self._is_en() else 'перезапись...'})" if elapsed > 1.5 else f"{pct}% • 0.0 MB/s"
                self.after(
                    0,
                    lambda pr=pct / 100, t=lbl: (
                        self.drop_bar.set(pr),
                        self.drop_stat.configure(text=t)
                    )
                )

        mt = threading.Thread(target=_mon, daemon=True)
        mt.start()

        p = subprocess.Popen(
            adb_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN
        )
        for line in p.stdout:
            s_line = line.strip()
            if s_line:
                self.log("  " + s_line)
                if "->" in s_line or "pulled" in s_line or "pushed" in s_line:
                    done_files[0] += 1
        p.wait()
        stop_m.set()
        mt.join(1)

        if p.returncode != 0:
            self.after(0, lambda: self.drop_stat.configure(text=("Transfer failed (connection lost)" if self._is_en() else "Ошибка передачи (обрыв связи)")))
            return self.log("[Ошибка] Передача прервана! Проверьте подключение телефона.")
        avg = (total_b / 1048576) / max(time.monotonic() - start_t, 0.1) if total_b > 0 else 0.0
        self.after(0, lambda: (self.drop_bar.set(1.0), self.drop_stat.configure(text=f"100% ({avg:.1f} MB/s)")))
        if direction == "pull":
            self.log(f"[2/2] OK -> {pc_dir}")
            self._open_folder(pc_dir)
        else:
            self.log(f"[2/2] OK -> {mob_dir}")


    def _load_audio_devices(self):
        if not FFMPEG_EXE: return
        def _scan():
            try:
                r = subprocess.run([FFMPEG_EXE, "-list_devices", "true", "-f", "dshow", "-i", "dummy"], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN)
                devs = re.findall(r'"([^"]+)"\s+\(audio\)', r.stderr)
                self.after(0, lambda: (self.sys_aud_cb.configure(values=["Без звука системы"] + devs), self.mic_aud_cb.configure(values=["Без микрофона"] + devs)))
            except Exception: pass
        threading.Thread(target=_scan, daemon=True).start()

    def _pipe_log(self, stream, prefix, keywords):
        try:
            for l in stream:
                if any(k in l for k in keywords):
                    self.log(prefix + l.strip())
        except Exception:
            pass

    def _esc_dshow(self, name):
        return name.replace('"', "").replace(":", r"\:")

    def start_pc_stream(self, mode, br):
        if not FFMPEG_EXE or not MEDIAMTX_EXE:
            return self.log("[Ошибка] Положите ffmpeg.exe и mediamtx.exe рядом с программой!")
        if getattr(self, "_stream_busy", False):
            return self.log("[!] Дождитесь запуска или остановки стрима...")
        self._stream_busy = True
        mon_idx = "1" if "2" in self.mon_var.get() else "0"
        sys_a, mic_a = self.sys_aud_cb.get(), self.mic_aud_cb.get()
        def _run():
            try:
                self._start_pc_stream_work(mode, br, mon_idx, sys_a, mic_a)
            finally:
                self._stream_busy = False
        threading.Thread(target=_run, daemon=True).start()

    def _refresh_pc_badge(self):
        if not hasattr(self, "pc_badge"):
            return
        is_en = self._is_en()
        url = getattr(self, "_pc_stream_url", "")
        if url:
            disp = "http://•••.•••.•••.•••:18889/pc_••••••••" if self.privacy_var.get() else url
            txt = f"🟢 Streaming: {disp}" if is_en else f"🟢 Стрим идёт: {disp}"
            self.pc_badge.configure(text=txt, text_color="#4ade80", fg_color="#064e3b")
        else:
            txt = "⚪ PC stream stopped" if is_en else "⚪ Стрим ПК остановлен"
            self.pc_badge.configure(text=txt, text_color="#94a3b8", fg_color="#1e293b")

    def _detect_vcodec(self):
        if getattr(self, "_vcodec_cache", None):
            return self._vcodec_cache
        try:
            out = subprocess.check_output(
                [PS_EXE, "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name"],
                text=True, encoding="utf-8", errors="replace", timeout=4, creationflags=NO_WIN
            ).strip()
            virt_kw = ("VIRTUAL", "RDP", "MIRROR", "BASIC DISPLAY", "SPACEDESK", "PARSEC", "OCULUS", "CITRIX", "VNC")
            gpus = [line.strip().upper() for line in out.splitlines() if line.strip() and not any(k in line.upper() for k in virt_kw)]
            joined = " ".join(gpus)
            is_hybrid = len(gpus) > 1
            if "NVIDIA" in joined:
                self._vcodec_cache = ("nvenc", is_hybrid)
            elif "AMD" in joined or "RADEON" in joined:
                self._vcodec_cache = ("amf", is_hybrid)
            elif "INTEL" in joined:
                self._vcodec_cache = ("qsv", is_hybrid)
            else:
                self._vcodec_cache = ("cpu", is_hybrid)
        except Exception:
            self._vcodec_cache = ("nvenc", False)
        return self._vcodec_cache

    def _start_pc_stream_work(self, mode, br, mon_idx, sys_a, mic_a):
        with self._stream_lock:
            self._stop_pc_procs_locked()
            vc, is_hybrid = self._detect_vcodec()
            stream_id = f"pc_{secrets.token_urlsafe(16)}"
            wifi_ip, _ = (None, None) if mode == "usb" else self._get_wifi_net_info()
            if mode != "usb" and not wifi_ip:
                return self.log("[Ошибка] Локальный Wi-Fi интерфейс не найден!")
            bind_ip = "127.0.0.1" if mode == "usb" else wifi_ip
            pub_pass = secrets.token_urlsafe(12)
            phone_ip = "127.0.0.1"
            if mode != "usb":
                phone_ip = self._extract_ip(self.wifi_target) if self.wifi_target else ""
                if not phone_ip and ADB_EXE:
                    try:
                        rt = subprocess.check_output([ADB_EXE, "shell", "ip", "-f", "inet", "addr", "show", "wlan0"], text=True, timeout=2, creationflags=NO_WIN)
                        m_ip = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", rt)
                        if m_ip: phone_ip = m_ip.group(1)
                    except Exception:
                        pass
                if not phone_ip:
                    phone_ip = self._extract_ip(self.man_conn_addr.get().strip())
                if not phone_ip:
                    return self.log("[Ошибка] Неизвестен IP телефона! Подключите телефон во вкладке Wi-Fi или впишите его IP.")
            cmd = [FFMPEG_EXE, "-fflags", "nobuffer", "-flags", "low_delay", "-init_hw_device", "d3d11va"]
            aud = []
            if sys_a and sys_a != "Без звука системы":
                cmd.extend(["-f", "dshow", "-audio_buffer_size", "10", "-i", f"audio={self._esc_dshow(sys_a)}"])
                aud.append(f"[{len(aud)}:a]")
            if mic_a and mic_a != "Без микрофона" and mic_a != sys_a:
                cmd.extend(["-f", "dshow", "-audio_buffer_size", "10", "-i", f"audio={self._esc_dshow(mic_a)}"])
                aud.append(f"[{len(aud)}:a]")
            use_zero_copy = (vc == "nvenc" and not is_hybrid)
            fc = f"ddagrab=output_idx={mon_idx}:framerate=60[v]" if use_zero_copy else f"ddagrab=output_idx={mon_idx}:framerate=60,hwdownload,format=bgra,format=nv12[v]"
            maps = ["-map", "[v]"]
            if len(aud) == 2:
                fc += f";{aud[0]}{aud[1]}amix=inputs=2:duration=first:normalize=0[a]"
                maps.extend(["-map", "[a]", "-c:a", "libopus", "-ar", "48000", "-ac", "2", "-b:a", "128k", "-application", "lowdelay"])
            elif len(aud) == 1:
                maps.extend(["-map", "0:a", "-c:a", "libopus", "-ar", "48000", "-ac", "2", "-b:a", "128k", "-application", "lowdelay"])
            if vc == "nvenc":
                v_args = ["-c:v", "h264_nvenc", "-preset", "p1", "-tune", "ull", "-zerolatency", "1", "-rc", "cbr", "-bf", "0", "-g", "60", "-forced-idr", "1", "-b:v", br, "-maxrate", br, "-bufsize", "400k", "-delay", "0"]
            elif vc == "amf":
                v_args = ["-c:v", "h264_amf", "-usage", "ultralowlatency", "-quality", "speed", "-rc", "cbr", "-g", "60", "-b:v", br, "-maxrate", br, "-bufsize", "400k"]
            elif vc == "qsv":
                v_args = ["-c:v", "h264_qsv", "-preset", "veryfast", "-low_power", "1", "-bf", "0", "-g", "60", "-b:v", br, "-maxrate", br, "-bufsize", "400k"]
            else:
                v_args = ["-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-bf", "0", "-g", "60", "-b:v", br, "-maxrate", br, "-bufsize", "400k"]
            cmd.extend(["-filter_complex", fc] + maps + v_args + ["-flush_packets", "1", "-rtsp_transport", "udp", "-f", "rtsp", f"rtsp://publisher:{pub_pass}@127.0.0.1:18554/{stream_id}"])
            mtx_env = os.environ.copy()
            mtx_env.update({
                "MTX_RTSPADDRESS": "127.0.0.1:18554", "MTX_RTPADDRESS": "127.0.0.1:18000", "MTX_RTCPADDRESS": "127.0.0.1:18001",
                "MTX_WEBRTCADDRESS": f"{bind_ip}:18889", "MTX_WEBRTCLOCALUDPADDRESS": f"{bind_ip}:18189",
                "MTX_RTMP": "no", "MTX_HLS": "no", "MTX_SRT": "no",
                "MTX_AUTHINTERNALUSERS_0_USER": "any",
                "MTX_AUTHINTERNALUSERS_0_IPS": phone_ip or "127.0.0.1",
                "MTX_AUTHINTERNALUSERS_0_PERMISSIONS_0_ACTION": "read",
                "MTX_AUTHINTERNALUSERS_1_USER": "publisher", "MTX_AUTHINTERNALUSERS_1_PASS": pub_pass,
                "MTX_AUTHINTERNALUSERS_1_IPS": "127.0.0.1",
                "MTX_AUTHINTERNALUSERS_1_PERMISSIONS_0_ACTION": "publish"
            })
            p_mtx = subprocess.Popen([MEDIAMTX_EXE], cwd=os.path.dirname(MEDIAMTX_EXE), env=mtx_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN)
            threading.Thread(target=self._pipe_log, args=(p_mtx.stdout, "MTX: ", ("ERR",)), daemon=True).start()
            time.sleep(1.2)
            p_ff = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NO_WIN)
            threading.Thread(target=self._pipe_log, args=(p_ff.stdout, "FF: ", ("Error", "failed")), daemon=True).start()
            self.stream_procs = [p_mtx, p_ff]
            if mode == "usb" and ADB_EXE:
                subprocess.run([ADB_EXE, "-d", "reverse", "tcp:18889", "tcp:18889"], creationflags=NO_WIN)
                url = "http://" + "127.0.0.1" + f":18889/{stream_id}"
            else:
                url = f"http://{bind_ip}:18889/{stream_id}"
            self._pc_stream_url = url
            self.after(0, self._refresh_pc_badge)
            self.log("[OK] Стрим запущен (URL скрыт режимом конфиденциальности)." if self.privacy_var.get() else f"[OK] Откройте в браузере телефона: {url}")
            if ADB_EXE:
                t_args = ["-d"] if mode == "usb" else (["-s", self.wifi_target] if self.wifi_target else [])
                if t_args:
                    subprocess.run([ADB_EXE] + t_args + ["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url], creationflags=NO_WIN)

    def _stop_pc_procs_locked(self):
        for p in getattr(self, "stream_procs", []):
            if p and p.poll() is None:
                subprocess.run([TASKKILL_EXE, "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=NO_WIN)
        self.stream_procs = []
        self._pc_stream_url = ""
        if ADB_EXE:
            try:
                subprocess.run([ADB_EXE, "-d", "reverse", "--remove", "tcp:18889"], capture_output=True, timeout=2, creationflags=NO_WIN)
            except Exception:
                pass
        time.sleep(0.4)

    def _stop_pc_procs(self):
        with self._stream_lock:
            self._stop_pc_procs_locked()

    def stop_pc_stream(self):
        if getattr(self, "_stream_busy", False):
            return self.log("[!] Дождитесь завершения текущей операции...")
        self._stream_busy = True
        def _bg():
            try:
                self._stop_pc_procs()
                self.after(0, self._refresh_pc_badge)
            finally:
                self._stream_busy = False
        threading.Thread(target=_bg, daemon=True).start()

if __name__ == "__main__":
    SeraphimApp().mainloop()

