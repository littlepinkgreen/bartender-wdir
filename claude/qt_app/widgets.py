"""通用控件与对话框。"""
import winsound
from datetime import datetime

from PySide6.QtCore import QDate, QPoint, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (QButtonGroup, QCalendarWidget, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
                               QSizePolicy, QStackedWidget, QVBoxLayout, QWidget, QWidgetAction)

from .theme import DANGER, ICON_FONT, MUTED, PRIMARY, SUCCESS, WARNING


def label(text="", name=None):
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    return widget


def set_style(widget, name, value):
    """修改样式属性并立即生效"""
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def button(text, on_click, kind="primary"):
    widget = QPushButton(text)
    widget.setProperty("kind", kind)
    widget.setCursor(Qt.PointingHandCursor)
    widget.setFocusPolicy(Qt.NoFocus)  # 点击按钮不移走扫描框的光标
    widget.clicked.connect(lambda: on_click())
    return widget


def icon_label(glyph, color, size, box=None, background=None):
    widget = QLabel(glyph)
    style = f'font-family: "{ICON_FONT}"; font-size: {size}px; color: {color};'
    if box:
        widget.setFixedSize(box, box)
        widget.setAlignment(Qt.AlignCenter)
        style += f"background: {background}; border-radius: 14px;"
    widget.setStyleSheet(style)
    return widget


class Card(QFrame):
    def __init__(self, title):
        super().__init__()
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 14, 18, 16)
        self.body.addWidget(label(title, "sectionTitle"))


class Page(QWidget):
    """带标题栏和页脚的页面；内容放入 self.content"""
    def __init__(self, title, on_back):
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground)
        header = self.header = QWidget(objectName="header")
        header.setAttribute(Qt.WA_StyledBackground)
        row = QHBoxLayout(header)
        row.setContentsMargins(28, 12, 28, 12)
        row.addWidget(label(title))
        row.addStretch()
        row.addWidget(button("返回主菜单", on_back, "neutral"))
        self.content = QVBoxLayout()
        self.content.setContentsMargins(28, 18, 28, 6)
        self.content.setSpacing(12)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 6)
        layout.setSpacing(0)
        layout.addWidget(header)
        layout.addLayout(self.content, 1)
        layout.addWidget(footer())

    def showEvent(self, event):
        super().showEvent(event)
        if not event.spontaneous():
            self.setFocus()  # 打开页面时不选中任何输入框，避免扫码枪内容误写入


def footer():
    widget = label("出品方：上海锎文电子科技有限公司", "footer")
    widget.setAlignment(Qt.AlignCenter)
    return widget


class Tile(QFrame):
    """主菜单功能卡片"""
    clicked = Signal()

    def __init__(self, glyph, title, detail, color):
        super().__init__()
        self.setObjectName("tile")
        self.setCursor(Qt.PointingHandCursor)
        self.color = color
        self.icon = icon_label(glyph, "white", 30, 68, color)
        row = QHBoxLayout(self)
        row.setContentsMargins(28, 28, 28, 28)
        row.setSpacing(20)
        row.addWidget(self.icon)
        texts = QVBoxLayout()
        texts.addWidget(label(title, "tileTitle"))
        texts.addWidget(label(detail, "muted"))
        row.addLayout(texts, 1)

    def setEnabled(self, enabled):
        super().setEnabled(enabled)
        self.icon.setStyleSheet(self.icon.styleSheet().replace(self.color if not enabled else "#CBD5E1",
                                                               "#CBD5E1" if not enabled else self.color))

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()


class TabView(QWidget):
    """分段式标签页"""
    changed = Signal(int)

    def __init__(self, tabs):
        super().__init__()
        bar = QFrame(objectName="tabBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(4)
        self.stack = QStackedWidget()
        self.group = QButtonGroup(self)
        self.buttons = []
        for i, (title, widget) in enumerate(tabs):
            tab = button(title, lambda i=i: self.select(i), "tab")
            tab.setCheckable(True)
            self.group.addButton(tab)
            self.buttons.append(tab)
            row.addWidget(tab)
            self.stack.addWidget(widget)
        self.buttons[0].setChecked(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(bar, 0, Qt.AlignLeft)
        layout.addWidget(self.stack, 1)

    def select(self, index):
        self.buttons[index].setChecked(True)
        self.stack.setCurrentIndex(index)
        self.changed.emit(index)


class ComboBox(QComboBox):
    """只读下拉框；滚动页面时鼠标经过不会误改数值"""
    def __init__(self, values=(), current=None):
        super().__init__()
        self.setMaxVisibleItems(12)
        self.setFocusPolicy(Qt.StrongFocus)
        self.addItems(list(values))
        if current is not None:
            self.setCurrentText(current)

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setPen(MUTED)
        painter.drawText(self.rect().adjusted(0, 0, -12, 0), Qt.AlignRight | Qt.AlignVCenter, "▾")


class PopupField(QPushButton):
    """点击后在下方弹出选择面板的字段"""
    def __init__(self, panel):
        super().__init__()
        panel.setObjectName("popupPanel")
        panel.setAttribute(Qt.WA_StyledBackground)
        self.setProperty("kind", "field")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.menu_ = QMenu(self)
        action = QWidgetAction(self.menu_)
        action.setDefaultWidget(panel)
        self.menu_.addAction(action)
        self.clicked.connect(self.open_panel)

    def prepare_panel(self):
        """每次弹出前恢复面板状态"""

    def open_panel(self):
        self.prepare_panel()
        self.menu_.popup(self.mapToGlobal(QPoint(0, self.height() + 4)))


class MonthPanel(QWidget):
    """年月面板：箭头换年，点击月份即选定"""
    picked = Signal(int, int)
    YEARS = range(2000, 2100)

    def __init__(self):
        super().__init__()
        self.selected = None
        self.back = button("‹", lambda: self.show_year(self.year - 1), "nav")
        self.title = label("", "sectionTitle")
        self.title.setAlignment(Qt.AlignCenter)
        self.forward = button("›", lambda: self.show_year(self.year + 1), "nav")
        row = QHBoxLayout()
        row.addWidget(self.back)
        row.addWidget(self.title, 1)
        row.addWidget(self.forward)
        grid = QGridLayout()
        grid.setSpacing(6)
        self.months = {}
        for month in range(1, 13):
            item = self.months[month] = button(f"{month}月", lambda month=month: self.picked.emit(self.year, month), "option")
            item.setCheckable(True)
            item.setMinimumSize(72, 42)
            grid.addWidget(item, (month - 1) // 4, (month - 1) % 4)
        self.today = button("本月", self.pick_today, "neutral")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)
        layout.addLayout(row)
        layout.addLayout(grid)
        layout.addStretch()
        layout.addWidget(self.today)

    def pick_today(self):
        now = datetime.now()
        self.picked.emit(now.year, now.month)

    def show_month(self, year, month):
        self.selected = (year, month)
        self.show_year(year)

    def show_year(self, year):
        self.year = year
        self.title.setText(f"{year}年")
        self.back.setEnabled(year - 1 in self.YEARS)
        self.forward.setEnabled(year + 1 in self.YEARS)
        for month, item in self.months.items():
            item.setChecked((year, month) == self.selected)


class MonthPicker(PopupField):
    """年月选择"""
    changed = Signal()

    def __init__(self, year, month):
        self.panel = MonthPanel()
        super().__init__(self.panel)
        self.panel.picked.connect(self.choose)
        self.choose(year, month)

    def prepare_panel(self):
        self.panel.show_month(self.year, self.month)

    def choose(self, year, month):
        self.year, self.month = year, month
        self.setText(f"{year}年{month:02d}月  ▾")
        self.menu_.close()
        self.changed.emit()


class DatePicker(PopupField):
    """日期选择：弹出日历；点击上方年月可直接跳到某月"""
    def __init__(self):
        self.calendar = QCalendarWidget()
        self.calendar.setNavigationBarVisible(False)
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.calendar.setMinimumSize(340, 250)
        self.calendar.setDateRange(QDate(MonthPanel.YEARS[0], 1, 1), QDate(MonthPanel.YEARS[-1], 12, 31))
        self.back = button("‹", self.calendar.showPreviousMonth, "nav")
        self.title = button("", self.show_months, "nav")
        self.forward = button("›", self.calendar.showNextMonth, "nav")
        row = QHBoxLayout()
        row.addWidget(self.back)
        row.addWidget(self.title, 1)
        row.addWidget(self.forward)
        days = QWidget()
        layout = QVBoxLayout(days)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row)
        layout.addWidget(self.calendar)
        self.panel = MonthPanel()
        self.stack = QStackedWidget()
        self.stack.addWidget(days)
        self.stack.addWidget(self.panel)
        super().__init__(self.stack)
        self.panel.picked.connect(self.show_days)
        self.calendar.currentPageChanged.connect(self.show_title)
        self.calendar.clicked.connect(self.choose)
        self.choose(QDate.currentDate())
        self.show_title()

    def prepare_panel(self):
        date = self.calendar.selectedDate()
        self.show_days(date.year(), date.month())

    def show_title(self, *args):
        self.title.setText(f"{self.calendar.yearShown()}年{self.calendar.monthShown():02d}月  ▾")

    def show_months(self):
        self.panel.show_month(self.calendar.yearShown(), self.calendar.monthShown())
        self.stack.setCurrentIndex(1)

    def show_days(self, year, month):
        self.calendar.setCurrentPage(year, month)
        self.stack.setCurrentIndex(0)

    def choose(self, date):
        self.calendar.setSelectedDate(date)
        self.setText(self.text_value() + "  ▾")
        self.menu_.close()

    def text_value(self):
        return self.calendar.selectedDate().toString("yyyy-MM-dd")


class Stepper(QWidget):
    """数量输入：可直接键入，也可用 -/+ 调整"""
    def __init__(self, value, low=0, high=99):
        super().__init__()
        self.low, self.high = low, high
        self.entry = QLineEdit(value)
        self.entry.setFixedWidth(56)
        self.entry.setAlignment(Qt.AlignCenter)
        self.minus = button("−", lambda: self.step(-1), "step")
        self.plus = button("+", lambda: self.step(1), "step")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        for widget in (self.minus, self.entry, self.plus):
            row.addWidget(widget)

    def step(self, delta):
        try:
            value = int(self.entry.text()) + delta
        except ValueError:
            value = self.low
        self.entry.setText(str(min(max(value, self.low), self.high)))


# ---------------------------- 对话框 ----------------------------

class MessageDialog(QDialog):
    KINDS = {"info": ("\uE946", PRIMARY, winsound.MB_ICONASTERISK), "warning": ("\uE7BA", WARNING, winsound.MB_ICONEXCLAMATION),
             "error": ("\uEA39", DANGER, winsound.MB_ICONHAND), "question": ("\uE9CE", PRIMARY, winsound.MB_ICONASTERISK)}

    def __init__(self, parent, kind, title, message, confirm="确定", cancel=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.kind, self.message = kind, message
        glyph, color, self.sound = self.KINDS[kind]
        text = label(message)
        text.setWordWrap(True)
        text.setMinimumWidth(300)
        text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.MinimumExpanding)
        texts = QVBoxLayout()
        texts.addWidget(label(title, "sectionTitle"))
        texts.addWidget(text)
        row = QHBoxLayout()
        row.setSpacing(18)
        row.addWidget(icon_label(glyph, color, 32), 0, Qt.AlignTop)
        row.addLayout(texts, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(18)
        layout.addLayout(row)
        layout.addLayout(dialog_buttons(self, confirm, cancel, "danger" if kind == "error" else "primary"))

    def showEvent(self, event):
        super().showEvent(event)
        winsound.MessageBeep(self.sound)


class TextDialog(QDialog):
    def __init__(self, parent, title, prompt, password=False):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.entry = QLineEdit()
        self.entry.setMinimumWidth(340)
        if password:
            self.entry.setEchoMode(QLineEdit.Password)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(label(prompt, "sectionTitle"))
        layout.addWidget(self.entry)
        layout.addLayout(dialog_buttons(self, "确定", "取消"))
        self.entry.setFocus()


def dialog_buttons(dialog, confirm, cancel=None, kind="primary"):
    row = QHBoxLayout()
    row.addStretch()
    if cancel:
        no = button(cancel, dialog.reject, "neutral")
        no.setAutoDefault(False)
        row.addWidget(no)
    yes = button(confirm, dialog.accept, kind)
    yes.setDefault(True)  # 回车确认，Esc取消
    row.addWidget(yes)
    return row


class ResultDialog(QDialog):
    def __init__(self, parent, title, text, passed, button_text):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.message = text
        color = SUCCESS if passed else DANGER
        verdict = label(text)
        verdict.setStyleSheet(f"color: {color}; font-size: 28px; font-weight: bold;")
        go_on = button(button_text, self.accept)
        go_on.setMinimumSize(160, 42)
        go_on.setDefault(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(150, 32, 150, 28)
        layout.setSpacing(18)
        for widget in (icon_label("\uE73E" if passed else "\uE711", "white", 44, 96, color), verdict, go_on):
            layout.addWidget(widget, 0, Qt.AlignCenter)


def show_result(parent, title, text, passed, button_text):
    ResultDialog(parent, title, text, passed, button_text).exec()


def show_message(parent, kind, title, message):
    MessageDialog(parent, kind, title, message).exec()


def confirm(parent, title, message, yes="确定", no="取消"):
    return MessageDialog(parent, "question", title, message, yes, no).exec() == QDialog.Accepted


def ask_text(parent, title, prompt, password=False):
    """确定返回文本，取消或关闭返回None"""
    dialog = TextDialog(parent, title, prompt, password)
    return dialog.entry.text() if dialog.exec() == QDialog.Accepted else None


def require_password(parent, title, prompt, password):
    """反复要求输入，直到密码正确"""
    while ask_text(parent, title, prompt, True) != password:
        show_message(parent, "error", "错误", "密码错误")
