"""PySide6导出与比对标签页测试（规则本身与v5.0的一致性见 test_core_matches_v5.py）。"""
import csv
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qt_base import SERIALS, QtCase, app
from PySide6.QtCore import QDate, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from core import scanning
from core.common import open_db, scan_db_path
from qt_app import files


class ScanTabsTest(QtCase):
    def tab(self, index):
        page = self.window.scan if self.window.scan.isVisible() else self.open_scan()
        self.click(page.tabs.buttons[index])
        self.assertEqual(page.tabs.stack.currentIndex(), index)
        return (page, page.export, page.compare)[index]

    def dialogs(self, **results):
        """替换文件对话框，记录传入的标题或默认文件名"""
        self.asked = []
        for name, value in results.items():
            patcher = mock.patch.object(files, name, lambda parent, text="", value=value: self.asked.append(text) or value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write(self, name, rows):
        path = os.path.join(self.dir, name)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerows([["h"] * 8] + rows)
        return path

    def read(self, path):
        with open(path, encoding="utf-8-sig", newline="") as f:
            return f.read()

    def test_cursor_and_tabs(self):
        page = self.open_scan()
        for index in (1, 2):
            self.tab(index)
            QTest.keyClicks(self.window.focusWidget(), SERIALS[0])  # 误扫不应写入任何输入框
            QTest.keyClick(self.window.focusWidget(), Qt.Key_Return)
            self.assertEqual((page.entry.text(), page.compare.scan_entry.text()), ("", ""))
            self.assertEqual([r.stepper.entry.text() for r in page.compare.rows.values()], ["1"] * 3)
            self.assertEqual(self.rows("valid_serials"), [])
        self.tab(0)
        self.scan(SERIALS[0])
        self.tab(2)
        self.window.show_menu()
        self.open_scan()
        self.assertEqual(page.tabs.stack.currentIndex(), 0)
        self.assertTrue(page.tabs.buttons[0].isChecked())
        self.scan(SERIALS[1])
        self.assertEqual(len(self.rows("valid_serials")), 2)
        self.tab(2)
        self.window.showMinimized()
        app.processEvents()
        self.window.showNormal()
        app.processEvents()
        self.assertEqual(page.tabs.stack.currentIndex(), 2)

    def test_exports(self):
        tab = self.tab(1)
        with open_db(scan_db_path(self.dir)) as conn:
            for table in ("valid_serials", "waste_serials", "unlock_logs"):
                conn.executemany(f"INSERT INTO {table} VALUES (?,?,?)",
                                 [(f"{table}{d}", f"2026-12-{d} 04:00:00", "备注") for d in range(10, 15)])
        self.assertEqual(tab.start.text_value(), QDate.currentDate().toString("yyyy-MM-dd"))
        self.click(tab.start)
        self.assertTrue(tab.start.calendar.isVisible())
        tab.start.calendar.clicked.emit(QDate(2026, 12, 11))
        self.assertFalse(tab.start.calendar.isVisible())
        self.click(tab.start)
        self.click(tab.start.title)  # 点击年月后可直接跳到某月
        self.assertEqual((tab.start.panel.year, tab.start.panel.selected), (2026, (2026, 12)))
        self.shot("calendar_months", tab.start.stack)
        self.click(tab.start.panel.back)
        self.click(tab.start.panel.months[3])
        self.assertEqual((tab.start.stack.currentIndex(), tab.start.title.text()), (0, "2025年03月  ▾"))
        self.assertEqual(tab.start.text_value(), "2026-12-11")  # 仅翻页，未改变所选日期
        self.click(tab.start.forward)
        self.assertEqual(tab.start.title.text(), "2025年04月  ▾")
        tab.start.menu_.close()
        self.click(tab.start)
        self.assertEqual(tab.start.title.text(), "2026年12月  ▾")
        image = tab.start.calendar.grab().toImage()
        blue = sum(image.pixelColor(x, y).name() == "#2563eb" for x in range(0, image.width(), 4) for y in range(0, image.height(), 4))
        self.assertGreater(blue, 50, "选中的日期应高亮显示")
        self.shot("calendar", tab.start.stack)
        tab.start.menu_.close()
        tab.end.choose(QDate(2026, 12, 13))
        self.shot("export")
        out, expected = os.path.join(self.dir, "out.csv"), os.path.join(self.dir, "expected.csv")
        self.dialogs(save_csv=out)
        for kind, control in tab.buttons.items():
            self.answer(None)
            self.click(control)
            self.assertEqual(self.asked[-1], f"{scanning.EXPORTS[kind][0]}-2026-12-11至2026-12-13.csv")
            self.assertIn("共3条记录", self.seen[-1][1])
            scanning.export_scans(self.dir, kind, "2026-12-11", "2026-12-13", expected)
            self.assertEqual(self.read(out), self.read(expected))

    def test_export_cancel_and_errors(self):
        tab = self.tab(1)
        self.dialogs(save_csv="")
        self.click(tab.buttons["valid"])
        self.assertEqual(self.seen, [])
        self.dialogs(save_csv=self.dir)  # 无法写入的位置
        self.answer(None)
        self.click(tab.buttons["valid"])
        self.assertIn("导出失败", self.seen[-1][1])
        self.window.config = {}
        self.answer(None)
        self.click(tab.buttons["valid"])
        self.assertEqual(self.seen[-1][0], "文件不存在")

    def test_compare(self):
        tab = self.tab(2)
        scan = self.write("scan.csv", [[s, "t", "正常入库"] for s in SERIALS[:4]] + [[SERIALS[9], "t", "异常"]])
        laser = [self.write(f"laser{i}.csv", [["x", SERIALS[i], "OK"]]) for i in range(4)]
        check = self.write("check.csv", [["", "", "", ""] + SERIALS[:4]])
        out = os.path.join(self.dir, "report.csv")
        rows = tab.rows
        self.dialogs(open_csv=scan, open_csvs=laser[:2], save_csv=out)

        def refuse(control, text):
            self.answer(None)
            self.click(control)
            self.assertIn(text, self.seen[-1][1])
        refuse(tab.compare_button, "请选择扫描CSV文件")
        tab.browse()
        self.assertEqual(tab.scan_entry.text(), scan)
        self.click(rows["portrait"].stepper.minus)
        self.click(rows["portrait"].stepper.minus)
        self.assertEqual(rows["portrait"].status.text(), "不参与比对")
        refuse(rows["portrait"].add_button, "设定为0个")
        rows["laser"].stepper.entry.setText("x")
        self.assertEqual(rows["laser"].status.text(), "数量无效")
        refuse(rows["laser"].add_button, "必须是0或正整数")
        for _ in range(4):
            self.click(rows["laser"].stepper.plus)
        self.assertEqual(rows["laser"].stepper.entry.text(), "3")
        self.click(rows["laser"].add_button)
        self.assertIn("还需3个", self.asked[-1])
        self.assertEqual(rows["laser"].status.text(), "已选 2/3")
        self.shot("compare")
        refuse(tab.compare_button, "激光：需要3个，已选2个")
        self.dialogs(open_csvs=laser[1:3])
        refuse(rows["laser"].add_button, "laser1.csv")
        self.assertEqual(rows["laser"].status.text(), "已选 3/3")
        self.dialogs(open_csvs=[check])
        self.click(rows["check"].add_button)
        self.assertFalse(os.path.exists(out))

        self.answer(None)
        self.click(tab.compare_button)
        self.assertEqual(self.seen[-1], ("比对结果", "比对不合格"))
        report = self.read(out)
        self.assertIn(f"{SERIALS[3]},未在激光合格数据中找到", report)
        self.assertIn("绝缘1个, 激光3个", report)
        self.assertIn("本次比对结果：不合格", report)

        self.click(rows["laser"].stepper.plus)
        self.dialogs(open_csvs=laser[2:])
        self.answer(None)
        self.click(rows["laser"].add_button)
        os.remove(out)
        self.answer(None)
        self.click(tab.compare_button)
        self.assertEqual(self.seen[-1], ("比对结果", "比对合格"))
        self.assertIn("本次比对结果：合格", self.read(out))

        os.remove(out)
        self.dialogs(save_csv="")
        self.answer(None)
        self.click(tab.compare_button)
        self.assertFalse(os.path.exists(out))
        with open(laser[0], "wb") as f:
            f.write(b"\xff\xfe\xff")
        self.answer(None)
        self.click(tab.compare_button)
        self.assertIn("比对失败", self.seen[-1][1])
        self.click(rows["laser"].clear_button)
        self.assertEqual((rows["laser"].status.text(), rows["laser"].names.text()), ("已选 0/4", ""))

    def test_save_dialog(self):
        captured, names = [], []  # 系统对话框未真正显示时没有选中文件，由测试代为返回

        def accept(dialog):
            captured.append((dialog.acceptMode(), dialog.defaultSuffix(), dialog.nameFilters()))
            return QFileDialog.Accepted
        with mock.patch.object(QFileDialog, "exec", accept), \
                mock.patch.object(QFileDialog, "selectFile", lambda d, name: names.append(name)), \
                mock.patch.object(QFileDialog, "selectedFiles", lambda d: list(names)):
            path = files.save_csv(self.window, "记录-2026-12-30.csv")
        self.assertEqual(os.path.basename(path), "记录-2026-12-30.csv")
        self.assertEqual(captured, [(QFileDialog.AcceptSave, "csv", ["CSV Files (*.csv)"])])
        with mock.patch.object(QFileDialog, "exec", lambda d: QFileDialog.Rejected):
            self.assertEqual(files.save_csv(self.window, "a.csv"), "")

    def test_small_screen(self):
        for index in (1, 2):
            tab = self.tab(index)
            self.window.resize(1346, 688)
            app.processEvents()
            self.assertEqual((self.window.width(), self.window.height()), (1346, 688))
            for control in (tab.buttons.values() if index == 1 else [tab.compare_button, tab.rows["laser"].clear_button]):
                corner = control.mapTo(self.window, QPoint(control.width(), control.height()))
                self.assertTrue(corner.x() <= 1346 and corner.y() <= 688)


if __name__ == "__main__":
    unittest.main()
