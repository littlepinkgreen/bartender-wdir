"""PySide6扫描页面测试：在临时目录中操作真实窗口和对话框（报警声静音）。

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
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from core import expiration, passwords, scanning
from qt_app import scan_page
from qt_app.main_window import MainWindow
from qt_app.widgets import MessageDialog, TextDialog

app = QApplication.instance() or QApplication([])
SERIALS = [f"YB5202701021200000{i:02d}C0301A1KKKKKLLLLLL" for i in range(1, 30)]


class ScanPageTest(unittest.TestCase):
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

    def test_startup_password(self):
        left = self.answer("wrong", None, Qt.Key_Escape, None, passwords.MAIN)
        self.window.unlock()
        self.assertEqual(left, [])
        self.assertEqual([t for t, _ in self.seen], ["权限", "错误", "权限", "错误", "权限"])
        self.shot("menu")

    def test_scanning(self):
        page = self.open_scan()
        self.assertEqual(page.banner.full_text, "● 系统就绪")
        for serial in SERIALS[:12]:
            self.scan(serial)
        self.assertEqual([r[0] for r in self.rows("valid_serials")], SERIALS[:12])
        shown = [page.history.item(i).text() for i in range(page.history.count())]
        self.assertEqual(shown, SERIALS[11:1:-1])
        self.assertEqual(shown, scanning.recent_serials(self.dir))
        self.assertEqual((page.box_label.text(), page.type_label.text()), ("12", "当前产品类型：C0301A"))
        self.assertEqual(page.today_label.text(), str(scanning.today_count(self.dir)))
        self.assertEqual((page.banner.property("level"), page.banner.full_text), ("success", f"录入成功：{SERIALS[11]}"))
        page.today_label.setText("4000")
        self.shot("scan")
        for text in ("short", "X" * 200):
            self.scan(text)
            self.assertEqual((page.banner.property("level"), page.banner.full_text), ("warning", f"拒收({len(text)}位)：{text}"))
        self.shot("rejected")
        self.assertLessEqual(self.window.width(), 1280)
        before = page.banner.full_text
        self.scan("")
        self.assertEqual(page.banner.full_text, before)
        padded = "YB520270102120000099C0301A1" + " " * 11
        self.scan(padded)
        self.assertEqual(self.rows("valid_serials")[-1][0], padded)

    def test_cursor_stays_in_scan_box(self):
        page = self.open_scan()
        self.assertIs(self.window.focusWidget(), page.entry)
        self.scan(SERIALS[0])
        for widget in (page, page.banner, page.history.viewport(), page.today_label, page.box_label):
            self.click(widget)
            self.assertIs(self.window.focusWidget(), page.entry)
        self.click(page.limit_entry)
        page.limit_entry.setFocus()
        self.click(page.lock_button)
        self.scan(SERIALS[1])
        QTest.keyClicks(page.entry, "half")
        self.window.show_menu()
        self.open_scan().reset_entry()
        self.scan(SERIALS[2])
        self.assertEqual(len(self.rows("valid_serials")), 3)

    def test_duplicate_lock(self):
        page = self.open_scan()
        self.scan(SERIALS[0])
        states = []
        run = scan_page.Alarm.run

        def during(alarm):
            time_limit = time.monotonic() + 5
            while not states and time.monotonic() < time_limit:
                QTest.qSleep(5)
            run(alarm)

        def check():
            QTest.keyClicks(page.entry, SERIALS[5])
            QTest.keyClick(page.entry, Qt.Key_Return)
            self.window.close()
            states.append((page.entry.isEnabled(), page.banner.property("level"), page.entry.text(), self.window.isVisible()))
            self.shot("locked")
        with mock.patch.object(scan_page.Alarm, "run", during):
            left = self.answer(None, "bad", None, Qt.Key_Escape, None, passwords.SCAN_ADMIN, "张三")
            QTimer.singleShot(0, check)
            self.scan(SERIALS[0])
            for _ in range(400):
                QTest.qWait(10)
                if not page.busy:
                    break
        self.assertEqual(states, [(False, "danger", "", True)])
        self.assertEqual(left, [])
        self.assertEqual(self.seen[0], ("重复拦截", f"重复码！内容：{SERIALS[0]}"))
        self.assertEqual(self.beeps, [3000, 4000, 5000] * 2)
        self.assertEqual(self.rows("waste_serials"), [(SERIALS[0], "扫描重复")])
        self.assertEqual(self.rows("unlock_logs"), [(SERIALS[0], "张三")])
        self.assertTrue(page.isEnabled())
        self.scan(SERIALS[1])  # 解锁后无需点击即可继续扫描
        self.assertEqual(len(self.rows("valid_serials")), 2)
        self.assertEqual(page.box_label.text(), "2")

    def test_box_limit_and_clear(self):
        page = self.open_scan()
        for text, expected in (("abc", "100"), ("-1", "1"), ("3", "3")):
            page.limit_entry.setText(text)
            self.click(page.lock_button)
            self.assertEqual((page.limit_entry.text(), page.limit_entry.isEnabled(), page.lock_button.text()), (expected, False, "解锁"))
            if expected != "3":
                self.click(page.lock_button)
                self.assertTrue(page.limit_entry.isEnabled())
        for serial in SERIALS[:4]:
            self.scan(serial)
        self.assertEqual(page.box_label.text(), "1")
        self.answer(Qt.Key_Escape)
        self.click(page.clear_button)
        self.assertEqual(page.box_label.text(), "1")
        self.answer(None)
        self.click(page.clear_button)
        self.assertEqual(page.box_label.text(), "0")

    def test_expired_and_renewal(self):
        menu = self.window.menu
        expiration.save_expiration_date(expiration.datetime(2026, 1, 1))
        with mock.patch.object(expiration, "datetime", wraps=expiration.datetime) as clock:
            clock.now.return_value = expiration.datetime(2026, 2, 1)
            menu.refresh()
            self.assertFalse(menu.scan_tile.isEnabled())
            self.shot("expired")
            self.answer("wrong", None)
            self.click(menu.expiry_label)
            self.assertFalse(menu.scan_tile.isEnabled())
            self.answer(expiration.RENEW_PASSWORD, None)
            self.click(menu.expiry_label)
        self.assertEqual(expiration.load_expiration_date(), expiration.datetime(2026, 2, 28))
        self.assertTrue(menu.scan_tile.isEnabled())

    def test_missing_settings(self):
        self.window.config = {}
        self.answer(None)
        self.click(self.window.menu.scan_tile)
        self.assertEqual(self.seen[0][0], "配置不全")
        self.assertIs(self.window.pages.currentWidget(), self.window.menu)

    def test_close_confirmation(self):
        self.answer(Qt.Key_Escape)
        self.window.close()
        self.assertTrue(self.window.isVisible())
        self.answer(None)
        self.window.close()
        self.assertFalse(self.window.isVisible())

    def test_small_screen(self):
        """1366×768屏幕：所有控件均完整显示"""
        page = self.open_scan()
        self.window.resize(1346, 688)
        app.processEvents()
        self.assertEqual((self.window.width(), self.window.height()), (1346, 688))
        for widget in (page.entry, page.lock_button, page.limit_entry, page.clear_button, page.box_label, page.today_label):
            bottom = widget.mapTo(self.window, QPoint(widget.width(), widget.height()))
            self.assertTrue(bottom.x() <= 1346 and bottom.y() <= 688)
            self.assertGreaterEqual(widget.height(), widget.minimumSizeHint().height())
        self.shot("small")


if __name__ == "__main__":
    unittest.main()
