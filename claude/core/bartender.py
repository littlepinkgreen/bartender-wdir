"""启动并控制Bartender。"""
import subprocess
import time

import pyautogui
import pygetwindow as gw


def start_printing(config, wait_seconds=5):
    """打开模板并发送打印快捷键（已知问题：等待后窗口仍未出现时报错；发送按键前不确认焦点）"""
    subprocess.Popen(f'"{config.get("bt_exe")}" /AF="{config.get("btw_path")}"', shell=True)
    time.sleep(wait_seconds)
    window = gw.getWindowsWithTitle("Bartender Designer")[0]
    if not window.isActive:
        window.activate()
    pyautogui.press('enter')
    pyautogui.hotkey('ctrl', 'p')
