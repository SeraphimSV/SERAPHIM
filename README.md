# SERAPHIM v3.8.0

**Автономный комбайн для Windows и Android (без облаков, аккаунтов и сторонних приложений на смартфоне).**

Позволяет управлять смартфоном с ПК по Wi-Fi, USB и Hotspot, использовать камеру телефона как 4K/1080p веб-камеру, мгновенно обмениваться файлами, а также транслировать экран и звук ПК (или мини-ПК без монитора) прямо в браузер смартфона с аппаратным ускорением видеокарты.

---

## 📦 Варианты релиза

1. **`SERAPHIM_Setup_v3.8.0.exe` (Основная сборка «Всё включено»)**
   * Готова к работе сразу после установки без консоли и докачки компонентов.
   * Включает скомпилированный `SERAPHIM.exe`, открытый исходный код `seraphim.py`, все необходимые утилиты (`scrcpy`, `adb`, `ffmpeg`, `mediamtx`) и файл лицензий `THIRD-PARTY-LICENSES.txt`.
2. **`SERAPHIM_Pro_WinGet_v3.8.0.exe` (Сборка для продвинутых пользователей / WinGet)**
   * Компактный установщик, содержащий только `SERAPHIM.exe`, исходный код `seraphim.py`, `README.md` и `THIRD-PARTY-LICENSES.txt`.
   * Автоматически находит и использует официальные пакеты, установленные пользователем через **Microsoft WinGet**.

### Установка зависимостей для версии `Pro (WinGet)`
Откройте **PowerShell** и выполните одну команду (установит `scrcpy` + `adb`, `FFmpeg` и `MediaMTX` из официальных репозиториев):

```powershell
winget install -e --id Genymobile.scrcpy; winget install -e --id Gyan.FFmpeg; winget install -e --id bluenviron.mediamtx
```

---

## ✨ Возможности

* **🏠 Wi-Fi управление (Android 11+):** автопоиск смартфона в локальной сети (mDNS + умный поиск портов), спаривание по 6-значному коду и запуск экрана до **120 FPS / H.265**.
* **🔌 USB и Точка доступа (Hotspot):** подключение по кабелю с удержанием экрана или работа в полевых условиях через модем телефона без роутера.
* **📷 Веб-камера 4K / 1080p:** вывод основной, фронтальной или широкоугольной камеры телефона на ПК с минимальной задержкой.
  * *💡 Подсказка: звук или микрофон с камеры телефона можно переключить или отключить во вкладке «Опции».*
* **🔴 Прямая запись на диск ПК:** запись видео с камеры смартфона сразу в `.mp4` без забивания памяти телефона.
  * *💡 Чтобы избежать потери записи при разрыве сети, надёжнее открыть вкладку «Камера» и писать через OBS.*
* **📦 Seraphim Drop:** быстрый двусторонний обмен папками и файлами между смартфоном и ПК с индикатором прогресса, скорости и защитой от случайной перезаписи файлов.
  * *📁 Важно: для корректной отправки файлов предварительно поместите их в папку и передавайте папкой.*
* **🖥️ Мост «ПК → Телефон» (WebRTC):**
  * Трансляция экрана и звука ПК/мини-ПК прямо в стандартный браузер смартфона (без установки приложений на Android).
  * Автоматическое аппаратное кодирование под вашу видеокарту: **NVIDIA (Zero-Copy NVENC)**, **AMD Radeon (AMF)**, **Intel (QuickSync)** и программный резерв (`x264`).
  * Идеально подходит для **мини-ПК (Headless-режим без монитора)** — смартфон превращается в беспроводной или проводной экран.
* **🌐 Двуязычный интерфейс и конфиденциальность:** мгновенное переключение **Русский / English** и шторка скрытия IP-адресов и логов на экране.

---

## 🛡️ Настройка Брандмауэра Windows для режима «ПК → Телефон» (по Wi-Fi)

При подключении **по кабелю (USB)** разрешение Брандмауэра не требуется — порт пробрасывается напрямую по проводу.

Если при запуске трансляции **по Wi-Fi** плеер на телефоне не открывается, разрешите входящие подключения для `mediamtx.exe` **только в частных (домашних) сетях**:

* **Для основной версии `Setup`** — при первом запуске Wi-Fi стрима нажмите **«Разрешить доступ»** (только для частных сетей) в стандартном окне Защитника Windows, которое появится автоматически.
* **Для версии `Pro (WinGet)`** — выполните в **PowerShell от имени Администратора**:
  ```powershell
  \$mtx = (Get-ChildItem "\(env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Filter "mediamtx.exe" -Recurse \vert{} Select-Object -First 1).FullName; if (\)mtx) { Remove-NetFirewallRule -DisplayName "Seraphim MediaMTX" -ErrorAction SilentlyContinue; New-NetFirewallRule -DisplayName "Seraphim MediaMTX" -Direction Inbound -Program \$mtx -Action Allow -Profile Private } else { Write-Warning "Файл mediamtx.exe не найден." }
  ```

---

## ⚠️ Правила безопасности

* **Wi-Fi отладка и стрим ПК:** используйте Wi-Fi отладку и трансляцию экрана ПК только в домашней сети! В общественных сетях (кафе, ТЦ, аэропорты) используйте только подключение по **USB**.
* **Режим Hotspot:** после использования точки доступа порт `5555` остаётся открытым на смартфоне до перезагрузки. Обязательно перезагрузите телефон перед подключением к публичным Wi-Fi сетям.
* **Шифрование и доступ:** видеопоток в режиме «ПК → Телефон» шифруется по стандарту WebRTC (**DTLS-SRTP / AES-128**), защищён одноразовым 128-битным токеном и жёстко привязан к локальному IP-адресу вашего смартфона.
* **Режим конфиденциальности:** шторка скрывает IP и логи только визуально на экране. Не копируйте и не передавайте текст логов посторонним лицам.

---

## 📄 Лицензии
Исходный код `seraphim.py` включён в состав каждого релиза. Информация о лицензиях используемых open-source утилит (`scrcpy`, `ADB`, `MediaMTX`, `FFmpeg`) находится в файле `THIRD-PARTY-LICENSES.txt`.
---

# 🇺🇸 English

**Autonomous Windows & Android control suite (no cloud, no accounts, and no companion apps required on your phone).**

Control your Android smartphone from a PC over Wi-Fi, USB, or Hotspot, use your phone's camera as a 4K/1080p webcam, transfer files seamlessly, and stream your PC (or headless Mini-PC) screen and audio directly to your phone's browser with hardware GPU acceleration.

---

## 📦 Release Editions

1. **`SERAPHIM_Setup_v3.8.0.exe` (All-in-One Setup)**
   * Ready to run right after installation with zero extra downloads.
   * Bundles `SERAPHIM.exe`, full open-source code (`seraphim.py`), all required engines (`scrcpy`, `adb`, `ffmpeg`, `mediamtx`), and `THIRD-PARTY-LICENSES.txt`.
2. **`SERAPHIM_Pro_WinGet_v3.8.0.exe` (Advanced / WinGet Edition)**
   * Lightweight installer containing only `SERAPHIM.exe`, open-source `seraphim.py`, `README.md`, and `THIRD-PARTY-LICENSES.txt`.
   * Automatically detects and uses official packages installed via **Microsoft WinGet**.

### Installing Dependencies for `Pro (WinGet)` Edition
Open **PowerShell** and run this single command to install `scrcpy` + `adb`, `FFmpeg`, and `MediaMTX` from official repositories:

```powershell
winget install -e --id Genymobile.scrcpy; winget install -e --id Gyan.FFmpeg; winget install -e --id bluenviron.mediamtx
```

---

## ✨ Key Features

* **🏠 Wi-Fi Control (Android 11+):** auto-discovery on LAN (mDNS + smart port scanner), 6-digit pairing, and screen mirroring up to **120 FPS / H.265**.
* **🔌 USB & Phone Hotspot (Tethering):** wired mode with stay-awake support or field operation via phone hotspot without a router.
* **📷 4K / 1080p Webcam:** stream rear, front, or wide-angle phone cameras to your PC with ultra-low latency.
  * *💡 Tip: You can switch or mute phone camera audio/microphone in the "Options" tab.*
* **🔴 Direct PC Recording:** record phone camera footage directly to an `.mp4` file on your PC drive without filling up phone storage.
  * *💡 To prevent recording loss on network drops, it's safer to use the "Camera" tab and record via OBS.*
* **📦 Seraphim Drop:** fast two-way folder and file transfer between your smartphone and PC with real-time progress, speed indicator, and overwrite protection.
  * *📁 Important: For proper file transfer, place your files inside a folder first and send the folder.*
* **🖥️ PC → Phone Bridge (WebRTC):**
  * Stream your PC/Mini-PC screen and system/mic audio straight to your phone's default mobile browser (no Android app needed).
  * Automatic hardware encoding for your GPU: **NVIDIA (Zero-Copy NVENC)**, **AMD Radeon (AMF)**, **Intel (QuickSync)**, and software fallback (`x264`).
  * Ideal for **Mini-PCs (Headless setups without a monitor)** — turns your phone into a wireless or wired display.
* **🌐 Bilingual UI & Privacy Mode:** instant **Русский / English** switching and a privacy cover to hide IP addresses and logs on screen.

---

## 🛡️ Windows Firewall Setup for "PC → Phone" (Wi-Fi Mode)

When using **Wired Only (USB)** mode, no firewall rule is needed — traffic is tunneled directly over USB.

If the mobile player fails to load over **Wi-Fi**, allow inbound connections for `mediamtx.exe` on **Private (home) networks only**:

* **For `Setup` (All-in-One) Edition** — click **Allow access** (Private networks only) in the Windows Defender Firewall prompt that pops up automatically on first launch.
* **For `Pro (WinGet)` Edition** — run in **PowerShell as Administrator**:
  ```powershell
  \$mtx = (Get-ChildItem "\(env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Filter "mediamtx.exe" -Recurse \vert{} Select-Object -First 1).FullName; if (\)mtx) { Remove-NetFirewallRule -DisplayName "Seraphim MediaMTX" -ErrorAction SilentlyContinue; New-NetFirewallRule -DisplayName "Seraphim MediaMTX" -Direction Inbound -Program \$mtx -Action Allow -Profile Private } else { Write-Warning "mediamtx.exe not found." }
  ```

---

## ⚠️ Security Guidelines

* **Wi-Fi Debugging & PC Streaming:** use Wi-Fi debugging and PC screen streaming on home networks only! On public Wi-Fi (cafes, malls, airports), use **USB** mode exclusively.
* **Hotspot Mode:** port `5555` remains open on your Android device after using Hotspot mode until reboot. Always reboot your phone before joining public Wi-Fi networks.
* **Encryption & Access Control:** the "PC → Phone" stream is encrypted via WebRTC (**DTLS-SRTP / AES-128**), protected by a one-time 128-bit session token, and strictly locked to your phone's local IP address.
* **Privacy Mode:** the privacy cover hides IPs and logs visually on screen only. Do not copy or share log contents with others.

---

## 📄 Licenses
The full source code (`seraphim.py`) is included with every release. License details for bundled/external open-source components (`scrcpy`, `ADB`, `MediaMTX`, `FFmpeg`) are available in `THIRD-PARTY-LICENSES.txt`.
