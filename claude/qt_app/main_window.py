"""主窗口：启动密码、页面切换与关闭确认。"""
import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from core import config, passwords
from .menu_page import MenuPage
from .scan_page import ScanPage
from .theme import STYLE
from .widgets import confirm, require_password, show_message


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("标签集成管理系统 PySide6 重构版（开发中）")
        self.setStyleSheet(STYLE)
        self.config = config.load_config()
        self.quitting = False
        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.menu = MenuPage(self)
        self.scan = ScanPage(self)
        self.pages.addWidget(self.menu)
        self.pages.addWidget(self.scan)
        area = self.screen().availableGeometry()
        self.resize(min(1280, area.width() - 20), min(860, area.height() - 40))
        self.move(area.center() - self.rect().center())

    def unlock(self):
        require_password(self, "权限", "请输入总权限密码：", passwords.MAIN)

    def show_menu(self):
        self.pages.setCurrentWidget(self.menu)

    def open_scan(self):
        if config.is_config_valid(self.config):
            self.pages.setCurrentWidget(self.scan)
        else:
            show_message(self, "warning", "配置不全", "请先完成路径设置！\n（设置页面尚在重构中，请先在 v5.0 中保存设置）")

    def quit(self):
        self.quitting = True
        self.close()

    def closeEvent(self, event):
        if self.scan.busy or not (self.quitting or confirm(self, "确认关闭", "确定要关闭系统吗？")):
            event.ignore()


def app_icon():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for folder in (here, os.path.dirname(here)):
        path = os.path.join(folder, "pg.ico")
        if os.path.exists(path):
            return QIcon(path)
    return QIcon()


def run():
    app = QApplication(sys.argv)
    app.setWindowIcon(app_icon())
    window = MainWindow()
    window.show()
    window.unlock()
    sys.exit(app.exec())
