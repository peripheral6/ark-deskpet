"""Restart the deskpet safely from its desktop shortcut."""
import ctypes
import json
import os
import subprocess
import time
from ctypes import wintypes

from single_instance import InstanceLock


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PYW_PATH = os.path.join(BASE_DIR, ".venv", "Scripts", "pythonw.exe")
MAIN_PATH = os.path.join(BASE_DIR, "main.py")
PID_FILE = os.path.join(BASE_DIR, "pet.pid")
SHUTDOWN_FLAG = os.path.join(BASE_DIR, "pet_shutdown.flag")
SETTINGS_PATH = os.path.join(BASE_DIR, "settings.json")

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_TERMINATE = 0x0001
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def pet_is_running():
    probe = InstanceLock(BASE_DIR)
    if probe.acquire():
        probe.close()
        return False
    return True


def read_pet_pid():
    try:
        with open(PID_FILE, encoding="utf-8") as stream:
            return int(stream.read().strip())
    except (OSError, ValueError):
        return None


def process_image(pid):
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(buffer))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
            return None
        return os.path.normcase(os.path.realpath(buffer.value))
    finally:
        kernel32.CloseHandle(handle)


def stop_pet():
    if not pet_is_running():
        return True

    try:
        with open(SHUTDOWN_FLAG, "w", encoding="utf-8") as stream:
            stream.write("1")
    except OSError:
        return False

    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if not pet_is_running():
            return True
        time.sleep(0.25)

    # If graceful shutdown stalled, terminate only the PID recorded by this
    # installation, and only when its executable resolves to this venv's Python.
    pid = read_pet_pid()
    actual = process_image(pid) if pid is not None else None
    try:
        is_pet_python = actual is not None and os.path.samefile(PYW_PATH, actual)
    except OSError:
        is_pet_python = (actual == os.path.normcase(os.path.realpath(PYW_PATH)))
    if not is_pet_python:
        return False

    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [ctypes.c_uint, wintypes.BOOL, wintypes.DWORD]
    kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    handle = kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
    if not handle:
        return False
    try:
        kernel32.TerminateProcess(handle, 1)
    finally:
        kernel32.CloseHandle(handle)

    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        if not pet_is_running():
            return True
        time.sleep(0.25)
    return False


def show_error(message, title):
    ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)


def english_ui():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as stream:
            return json.load(stream).get("subtitle_language") == "en"
    except (OSError, ValueError, TypeError):
        return False


def main():
    english = english_ui()
    title = "Codex Pet" if english else "Codex 桌宠"
    if not stop_pet():
        show_error("The pet did not exit cleanly and its process could not be verified safely. A second instance was not started."
                   if english else "桌宠没有正常退出，且无法安全确认其进程。未启动第二个实例。", title)
        return 1
    try:
        subprocess.Popen(
            [PYW_PATH, MAIN_PATH, "--recover"],
            cwd=BASE_DIR,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except OSError as exc:
        show_error(f"Failed to start the pet: {exc}" if english else f"桌宠启动失败：{exc}", title)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
