import os
import json
import sys
import winreg

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(BASE_DIR, "settings.json")
TRAY_PID_FILE = os.path.join(BASE_DIR, "tray.pid")
TRAY_STOP_FLAG = os.path.join(BASE_DIR, "tray_stop.flag")
WATCHER_EXIT_FLAG = os.path.join(BASE_DIR, "watcher_exit.flag")
SHOW_FLAG = os.path.join(BASE_DIR, "pet_show.flag")
HIDE_FLAG = os.path.join(BASE_DIR, "pet_hide.flag")
SHUTDOWN_FLAG = os.path.join(BASE_DIR, "pet_shutdown.flag")
DISABLED_FLAG = os.path.join(BASE_DIR, "pet_disabled.flag")
PYW_PATH = os.path.join(BASE_DIR, ".venv", "Scripts", "pythonw.exe")
WATCHER_PATH = os.path.join(BASE_DIR, "codex_pet_launcher.pyw")
RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "CodexDeskpetWatcher"


def write_flag(path):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("1")
    except OSError:
        pass


def remove_flag(path):
    try:
        os.remove(path)
    except OSError:
        pass


def make_icon():
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(30, 120, 70))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(8, 8, 48, 48)
    painter.setPen(QColor(255, 255, 255))
    font = painter.font()
    font.setPixelSize(30)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignCenter, "C")
    painter.end()
    return QIcon(pix)


def show_pet():
    remove_flag(DISABLED_FLAG)
    write_flag(SHOW_FLAG)


def hide_pet():
    write_flag(HIDE_FLAG)


def close_pet():
    write_flag(DISABLED_FLAG)
    write_flag(SHUTDOWN_FLAG)


def autostart_enabled():
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ
        )
        try:
            winreg.QueryValueEx(key, RUN_VALUE_NAME)
            return True
        except FileNotFoundError:
            return False
        finally:
            winreg.CloseKey(key)
    except OSError:
        return False


def set_autostart(enabled):
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE,
        )
        try:
            if enabled:
                command = f'"{PYW_PATH}" "{WATCHER_PATH}"'
                winreg.SetValueEx(
                    key, RUN_VALUE_NAME, 0, winreg.REG_SZ, command
                )
            else:
                try:
                    winreg.DeleteValue(key, RUN_VALUE_NAME)
                except FileNotFoundError:
                    pass
        finally:
            winreg.CloseKey(key)
        return True
    except OSError:
        return False


def quit_watcher():
    write_flag(WATCHER_EXIT_FLAG)
    QApplication.instance().quit()


def english_ui():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            return json.load(f).get("subtitle_language") == "en"
    except (OSError, ValueError, TypeError):
        return False


def main():
    with open(TRAY_PID_FILE, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    try:
        app = QApplication(sys.argv)
        app.setQuitOnLastWindowClosed(False)
        tray = QSystemTrayIcon(make_icon(), app)
        tray.setToolTip("Ark Codex Deskpet")
        menu = QMenu()
        show_action = QAction(menu)
        show_action.triggered.connect(show_pet)
        close_action = QAction(menu)
        close_action.triggered.connect(close_pet)
        autostart_action = QAction(menu)
        autostart_action.setCheckable(True)
        autostart_action.setChecked(autostart_enabled())
        autostart_action.toggled.connect(set_autostart)
        exit_action = QAction(menu)
        exit_action.triggered.connect(quit_watcher)

        def refresh_menu_language():
            english = english_ui()
            show_action.setText("Show pet" if english else "显示桌宠")
            close_action.setText("Hide pet" if english else "隐藏桌宠")
            autostart_action.setText("Start with Windows" if english else "开机自启动")
            exit_action.setText("Exit" if english else "退出")
            tray.setToolTip("Ark Codex Deskpet" if english else "Ark Codex 桌宠")

        menu.addAction(show_action)
        menu.addAction(close_action)
        menu.addSeparator()
        menu.addAction(autostart_action)
        menu.addSeparator()
        menu.addAction(exit_action)
        menu.aboutToShow.connect(refresh_menu_language)
        refresh_menu_language()
        tray.setContextMenu(menu)
        tray.show()

        timer = QTimer()
        timer.timeout.connect(
            lambda: (
                remove_flag(TRAY_STOP_FLAG),
                QApplication.instance().quit(),
            )
            if os.path.exists(TRAY_STOP_FLAG)
            else None
        )
        timer.start(1000)
        app.exec()
    finally:
        remove_flag(TRAY_PID_FILE)


if __name__ == "__main__":
    main()
