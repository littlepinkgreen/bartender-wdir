"""启动并控制Bartender。

v5.0固定等待5秒，窗口未出现即失败；现改为等到窗口就绪为止，并在确认焦点后才发送按键。
"""
import ctypes
import os
import subprocess
import time
from ctypes import wintypes

import pyautogui
import pygetwindow as gw

WINDOW_TITLE = "Bartender Designer"
WAIT_SECONDS = 90       # 等待窗口就绪的上限
FOCUS_SECONDS = 10      # 等待窗口切换到前台的上限
# 窗口需保持不变多久才视为就绪
SETTLE_LOADED = 1.5     # 标题中已出现模板名
SETTLE_UNKNOWN = 5      # 标题中没有模板名，无法确认模板是否已打开
SETTLE_EXISTING = 10    # 启动之前就已打开的窗口，新窗口可能仍在启动

user32 = ctypes.WinDLL("user32")
user32.IsHungAppWindow.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]


class LaunchError(Exception):
    """reason: missing=文件不存在，timeout=等待超时，focus=无法切换到前台，stopped=用户停止等待"""
    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def open_windows():
    return {w._hWnd: w for w in gw.getWindowsWithTitle(WINDOW_TITLE)}


def is_responding(window):
    return not user32.IsHungAppWindow(window._hWnd)


def process_id(handle):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    return pid.value


def has_focus(window):
    """前台窗口属于Bartender（包括其弹出的对话框）"""
    front = user32.GetForegroundWindow()
    return bool(front) and process_id(front) == process_id(window._hWnd)


def check_files(config):
    for key, name in (("bt_exe", "Bartender程序"), ("btw_path", "BTW模板")):
        if not os.path.exists(config.get(key) or ""):
            raise LaunchError("missing", f"{name}不存在：{config.get(key)}")


def launch(config):
    """启动Bartender并打开模板，返回启动之前已打开的窗口"""
    check_files(config)
    existing = set(open_windows())
    subprocess.Popen(f'"{config.get("bt_exe")}" /AF="{config.get("btw_path")}"', shell=True)
    return existing


def wait_ready(config, existing=(), progress=lambda seconds: None, stopped=lambda: False, timeout=WAIT_SECONDS):
    """等待Bartender窗口就绪并返回该窗口"""
    template = os.path.splitext(os.path.basename(config.get("btw_path") or ""))[0].lower()

    def rank(window):
        return window._hWnd in existing, not (template and template in window.title.lower())

    start, current, since = time.monotonic(), None, 0
    while True:
        if stopped():
            raise LaunchError("stopped", "已停止等待Bartender")
        now = time.monotonic()
        progress(int(now - start))
        window = min(open_windows().values(), key=rank, default=None)
        state = (window._hWnd, window.title) if window and is_responding(window) else None
        if state != current:
            current, since = state, now
        if state:
            old, unknown = rank(window)
            if now - since >= (SETTLE_EXISTING if old else SETTLE_UNKNOWN if unknown else SETTLE_LOADED):
                return window
        if now - start >= timeout:
            raise LaunchError("timeout", f"等待{timeout}秒后，Bartender仍未就绪")
        time.sleep(.5)


def focus(window, stopped=lambda: False):
    deadline = time.monotonic() + FOCUS_SECONDS
    while not has_focus(window):
        if stopped():
            raise LaunchError("stopped", "已停止等待Bartender")
        if time.monotonic() >= deadline:
            raise LaunchError("focus", "无法将Bartender切换到前台，未发送打印命令")
        try:
            if window.isMinimized:
                window.restore()
            window.activate()
        except gw.PyGetWindowException:
            pass  # 系统暂时不允许切换，稍后重试
        time.sleep(.3)


def send_print(window, stopped=lambda: False):
    """发送打印快捷键；每次按键前都确认焦点，避免误发到其他程序"""
    focus(window, stopped)
    pyautogui.press('enter')
    focus(window, stopped)
    pyautogui.hotkey('ctrl', 'p')
