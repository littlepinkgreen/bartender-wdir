"""PySide6打印、检索、设置页面测试；不会启动Bartender，也不会使用真实数据库。"""
import csv
import json
import os
import sys
import time
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qt_base import SERIALS, QtCase, app
from PySide6.QtCore import QDate, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QScrollArea

from core import bartender, config, expiration, passwords
from core.common import open_db, print_db_path, scan_db_path
from qt_app import files, print_page


class PagesTest(QtCase):
    def setUp(self):
        self.printers = mock.patch.object(config, "get_system_printers", lambda: ["打印机A", "打印机B"])
        self.printers.start()
        self.addCleanup(self.printers.stop)
        # 双重保险：任何情况下测试都不能真正启动程序或发送按键
        blocked = mock.Mock(side_effect=AssertionError("测试中不允许启动Bartender"))
        for target, name in ((bartender.subprocess, "Popen"), (bartender.pyautogui, "press"), (bartender.pyautogui, "hotkey")):
            patcher = mock.patch.object(target, name, blocked)
            patcher.start()
            self.addCleanup(patcher.stop)
        super().setUp()

    def wait(self, condition):
        deadline = time.monotonic() + 5
        while not condition():
            self.assertLess(time.monotonic(), deadline, "等待超时")
            QTest.qWait(20)

    def query(self, path, sql):
        with open_db(path) as conn:
            return conn.execute(sql).fetchall()

    # ---------------- 打印 ----------------

    def open_print(self):
        self.write_config(work_dir=self.dir, db_dir=self.dir, check_path="")
        self.window.config = config.load_config()
        self.answer("wrong", None, passwords.PRINT)
        self.click(self.window.menu.print_tile)
        self.assertIs(self.window.pages.currentWidget(), self.window.printing)
        self.assertEqual([t for t, _ in self.seen], ["权限", "错误", "权限"])
        self.seen.clear()
        page = self.window.printing
        page.month.choose(2027, 2)
        return page

    def fill(self, entry, text):
        entry.clear()
        QTest.keyClicks(entry, text)

    def prepare(self, page, *answers):
        self.seen.clear()
        self.answer(*(answers or (None,)))
        self.click(page.check_button)
        return self.seen[0]

    def start(self, page, *answers, failures=(), button=None):
        """点击打印；failures为各次等待依次发生的错误，None表示成功"""
        self.seen.clear()
        steps = self.answer(*answers)
        outcomes = list(failures) or [None]
        self.calls = calls = []

        def wait_ready(config, existing, progress, stopped):
            calls.append("wait")
            progress(3)
            error = outcomes.pop(0)
            if error:
                raise error
            return "window"
        with mock.patch.object(bartender, "launch", lambda c: calls.append("launch") or set()), \
                mock.patch.object(bartender, "open_windows", lambda: self.windows), \
                mock.patch.object(bartender, "wait_ready", wait_ready), \
                mock.patch.object(bartender, "send_print", lambda w, s: calls.append("send")):
            self.click(button or page.print_button)
            self.wait(lambda: not steps and not app.activeModalWidget() and not page.busy and page.area.isEnabled())
        return calls

    windows = {}

    def printed(self):
        return [r[0] for r in self.query(print_db_path(self.dir), "SELECT serial FROM printed_serials")]

    def test_preview_follows_every_field(self):
        page = self.open_print()
        self.assertEqual(page.preview.text(), "YB5202702" + "02" + "12" + "0000001" + "C0301A" + "1" + " " * 11)
        self.assertEqual((page.h_end.text(), page.model.text()), ("0004000", "C0301A"))
        for e, volt in (("1", "2"), ("4", "3"), ("0", "1")):
            for f, capacity in (("3", "060"), ("4", "120"), ("2", "030")):
                for g in ("Z ", "12"):
                    for key, value in (("E", e), ("F", f), ("G", g)):
                        self.click(page.options[key].buttons[value])
                        self.assertTrue(page.options[key].buttons[value].isChecked())
                    self.assertEqual(page.preview.text(), f"YB5202702{e}{f}{g}0000001C{capacity}{volt}A1" + " " * 11)
        enabled = {k: [v for v, b in g.buttons.items() if b.isEnabled()] for k, g in page.options.items()}
        self.assertEqual(enabled, {"E": ["0", "1", "4"], "F": ["2", "3", "4"], "J": ["1"], "G": ["12", "Z "]})
        self.fill(page.k, "ab")
        self.fill(page.l, "cdefghi")
        self.fill(page.h_start, "25")
        self.fill(page.h_amount, "10")
        self.assertEqual(page.preview.text(), "YB520270202120000025C0301A1AB   CDEFGH")
        self.assertEqual(page.h_end.text(), "0000034")
        self.fill(page.h_start, "x")
        self.assertEqual(page.h_end.text(), "")
        self.assertEqual(self.prepare(page), ("错误", "起始制造编号和连续打印数量必须为数字！"))
        self.shot("print")

    def test_print_flow(self):
        page = self.open_print()
        self.fill(page.h_amount, "3")
        self.fill(page.k, "k")
        self.assertFalse(page.print_button.isEnabled())
        self.assertEqual(self.prepare(page)[0], "打印准备就绪")
        self.assertTrue(page.print_button.isEnabled())
        self.shot("print_ready")
        with open("test.json", encoding="utf-8") as f:
            self.assertEqual(json.load(f), [{"A": "Y", "B": "B5", "C": "2027", "D": "02", "E": "0", "F": "2", "G": "12",
                                             "H": "0000003", "I": "C0301A", "J": "1", "K": "K    ", "L": " " * 6,
                                             "AMOUNT": "3", "PRINTER": "p"}])
        for change in (lambda: self.fill(page.l, "z"), lambda: self.fill(page.h_amount, "3"),
                       lambda: self.click(page.options["E"].buttons["1"]), lambda: self.click(page.options["E"].buttons["0"]),
                       lambda: page.month.choose(2027, 3), lambda: page.month.choose(2027, 2),
                       lambda: page.export_start.choose(QDate(2026, 12, 1))):
            page.l.setText("q")  # 任何修改都要求重新检测
            page.l.setText("")
            self.prepare(page)
            self.assertTrue(page.print_button.isEnabled())
            change()
            self.assertFalse(page.print_button.isEnabled())
        self.prepare(page)

        self.assertEqual(self.start(page, None), ["launch", "wait", "send"])
        self.assertEqual(page.starter.config, self.window.config)
        self.assertEqual(self.seen, [("注意", "请在打印完毕后关闭Bartender标签软件！")])
        self.assertEqual((page.check_button.isEnabled(), page.print_button.isEnabled()), (True, False))
        self.assertEqual(self.printed(), [f"YB520270202120{i:06d}C0301A1K          " for i in (1, 2, 3)])

        self.assertEqual(self.prepare(page), ("序列重复", "与打印记录库存在重复！\n最大重复H序号为:3\n现将起始序号设为:4"))
        self.assertEqual((page.h_start.text(), page.h_end.text()), ("4", "0000006"))
        self.assertFalse(page.print_button.isEnabled())
        with open_db(scan_db_path(self.dir)) as conn:
            conn.execute("INSERT INTO valid_serials (serial) VALUES ('YB520270202120000005C0301A1K          ')")
        title, message = self.prepare(page)
        self.assertEqual(title, "序列重复")
        self.assertIn("已入库，禁止打印", message)
        self.assertFalse(page.print_button.isEnabled())

    def test_after_printing(self):
        page = self.open_print()
        self.fill(page.h_amount, "2")
        check = os.path.join(self.dir, "check.xlsm")
        open(check, "w").close()
        self.window.config["check_path"] = check
        for answer, opened in ((None, [mock.call(check)]), (Qt.Key_Escape, [])):
            self.prepare(page)
            with mock.patch.object(print_page.os, "startfile") as startfile:
                self.start(page, answer, None)
            self.assertEqual([t for t, _ in self.seen], ["点检", "注意"])
            self.assertEqual(startfile.mock_calls, opened)
            self.fill(page.h_start, "10")

    def test_wait_and_resend(self):
        page = self.open_print()
        self.fill(page.h_amount, "1")
        late, lost = bartender.LaunchError("timeout", "超时"), bartender.LaunchError("focus", "焦点")
        self.prepare(page)
        # 超时后继续等待，成功后只登记一次
        self.assertEqual(self.start(page, None, None, None, failures=[late, lost, None]),
                         ["launch", "wait", "wait", "wait", "send"])
        self.assertEqual([t for t, _ in self.seen], ["BarTender未就绪", "BarTender未就绪", "注意"])
        self.assertEqual(len(self.printed()), 1)
        self.assertIn("已发送", page.status.text())
        self.shot("print_sent")
        # 没有反应时重新发送：先确认，不重新登记；Bartender已关闭时重新启动
        self.assertEqual(self.start(page, Qt.Key_Escape, button=page.resend_button), [])
        self.windows = {1: "window"}
        self.assertEqual(self.start(page, None, None, button=page.resend_button), ["wait", "send"])
        self.windows = {}
        self.assertEqual(self.start(page, None, None, button=page.resend_button), ["launch", "wait", "send"])
        self.assertEqual(self.seen[0][0], "重新发送")
        self.assertEqual(len(self.printed()), 1)
        # 选择停止后仍可重新发送；生成新任务后不能再重发旧任务
        self.assertEqual(self.start(page, None, Qt.Key_Escape, button=page.resend_button, failures=[late]), ["launch", "wait"])
        self.assertIn("未发送", page.status.text())
        self.assertTrue(page.resend_button.isVisible() and page.check_button.isEnabled())
        self.prepare(page)  # 重复：仍保留
        self.assertTrue(page.status_bar.isVisible())
        self.prepare(page)
        self.assertFalse(page.status_bar.isVisible())
        self.start(page, None, failures=[RuntimeError("其他错误")])
        self.assertIn("其他错误", self.seen[0][1])

    def test_locked_while_waiting(self):
        page = self.open_print()
        self.fill(page.h_amount, "1")
        self.prepare(page)

        def wait_ready(config, existing, progress, stopped):
            progress(12)
            while not stopped():
                QTest.qSleep(20)
            raise bartender.LaunchError("stopped", "已停止")
        with mock.patch.object(bartender, "launch", lambda c: set()), mock.patch.object(bartender, "wait_ready", wait_ready):
            self.click(page.print_button)
            self.wait(lambda: "12 秒" in page.status.text())
            self.shot("print_waiting")
            self.assertTrue(page.busy)
            self.assertFalse(page.check_button.isEnabled() or page.area.isEnabled() or page.header.isEnabled())
            self.window.close()
            self.assertTrue(self.window.isVisible())
            self.click(page.stop_button)
            self.wait(lambda: not page.busy and page.area.isEnabled())
        self.assertIn("未发送", page.status.text())

    def test_month_picker(self):
        page = self.open_print()
        now = datetime.now()
        self.click(page.month)
        self.assertEqual((page.month.panel.year, page.month.panel.selected), (2027, (2027, 2)))
        self.assertEqual([m for m, b in page.month.panel.months.items() if b.isChecked()], [2])
        self.shot("month_panel", page.month.panel)
        self.click(page.month.panel.forward)
        self.assertEqual([m for m, b in page.month.panel.months.items() if b.isChecked()], [])
        self.click(page.month.panel.months[11])
        self.assertFalse(page.month.panel.isVisible())
        self.assertEqual((page.fields.C, page.fields.D, page.month.text()), ("2028", "11", "2028年11月  ▾"))
        self.assertIn("YB5202811", page.preview.text())
        self.assertTrue(page.reminder.isVisible())
        self.shot("print_reminder")
        self.click(page.month)
        self.click(page.month.panel.today)
        self.assertEqual((page.fields.C, page.fields.D), (now.strftime("%Y"), now.strftime("%m")))
        self.assertFalse(page.reminder.isVisible())
        for year, blocked in ((2000, page.month.panel.back), (2099, page.month.panel.forward)):
            page.month.panel.show_month(year, 1)
            self.assertFalse(blocked.isEnabled())

    def test_print_problems(self):
        page = self.open_print()
        self.window.config["db_dir"] = ""
        self.assertIn("未设置数据库目录", self.prepare(page)[1])
        self.window.config.update(db_dir=self.dir, work_dir=os.path.join(self.dir, "missing"))
        self.assertIn("生成任务失败", self.prepare(page)[1])
        self.assertFalse(page.print_button.isEnabled())

    def test_print_export(self):
        page = self.open_print()
        self.answer(None)
        self.click(page.export_button)
        self.assertEqual(self.seen.pop()[0], "文件不存在")
        self.assertFalse(os.path.exists(print_db_path(self.dir)))
        with open_db(print_db_path(self.dir)) as conn:
            conn.execute("CREATE TABLE printed_serials (serial TEXT PRIMARY KEY, dump_time TIMESTAMP, notes TEXT)")
            conn.executemany("INSERT INTO printed_serials VALUES (?,?,'正常打印')",
                             [(f"S{d}", f"2026-12-{d} 04:00:00") for d in range(10, 15)])
        page.export_start.choose(QDate(2026, 12, 11))
        page.export_end.choose(QDate(2026, 12, 13))
        out = os.path.join(self.dir, "out.csv")
        names = []
        with mock.patch.object(files, "save_csv", lambda parent, name: names.append(name) or out):
            self.answer(None)
            self.click(page.export_button)
        self.assertEqual(names, ["打印记录-2026-12-11至2026-12-13.csv"])
        self.assertEqual(self.seen, [("成功", "范围 2026-12-11 至 2026-12-13 导出完成。\n共 3 条记录。")])
        with open(out, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual((rows[0], [r[0] for r in rows[1:]]), (["打印序列号", "批量打印时间", "打印状态"], ["S11", "S12", "S13"]))

    # ---------------- 检索 ----------------

    def test_search_and_notes(self):
        with open_db(print_db_path(self.dir)) as conn:
            conn.execute("CREATE TABLE printed_serials (serial TEXT PRIMARY KEY, dump_time TIMESTAMP, notes TEXT)")
            conn.executemany("INSERT INTO printed_serials VALUES (?,'2026-12-01 01:00:00','正常打印')", [("AB  C",), ("P2",)])
        with open_db(scan_db_path(self.dir)) as conn:
            conn.execute("INSERT INTO valid_serials VALUES ('AB  C','2026-12-02 02:00:00','入库')")
            conn.execute("INSERT INTO waste_serials VALUES ('W1','2026-12-03 03:00:00','重复')")
        self.click(self.window.menu.search_tile)
        page = self.window.search
        self.assertIs(self.window.pages.currentWidget(), page)

        def find(text):
            page.entry.clear()
            self.scan(text)
            return [page.results[k].text() for k in ("print_status", "scan_status", "print_time", "scan_time",
                                                     "print_notes", "scan_notes")]
        self.answer(None)
        find("")
        self.assertEqual(self.seen.pop(), ("提示", "请输入序列号"))
        self.assertEqual(find("nothing"), ["否", "否", "", "", "", ""])
        self.assertFalse(page.edit_button.isEnabled())
        self.assertEqual(find("W1"), ["否", "是（重复）", "", "2026-12-03 03:00:00", "", "重复"])
        self.assertEqual(find("ABC"), ["是", "是", "2026-12-01 01:00:00", "2026-12-02 02:00:00", "正常打印", "入库"])
        self.shot("search")

        for steps in ((Qt.Key_Escape,), ("wrong", None)):
            self.answer(*steps)
            self.click(page.edit_button)
            self.assertTrue(page.results["print_notes"].isReadOnly())
            self.assertFalse(page.save_button.isEnabled())
        self.answer(passwords.SCAN_ADMIN, None)
        self.click(page.edit_button)
        self.assertFalse(page.results["print_notes"].isReadOnly() or page.results["scan_notes"].isReadOnly())
        self.assertTrue(page.results["print_status"].isReadOnly())
        page.results["print_notes"].setText(" 新备注1 ")
        page.results["scan_notes"].setText("新备注2")
        self.shot("search_edit")
        self.answer(None)
        self.click(page.save_button)
        self.assertEqual((page.save_button.isEnabled(), page.edit_button.isEnabled()), (False, True))
        self.assertTrue(page.results["print_notes"].isReadOnly())
        self.assertEqual(self.query(print_db_path(self.dir), "SELECT serial, notes FROM printed_serials"),
                         [("AB  C", "新备注1"), ("P2", "正常打印")])
        self.assertEqual(self.query(scan_db_path(self.dir), "SELECT notes FROM valid_serials UNION ALL SELECT notes FROM waste_serials"),
                         [("新备注2",), ("重复",)])

        find("P2")  # 只在一侧找到时，只能修改该侧
        self.answer(passwords.SCAN_ADMIN, None)
        self.click(page.edit_button)
        self.assertEqual((page.results["print_notes"].isReadOnly(), page.results["scan_notes"].isReadOnly()), (False, True))
        find("W1")  # 重新检索即退出编辑
        self.assertTrue(page.results["print_notes"].isReadOnly())
        self.assertFalse(page.save_button.isEnabled())

    # ---------------- 设置 ----------------

    def test_settings(self):
        os.remove("config.json")
        self.window.config = {}
        page = self.window.settings
        self.assertEqual(page.entries["db_dir"].text(), self.dir)
        for tile in (self.window.menu.print_tile, self.window.menu.scan_tile):
            self.window.show_menu()
            self.answer(None)
            self.click(tile)
            self.assertEqual(self.seen.pop(), ("配置不全", "请先完成路径设置！"))
            self.assertIs(self.window.pages.currentWidget(), page)
        self.wait(lambda: page.printer.count() == 3)
        self.assertEqual([page.printer.itemText(i) for i in range(3)], ["p", "打印机A", "打印机B"])
        self.assertEqual(page.printer.currentText(), "p")
        page.printer.setCurrentText("打印机B")

        page.entries["bt_exe"].clear()
        self.answer(None)
        self.click(page.save_button)
        self.assertEqual(self.seen.pop(), ("提示", "基本设置不能为空！"))
        self.assertFalse(os.path.exists("config.json"))
        other = os.path.join(self.dir, "其他")
        os.mkdir(other)
        buttons = [b for b in page.findChildren(type(page.save_button)) if b.text() == "浏览"]
        with mock.patch.object(QFileDialog, "getOpenFileName", lambda *a: ("D:/BarTend.exe", "")), \
                mock.patch.object(QFileDialog, "getExistingDirectory", lambda *a: other):
            self.click(buttons[2])
            self.click(buttons[3])
        with mock.patch.object(QFileDialog, "getExistingDirectory", lambda *a: ""):
            self.click(buttons[0])  # 取消时保持原值
        self.answer(None)
        self.click(page.save_button)
        self.assertEqual(self.seen.pop(), ("成功", "设置已保存"))
        expected = {"work_dir": "w", "btw_path": "b", "bt_exe": "D:/BarTend.exe", "db_dir": other, "check_path": "",
                    "printer": "打印机B"}
        with open("config.json", encoding="utf-8") as f:
            self.assertEqual(f.read(), json.dumps([expected], indent=4, ensure_ascii=False))
        self.shot("settings")
        self.window.show_menu()
        self.open_scan()  # 新数据库立即可用
        self.scan(SERIALS[0])
        self.assertEqual(self.query(scan_db_path(other), "SELECT serial FROM valid_serials"), [(SERIALS[0],)])

    def test_stray_scan_changes_nothing(self):
        page = self.open_print()
        before = page.fields
        self.scan(SERIALS[0])
        self.assertEqual(page.fields, before)
        self.window.show_menu()
        self.click(self.window.menu.settings_tile)
        before = {k: e.text() for k, e in self.window.settings.entries.items()}
        self.scan(SERIALS[0])
        self.assertEqual({k: e.text() for k, e in self.window.settings.entries.items()}, before)

    def test_expired(self):
        expiration.save_expiration_date(expiration.datetime(2020, 1, 1))
        menu = self.window.menu
        menu.refresh()
        self.assertEqual([t.isEnabled() for t in (menu.print_tile, menu.scan_tile, menu.search_tile, menu.settings_tile)],
                         [False, False, True, False])

    def test_small_screen(self):
        page = self.open_print()
        page.set_waiting(False)  # 显示状态栏时也应完整显示
        for current, controls in ((page, [page.resend_button, page.check_button, page.print_button, page.preview]),
                                  (self.window.search, [self.window.search.save_button]),
                                  (self.window.settings, [self.window.settings.save_button])):
            self.window.pages.setCurrentWidget(current)
            self.window.resize(1346, 688)
            app.processEvents()
            self.assertEqual((self.window.width(), self.window.height()), (1346, 688))
            for control in controls:
                corner = control.mapTo(self.window, QPoint(control.width(), control.height()))
                self.assertTrue(corner.x() <= 1346 and corner.y() <= 688)
        area = page.findChild(QScrollArea)
        self.window.pages.setCurrentWidget(page)
        self.assertGreaterEqual(area.viewport().width(), area.widget().minimumSizeHint().width())
        area.ensureWidgetVisible(page.export_button)
        app.processEvents()
        self.assertFalse(page.export_button.visibleRegion().isEmpty())
        self.shot("print_small")


if __name__ == "__main__":
    unittest.main()
