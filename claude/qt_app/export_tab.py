"""记录导出标签页。"""
import sqlite3

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from core import scanning
from . import files
from .widgets import Card, DatePicker, button, label, show_message


class ExportTab(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        card = Card("扫描入库记录导出")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(card)
        layout.addStretch()

        self.start, self.end = DatePicker(), DatePicker()
        dates = QHBoxLayout()
        dates.setSpacing(12)
        for widget in (label("范围"), self.start, label("—", "muted"), self.end):
            dates.addWidget(widget)
        dates.addStretch()
        card.body.addSpacing(6)
        card.body.addLayout(dates)
        card.body.addSpacing(16)

        row = QHBoxLayout()
        row.setSpacing(12)
        self.buttons = {}
        for kind, text in (("valid", "导出录入记录"), ("waste", "导出重复记录"), ("unlock", "导出解锁记录")):
            self.buttons[kind] = button(text, lambda kind=kind: self.export(kind))
            self.buttons[kind].setMinimumHeight(46)
            row.addWidget(self.buttons[kind], 1)
        card.body.addLayout(row)

    def export(self, kind):
        if not self.page.db_dir:
            show_message(self, "error", "文件不存在", "扫描录入数据库不存在，请在完成扫描后导出！")
            return
        prefix, start, end = scanning.EXPORTS[kind][0], self.start.text_value(), self.end.text_value()
        path = files.save_csv(self, f"{prefix}-{start}至{end}.csv")
        if not path:
            return
        try:
            count = scanning.export_scans(self.page.db_dir, kind, start, end, path)
        except (OSError, sqlite3.Error) as e:
            show_message(self, "error", "错误", f"导出失败：{e}")
            return
        show_message(self, "info", "导出成功", f"范围{start}至{end}的{prefix}导出完成。\n共{count}条记录。")
