"""基本设置页面。"""
from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import QGridLayout, QLineEdit

from core import config
from core.common import RuleError
from . import files
from .widgets import Card, ComboBox, Page, button, label, show_message

# 带 * 的为必填项，与保存时的检查一致
FIELDS = (("工作目录 *", "work_dir", files.open_folder), ("BTW模板路径 *", "btw_path", files.open_any),
          ("Bartender程序 *", "bt_exe", files.open_any), ("数据库目录", "db_dir", files.open_folder),
          ("点检文件路径", "check_path", files.open_any))


class PrinterLoader(QThread):
    """在后台读取打印机列表（需启动PowerShell，约1秒），画面不会卡顿"""
    printers = ()

    def run(self):
        try:
            self.printers = config.get_system_printers()
        except Exception:
            self.printers = ()  # 读取失败时仍可使用已保存的打印机


class SettingsPage(Page):
    def __init__(self, window):
        super().__init__("系统基本设置", window.show_menu)
        self.window_ = window
        card = Card("路径配置")
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(1, 1)
        self.entries = {}
        for i, (text, key, pick) in enumerate(FIELDS):
            entry = self.entries[key] = QLineEdit(window.config.get(key, ""))
            grid.addWidget(label(text), i, 0)
            grid.addWidget(entry, i, 1)
            grid.addWidget(button("浏览", lambda entry=entry, pick=pick: self.browse(entry, pick), "neutral"), i, 2)
        self.printer = ComboBox()
        self.show_printers([], window.config.get("printer", ""))
        grid.addWidget(label("默认打印机 *"), len(FIELDS), 0)
        grid.addWidget(self.printer, len(FIELDS), 1)
        grid.addWidget(label("* 为必填项", "muted"), len(FIELDS) + 1, 1)
        card.body.addSpacing(6)
        card.body.addLayout(grid)
        self.content.addWidget(card)
        self.save_button = button("保存配置", self.save)
        self.save_button.setMinimumSize(220, 48)
        self.content.addSpacing(6)
        self.content.addWidget(self.save_button, 0, Qt.AlignCenter)
        self.content.addStretch()

        self.loader = PrinterLoader(self)
        self.loader.finished.connect(lambda: self.show_printers(self.loader.printers, self.printer.currentText()))

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loader.printers and not self.loader.isRunning():
            self.loader.start()

    def show_printers(self, printers, current):
        """更新列表并保持当前选择；已保存的打印机不在本机时仍然显示"""
        names = list(printers)
        if current not in names:
            names.insert(0, current)
        self.printer.clear()
        self.printer.addItems(names)
        self.printer.setCurrentText(current)

    def browse(self, entry, pick):
        path = pick(self)
        if path:
            entry.setText(path)

    def save(self):
        new_config = {key: self.entries[key].text() for key in ("work_dir", "btw_path", "bt_exe", "db_dir", "check_path")}
        new_config["printer"] = self.printer.currentText()
        try:
            config.save_config(new_config)
            self.window_.config = new_config
            self.window_.scan.connect_database()
        except RuleError as e:
            show_message(self, e.level, e.title, e.message)
        except Exception as e:
            show_message(self, "error", "错误", str(e))
        else:
            show_message(self, "info", "成功", "设置已保存")
