"""数据库检索页面。"""
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit

from core import passwords, search
from .widgets import Card, Page, ask_text, button, label, set_style, show_message


class SearchPage(Page):
    def __init__(self, window):
        super().__init__("数据库检索", window.show_menu)
        self.window_ = window
        self.serial = None  # 当前检索的序列号
        self.print_record = self.scan_record = search.Record()

        card = Card("序列号检索")
        self.entry = QLineEdit(objectName="scanEntry")
        self.entry.returnPressed.connect(self.search)
        self.search_button = button("检索记录", self.search)
        self.search_button.setMinimumSize(130, 56)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self.entry, 1)
        row.addWidget(self.search_button)
        card.body.addLayout(row)
        self.content.addWidget(card)

        card = Card("检索结果")
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)
        self.results = {}
        for i, (text, key) in enumerate((("是否在打印记录内：", "print_status"), ("是否在扫描记录内：", "scan_status"),
                                         ("打印录入时间：", "print_time"), ("扫描录入时间：", "scan_time"),
                                         ("打印备注：", "print_notes"), ("扫描备注：", "scan_notes"))):
            self.results[key] = QLineEdit(readOnly=True)
            self.results[key].setProperty("result", "plain")
            grid.addWidget(label(text, "muted"), i, 0)
            grid.addWidget(self.results[key], i, 1)
        card.body.addSpacing(6)
        card.body.addLayout(grid)
        self.edit_button = button("修改备注", self.edit_notes, "warning")
        self.save_button = button("保存", self.save_notes, "success")
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addStretch()
        for widget in (self.edit_button, self.save_button):
            widget.setMinimumSize(120, 42)
            widget.setEnabled(False)
            row.addWidget(widget)
        card.body.addSpacing(8)
        card.body.addLayout(row)
        self.content.addWidget(card)
        self.content.addStretch()

    @property
    def db_dir(self):
        return self.window_.config.get("db_dir")

    def showEvent(self, event):
        super().showEvent(event)
        if not event.spontaneous():
            self.entry.setFocus()

    def search(self):
        serial = self.entry.text().strip()
        if not serial:
            show_message(self, "warning", "提示", "请输入序列号")
            return
        self.serial = serial
        self.show_records(search.Record(), search.Record())
        try:
            self.show_records(*search.search(self.db_dir, serial))
        except Exception as e:
            show_message(self, "error", "错误", f"检索失败：{e}")

    def show_records(self, print_record, scan_record):
        self.print_record, self.scan_record = print_record, scan_record
        for side, record in (("print", print_record), ("scan", scan_record)):
            self.results[f"{side}_status"].setText(record.status)
            set_style(self.results[f"{side}_status"], "result",
                      "duplicate" if "重复" in record.status else "yes" if record.found else "no")
            self.results[f"{side}_time"].setText(record.time)
            self.results[f"{side}_notes"].setText(record.notes)
        self.set_editing(False)

    def set_editing(self, editing):
        for side, record in (("print", self.print_record), ("scan", self.scan_record)):
            editable = editing and record.found
            self.results[f"{side}_notes"].setReadOnly(not editable)
            set_style(self.results[f"{side}_notes"], "result", "editing" if editable else "plain")
        self.save_button.setEnabled(editing)
        self.edit_button.setEnabled(not editing and (self.print_record.found or self.scan_record.found))

    def edit_notes(self):
        password = ask_text(self, "验证", "请输入管理员密码：", True)
        if password is None:
            return
        if password != passwords.SCAN_ADMIN:
            show_message(self, "error", "错误", "密码错误")
            return
        self.set_editing(True)
        show_message(self, "info", "提示", "可以修改备注了，修改完成后点击保存。")

    def save_notes(self):
        try:
            search.save_notes(self.db_dir, self.serial,
                              self.results["print_notes"].text() if self.print_record.found else None,
                              self.results["scan_notes"].text() if self.scan_record.found else None)
        except Exception as e:
            show_message(self, "error", "错误", f"保存失败：{e}")
            return
        self.set_editing(False)
        show_message(self, "info", "成功", "备注已保存")
