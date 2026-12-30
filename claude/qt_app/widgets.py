"""通用控件与对话框。"""
import winsound

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from .theme import DANGER, ICON_FONT, PRIMARY, WARNING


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
        header = QWidget(objectName="header")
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
