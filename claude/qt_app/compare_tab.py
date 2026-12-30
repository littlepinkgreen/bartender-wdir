"""记录比对标签页。"""
import os
from datetime import datetime

from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from core import comparison
from core.common import RuleError
from . import files
from .theme import DANGER, MUTED, SUCCESS
from .widgets import Card, Stepper, button, label, show_message, show_result


class FileRow(QWidget):
    """一类比对文件：所需数量、已选进度、文件名、添加/清空"""
    def __init__(self, type_name):
        super().__init__()
        self.type_name, self.paths = type_name, []
        self.stepper = Stepper("1")
        self.status = label()
        self.status.setFixedWidth(100)
        self.names = QLineEdit(readOnly=True)
        self.add_button = button("添加...", self.add, "neutral")
        self.clear_button = button("清空", self.clear, "neutral")
        title = label(f"{type_name}CSV数量")
        title.setFixedWidth(100)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        for widget in (title, self.stepper, self.status):
            row.addWidget(widget)
        row.addWidget(self.names, 1)
        row.addWidget(self.add_button)
        row.addWidget(self.clear_button)
        self.stepper.entry.textChanged.connect(self.refresh)
        self.refresh()

    @property
    def required(self):
        """设定数量；输入无效时为None"""
        return comparison.parse_count(self.stepper.entry.text())

    def refresh(self):
        self.names.setText("; ".join(os.path.basename(p) for p in self.paths))
        self.names.setToolTip("\n".join(self.paths))
        if self.required is None:
            text, color = "数量无效", DANGER
        elif self.required == 0 and not self.paths:
            text, color = "不参与比对", MUTED
        else:
            text = f"已选 {len(self.paths)}/{self.required}"
            color = SUCCESS if len(self.paths) == self.required else DANGER
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {color}; font-weight: bold;")

    def add(self):
        try:
            comparison.check_can_add(self.type_name, self.required, self.paths)
            chosen = files.open_csvs(self, f"选择{self.type_name}CSV文件（还需{self.required - len(self.paths)}个）")
            if not chosen:
                return
            self.paths, duplicates = comparison.add_files(self.type_name, self.required, self.paths, chosen)
        except RuleError as e:
            show_message(self, e.level, e.title, e.message)
            return
        self.refresh()
        if duplicates:
            show_message(self, "warning", "提示", "以下文件已选择过，未重复添加：\n" + "\n".join(duplicates))

    def clear(self):
        self.paths = []
        self.refresh()


class CompareTab(QWidget):
    def __init__(self):
        super().__init__()
        card = Card("入库/绝缘/画像/激光记录比对")
        card.body.setSpacing(14)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(card)
        layout.addStretch()

        title = label("扫描CSV路径")
        title.setFixedWidth(100)
        self.scan_entry = QLineEdit()
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(title)
        row.addWidget(self.scan_entry, 1)
        row.addWidget(button("浏览...", self.browse, "neutral"))
        card.body.addLayout(row)

        self.rows = {}
        for type_name, file_type in comparison.COMPARE_TYPES:
            self.rows[file_type] = FileRow(type_name)
            card.body.addWidget(self.rows[file_type])
        self.compare_button = button("比对并生成结果文件", self.compare)
        self.compare_button.setMinimumHeight(48)
        card.body.addSpacing(6)
        card.body.addWidget(self.compare_button)

    def browse(self):
        path = files.open_csv(self, "选择扫描CSV文件")
        if path:
            self.scan_entry.setText(path)

    def compare(self):
        scan_path = self.scan_entry.text()
        try:
            selected = comparison.check_selection(scan_path, {k: r.required for k, r in self.rows.items()},
                                                  {k: r.paths for k, r in self.rows.items()})
            result = comparison.compare(scan_path, selected)
            show_result(self, "比对结果", "比对合格" if result.passed else "比对不合格", result.passed, "继续导出")
            save_path = files.save_csv(self, f"比对结果_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
            if save_path:
                comparison.write_report(result, save_path)
        except RuleError as e:
            show_message(self, e.level, e.title, e.message)
        except Exception as e:
            show_message(self, "error", "错误", f"比对失败：{e}")
