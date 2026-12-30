"""扫描入库页面。"""
import sqlite3
import time
import winsound

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QListWidget, QSizePolicy, QVBoxLayout, QWidget

from core import passwords, scanning
from .compare_tab import CompareTab
from .export_tab import ExportTab
from .widgets import Card, Page, TabView, ask_text, button, confirm, label, require_password, set_style, show_message


class Alarm(QThread):
    """重复报警声，持续约10秒；在后台播放，画面不会卡死"""
    def run(self):
        start = time.time()
        while time.time() - start < 10:
            for frequency, pause in ((3000, .1), (4000, .1), (5000, .2)):
                winsound.Beep(frequency, 200)
                time.sleep(pause)


class Banner(QLabel):
    """状态横幅；过长内容显示省略号，不撑开页面"""
    def __init__(self):
        super().__init__(objectName="banner", alignment=Qt.AlignCenter)
        self.setFixedHeight(64)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setTextFormat(Qt.PlainText)
        self.full_text = ""

    def show_status(self, text, level):
        self.full_text = text
        set_style(self, "level", level)
        self.elide()

    def elide(self):
        self.setText(self.fontMetrics().elidedText(self.full_text, Qt.ElideRight, max(self.width() - 40, 50)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.elide()


class ScanPage(Page):
    def __init__(self, window):
        super().__init__("标签扫描入库", window.show_menu)
        self.window_ = window
        self.box = scanning.BoxCounter()
        self.locked_serial = None
        self.alarm = Alarm(self)
        self.alarm.finished.connect(self.unlock)

        scan_tab = QWidget()
        self.build_scan_tab(scan_tab)
        self.export, self.compare = ExportTab(self), CompareTab()
        self.tabs = TabView([("扫描入库", scan_tab), ("记录导出", self.export), ("记录比对", self.compare)])
        self.tabs.changed.connect(self.focus_current_tab)
        self.content.addWidget(self.tabs, 1)
        self.connect_database()

    def build_scan_tab(self, tab):
        content = QVBoxLayout(tab)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(12)
        content.addWidget(label("精确长度扫描(38位)", "sectionTitle"))
        self.entry = QLineEdit(objectName="scanEntry")
        self.entry.returnPressed.connect(self.process_scan)  # 扫码枪在末尾发送回车
        reset = button("复位", self.reset_entry, "neutral")
        reset.setMinimumSize(110, 56)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self.entry, 1)
        row.addWidget(reset)
        content.addLayout(row)
        self.banner = Banner()
        self.banner.show_status("● 等待初始化", "warning")
        content.addWidget(self.banner)

        cards = QHBoxLayout()
        cards.setSpacing(14)
        content.addLayout(cards, 1)

        history = Card("最近成功记录")
        self.history = QListWidget()
        self.history.setFocusPolicy(Qt.NoFocus)
        history.body.addWidget(self.history, 1)
        cards.addWidget(history, 5)

        box = Card("装箱数量检测")
        self.type_label = label("当前产品类型：-", "muted")
        self.box_label = label("0", "boxCount")
        self.limit_entry = QLineEdit("100")
        self.limit_entry.setFixedWidth(80)
        self.limit_entry.setAlignment(Qt.AlignCenter)
        self.lock_button = button("锁定", self.toggle_box_lock, "warning")
        self.box_locked = False
        setting = QHBoxLayout()
        setting.addStretch()
        for widget in (label("每箱数量设定："), self.limit_entry, self.lock_button):
            setting.addWidget(widget)
        setting.addStretch()
        box.body.addWidget(self.type_label, 0, Qt.AlignCenter)
        box.body.addWidget(self.box_label, 1, Qt.AlignCenter)
        self.clear_button = button("清零", self.clear_box, "danger")
        box.body.addWidget(self.clear_button, 0, Qt.AlignCenter)
        box.body.addLayout(setting)
        cards.addWidget(box, 4)

        today = Card("今日成功扫描")
        self.today_label = label("0", "todayCount")
        today.body.addWidget(self.today_label, 1, Qt.AlignCenter)
        cards.addWidget(today, 4)

    @property
    def db_dir(self):
        return self.window_.config.get("db_dir")

    def showEvent(self, event):
        super().showEvent(event)
        if not event.spontaneous():  # 从主菜单进入时回到扫描标签页；窗口最小化后还原则保持原标签页
            self.tabs.select(0)

    def focus_current_tab(self, index):
        """扫描页聚焦扫描框；其他页移走光标，避免扫码枪内容误写入输入框"""
        (self.entry if index == 0 else self.tabs).setFocus()

    def connect_database(self):
        if not self.db_dir:
            return
        try:
            scanning.init_db(self.db_dir)
            self.show_history(scanning.recent_serials(self.db_dir))
            self.refresh_today()
            self.banner.show_status("● 系统就绪", "success")
        except sqlite3.OperationalError:
            self.banner.show_status("● 数据库异常", "danger")

    def show_history(self, serials):
        self.history.clear()
        self.history.addItems(serials)

    def refresh_today(self):
        self.today_label.setText(str(scanning.today_count(self.db_dir)))

    def reset_entry(self):
        self.entry.clear()
        self.entry.setFocus()

    # ---------------- 扫描与重复拦截 ----------------

    def process_scan(self):
        if self.locked_serial is not None or not self.db_dir:
            return
        serial = self.entry.text()
        self.entry.clear()
        result = scanning.register_scan(self.db_dir, serial)
        if result == scanning.REJECTED:
            self.banner.show_status(f"拒收({len(serial)}位)：{serial}", "warning")
        elif result == scanning.ACCEPTED:
            self.show_history([serial] + [self.history.item(i).text() for i in range(self.history.count())][:9])
            self.refresh_today()
            self.box.add(serial)
            self.type_label.setText(f"当前产品类型：{self.box.product_type}")
            self.box_label.setText(str(self.box.count))
            self.banner.show_status(f"录入成功：{serial}", "success")
        elif result == scanning.DUPLICATE:
            self.lock(serial)

    @property
    def busy(self):
        """锁定期间不允许离开或关闭"""
        return self.locked_serial is not None

    def lock(self, serial):
        self.locked_serial = serial
        self.setEnabled(False)  # 与原版一致：报警期间不能进行任何操作
        set_style(self.entry, "locked", True)
        self.banner.show_status(f"锁定：{serial}", "danger")
        self.alarm.start()

    def unlock(self):
        serial = self.locked_serial
        parent = self.window_
        show_message(parent, "warning", "重复拦截", f"重复码！内容：{serial}")
        require_password(parent, "验证", "请输入管理员密码：", passwords.SCAN_ADMIN)
        scanning.log_unlock(self.db_dir, serial, ask_text(parent, "登记", "解锁人姓名/工号："))
        self.locked_serial = None
        self.setEnabled(True)
        set_style(self.entry, "locked", False)
        self.banner.show_status("● 系统就绪", "success")
        self.entry.setFocus()

    # ---------------- 装箱计数 ----------------

    def toggle_box_lock(self):
        self.box_locked = not self.box_locked
        if self.box_locked:
            self.limit_entry.setText(str(self.box.set_limit(self.limit_entry.text())))
        self.limit_entry.setEnabled(not self.box_locked)
        self.lock_button.setText("解锁" if self.box_locked else "锁定")
        set_style(self.lock_button, "kind", "success" if self.box_locked else "warning")
        if self.box_locked:
            self.entry.setFocus()  # 锁定数量后光标回到扫描框

    def clear_box(self):
        if confirm(self, "确认清零", "确定要将装箱数量清零吗？", "是", "否"):
            self.box.clear()
            self.box_label.setText("0")
