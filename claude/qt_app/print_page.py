"""标签批量打印页面。"""
import os
import sqlite3
from datetime import datetime

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout,
                               QWidget)

from core import labels, passwords
from core.common import RuleError, print_db_path
from . import files
from .widgets import Card, ComboBox, DatePicker, Page, button, confirm, label, require_password, show_message

# 字段 -> (标题, [(文字, 值, 是否可选)])
OPTIONS = {
    "E": ("E-相线电压", [("0: 单相2线 100V", "0", True), ("1: 单相2线 200V", "1", True), ("2: 单相3线 100/200V", "2", False),
                     ("3: 三相3线 200V", "3", False), ("4: 单相、三相3线 100/200V", "4", True), ("5: 单相2线 100V,200V", "5", False)]),
    "F": ("F-容量范围", [("1: 5A", "1", False), ("2: 30A", "2", True), ("3: 60A", "3", True), ("4: 120A", "4", True),
                     ("5: 200A", "5", False), ("6: 250A", "6", False)]),
    "J": ("J-构造类别区分", [("1: 单独计器 压线螺丝", "1", True), ("2: 120A 端子固定开闭", "2", False), ("3: 120A 压接端子", "3", False),
                       ("4: 250A 5端子", "4", False), ("5: 250A 6端子", "5", False), ("6: 5A 压线螺丝", "6", False)]),
    "G": ("G-制造商", [("12: 厂家12", "12", True), ("Z : 厂家Z", "Z ", True)]),
}


class OptionGroup(QWidget):
    """单选按钮组：选中项高亮"""
    def __init__(self, options, value, on_change):
        super().__init__()
        self.value, self.on_change, self.buttons = value, on_change, {}
        self.group = QButtonGroup(self)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        for i, (text, key, enabled) in enumerate(options):
            option = self.buttons[key] = button(text, lambda key=key: self.choose(key), "option")
            option.setCheckable(True)
            option.setEnabled(enabled)
            self.group.addButton(option)
            grid.addWidget(option, i // 2, i % 2)
            grid.setColumnStretch(i % 2, 1)
        self.buttons[value].setChecked(True)

    def choose(self, value):
        self.value = value
        self.on_change()


class BartenderStarter(QThread):
    """在后台启动Bartender并等待其窗口出现，画面不会卡死"""
    def __init__(self, parent):
        super().__init__(parent)
        self.config, self.error = {}, None

    def run(self):
        self.error = None
        try:
            from core import bartender  # pyautogui会改动显示缩放设置，须在窗口创建之后导入
            bartender.start_printing(self.config)
        except IndexError:
            self.error = "未找到Bartender窗口"
        except Exception as e:
            self.error = str(e)


class PrintPage(Page):
    def __init__(self, window):
        super().__init__("标签批量打印", window.show_menu)
        self.window_ = window
        self.serials = []
        self.starter = BartenderStarter(self)
        self.starter.finished.connect(self.after_start)
        now, default = datetime.now(), labels.LabelFields()

        body = QWidget(objectName="page")
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 8, 0)
        column.setSpacing(10)
        area = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setWidget(body)
        self.content.addWidget(area, 1)

        self.year = ComboBox([str(y) for y in range(2000, 2100)], now.strftime("%Y"))
        self.month = ComboBox([f"{m:02d}" for m in range(1, 13)], now.strftime("%m"))
        self.k, self.l = QLineEdit(), QLineEdit()
        self.h_start, self.h_amount = QLineEdit(default.H_START), QLineEdit(default.H_AMOUNT)
        self.h_end, self.model = QLineEdit(enabled=False), QLineEdit(enabled=False)
        column.addWidget(self.field_card("基本信息", (
            ("A-端子识别", QLineEdit(default.A, enabled=False), 90), ("B-外壳种类", QLineEdit(default.B, enabled=False), 90),
            ("C-制造年份", self.year, 100), ("D-制造月份", self.month, 90), ("K-电力预留", self.k, 130), ("L-东邦预留", self.l, 130))))

        grid = QGridLayout()
        grid.setSpacing(10)
        self.options = {}
        for i, (key, (title, options)) in enumerate(OPTIONS.items()):
            card = Card(title)
            self.options[key] = OptionGroup(options, getattr(default, key), self.on_change)
            card.body.addWidget(self.options[key])
            card.body.addStretch()
            grid.addWidget(card, i // 2, i % 2)
            grid.setColumnStretch(i % 2, 1)
        column.addLayout(grid)

        column.addWidget(self.field_card("序号设置", (
            ("H-起始制造编号", self.h_start, 150), ("H-连续打印数量", self.h_amount, 150),
            ("H-最末制造编号", self.h_end, 150), ("I-型号名", self.model, 150))))

        card = Card("打印记录导出")
        self.export_start, self.export_end = DatePicker(), DatePicker()
        self.export_button = button("导出打印记录", self.export)
        row = QHBoxLayout()
        row.setSpacing(12)
        for widget in (label("范围"), self.export_start, label("—", "muted"), self.export_end):
            row.addWidget(widget)
        row.addStretch()
        row.addWidget(self.export_button)
        card.body.addLayout(row)
        column.addWidget(card)
        column.addStretch()

        bar = QFrame(objectName="previewBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(20, 10, 18, 10)
        row.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.preview = QLineEdit(objectName="preview", readOnly=True)
        texts.addWidget(label("示例代码"))
        texts.addWidget(self.preview)
        row.addLayout(texts, 1)
        self.check_button = button("检测重复并生成任务", self.prepare, "warning")
        self.print_button = button("执行Bartender打印", self.start_printing, "success")
        for widget in (self.check_button, self.print_button):
            widget.setMinimumSize(190, 48)
            row.addWidget(widget)
        self.content.addWidget(bar)

        for combo in (self.year, self.month):
            combo.currentTextChanged.connect(self.on_change)
        for entry in (self.k, self.l, self.h_start, self.h_amount):
            entry.textChanged.connect(self.on_change)
        for picker in (self.export_start, self.export_end):  # 与v5.0一致：修改导出日期后也需重新检测
            picker.calendar.selectionChanged.connect(self.on_change)
        self.on_change()

    @staticmethod
    def field_card(title, fields):
        card = Card(title)
        row = QHBoxLayout()
        row.setSpacing(22)
        for text, widget, width in fields:
            widget.setFixedWidth(width)
            column = QVBoxLayout()
            column.setSpacing(4)
            column.addWidget(label(text, "muted"))
            column.addWidget(widget)
            row.addLayout(column)
        row.addStretch()
        card.body.addLayout(row)
        return card

    @property
    def fields(self):
        options = {key: group.value for key, group in self.options.items()}
        return labels.LabelFields(C=self.year.currentText(), D=self.month.currentText(), H_START=self.h_start.text(),
                                  H_AMOUNT=self.h_amount.text(), K=self.k.text(), L=self.l.text(), **options)

    @property
    def busy(self):
        """正在启动Bartender，期间不允许操作或关闭"""
        return self.starter.isRunning()

    def on_change(self, *args):
        """任何内容变化后更新预览，并要求重新检测"""
        fields = self.fields
        try:
            end = fields.end_number()
        except ValueError:
            end = ""
        self.h_end.setText(end)
        self.model.setText(fields.I)
        self.preview.setText(fields.serial(fields.H_START))
        self.print_button.setEnabled(False)

    def prepare(self):
        if not self.has_database():
            return
        try:
            self.serials = labels.prepare_task(self.fields, self.window_.config)
        except labels.DuplicateSerial as e:
            show_message(self, e.level, e.title, e.message)
            self.h_start.setText(e.next_start)
            self.on_change()
        except RuleError as e:
            show_message(self, e.level, e.title, e.message)
        except ValueError:
            show_message(self, "error", "错误", "起始制造编号和连续打印数量必须为数字！")
        except Exception as e:
            show_message(self, "error", "错误", f"生成任务失败：{e}")
        else:
            self.print_button.setEnabled(True)
            show_message(self, "info", "打印准备就绪", "校验通过！打印任务准备完毕，请开始打印！")

    def has_database(self):
        if self.window_.config.get("db_dir"):
            return True
        show_message(self, "error", "错误", "未设置数据库目录，请先在基本设置中设置！")
        return False

    def start_printing(self):
        try:
            labels.record_printed(self.serials, self.window_.config)
        except sqlite3.Error as e:
            show_message(self, "error", "错误", f"登记打印记录失败，未启动打印：{e}")
            return
        self.print_button.setEnabled(False)
        self.setEnabled(False)
        self.starter.config = dict(self.window_.config)
        self.starter.start()

    def after_start(self):
        self.setEnabled(True)
        if self.starter.error:
            show_message(self, "error", "错误", f"自动打印未完成：{self.starter.error}\n"
                         "本次序列号已登记为已打印。如Bartender已打开，可在其中手动打印。")
            return
        check_path = self.window_.config.get("check_path")
        if check_path and os.path.exists(check_path):
            if confirm(self, "点检", "已启动Bartender，是否打开点检文件？", "是", "否"):
                try:
                    os.startfile(check_path)
                except OSError as e:
                    show_message(self, "error", "错误", f"无法打开点检文件：{e}")
        show_message(self, "warning", "注意", "请在打印完毕后关闭Bartender标签软件！")

    def export(self):
        config = self.window_.config
        if not config.get("db_dir") or not os.path.exists(print_db_path(config["db_dir"])):
            show_message(self, "error", "文件不存在", "打印记录文件不存在，请在完成打印后导出！")
            return
        start, end = self.export_start.text_value(), self.export_end.text_value()
        path = files.save_csv(self, f"打印记录-{start}至{end}.csv")
        if not path:
            return
        try:
            count = labels.export_printed(config, start, end, path)
        except (OSError, sqlite3.Error) as e:
            show_message(self, "error", "错误", f"导出失败：{e}")
            return
        show_message(self, "info", "成功", f"范围 {start} 至 {end} 导出完成。\n共 {count} 条记录。")
