"""主菜单。"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget

from core import expiration
from . import VERSION
from .theme import PRIMARY, SUCCESS, WARNING
from .widgets import Tile, ask_text, button, footer, label, show_message


class MenuPage(QWidget):
    def __init__(self, window):
        super().__init__(objectName="page")
        self.setAttribute(Qt.WA_StyledBackground)
        self.window_ = window

        hero = QWidget(objectName="hero")
        hero.setAttribute(Qt.WA_StyledBackground)
        top = QVBoxLayout(hero)
        top.setContentsMargins(0, 48, 0, 36)
        top.setSpacing(10)
        self.expiry_label = label()
        self.expiry_label.mousePressEvent = lambda event: self.renew()
        for widget in (label("端子标签集成管理系统", "heroTitle"), label(VERSION), self.expiry_label):
            widget.setAlignment(Qt.AlignCenter)
            top.addWidget(widget)

        grid = QGridLayout()
        grid.setSpacing(24)
        grid.setContentsMargins(100, 0, 100, 0)
        self.print_tile = Tile("\uE749", "标签批量打印", "生成序列号并打印标签", PRIMARY)
        self.scan_tile = Tile("\uED14", "标签扫描入库", "扫描、导出与记录比对", SUCCESS)
        self.search_tile = Tile("\uE721", "数据库检索", "查询序列号与修改备注", WARNING)
        self.settings_tile = Tile("\uE713", "基本设置", "路径与打印机配置", "#475569")
        for i, tile in enumerate((self.print_tile, self.scan_tile, self.search_tile, self.settings_tile)):
            grid.addWidget(tile, i // 2, i % 2)
            grid.setColumnStretch(i % 2, 1)
        self.print_tile.clicked.connect(window.open_print)
        self.scan_tile.clicked.connect(window.open_scan)
        self.search_tile.clicked.connect(window.open_search)
        self.settings_tile.clicked.connect(window.open_settings)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 6)
        layout.addWidget(hero)
        layout.addStretch()
        layout.addLayout(grid)
        layout.addStretch()
        quit_button = button("退出系统", window.quit, "danger")
        quit_button.setMinimumSize(160, 44)
        layout.addWidget(quit_button, 0, Qt.AlignCenter)
        layout.addSpacing(18)
        layout.addWidget(footer())
        self.refresh()

    def refresh(self):
        days = expiration.get_days_until_expiration()
        self.expired = days <= 0
        for tile in (self.print_tile, self.scan_tile, self.settings_tile):  # 到期后仍可检索
            tile.setEnabled(not self.expired)
        if self.expired:
            self.expiry_label.setText("已到达使用期限，请出品方输入续期密码")
        else:
            self.expiry_label.setText(f"离使用期限还有{days}日")
        self.expiry_label.setStyleSheet(f"color: {'#FCA5A5' if self.expired else 'white'};")
        self.expiry_label.setCursor(Qt.PointingHandCursor if self.expired else Qt.ArrowCursor)

    def renew(self):
        if expiration.get_days_until_expiration() > 0:
            return
        password = ask_text(self, "续期", "请输入续期密码：", True)
        if password == expiration.RENEW_PASSWORD:
            new_date = expiration.renew_expiration()
            self.refresh()
            show_message(self, "info", "成功", f"续期成功！新期限为 {new_date.strftime('%Y年%m月%d日')}")
        elif password is not None:
            show_message(self, "error", "错误", "密码错误")
