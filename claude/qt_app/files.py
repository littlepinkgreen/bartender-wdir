"""文件选择对话框（使用Windows标准对话框）。取消时返回空值。"""
from PySide6.QtWidgets import QFileDialog

CSV_FILTER = "CSV Files (*.csv)"


def open_folder(parent):
    return QFileDialog.getExistingDirectory(parent, "选择目录")


def open_any(parent):
    return QFileDialog.getOpenFileName(parent, "选择文件")[0]


def open_csv(parent, title="选择CSV文件"):
    return QFileDialog.getOpenFileName(parent, title, "", CSV_FILTER)[0]


def open_csvs(parent, title):
    return QFileDialog.getOpenFileNames(parent, title, "", CSV_FILTER)[0]


def save_csv(parent, default_name):
    dialog = QFileDialog(parent, "保存CSV文件", "", CSV_FILTER)
    dialog.setAcceptMode(QFileDialog.AcceptSave)
    dialog.setDefaultSuffix("csv")
    dialog.selectFile(default_name)
    return dialog.selectedFiles()[0] if dialog.exec() == QFileDialog.Accepted else ""
