"""主窗口：启动密码、页面切换与关闭确认。"""
import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from core import config, passwords
from . import VERSION
from .menu_page import MenuPage
from .print_page import PrintPage
from .scan_page import ScanPage
from .search_page import SearchPage
from .settings_page import SettingsPage
from .theme import STYLE
from .widgets import confirm, require_password, show_message


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"标签集成管理系统 {VERSION}")
        self.setStyleSheet(STYLE)
        self.config = config.load_config()
        self.quitting = False
        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.menu = MenuPage(self)
        self.printing, self.scan = PrintPage(self), ScanPage(self)
        self.search, self.settings = SearchPage(self), SettingsPage(self)
        for page in (self.menu, self.printing, self.scan, self.search, self.settings):
            self.pages.addWidget(page)
        area = self.screen().availableGeometry()
        self.resize(min(1280, area.width() - 20), min(860, area.height() - 40))
        self.move(area.center() - self.rect().center())

    def unlock(self):
        require_password(self, "权限", "请输入总权限密码：", passwords.MAIN)

    def show_menu(self):
        self.pages.setCurrentWidget(self.menu)

    def open_configured(self, page):
        """打开需要完整设置的页面；设置不全时转到设置页面"""
        if config.is_config_valid(self.config):
            self.pages.setCurrentWidget(page)
            return True
        show_message(self, "warning", "配置不全", "请先完成路径设置！")
        self.open_settings()
        return False

    def open_print(self):
        if self.open_configured(self.printing):
            require_password(self, "权限", "请输入打印权限密码：", passwords.PRINT)

    def open_scan(self):
        self.open_configured(self.scan)

    def open_search(self):
        self.pages.setCurrentWidget(self.search)

    def open_settings(self):
        self.pages.setCurrentWidget(self.settings)

    def quit(self):
        self.quitting = True
        self.close()

    def closeEvent(self, event):
        if self.scan.busy or self.printing.busy or not (self.quitting or confirm(self, "确认关闭", "确定要关闭系统吗？")):
            event.ignore()
        else:
            self.settings.loader.wait()  # 等待打印机列表读取结束再退出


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
