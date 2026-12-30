"""PySide6界面测试的公共部分：临时目录、真实窗口、自动应答对话框（报警声静音）。

设置环境变量 SHOTS=文件夹 时保存各状态截图。
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qt_app import scan_page
from qt_app.main_window import MainWindow
from qt_app.widgets import TextDialog

app = QApplication.instance() or QApplication([])
SERIALS = [f"YB5202701021200000{i:02d}C0301A1KKKKKLLLLLL" for i in range(1, 30)]


class QtCase(unittest.TestCase):
    def setUp(self):
        self.dir, self.cwd = tempfile.mkdtemp(), os.getcwd()
        os.chdir(self.dir)
        self.write_config(db_dir=self.dir)
        self.beeps, self.errors, self.seen = [], [], []
        for target, name, value in ((scan_page.winsound, "Beep", lambda f, d: self.beeps.append(f)),
                                    (scan_page.time, "sleep", lambda s: None),
                                    (scan_page.time, "time", mock.Mock(side_effect=[0, 0, 5, 11] * 50)),
                                    (sys, "excepthook", lambda *e: self.errors.append(e))):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.window = MainWindow()
        self.window.show()
        QTest.qWaitForWindowExposed(self.window)

    def tearDown(self):
        self.window.quitting = True
        self.window.close()
        self.window.deleteLater()
        os.chdir(self.cwd)
        shutil.rmtree(self.dir, ignore_errors=True)
        self.assertEqual(self.errors, [])

    def write_config(self, **values):
        base = dict(work_dir="w", btw_path="b", bt_exe="e", printer="p", db_dir="", check_path="")
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump([dict(base, **values)], f)

    def answer(self, *steps):
        """依次应答对话框：文本=输入后回车，None=直接回车，Qt.Key_Escape=取消"""
        steps = list(steps)

        def tick():
            dialog = QApplication.activeModalWidget()
            if dialog is not None and steps:
                step = steps.pop(0)
                self.seen.append((dialog.windowTitle(), getattr(dialog, "message", None)))
                self.shot(f"dialog_{dialog.windowTitle()}", dialog)
                target = dialog.entry if isinstance(dialog, TextDialog) else dialog
                if isinstance(step, str):
                    # QTest只能模拟ASCII按键，中文直接填入
                    QTest.keyClicks(target, step) if step.isascii() else target.insert(step)
                QTest.keyClick(target, step if isinstance(step, Qt.Key) else Qt.Key_Return)
            if steps:
                QTimer.singleShot(20, tick)
        QTimer.singleShot(20, tick)
        return steps

    def shot(self, name, widget=None):
        if os.environ.get("SHOTS"):
            app.processEvents()
            (widget or self.window).grab().save(os.path.join(os.environ["SHOTS"], name + ".png"))

    def rows(self, table):
        conn = sqlite3.connect("factory_data.db")
        try:
            return conn.execute(f"SELECT serial, notes FROM {table} ORDER BY rowid").fetchall()
        finally:
            conn.close()

    def scan(self, text):
        """像扫码枪一样，把按键发给当前拥有光标的控件"""
        target = self.window.focusWidget()
        QTest.keyClicks(target, text)
        QTest.keyClick(target, Qt.Key_Return)

    def click(self, widget):
        QTest.mouseClick(widget, Qt.LeftButton)

    def open_scan(self):
        self.click(self.window.menu.scan_tile)
        self.assertIs(self.window.pages.currentWidget(), self.window.scan)
        return self.window.scan
