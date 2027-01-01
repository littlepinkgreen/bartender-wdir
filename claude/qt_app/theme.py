"""配色与样式表。"""
PRIMARY, SUCCESS, WARNING, DANGER = "#2563EB", "#16A34A", "#D97706", "#DC2626"
TEXT, MUTED = "#1E293B", "#64748B"
ICON_FONT = "Segoe MDL2 Assets"

STYLE = """
* { font-family: "Microsoft YaHei UI"; font-size: 14px; color: #1E293B; }
QMainWindow, QWidget#page { background: #F1F5F9; }
QLabel { background: transparent; }
QDialog { background: white; }
QWidget#header { background: #0F172A; }
QWidget#header QLabel { color: white; font-size: 20px; font-weight: bold; }
QWidget#hero { background: #0F172A; }
QWidget#hero QLabel { color: #94A3B8; font-size: 15px; }
QWidget#hero QLabel#heroTitle { color: white; font-size: 34px; font-weight: bold; }
QLabel#footer { color: #94A3B8; font-size: 11px; }
QLabel#muted { color: #64748B; }
QLabel#sectionTitle { font-size: 15px; font-weight: bold; }
QFrame#card { background: white; border: 1px solid #E2E8F0; border-radius: 14px; }

QPushButton { border: none; border-radius: 8px; padding: 9px 20px; font-weight: bold; color: white; background: #2563EB; }
QPushButton:hover { background: #1D4ED8; }
QPushButton[kind="danger"] { background: #DC2626; }
QPushButton[kind="danger"]:hover { background: #B91C1C; }
QPushButton[kind="success"] { background: #16A34A; }
QPushButton[kind="success"]:hover { background: #15803D; }
QPushButton[kind="warning"] { background: #D97706; }
QPushButton[kind="warning"]:hover { background: #B45309; }
QPushButton[kind="neutral"] { background: #E2E8F0; color: #1E293B; }
QPushButton[kind="neutral"]:hover { background: #CBD5E1; }
QPushButton[kind="field"] { background: white; color: #1E293B; border: 1px solid #CBD5E1; font-weight: normal; padding: 8px 14px; }
QPushButton[kind="field"]:hover { border-color: #2563EB; }
QPushButton[kind="step"] { background: #E2E8F0; color: #1E293B; font-size: 16px; padding: 7px 0; min-width: 36px; }
QPushButton[kind="step"]:hover { background: #CBD5E1; }
QPushButton[kind="nav"] { background: transparent; color: #1E293B; font-size: 16px; padding: 6px 14px; }
QPushButton[kind="nav"]:hover { background: #E2E8F0; }
QPushButton[kind="nav"]:disabled { color: #CBD5E1; }
QFrame#tabBar { background: #E2E8F0; border-radius: 10px; }
QPushButton[kind="tab"] { background: transparent; color: #1E293B; font-size: 15px; padding: 7px 18px; }
QPushButton[kind="tab"]:hover { background: #CBD5E1; }
QPushButton[kind="tab"]:checked { background: #2563EB; color: white; }
QPushButton:disabled { background: #E2E8F0; color: #94A3B8; }
QPushButton[kind="option"] { background: white; color: #1E293B; border: 1px solid #CBD5E1; font-size: 13px; font-weight: normal; padding: 7px 8px; }
QPushButton[kind="option"]:hover { background: #EFF6FF; }
QPushButton[kind="option"]:checked { background: #2563EB; color: white; border-color: #2563EB; }
QPushButton[kind="option"]:disabled { background: #F8FAFC; color: #B6C2D1; border-color: #E2E8F0; }
QPushButton[kind="option"]:checked:disabled { background: #93B4F5; color: white; border-color: #93B4F5; }

QLineEdit { background: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 8px 10px;
            selection-background-color: #2563EB; }
QLineEdit:focus { border-color: #2563EB; }
QLineEdit:disabled { background: #F1F5F9; color: #64748B; }
QLineEdit#scanEntry { font-family: Consolas; font-size: 24px; padding: 11px 12px; border-width: 2px; }
QLineEdit#scanEntry[locked="true"] { background: #FFEBEE; border-color: #DC2626; }

QLineEdit[result="plain"], QLineEdit[result="yes"], QLineEdit[result="no"], QLineEdit[result="duplicate"] { background: #F8FAFC; }
QLineEdit[result="yes"] { color: #16A34A; }
QLineEdit[result="no"] { color: #64748B; }
QLineEdit[result="duplicate"] { color: #D97706; }
QLineEdit[result="editing"] { background: #FFFACD; }

QComboBox { background: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 8px 10px; combobox-popup: 0; }
QComboBox:focus { border-color: #2563EB; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: none; }
QComboBox QAbstractItemView { background: white; border: 1px solid #CBD5E1; outline: none;
                              selection-background-color: #2563EB; selection-color: white; }

QScrollArea { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #CBD5E1; border-radius: 5px; min-height: 40px; }
QScrollBar::handle:vertical:hover { background: #94A3B8; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

QLabel#reminder { color: #B45309; font-weight: bold; }
QFrame#statusBar { background: #FEF3C7; border: 1px solid #FCD34D; border-radius: 12px; }
QFrame#statusBar QLabel { color: #92400E; font-weight: bold; }

QFrame#previewBar { background: #0F172A; border-radius: 14px; }
QFrame#previewBar QLabel { color: #94A3B8; font-size: 12px; }
QLineEdit#preview { background: transparent; border: none; color: #4ADE80; font-family: Consolas; font-size: 21px; font-weight: bold; padding: 2px 0; }

QLabel#banner { color: white; font-size: 22px; font-weight: bold; border-radius: 12px; }
QLabel#banner[level="success"] { background: #16A34A; }
QLabel#banner[level="warning"] { background: #D97706; }
QLabel#banner[level="danger"] { background: #DC2626; }
QLabel#boxCount { color: #2563EB; font-size: 72px; font-weight: bold; }
QLabel#todayCount { color: #16A34A; font-size: 72px; font-weight: bold; }
QListWidget { border: none; background: transparent; font-family: Consolas; font-size: 15px; outline: none; }
QListWidget::item { padding: 3px 0; font-family: Consolas; }
QListWidget::item:selected { background: #DBEAFE; color: #1E293B; }

QWidget#popupPanel { background: white; }
QMenu { background: white; border: 1px solid #CBD5E1; padding: 6px; }
QCalendarWidget QAbstractItemView { background: white; border: none; outline: none; selection-background-color: #2563EB; selection-color: white; }
QCalendarWidget QAbstractItemView::item:selected { background: #2563EB; color: white; border-radius: 6px; }

QFrame#tile { background: white; border: 1px solid #E2E8F0; border-radius: 16px; }
QFrame#tile:hover { border-color: #2563EB; }
QFrame#tile:disabled { background: #F8FAFC; border-color: #E2E8F0; }
QFrame#tile QLabel#tileTitle { font-size: 20px; font-weight: bold; }
QFrame#tile QLabel:disabled { color: #94A3B8; }
"""
