"""XlsxSearcher 主界面 - PyQt5 版本"""
import csv
import locale
import logging
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from string import Template

import yaml

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTreeWidget, QTreeWidgetItem, QLabel, QLineEdit, QPushButton,
    QStatusBar, QProgressBar, QMessageBox, QFileDialog, QComboBox,
    QSplitter, QTableWidget, QTableWidgetItem, QHeaderView, QAction,
    QSystemTrayIcon, QMenu, QFrame, QToolButton, QStackedWidget,
    QSizePolicy, QStyle, QActionGroup, QAbstractItemView, QListView,
    QStyledItemDelegate, QStyleOptionViewItem, QDialog
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QSettings, QTimer, QEvent,
    QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRectF, QLockFile
)
from PyQt5.QtGui import (
    QBrush, QColor, QIcon, QFont, QFontDatabase, QKeySequence, QPalette,
    QPainter, QPainterPath, QPen
)
from PyQt5.QtNetwork import QLocalServer, QLocalSocket

from core.indexer import IndexManager
from core.alias_parser import parse_sheet_alias_file
from core.scanner import XlsxScanner
from core.searcher import Searcher
from utils.file_utils import open_file, open_in_explorer, copy_to_clipboard

if getattr(sys, 'frozen', False):
    _APP_ROOT = sys._MEIPASS
else:
    _APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_CONFIG_PATH = os.path.join(_APP_ROOT, 'app.yml')
try:
    with open(_CONFIG_PATH, encoding='utf-8') as f:
        _CONFIG = yaml.safe_load(f) or {}
except Exception:
    _CONFIG = {}

_cfg_app = _CONFIG.get('app', {})
VERSION = _cfg_app.get('version', '0.0.0')
DATA_DIR = os.path.normpath(os.path.expanduser(_cfg_app.get('data_dir', '~/.local/XlsxSearcher')))
ICON_REL = _cfg_app.get('icon', 'icons/app_icon.png')

os.makedirs(DATA_DIR, exist_ok=True)
LOG_PATH = os.path.join(DATA_DIR, "app.log")
logging.basicConfig(
    filename=LOG_PATH,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(threadName)s %(message)s",
)

LIGHT_THEME = {
    'bg': '#F3F5F8',
    'card': '#FFFFFF',
    'border': '#E1E5EA',
    'border_strong': '#C9D0D9',
    'text': '#1E2430',
    'muted': '#6E7683',
    'faint': '#9AA3AF',
    'accent': '#2563EB',
    'accent_hover': '#1D4ED8',
    'accent_press': '#1E40AF',
    'accent_soft': '#E8F0FE',
    'hover': '#F3F6FA',
    'press': '#E9EEF5',
    'input': '#FFFFFF',
    'header': '#F8FAFC',
    'row_alt': '#FBFCFE',
    'row_hover': '#F4F7FB',
    'selected': '#E6EEFD',
    'danger': '#DC2626',
    'danger_soft': '#FEF2F2',
    'disabled': '#A7AFBA',
    'disabled_bg': '#F5F6F8',
    'hit': '#FFF3C4',
    'hit_current': '#FFD98A',
    'hit_text': '#4A3B00',
    'scroll': '#C7CEDA',
    'scroll_hover': '#AEB7C4',
    'tooltip_bg': '#111827',
    'tooltip_text': '#F9FAFB',
    'branch': '#8A94A3',
    'status': '#F8FAFC',
}

DARK_THEME = {
    'bg': '#0F1216',
    'card': '#171B21',
    'border': '#2A3038',
    'border_strong': '#3A424D',
    'text': '#E6E9ED',
    'muted': '#9AA3AF',
    'faint': '#6B7280',
    'accent': '#5B9DFF',
    'accent_hover': '#7AB0FF',
    'accent_press': '#4A8AEB',
    'accent_soft': '#1D2E47',
    'hover': '#20262E',
    'press': '#242B34',
    'input': '#12161B',
    'header': '#1B2026',
    'row_alt': '#151A20',
    'row_hover': '#1D232B',
    'selected': '#22324A',
    'danger': '#F87171',
    'danger_soft': '#3A1D1D',
    'disabled': '#6B7280',
    'disabled_bg': '#1B2026',
    'hit': '#5F4A12',
    'hit_current': '#8A6A12',
    'hit_text': '#FFF4C7',
    'scroll': '#3A424D',
    'scroll_hover': '#4B5563',
    'tooltip_bg': '#0B0E12',
    'tooltip_text': '#F3F4F6',
    'branch': '#6B7280',
    'status': '#14181D',
}

_STYLE_TEMPLATE = Template("""
QWidget {
    font-family: "$font";
    font-size: 13px;
    color: $text;
}
QMainWindow, QDialog {
    background: $bg;
}
QWidget#centralWidget {
    background: $bg;
}
QFrame#card, QFrame#topBar {
    background: $card;
    border: 1px solid $border;
    border-radius: 12px;
}
QFrame#actionBar {
    background: transparent;
    border: none;
}
QLabel {
    background: transparent;
}
QLabel#fieldLabel, QLabel#inlineLabel, QLabel#muted, QLabel#resultSummary {
    color: $muted;
    font-size: 12px;
}
QLabel#sectionTitle {
    font-size: 15px;
    font-weight: 600;
    color: $text;
}
QLabel#dirPath {
    color: $text;
    font-size: 13px;
    font-weight: 500;
}
QLabel#emptyTitle {
    font-size: 19px;
    font-weight: 600;
    color: $text;
}
QLabel#emptyText, QLabel#previewPlaceholder {
    color: $muted;
    font-size: 13px;
}
QLabel#statusChip {
    color: $muted;
    padding: 0 10px;
}
QPushButton {
    background: $card;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 500;
    min-height: 18px;
}
QPushButton:hover {
    background: $hover;
    border-color: $accent;
}
QPushButton:pressed {
    background: $press;
}
QPushButton:focus {
    border-color: $accent;
}
QPushButton:disabled {
    background: $disabled_bg;
    border-color: $border;
    color: $disabled;
}
QPushButton#primaryButton {
    background: $accent;
    border: 1px solid $accent;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton#primaryButton:hover {
    background: $accent_hover;
    border-color: $accent_hover;
}
QPushButton#primaryButton:pressed {
    background: $accent_press;
    border-color: $accent_press;
}
QPushButton#primaryButton:disabled {
    background: $disabled_bg;
    border-color: $border;
    color: $disabled;
}
QPushButton#dangerButton {
    color: $danger;
}
QPushButton#dangerButton:hover {
    background: $danger_soft;
    border-color: $danger;
}
QPushButton#linkButton {
    background: transparent;
    border: none;
    color: $accent;
    padding: 4px 6px;
    font-weight: 500;
}
QPushButton#linkButton:hover {
    background: $accent_soft;
}
QToolButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 4px;
    color: $muted;
}
QToolButton:hover {
    background: $hover;
    color: $text;
}
QToolButton#moreButton {
    background: $card;
    border: 1px solid $border_strong;
    border-radius: 8px;
    padding: 7px 10px;
    color: $text;
    font-weight: 500;
}
QToolButton#moreButton:hover {
    background: $hover;
    border-color: $accent;
}
QToolButton#moreButton::menu-indicator {
    image: none;
    width: 0px;
}
QLineEdit {
    background: $input;
    border: 1px solid $border_strong;
    border-radius: 8px;
    padding: 7px 10px;
    selection-background-color: $accent;
    selection-color: #FFFFFF;
}
QLineEdit:focus {
    border: 1px solid $accent;
}
QLineEdit:disabled {
    background: $disabled_bg;
    color: $disabled;
}
QComboBox {
    background: $input;
    border: 1px solid $border_strong;
    border-radius: 8px;
    padding: 6px 10px;
    min-height: 20px;
}
QComboBox:hover {
    border-color: $accent;
}
QComboBox:focus {
    border-color: $accent;
}
QComboBox:disabled {
    background: $disabled_bg;
    color: $disabled;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 30px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    image: none;
    width: 0;
    height: 0;
}
QComboBox QAbstractItemView {
    background: $card;
    border: 1px solid $border_strong;
    border-radius: 10px;
    padding: 6px;
    outline: none;
    selection-background-color: transparent;
    selection-color: $text;
}
QComboBox QAbstractItemView::item {
    min-height: 30px;
    padding: 3px 12px;
    border-radius: 7px;
    margin: 1px 2px;
    text-align: left;
}
QComboBox QAbstractItemView::item:hover {
    background: $hover;
}
QComboBox QAbstractItemView::item:selected {
    background: $accent_soft;
    color: $text;
}
QListView#comboPopupList {
    background: transparent;
    border: none;
    padding: 0px;
    outline: none;
    selection-background-color: transparent;
    selection-color: $text;
}
QListView#comboPopupList::item {
    min-height: 30px;
    padding: 3px 12px;
    border-radius: 7px;
    margin: 1px 2px;
    text-align: left;
}
QListView#comboPopupList::item:hover {
    background: $hover;
}
QListView#comboPopupList::item:selected {
    background: $accent_soft;
    color: $text;
}
QTreeWidget, QTableWidget {
    background: $card;
    border: none;
    alternate-background-color: $row_alt;
    selection-background-color: $selected;
    selection-color: $text;
    outline: none;
}
QTreeWidget::item {
    padding: 5px 4px;
}
QTreeWidget::item:hover, QTableWidget::item:hover {
    background: $row_hover;
}
QTreeWidget::item:selected, QTableWidget::item:selected {
    background: $selected;
    color: $text;
}
QTableWidget {
    gridline-color: $border;
}
QHeaderView::section {
    background: $header;
    color: $muted;
    border: none;
    border-bottom: 1px solid $border;
    padding: 7px 8px;
    font-weight: 600;
}
QHeaderView::section:first {
    border-top-left-radius: 8px;
}
QHeaderView::section:last {
    border-top-right-radius: 8px;
}
QTableCornerButton::section {
    background: $header;
    border: none;
    border-bottom: 1px solid $border;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: $scroll;
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:horizontal {
    background: $scroll;
    border-radius: 3px;
    min-width: 28px;
}
QScrollBar::handle:hover {
    background: $scroll_hover;
}
QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
    border: none;
    width: 0px;
    height: 0px;
}
QSplitter::handle {
    background: transparent;
}
QSplitter::handle:hover {
    background: $accent_soft;
}
QProgressBar {
    background: $border;
    border: none;
    border-radius: 3px;
    max-height: 6px;
    min-height: 6px;
}
QProgressBar::chunk {
    background: $accent;
    border-radius: 3px;
}
QStatusBar {
    background: $status;
    border-top: 1px solid $border;
    color: $muted;
    padding: 2px 10px;
}
QStatusBar::item {
    border: none;
}
QStatusBar QLabel {
    color: $muted;
}
QMenu {
    background: $card;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 26px 7px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background: $accent_soft;
    color: $text;
}
QMenu::item:disabled {
    color: $disabled;
}
QMenu::separator {
    height: 1px;
    background: $border;
    margin: 4px 8px;
}
QMenuBar {
    background: $card;
    color: $text;
    border-bottom: 1px solid $border;
}
QMenuBar::item {
    background: transparent;
    padding: 6px 10px;
    border-radius: 4px;
}
QMenuBar::item:selected {
    background: $hover;
}
QToolTip {
    background: $tooltip_bg;
    color: $tooltip_text;
    border: none;
    padding: 6px 9px;
    border-radius: 6px;
}
QDialog#modernDialog {
    background: transparent;
}
QFrame#dialogCard {
    background: $card;
    border: 1px solid $border_strong;
    border-radius: 14px;
}
QLabel#dialogTitle {
    font-size: 16px;
    font-weight: 600;
    color: $text;
}
QLabel#dialogText {
    color: $muted;
    font-size: 13px;
}
QPushButton#dialogDanger {
    background: $danger;
    color: #FFFFFF;
    border: 1px solid $danger;
    font-weight: 600;
}
QPushButton#dialogDanger:hover {
    border-color: $text;
}
QPushButton#dialogDanger:pressed {
    background: $danger;
}
QMessageBox {
    background: $card;
}
QMessageBox QLabel {
    color: $text;
}
""")


def _ui_font_family():
    """选择当前系统可用的现代界面字体。"""
    try:
        available = set(QFontDatabase().families())
    except Exception:
        available = set()
    for name in (
        'PingFang SC', 'Microsoft YaHei UI', 'Microsoft YaHei',
        'Segoe UI', 'Noto Sans CJK SC', 'Noto Sans SC',
        'Helvetica Neue', 'Arial'
    ):
        if name in available:
            return name
    return QApplication.font().family()


def _is_dark_system():
    """尽量判断系统当前是否为深色外观，失败时按浅色处理。"""
    if sys.platform == 'darwin':
        try:
            import subprocess
            result = subprocess.run(
                ['defaults', 'read', '-g', 'AppleInterfaceStyle'],
                capture_output=True, text=True, timeout=1.5
            )
            return 'dark' in (result.stdout or '').lower()
        except Exception:
            return False
    if sys.platform.startswith('win'):
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize',
            )
            value, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
            return value == 0
        except Exception:
            return False
    return False


def _build_palette(colors):
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(colors['bg']))
    palette.setColor(QPalette.WindowText, QColor(colors['text']))
    palette.setColor(QPalette.Base, QColor(colors['input']))
    palette.setColor(QPalette.AlternateBase, QColor(colors['row_alt']))
    palette.setColor(QPalette.ToolTipBase, QColor(colors['tooltip_bg']))
    palette.setColor(QPalette.ToolTipText, QColor(colors['tooltip_text']))
    palette.setColor(QPalette.Text, QColor(colors['text']))
    palette.setColor(QPalette.Button, QColor(colors['card']))
    palette.setColor(QPalette.ButtonText, QColor(colors['text']))
    palette.setColor(QPalette.BrightText, QColor('#FFFFFF'))
    palette.setColor(QPalette.Link, QColor(colors['accent']))
    palette.setColor(QPalette.Highlight, QColor(colors['accent']))
    palette.setColor(QPalette.HighlightedText, QColor('#FFFFFF'))
    placeholder_role = getattr(QPalette, 'PlaceholderText', None)
    if placeholder_role is not None:
        palette.setColor(placeholder_role, QColor(colors['faint']))
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(colors['disabled']))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(colors['disabled']))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(colors['disabled']))
    return palette


def _build_stylesheet(colors):
    return _STYLE_TEMPLATE.substitute(font=_ui_font_family(), **colors)


class _ComboItemDelegate(QStyledItemDelegate):
    """让下拉项左对齐，避免 QComboBox 在 macOS 上默认居中。"""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.displayAlignment = Qt.AlignLeft | Qt.AlignVCenter

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ''
        style = opt.widget.style() if opt.widget is not None else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        text = index.data(Qt.DisplayRole) or ''
        painter.save()
        color = opt.palette.color(
            QPalette.HighlightedText if opt.state & QStyle.State_Selected else QPalette.Text
        )
        painter.setPen(color)
        painter.drawText(
            option.rect.adjusted(12, 0, -12, 0),
            Qt.AlignLeft | Qt.AlignVCenter,
            str(text),
        )
        painter.restore()


class ModernMenu(QMenu):
    """无原生方框阴影的圆角菜单。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)


class _ComboPopupPanel(QFrame):
    """自绘圆角卡片，使用抗锯齿描边，避免 mask 造成的锯齿和模糊。"""

    def __init__(self, parent=None, flags=Qt.Widget):
        super().__init__(parent, flags)
        self._bg = QColor("#FFFFFF")
        self._border = QColor("#D9DEE7")

    def set_colors(self, bg, border):
        self._bg = QColor(bg)
        self._border = QColor(border).darker(112)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 8, 8)
        painter.fillPath(path, self._bg)
        painter.setPen(QPen(self._border, 1))
        painter.drawPath(path)
        painter.end()


class _ComboListView(QListView):
    """下拉浮层里的列表：回车选中，Esc 关闭。"""

    committed = pyqtSignal(int)
    dismissed = pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            index = self.currentIndex()
            if index.isValid():
                self.committed.emit(index.row())
            event.accept()
            return
        if event.key() == Qt.Key_Escape:
            self.dismissed.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class ModernComboBox(QComboBox):
    """带圆角浮层、逐像素滚动和淡入动画的下拉框，接近 Web 组件的质感。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._chevron_color = QColor("#6E7683")
        self._chevron_disabled = QColor("#A7AFBA")
        self._popup_bg = "#FFFFFF"
        self._popup_border = "#D9DEE7"
        self._popup_panel = None
        self._popup_list = None
        self._popup_anim = QPropertyAnimation(self)
        self._popup_anim.setDuration(110)
        self._popup_anim.setEasingCurve(QEasingCurve.OutCubic)

    def set_chevron_color(self, color, disabled_color=None):
        self._chevron_color = QColor(color)
        if disabled_color:
            self._chevron_disabled = QColor(disabled_color)
        self.update()

    def set_popup_background(self, color, border=None):
        self._popup_bg = color
        if border:
            self._popup_border = border
        if self._popup_panel is not None:
            self._popup_panel.set_colors(self._popup_bg, self._popup_border)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        color = self._chevron_color if self.isEnabled() else self._chevron_disabled
        pen = QPen(color, 1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        x = self.width() - 17
        y = self.height() / 2 - 1
        painter.drawLine(QPointF(x - 3.5, y - 2.0), QPointF(x, y + 2.0))
        painter.drawLine(QPointF(x, y + 2.0), QPointF(x + 3.5, y - 2.0))
        painter.end()

    def _ensure_popup(self):
        if self._popup_panel is not None:
            return
        popup = _ComboPopupPanel(
            self.window(),
            Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint,
        )
        popup.setObjectName("comboPopupPanel")
        popup.setFrameShape(QFrame.NoFrame)
        popup.set_colors(self._popup_bg, self._popup_border)
        # 使用真正的半透明圆角 + 自绘描边，避免 1 位 mask 的锯齿/模糊。
        popup.setAttribute(Qt.WA_TranslucentBackground, True)
        popup.setAttribute(Qt.WA_StyledBackground, False)
        popup.setAutoFillBackground(False)

        layout = QVBoxLayout(popup)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(0)

        view = _ComboListView(popup)
        view.setObjectName("comboPopupList")
        view.setSpacing(2)
        view.setUniformItemSizes(True)
        view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.setFrameShape(QFrame.NoFrame)
        view.setMouseTracking(True)
        view.setItemDelegate(_ComboItemDelegate(view))
        view.setModel(self.model())
        view.clicked.connect(lambda index: self._commit_popup_index(index.row()))
        view.committed.connect(self._commit_popup_index)
        view.dismissed.connect(self.hidePopup)
        layout.addWidget(view)

        self._popup_panel = popup
        self._popup_list = view

    def _place_popup(self):
        popup = self._popup_panel
        if popup is None:
            return
        anchor = self.mapToGlobal(QPoint(0, 0))
        pos = QPoint(anchor.x(), anchor.y() + self.height() + 6)
        screen = QApplication.screenAt(anchor) or self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            width, height = popup.width(), popup.height()
            x = min(max(pos.x(), available.left() + 8), available.right() - width - 8)
            if pos.y() + height > available.bottom() - 8:
                pos.setY(anchor.y() - height - 6)
            pos.setX(x)
        popup.move(pos)

    def _commit_popup_index(self, row):
        if 0 <= row < self.count():
            self.setCurrentIndex(row)
        self.hidePopup()
        self.setFocus(Qt.OtherFocusReason)

    def showPopup(self):
        if self._popup_panel is not None and self._popup_panel.isVisible():
            self.hidePopup()
            return
        if self.count() == 0:
            return
        self._ensure_popup()
        view = self._popup_list
        view.setModel(self.model())
        view.setCurrentIndex(self.model().index(self.currentIndex(), 0))

        rows = min(self.count(), max(1, self.maxVisibleItems()))
        row_height = view.sizeHintForRow(0)
        if row_height <= 0:
            row_height = 34
        content_height = (
            rows * row_height
            + max(0, rows - 1) * view.spacing() * 2
            + 16
        )
        width = max(self.width(), view.sizeHintForColumn(0) + 28)
        if self.count() > rows:
            width += 10
        screen = QApplication.screenAt(self.mapToGlobal(QPoint(0, 0))) or self.screen()
        if screen is not None:
            width = min(width, screen.availableGeometry().width() - 16)
        self._popup_panel.resize(width, content_height)
        self._place_popup()
        self._popup_panel.setWindowOpacity(0.9)
        self._popup_panel.show()
        self._popup_panel.raise_()
        # 部分平台在 show() 时会重新套用原生位置，show 之后再校正一次。
        self._place_popup()
        QTimer.singleShot(0, self._place_popup)
        QTimer.singleShot(30, self._place_popup)
        view.setFocus(Qt.PopupFocusReason)

        self._popup_anim.stop()
        self._popup_anim.setTargetObject(self._popup_panel)
        self._popup_anim.setPropertyName(b"windowOpacity")
        self._popup_anim.setStartValue(0.9)
        self._popup_anim.setEndValue(1.0)
        self._popup_anim.start()

    def hidePopup(self):
        self._popup_anim.stop()
        if self._popup_panel is not None:
            self._popup_panel.hide()


class ElidedLabel(QLabel):
    """按可用宽度省略中间文字的标签，悬停可查看全文。"""

    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self._full_text = text
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._update_elided()

    def setText(self, text):
        self._full_text = text or ''
        self._update_elided()

    def fullText(self):
        return self._full_text

    def _update_elided(self):
        available = max(self.width() - 2, 0)
        if available <= 0:
            elided = self._full_text
        else:
            elided = self.fontMetrics().elidedText(
                self._full_text, Qt.ElideMiddle, available
            )
        super().setText(elided)
        self.setToolTip(self._full_text)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_elided()

    def changeEvent(self, event):
        if event.type() == QEvent.FontChange:
            self._update_elided()
        super().changeEvent(event)


class ModernDialog(QDialog):
    """与当前主题一致的自绘确认 / 提示弹窗。"""

    _BADGE_TEXT = {'info': 'i', 'warn': '!', 'error': '×', 'question': '!'}

    def __init__(self, parent, level, title, text, confirm_text='确定',
                 cancel_text='取消', show_cancel=True, destructive=False):
        super().__init__(parent)
        self.setObjectName('modernDialog')
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedWidth(480)
        self._destructive = destructive

        colors = getattr(parent, '_colors', None) or {}
        card = QFrame()
        card.setObjectName('dialogCard')

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(12)
        badge = QLabel(self._BADGE_TEXT.get(level, 'i'))
        badge.setObjectName('dialogBadge')
        badge.setFixedSize(36, 36)
        badge.setAlignment(Qt.AlignCenter)
        if level == 'info':
            badge_bg = colors.get('accent_soft', '#E7F0FF')
            badge_fg = colors.get('accent', '#2F6FEB')
        else:
            badge_bg = colors.get('danger_soft', '#FDECEC')
            badge_fg = colors.get('danger', '#C0392B')
        badge.setStyleSheet(
            f'background: {badge_bg}; color: {badge_fg}; '
            'border-radius: 18px; font-size: 18px; font-weight: 700;'
        )
        top.addWidget(badge, 0, Qt.AlignTop)

        title_label = QLabel(title)
        title_label.setObjectName('dialogTitle')
        title_label.setWordWrap(True)
        top.addWidget(title_label, 1)
        layout.addLayout(top)

        body = QLabel(text)
        body.setObjectName('dialogText')
        body.setWordWrap(True)
        body.setTextFormat(Qt.PlainText)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(body)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)

        self.cancel_button = None
        if show_cancel:
            cancel = QPushButton(cancel_text)
            cancel.setObjectName('dialogCancel')
            cancel.setMinimumWidth(84)
            cancel.clicked.connect(self.reject)
            buttons.addWidget(cancel)
            self.cancel_button = cancel

        confirm = QPushButton(confirm_text)
        confirm.setObjectName('dialogDanger' if destructive else 'primaryButton')
        confirm.setMinimumWidth(96)
        confirm.clicked.connect(self.accept)
        buttons.addWidget(confirm)
        layout.addLayout(buttons)

        if destructive and self.cancel_button is not None:
            self.cancel_button.setDefault(True)
            self.cancel_button.setFocus()
        else:
            confirm.setDefault(True)
            confirm.setFocus()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None:
            parent = parent.window()
            center = parent.frameGeometry().center()
            self.move(center - self.rect().center())


def _msgbox(parent, level, title, text, buttons=QMessageBox.Ok,
            default_button=None, confirm_text=None, destructive=False):
    """统一的自绘弹窗；返回 QMessageBox 风格的按钮常量。"""
    has_cancel = bool(buttons & (QMessageBox.No | QMessageBox.Cancel))
    dialog = ModernDialog(
        parent, level, title, text,
        confirm_text=confirm_text or ('确定' if has_cancel else '知道了'),
        cancel_text='取消',
        show_cancel=has_cancel,
        destructive=destructive,
    )
    accepted = dialog.exec_() == QDialog.Accepted
    if has_cancel:
        return QMessageBox.Yes if accepted else QMessageBox.No
    return QMessageBox.Ok


class ScanWorker(QThread):
    """扫描工作线程"""
    finished = pyqtSignal(int, int, int, float)  # added, updated, deleted, duration
    error = pyqtSignal(str)
    progress = pyqtSignal(int, int)  # current, total

    def __init__(self, directory, scanner, index_manager):
        super().__init__()
        self.directory = directory
        self.scanner = scanner
        self.index_manager = index_manager

    def _on_progress(self, current, total):
        self.progress.emit(current, total)

    def run(self):
        import time
        start_time = time.time()
        try:
            added, updated, deleted = self.scanner.scan_directory_incremental(
                self.directory, self.index_manager, progress_callback=self._on_progress
            )
            duration = time.time() - start_time
            self.finished.emit(added, updated, deleted, duration)
        except Exception as e:
            self.error.emit(str(e))


class DeepIndexWorker(QThread):
    """深度索引工作线程 — 并行提取所有未索引 sheet 的单元格内容"""
    finished = pyqtSignal(int, int, float)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, int)
    DEFAULT_MAX_PROCESSES = 4

    def __init__(self, index_manager, scanner):
        super().__init__()
        self.index_manager = index_manager
        self.scanner = scanner
        self.warning_summary = ""

    def _deep_index_process_count(self, file_count):
        cpu_count = os.cpu_count() or 2
        default_count = min(self.DEFAULT_MAX_PROCESSES, max(1, cpu_count - 1), file_count)
        configured = os.environ.get("XLSXSEARCHER_DEEP_INDEX_PROCESSES")
        if not configured:
            return default_count
        try:
            return max(1, min(int(configured), file_count))
        except ValueError:
            logging.warning("Invalid XLSXSEARCHER_DEEP_INDEX_PROCESSES=%s", configured)
            return default_count

    def run(self):
        import time
        from collections import defaultdict
        from multiprocessing import get_context
        from core.deep_index_worker import extract_file_cell_texts_pool

        start = time.time()
        processed = 0
        try:
            pending = self.index_manager.get_sheets_without_cell_text()
            total = len(pending)
            if total == 0:
                self.finished.emit(0, 0, 0.0)
                return

            by_file = defaultdict(list)
            for entry in pending:
                by_file[entry['filepath']].append(entry)

            errors = []
            ctx = get_context("spawn")
            max_workers = self._deep_index_process_count(len(by_file))
            logging.info("Deep indexing pool workers: %s", max_workers)

            # Build pool args and metadata lookup
            file_args = []
            file_meta = {}
            for filepath, entries in by_file.items():
                sheet_names = [e['sheet_name'] for e in entries]
                sheet_ids = [e['sheet_id'] for e in entries]
                file_args.append((filepath, sheet_names, True))
                file_meta[filepath] = {
                    'sheet_ids': sheet_ids,
                    'count': len(entries),
                }

            with ctx.Pool(max_workers) as pool:
                for result in pool.imap_unordered(extract_file_cell_texts_pool, file_args):
                    filepath = result['filepath']
                    meta = file_meta[filepath]
                    count = meta['count']

                    if result.get("ok"):
                        texts = result.get("texts") or []
                        updates = [
                            (text, sid)
                            for text, sid in zip(texts, meta['sheet_ids'])
                        ]
                        if updates:
                            self.index_manager.update_sheet_cell_texts_batch(updates)
                        logging.info("Deep indexing finished: %s", filepath)
                    else:
                        error_text = result.get("error", "unknown error")
                        logging.error(
                            "Deep indexing failed: %s: %s\n%s",
                            filepath,
                            error_text,
                            result.get("traceback", ""),
                        )
                        errors.append(f"{os.path.basename(filepath)}: {error_text}")

                    processed += count
                    self.progress.emit(processed, total)

            if errors:
                summary = f"{len(errors)} files failed during deep indexing.\n" + "\n".join(errors[:5])
                if len(errors) > 5:
                    summary += f"\n...and {len(errors) - 5} more."
                self.warning_summary = summary
                logging.warning(summary)

            self.finished.emit(processed, total, time.time() - start)
        except BaseException as e:
            logging.exception("Deep indexing worker failed")
            self.error.emit(str(e))

class SearchWorker(QThread):
    """搜索工作线程 — 在后台执行 SQLite 查询和结果分组，避免阻塞 UI"""
    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, searcher, index_manager, name_keyword, cell_keyword,
                 match_mode, sort_mode='filename_asc'):
        super().__init__()
        self.searcher = searcher
        self.index_manager = index_manager
        self.name_keyword = name_keyword
        self.cell_keyword = cell_keyword
        self.match_mode = match_mode
        self.sort_mode = sort_mode
        self._cancelled = False

    def cancel(self):
        """标记取消，run() 完成后不发射结果"""
        self._cancelled = True

    def run(self):
        try:
            if not self.name_keyword and not self.cell_keyword:
                results = self.index_manager.get_all_files_with_sheets(sort_mode=self.sort_mode)
            else:
                results = self.searcher.search(
                    name_keyword=self.name_keyword,
                    cell_keyword=self.cell_keyword,
                    match_mode=self.match_mode,
                    sort_mode=self.sort_mode,
                )
            if not self._cancelled:
                self.finished.emit(results)
        except Exception as e:
            if not self._cancelled:
                self.error.emit(str(e))


class PreviewWorker(QThread):
    """预览读取工作线程 — 在后台打开文件、流式提取命中与预览窗口，避免阻塞 UI。

    选中大表时旧实现会在主线程同步读取整张表，导致界面冻结数秒；
    这里把 read_sheet_with_hits 移到后台线程，UI 线程只负责渲染。
    支持协作式取消：被新请求取代后，旧结果不会回写 UI（通过 token 判定）。
    """
    finished = pyqtSignal(list, list, list)  # hits, preview_data, header_row
    error = pyqtSignal(str)

    def __init__(self, scanner, filepath, sheet_name, keyword, match_mode,
                 start_row, start_col):
        super().__init__()
        self.scanner = scanner
        self.filepath = filepath
        self.sheet_name = sheet_name
        self.keyword = keyword
        self.match_mode = match_mode
        self.start_row = start_row
        self.start_col = start_col
        self._cancelled = False
        # 由调用方设置，用于在回写时判断是否仍是最新请求
        self.token = 0

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            result = self.scanner.read_sheet_with_hits(
                self.filepath, self.sheet_name,
                keyword=self.keyword, match_mode=self.match_mode,
                start_row=self.start_row, start_col=self.start_col,
            )
            if not self._cancelled:
                hits, preview_data, header_row = result
                self.finished.emit(hits, preview_data, header_row)
        except Exception as e:
            if not self._cancelled:
                self.error.emit(str(e))


_ANSI_ESCAPE_RE = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


def _clean_command_output(text: str) -> str:
    """去掉 ANSI 颜色控制符并统一换行。"""
    text = _ANSI_ESCAPE_RE.sub('', text)
    return text.replace('\r\n', '\n').replace('\r', '\n')


def _decode_command_output(raw: bytes) -> str:
    """解码 git/svn 输出。

    Windows 上 svn 等命令行工具可能按系统 ANSI 代码页（中文系统通常是
    GBK/CP936）输出，不能假定一定是 UTF-8。这里按 BOM/UTF-8、系统首选
    编码、Windows 常见代码页依次严格尝试，避免把中文解成替换字符。
    """
    if not raw:
        return ''
    candidates = ['utf-8-sig', 'utf-8']
    preferred = locale.getpreferredencoding(False)
    if preferred:
        candidates.append(preferred)
    if sys.platform == 'win32':
        candidates.extend(['gb18030', 'gbk', 'cp936', 'big5', 'mbcs'])
    else:
        candidates.append('gb18030')

    tried = set()
    for encoding in candidates:
        key = encoding.lower()
        if key in tried:
            continue
        tried.add(key)
        try:
            text = raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
        if encoding not in ('utf-8', 'utf-8-sig'):
            logging.info("VCS 输出使用 %s 解码", encoding)
        return _clean_command_output(text)

    fallback = preferred or 'utf-8'
    return _clean_command_output(raw.decode(fallback, errors='replace'))


class VcsUpdateWorker(QThread):
    """版本控制更新工作线程：自动识别 git/svn 并执行更新"""
    finished = pyqtSignal(str, float)  # output_text, duration
    error = pyqtSignal(str)

    def __init__(self, directory, parent=None):
        super().__init__(parent)
        self.directory = directory
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        import time
        start = time.time()
        try:
            svn_dir = os.path.join(self.directory, '.svn')
            git_dir = os.path.join(self.directory, '.git')

            if os.path.isdir(svn_dir):
                cmd = ['svn', 'up']
            elif os.path.isdir(git_dir):
                cmd = ['git', 'pull']
            else:
                self.error.emit('未检测到 .svn 或 .git 目录，请确认该目录受版本控制')
                return

            proc = subprocess.Popen(
                cmd,
                cwd=self.directory,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                shell=False,
            )
            chunks = []
            if proc.stdout is not None:
                for chunk in proc.stdout:
                    if self._cancelled:
                        proc.terminate()
                        return
                    chunks.append(chunk)
            proc.wait()
            duration = time.time() - start
            output = _decode_command_output(b''.join(chunks))

            if proc.returncode != 0:
                self.error.emit(f'命令返回非零: {proc.returncode}\n{output}')
            else:
                self.finished.emit(output, duration)
        except FileNotFoundError:
            self.error.emit('未找到命令，请确认 svn/git 已安装并添加到 PATH 环境变量')
        except Exception as e:
            self.error.emit(str(e))


class XlsxSearcherApp(QMainWindow):
    def __init__(self):
        super().__init__()

        # 核心组件
        db_path = os.path.join(DATA_DIR, 'index.db')
        self.index_manager = IndexManager(db_path=db_path)
        self.scanner = XlsxScanner(use_calamine=True)
        self.searcher = Searcher(self.index_manager)
        self.settings = QSettings('XlsxSearcher', 'XlsxSearcher')

        # 状态变量
        self.scan_directory = None
        self.search_results = []
        self.is_scanning = False
        self.search_worker = None
        self.preview_worker = None
        self._preview_token = 0
        self.current_sort_mode = 'filename_asc'
        self.current_view_mode = 'grouped'
        self._pending_status_prefix = ''
        # 托盘常驻
        self.tray_icon = None
        self._really_quit = False
        self._tray_hint_shown = False
        self._close_to_tray = self.settings.value('ui/close_to_tray', True, type=bool)
        self._theme_mode = self.settings.value('ui/theme', 'system')
        if self._theme_mode not in ('light', 'dark', 'system'):
            self._theme_mode = 'system'
        self._system_is_dark = _is_dark_system()
        self._dark_theme = False
        self._preview_render_args = None
        self.preview_state = {
            'filepath': '',
            'sheet_name': '',
            'start_row': 1,
            'start_col': 1,
            'hits': [],
            'current_hit_index': -1,
            'active_keyword': '',
        }

        self._init_actions()
        self._init_ui()
        self._init_menu_bar()
        self._init_tray()
        self._restore_ui_preferences()
        self._restore_scan_directory()
        # 索引查询与初始搜索延后到窗口显示后执行（见 _deferred_startup），
        # 避免拖慢首帧绘制。

    def _deferred_startup(self):
        """窗口显示后再查库并触发初始搜索，保证启动首帧尽快可见。"""
        self._refresh_index_status_label()
        self._check_existing_index()

    def _init_actions(self):
        """集中创建菜单、快捷键和工具栏共用的动作。"""
        self.act_select_dir = QAction("选择目录...", self)
        self.act_select_dir.setShortcut(QKeySequence.Open)
        self.act_select_dir.triggered.connect(self._select_directory)

        self.act_rescan = QAction("重新扫描", self)
        self.act_rescan.setShortcut(QKeySequence.Refresh)
        self.act_rescan.triggered.connect(self._rescan)

        self.act_deep_index = QAction("深度索引", self)
        self.act_deep_index.setToolTip("提取所有文件的单元格内容以支持单元格搜索")
        self.act_deep_index.triggered.connect(self._start_deep_index)

        self.act_import_aliases = QAction("导入映射...", self)
        self.act_import_aliases.setToolTip("导入 bat/txt 映射脚本，支持英文名搜索中文子表")
        self.act_import_aliases.triggered.connect(self._import_sheet_aliases)

        self.act_vcs_update = QAction("更新代码", self)
        self.act_vcs_update.setToolTip("对当前目录执行 svn up 或 git pull")
        self.act_vcs_update.triggered.connect(self._vcs_update)

        self.act_clear_index = QAction("清空索引...", self)
        self.act_clear_index.triggered.connect(self._clear_index)

        self.act_open_log = QAction("打开日志", self)
        self.act_open_log.setShortcut(QKeySequence("Ctrl+L"))
        self.act_open_log.triggered.connect(self._open_log)

        self.act_open_data_dir = QAction("打开数据目录", self)
        self.act_open_data_dir.triggered.connect(
            lambda: open_in_explorer(DATA_DIR)
        )

        self.act_export = QAction("导出结果...", self)
        self.act_export.setShortcut(QKeySequence.SaveAs)
        self.act_export.triggered.connect(self._export_results)

        self.act_toggle_preview = QAction("显示/隐藏预览面板", self)
        self.act_toggle_preview.setShortcuts([
            QKeySequence("Ctrl+`"), QKeySequence("Meta+`")
        ])
        self.act_toggle_preview.triggered.connect(self._toggle_preview)

        self.act_focus_search = QAction("聚焦搜索框", self)
        self.act_focus_search.setShortcut(QKeySequence.Find)
        self.act_focus_search.triggered.connect(self._focus_search_entry)

        self.act_next_hit = QAction("下一个命中", self)
        self.act_next_hit.setShortcut(QKeySequence(Qt.Key_F3))
        self.act_next_hit.triggered.connect(self._goto_next_preview_hit)

        self.act_prev_hit = QAction("上一个命中", self)
        self.act_prev_hit.setShortcut(QKeySequence("Shift+F3"))
        self.act_prev_hit.triggered.connect(self._goto_prev_preview_hit)

        self.act_about = QAction(f"关于 XlsxSearcher {VERSION}", self)
        self.act_about.setMenuRole(QAction.AboutRole)
        self.act_about.triggered.connect(self._show_about)

        self.act_quit = QAction("退出", self)
        self.act_quit.setShortcut(QKeySequence.Quit)
        self.act_quit.setMenuRole(QAction.QuitRole)
        self.act_quit.triggered.connect(self._quit_app)

    def _init_ui(self):
        """初始化现代化、卡片式主界面。"""
        self.setWindowTitle("XlsxSearcher")
        self.setMinimumSize(1000, 700)
        self.resize(1120, 760)

        self.search_timer = QTimer()
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self._do_search)

        if sys.platform == 'darwin':
            self.setUnifiedTitleAndToolBarOnMac(True)

        icon_path = _get_icon_path()
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        if sys.platform == 'darwin':
            # 透明全尺寸标题栏下给交通灯留出安全区，避免顶部卡片压住红黄绿按钮。
            main_layout.setContentsMargins(16, 34, 16, 10)
            central_widget.installEventFilter(self)
        else:
            main_layout.setContentsMargins(16, 12, 16, 10)
        main_layout.setSpacing(12)

        # ── 顶部目录栏 ─────────────────────────────────────────────
        self.top_card = QFrame()
        self.top_card.setObjectName("topBar")
        top_layout = QHBoxLayout(self.top_card)
        if sys.platform == 'darwin':
            self.top_card.installEventFilter(self)
        top_layout.setContentsMargins(14, 10, 14, 10)
        top_layout.setSpacing(10)

        folder_icon = QLabel()
        folder_icon.setObjectName("muted")
        folder_icon.setPixmap(
            self.style().standardIcon(QStyle.SP_DirIcon).pixmap(18, 18)
        )
        folder_icon.setFixedSize(20, 20)
        top_layout.addWidget(folder_icon)

        self.dir_label = ElidedLabel("未选择目录")
        self.dir_label.setObjectName("dirPath")
        self.dir_label.setMinimumWidth(120)
        top_layout.addWidget(self.dir_label, 1)

        self.btn_select_dir = QPushButton("选择目录")
        self.btn_select_dir.setObjectName("primaryButton")
        self.btn_select_dir.setMinimumWidth(96)
        self.btn_select_dir.clicked.connect(self._select_directory)
        top_layout.addWidget(self.btn_select_dir)

        self.btn_rescan = QPushButton("重新扫描")
        self.btn_rescan.setToolTip("重新扫描当前目录 (F5)")
        self.btn_rescan.clicked.connect(self._rescan)
        top_layout.addWidget(self.btn_rescan)

        self.btn_deep_index = QPushButton("深度索引")
        self.btn_deep_index.setToolTip("提取所有文件的单元格内容以支持单元格搜索")
        self.btn_deep_index.clicked.connect(self._start_deep_index)
        top_layout.addWidget(self.btn_deep_index)

        self.btn_import_aliases = QPushButton("导入映射")
        self.btn_import_aliases.setToolTip("导入映射文件，支持用英文配置名搜索中文子表")
        self.btn_import_aliases.clicked.connect(self._import_sheet_aliases)
        top_layout.addWidget(self.btn_import_aliases)

        self.btn_clear_index = QPushButton("清空索引")
        self.btn_clear_index.setObjectName("dangerButton")
        self.btn_clear_index.setToolTip("删除本机索引缓存，不会删除任何 Excel 文件")
        self.btn_clear_index.clicked.connect(self._clear_index)
        top_layout.addWidget(self.btn_clear_index)

        self.btn_more = QToolButton()
        self.btn_more.setObjectName("moreButton")
        self.btn_more.setText("更多")
        self.btn_more.setPopupMode(QToolButton.InstantPopup)
        self.btn_more.setToolButtonStyle(Qt.ToolButtonTextOnly)
        more_menu = ModernMenu(self.btn_more)
        more_menu.addAction(self.act_vcs_update)
        more_menu.addSeparator()
        more_menu.addAction(self.act_open_log)
        more_menu.addAction(self.act_open_data_dir)
        self.btn_more.setMenu(more_menu)
        top_layout.addWidget(self.btn_more)

        main_layout.addWidget(self.top_card)

        # ── 搜索条件卡片 ───────────────────────────────────────────
        self.search_card = QFrame()
        self.search_card.setObjectName("card")
        search_layout = QVBoxLayout(self.search_card)
        search_layout.setContentsMargins(16, 14, 16, 14)
        search_layout.setSpacing(10)

        search_header = QHBoxLayout()
        search_header.setSpacing(8)
        search_title = QLabel("搜索条件")
        search_title.setObjectName("sectionTitle")
        search_header.addWidget(search_title)
        search_hint = QLabel("支持文件名、子表名、英文别名与单元格内容")
        search_hint.setObjectName("muted")
        search_header.addWidget(search_hint)
        search_header.addStretch(1)

        self.btn_clear_search = QPushButton("清空条件")
        self.btn_clear_search.setObjectName("linkButton")
        self.btn_clear_search.setToolTip("清空文件名、子表名、单元格内容和匹配方式")
        self.btn_clear_search.clicked.connect(self._clear_search_conditions)
        search_header.addWidget(self.btn_clear_search)
        search_layout.addLayout(search_header)

        field_row = QHBoxLayout()
        field_row.setSpacing(12)

        self.name_entry = self._make_search_entry("文件名、子表名或英文配置名")
        self.name_entry.textChanged.connect(self._schedule_search)
        self.name_entry.returnPressed.connect(self._on_search_committed)
        self.name_entry.setAccessibleName("文件名或子表名")
        field_row.addWidget(self._field_container("文件名 / 子表名", self.name_entry), 1)

        self.cell_entry = self._make_search_entry("单元格内容（需先深度索引）")
        self.cell_entry.textChanged.connect(self._schedule_search)
        self.cell_entry.returnPressed.connect(self._on_search_committed)
        self.cell_entry.setAccessibleName("单元格内容")
        field_row.addWidget(self._field_container("单元格内容", self.cell_entry), 1)

        self.match_mode_combo = ModernComboBox()
        self.match_mode_combo.addItem("模糊匹配", 'fuzzy')
        self.match_mode_combo.addItem("前缀匹配", 'prefix')
        self.match_mode_combo.addItem("精确匹配", 'exact')
        self.match_mode_combo.currentIndexChanged.connect(self._schedule_search)
        self.match_mode_combo.setAccessibleName("匹配方式")
        self.match_mode_combo.setFixedWidth(128)
        match_container = self._field_container("匹配", self.match_mode_combo)
        match_container.setFixedWidth(128)
        field_row.addWidget(match_container, 0)

        search_layout.addLayout(field_row)
        main_layout.addWidget(self.search_card)

        # ── 结果卡片 ───────────────────────────────────────────────
        self.results_card = QFrame()
        self.results_card.setObjectName("card")
        results_layout = QVBoxLayout(self.results_card)
        results_layout.setContentsMargins(14, 12, 14, 12)
        results_layout.setSpacing(8)

        results_header = QHBoxLayout()
        results_header.setSpacing(8)
        results_title = QLabel("搜索结果")
        results_title.setObjectName("sectionTitle")
        results_header.addWidget(results_title)

        self.result_summary_label = QLabel("尚未搜索")
        self.result_summary_label.setObjectName("resultSummary")
        self.result_summary_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.result_summary_label.setMinimumWidth(80)
        results_header.addWidget(self.result_summary_label, 1)

        results_header.addWidget(self._inline_label("视图"))
        self.view_mode_combo = ModernComboBox()
        self.view_mode_combo.addItem("分组视图", 'grouped')
        self.view_mode_combo.addItem("列表视图", 'flat')
        self.view_mode_combo.currentIndexChanged.connect(self._on_view_mode_changed)
        self.view_mode_combo.setFixedWidth(108)
        results_header.addWidget(self.view_mode_combo)

        results_header.addSpacing(4)
        results_header.addWidget(self._inline_label("排序"))
        self.sort_mode_combo = ModernComboBox()
        self.sort_mode_combo.addItem("文件名 A-Z", 'filename_asc')
        self.sort_mode_combo.addItem("文件名 Z-A", 'filename_desc')
        self.sort_mode_combo.addItem("子表数最多", 'sheet_count_desc')
        self.sort_mode_combo.addItem("子表数最少", 'sheet_count_asc')
        self.sort_mode_combo.currentIndexChanged.connect(self._on_sort_mode_changed)
        self.sort_mode_combo.setFixedWidth(118)
        results_header.addWidget(self.sort_mode_combo)

        results_layout.addLayout(results_header)

        self.result_stack = QStackedWidget()

        self.result_tree = QTreeWidget()
        self.result_tree.setHeaderLabels(["文件名 / 子表", "命中子表数", "别名", "文件路径"])
        self.result_tree.setColumnCount(4)
        self.result_tree.setRootIsDecorated(True)
        self.result_tree.setAlternatingRowColors(False)
        self.result_tree.setUniformRowHeights(True)
        self.result_tree.setIndentation(18)
        self.result_tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.result_tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.result_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.result_tree.setTextElideMode(Qt.ElideMiddle)
        self.result_tree.header().setHighlightSections(False)
        self.result_tree.header().setStretchLastSection(False)
        self.result_tree.header().setMinimumSectionSize(60)
        self.result_tree.currentItemChanged.connect(self._on_current_item_changed)
        self.result_tree.itemDoubleClicked.connect(self._open_file)
        self.result_tree.customContextMenuRequested.connect(self._show_result_context_menu)
        self.result_stack.addWidget(self.result_tree)

        self.result_empty = QWidget()
        empty_layout = QVBoxLayout(self.result_empty)
        empty_layout.setContentsMargins(16, 10, 16, 10)
        empty_layout.setSpacing(6)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.addStretch(1)

        empty_icon = QLabel()
        empty_icon.setPixmap(
            self.style().standardIcon(QStyle.SP_DirOpenIcon).pixmap(32, 32)
        )
        empty_icon.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(empty_icon, 0, Qt.AlignHCenter)

        self.empty_title = QLabel("还没有搜索结果")
        self.empty_title.setObjectName("emptyTitle")
        self.empty_title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(self.empty_title)

        self.empty_text = QLabel("先选择一个 Excel 目录，扫描建立索引后即可快速搜索子表与单元格内容。")
        self.empty_text.setObjectName("emptyText")
        self.empty_text.setAlignment(Qt.AlignCenter)
        self.empty_text.setWordWrap(True)
        empty_layout.addWidget(self.empty_text)

        empty_buttons = QHBoxLayout()
        empty_buttons.setSpacing(8)
        empty_buttons.addStretch(1)
        self.btn_empty_select = QPushButton("选择目录")
        self.btn_empty_select.setObjectName("primaryButton")
        self.btn_empty_select.clicked.connect(self._select_directory)
        empty_buttons.addWidget(self.btn_empty_select)
        self.btn_empty_rescan = QPushButton("重新扫描")
        self.btn_empty_rescan.clicked.connect(self._rescan)
        empty_buttons.addWidget(self.btn_empty_rescan)
        self.btn_empty_clear = QPushButton("清空索引")
        self.btn_empty_clear.setObjectName("linkButton")
        self.btn_empty_clear.clicked.connect(self._clear_index)
        empty_buttons.addWidget(self.btn_empty_clear)
        empty_buttons.addStretch(1)
        empty_layout.addLayout(empty_buttons)
        empty_layout.addStretch(1)

        self.result_stack.addWidget(self.result_empty)
        self.result_stack.setCurrentWidget(self.result_empty)
        results_layout.addWidget(self.result_stack, 1)

        self.splitter = QSplitter(Qt.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(10)
        self.splitter.addWidget(self.results_card)

        # ── 预览卡片 ───────────────────────────────────────────────
        self.preview_container = QFrame()
        self.preview_container.setObjectName("card")
        preview_layout = QVBoxLayout(self.preview_container)
        preview_layout.setContentsMargins(14, 10, 14, 12)
        preview_layout.setSpacing(8)

        preview_header = QHBoxLayout()
        preview_header.setSpacing(8)
        self.btn_toggle_preview = QToolButton()
        self.btn_toggle_preview.setObjectName("iconButton")
        self.btn_toggle_preview.setText("▾")
        self.btn_toggle_preview.setToolTip("收起/展开预览面板 (Ctrl+`)")
        self.btn_toggle_preview.setFixedSize(26, 26)
        self.btn_toggle_preview.clicked.connect(self._toggle_preview)
        preview_header.addWidget(self.btn_toggle_preview)

        self.preview_label = ElidedLabel("预览：请选择一个结果项")
        self.preview_label.setObjectName("sectionTitle")
        self.preview_label.setMinimumWidth(180)
        preview_header.addWidget(self.preview_label, 1)

        self.preview_hit_label = QLabel("命中: 0")
        self.preview_hit_label.setObjectName("muted")
        preview_header.addWidget(self.preview_hit_label)
        preview_layout.addLayout(preview_header)

        self.preview_body = QWidget()
        preview_body_layout = QVBoxLayout(self.preview_body)
        preview_body_layout.setContentsMargins(0, 0, 0, 0)
        preview_body_layout.setSpacing(8)

        preview_search_layout = QHBoxLayout()
        preview_search_layout.setSpacing(8)
        self.preview_search_entry = QLineEdit()
        self.preview_search_entry.setPlaceholderText("在当前预览中搜索")
        self.preview_search_entry.returnPressed.connect(self._search_within_preview)
        self.preview_search_entry.setClearButtonEnabled(True)
        self.preview_search_entry.setEnabled(False)
        preview_search_layout.addWidget(self.preview_search_entry, 1)

        self.btn_preview_prev = QPushButton("上一个")
        self.btn_preview_prev.clicked.connect(self._goto_prev_preview_hit)
        self.btn_preview_prev.setEnabled(False)
        preview_search_layout.addWidget(self.btn_preview_prev)
        self.btn_preview_next = QPushButton("下一个")
        self.btn_preview_next.clicked.connect(self._goto_next_preview_hit)
        self.btn_preview_next.setEnabled(False)
        preview_search_layout.addWidget(self.btn_preview_next)
        preview_body_layout.addLayout(preview_search_layout)

        self.preview_stack = QStackedWidget()
        self.preview_table = QTableWidget()
        self.preview_table.setAlternatingRowColors(True)
        self.preview_table.setShowGrid(False)
        self.preview_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.preview_table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.preview_table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.preview_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.preview_table.customContextMenuRequested.connect(
            self._show_preview_context_menu
        )
        self.preview_table.horizontalHeader().setStretchLastSection(False)
        self.preview_table.horizontalHeader().setHighlightSections(False)
        self.preview_table.verticalHeader().setVisible(True)
        self.preview_table.verticalHeader().setDefaultSectionSize(24)
        self.preview_stack.addWidget(self.preview_table)

        self.preview_placeholder = QLabel("选择上方结果项后，这里会显示工作表的局部预览。")
        self.preview_placeholder.setObjectName("previewPlaceholder")
        self.preview_placeholder.setAlignment(Qt.AlignCenter)
        self.preview_placeholder.setWordWrap(True)
        self.preview_stack.addWidget(self.preview_placeholder)
        self.preview_stack.setCurrentWidget(self.preview_placeholder)
        preview_body_layout.addWidget(self.preview_stack, 1)

        self.preview_body.setMinimumHeight(110)
        preview_layout.addWidget(self.preview_body, 1)
        self.preview_visible = True
        self._saved_splitter_sizes = None
        self.results_card.setMinimumHeight(150)
        self.splitter.addWidget(self.preview_container)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([340, 340])
        main_layout.addWidget(self.splitter, 1)

        # ── 底部操作栏 ─────────────────────────────────────────────
        bottom_widget = QWidget()
        bottom_widget.setObjectName("actionBar")
        bottom_layout = QHBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(2, 0, 2, 2)
        bottom_layout.setSpacing(8)

        self.btn_open = QPushButton("打开文件")
        self.btn_open.setObjectName("primaryButton")
        self.btn_open.clicked.connect(self._open_file)
        self.btn_open.setEnabled(False)
        bottom_layout.addWidget(self.btn_open)

        self.btn_locate = QPushButton("定位文件")
        self.btn_locate.clicked.connect(self._locate_file)
        self.btn_locate.setEnabled(False)
        bottom_layout.addWidget(self.btn_locate)

        self.btn_copy = QPushButton("复制路径")
        self.btn_copy.clicked.connect(self._copy_path)
        self.btn_copy.setEnabled(False)
        bottom_layout.addWidget(self.btn_copy)

        self.btn_export = QPushButton("导出结果")
        self.btn_export.clicked.connect(self._export_results)
        self.btn_export.setEnabled(False)
        bottom_layout.addWidget(self.btn_export)

        bottom_layout.addStretch(1)
        self.scan_progress = QProgressBar()
        self.scan_progress.setFixedWidth(200)
        self.scan_progress.setRange(0, 100)
        self.scan_progress.setValue(0)
        self.scan_progress.setTextVisible(False)
        self.scan_progress.setVisible(False)
        bottom_layout.addWidget(self.scan_progress)
        main_layout.addWidget(bottom_widget)

        # ── 状态栏 ─────────────────────────────────────────────────
        self.status_bar = QStatusBar()
        self.status_bar.setSizeGripEnabled(False)
        self.setStatusBar(self.status_bar)
        self.index_status_label = QLabel("索引：0 文件 · 0 子表 · 深索引 0%")
        self.index_status_label.setObjectName("statusChip")
        self.status_bar.addPermanentWidget(self.index_status_label)
        self.status_bar.showMessage("就绪")

        self.btn_vcs_update = self.act_vcs_update

        saved_preview = self.settings.value('ui/preview_visible', True, type=bool)
        self._set_preview_visible(
            saved_preview, persist=False, remember=False, announce=False
        )
        self._apply_theme()

    def _make_search_entry(self, placeholder):
        entry = QLineEdit()
        entry.setPlaceholderText(placeholder)
        entry.setClearButtonEnabled(True)
        entry.setMinimumHeight(34)
        return entry

    def _field_container(self, caption, widget):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        label = QLabel(caption)
        label.setObjectName("fieldLabel")
        label.setBuddy(widget)
        layout.addWidget(label)
        layout.addWidget(widget)
        return container

    def _inline_label(self, text):
        label = QLabel(text)
        label.setObjectName("inlineLabel")
        return label

    def _init_menu_bar(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件")
        file_menu.addAction(self.act_select_dir)
        file_menu.addAction(self.act_rescan)
        file_menu.addAction(self.act_export)
        file_menu.addSeparator()
        file_menu.addAction(self.act_quit)

        view_menu = menubar.addMenu("视图")
        view_menu.addAction(self.act_toggle_preview)
        view_menu.addAction(self.act_focus_search)
        view_menu.addSeparator()
        view_menu.addAction(self.act_prev_hit)
        view_menu.addAction(self.act_next_hit)
        view_menu.addSeparator()

        theme_menu = view_menu.addMenu("主题")
        theme_group = QActionGroup(self)
        theme_group.setExclusive(True)
        self.theme_actions = {}
        for mode, label in (
            ('system', '跟随系统'), ('light', '浅色'), ('dark', '深色')
        ):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setData(mode)
            action.triggered.connect(
                lambda checked, selected=mode: self._set_theme_mode(selected)
            )
            theme_group.addAction(action)
            theme_menu.addAction(action)
            self.theme_actions[mode] = action

        tools_menu = menubar.addMenu("工具")
        tools_menu.addAction(self.act_deep_index)
        tools_menu.addAction(self.act_import_aliases)
        tools_menu.addAction(self.act_vcs_update)
        tools_menu.addSeparator()
        tools_menu.addAction(self.act_open_log)
        tools_menu.addAction(self.act_open_data_dir)
        tools_menu.addSeparator()
        tools_menu.addAction(self.act_clear_index)

        help_menu = menubar.addMenu("帮助")
        help_menu.addAction(self.act_about)

    def _set_theme_mode(self, mode):
        if mode not in ('system', 'light', 'dark'):
            return
        self._theme_mode = mode
        self.settings.setValue('ui/theme', mode)
        self._apply_theme()

    def _apply_theme(self):
        mode = getattr(self, '_theme_mode', 'system')
        dark = mode == 'dark' or (mode == 'system' and self._system_is_dark)
        self._dark_theme = dark
        self._colors = DARK_THEME if dark else LIGHT_THEME
        app = QApplication.instance()
        if app is not None:
            app.setStyle('Fusion')
            app.setPalette(_build_palette(self._colors))
            app.setStyleSheet(_build_stylesheet(self._colors))
        for combo in self.findChildren(ModernComboBox):
            combo.set_chevron_color(self._colors['muted'], self._colors['disabled'])
            combo.set_popup_background(self._colors['card'], self._colors['border_strong'])
        for theme_mode, action in getattr(self, 'theme_actions', {}).items():
            action.setChecked(theme_mode == mode)
        if hasattr(self, 'dir_label'):
            self.dir_label._update_elided()
        if hasattr(self, 'preview_label'):
            self.preview_label._update_elided()
        if getattr(self, '_preview_render_args', None):
            try:
                self._render_preview_table(*self._preview_render_args)
            except Exception:
                logging.exception("重新应用主题时刷新预览失败")

    def _set_preview_visible(self, visible, persist=True, remember=True, announce=True):
        visible = bool(visible)
        if not hasattr(self, 'preview_body'):
            self.preview_visible = visible
            return
        if not visible and remember and self.preview_visible:
            sizes = self.splitter.sizes()
            if sizes and sizes[1] > 0:
                self._saved_splitter_sizes = sizes
        self.preview_body.setVisible(visible)
        self.btn_toggle_preview.setText("▾" if visible else "▸")
        self.btn_toggle_preview.setToolTip(
            "收起预览面板 (Ctrl+`)" if visible else "展开预览面板 (Ctrl+`)"
        )
        if visible:
            self.preview_container.setMaximumHeight(16777215)
            if self._saved_splitter_sizes:
                QTimer.singleShot(0, lambda: self.splitter.setSizes(self._saved_splitter_sizes))
        else:
            # 折叠时只保留卡片标题栏，避免留下大片空白区域
            self.preview_container.setMaximumHeight(56)
        self.preview_visible = visible
        if persist:
            self.settings.setValue('ui/preview_visible', visible)
        if announce:
            self.status_bar.showMessage(
                "预览面板已展开" if visible else "预览面板已折叠", 2000
            )

    def _show_about(self):
        # 窗口隐藏到托盘时用 None 作父窗口，确保弹窗能正常置顶获得焦点
        parent = self if self.isVisible() else None
        _msgbox(
            parent, 'info', '关于 XlsxSearcher',
            f'XlsxSearcher v{VERSION}\n'
            'Excel 子表搜索工具\n\n'
            '快速搜索 Excel 文件中的工作表名称和单元格内容。'
        )


    def _init_tray(self):
        """创建系统托盘图标，实现关闭窗口后常驻托盘。"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.tray_icon = QSystemTrayIcon(QApplication.windowIcon(), self)
        self.tray_icon.setToolTip("XlsxSearcher")

        menu = QMenu(self)
        show_action = QAction("显示主窗口", self)
        show_action.triggered.connect(self._restore_from_tray)
        menu.addAction(show_action)

        self._tray_toggle_action = QAction("关闭时最小化到托盘", self)
        self._tray_toggle_action.setCheckable(True)
        self._tray_toggle_action.setChecked(self._close_to_tray)
        self._tray_toggle_action.toggled.connect(self._on_tray_toggle)
        menu.addAction(self._tray_toggle_action)

        menu.addSeparator()
        about_action = QAction(f"关于 XlsxSearcher {VERSION}", self)
        about_action.triggered.connect(self._show_about)
        menu.addAction(about_action)

        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._quit_app)
        menu.addAction(quit_action)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason):
        """托盘图标激活：双击（全平台）或单击（非 macOS）恢复主窗口。"""
        if reason == QSystemTrayIcon.DoubleClick:
            self._restore_from_tray()
        elif reason == QSystemTrayIcon.Trigger and sys.platform != 'darwin':
            self._restore_from_tray()

    def _on_tray_toggle(self, checked):
        """切换“关闭时最小化到托盘”开关并持久化。"""
        self._close_to_tray = bool(checked)
        self.settings.setValue('ui/close_to_tray', self._close_to_tray)

    def _restore_from_tray(self):
        """从托盘恢复主窗口。"""
        self.show()
        self.setWindowState(
            (self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive
        )
        self.raise_()
        self.activateWindow()

    def _quit_app(self):
        """真正退出程序：保存状态、清理连接并结束事件循环。"""
        self._really_quit = True
        self._save_ui_preferences()
        self._save_scan_directory()
        try:
            self.index_manager.close_thread_connection()
        except Exception:
            pass
        if self.tray_icon is not None:
            self.tray_icon.hide()
        QApplication.instance().quit()

    def _toggle_preview(self):
        """折叠/展开预览面板。"""
        self._set_preview_visible(not self.preview_visible)

    def keyPressEvent(self, event):
        """保留 Esc 清除焦点，其余快捷键交给 QAction。"""
        if event.key() == Qt.Key_Escape:
            self.result_tree.clearSelection()
            self.result_tree.setCurrentItem(None)
            self._clear_preview()
            self._restore_action_buttons()
            return
        super().keyPressEvent(event)

    def _focus_search_entry(self):
        """Ctrl+F：聚焦主搜索框并全选。"""
        self.name_entry.setFocus(Qt.ShortcutFocusReason)
        self.name_entry.selectAll()

    def _clear_search_conditions(self):
        """清空所有搜索条件并恢复浏览状态。"""
        for entry in (self.name_entry, self.cell_entry):
            entry.blockSignals(True)
            entry.clear()
            entry.blockSignals(False)
        self.match_mode_combo.blockSignals(True)
        self.match_mode_combo.setCurrentIndex(0)
        self.match_mode_combo.blockSignals(False)
        self.search_timer.stop()
        self._do_search()
        self.name_entry.setFocus()

    def _open_log(self):
        """在系统文件管理器中定位日志文件。"""
        log_path = globals().get('LOG_PATH') or ''
        if log_path and os.path.exists(log_path):
            try:
                open_in_explorer(log_path)
                return
            except Exception as exc:
                logging.exception("打开日志失败")
                _msgbox(self, 'error', '打开日志失败', str(exc))
                return
        _msgbox(self, 'info', '日志', '当前还没有生成日志文件。')

    def _check_existing_index(self):
        """检查是否存在已保存的扫描目录（可选显示）"""
        stats = self.index_manager.get_stats()
        if stats['file_count'] > 0:
            self._do_search()
        else:
            self._update_status_summary()

    def _restore_scan_directory(self):
        """恢复上次扫描目录"""
        saved_directory = self.settings.value('scan/last_directory', '')
        if saved_directory and os.path.isdir(saved_directory):
            self.scan_directory = saved_directory
            self.dir_label.setText(saved_directory)
            return

        self.dir_label.setText("未选择目录")

    def _restore_ui_preferences(self):
        """恢复窗口、面板、列宽等界面偏好。"""
        self.match_mode_combo.blockSignals(True)
        self.sort_mode_combo.blockSignals(True)
        self.view_mode_combo.blockSignals(True)

        self._set_combo_by_data(
            self.match_mode_combo,
            self.settings.value('search/match_mode', 'fuzzy')
        )
        self._set_combo_by_data(
            self.sort_mode_combo,
            self.settings.value('search/sort_mode', self.current_sort_mode)
        )
        self._set_combo_by_data(
            self.view_mode_combo,
            self.settings.value('search/view_mode', self.current_view_mode)
        )

        self.match_mode_combo.blockSignals(False)
        self.sort_mode_combo.blockSignals(False)
        self.view_mode_combo.blockSignals(False)

        self.current_sort_mode = self.sort_mode_combo.currentData()
        self.current_view_mode = self.view_mode_combo.currentData()

        geometry = self.settings.value('ui/geometry')
        if geometry:
            self.restoreGeometry(geometry)
        splitter_state = self.settings.value('ui/splitter_state')
        if splitter_state:
            self.splitter.restoreState(splitter_state)
        header_state = self.settings.value('ui/tree_header')
        if header_state:
            self.result_tree.header().restoreState(header_state)
        self._apply_tree_column_layout()
        self._apply_theme()

    def _set_combo_by_data(self, combo_box, value):
        """按 data 值选中下拉项，避免启动时触发多余刷新"""
        for index in range(combo_box.count()):
            if combo_box.itemData(index) == value:
                combo_box.setCurrentIndex(index)
                return

    def _save_ui_preferences(self):
        """保存界面偏好设置"""
        self.settings.setValue('search/match_mode', self.match_mode_combo.currentData())
        self.settings.setValue('search/sort_mode', self.current_sort_mode)
        self.settings.setValue('search/view_mode', self.current_view_mode)
        try:
            self.settings.setValue('ui/geometry', self.saveGeometry())
            self.settings.setValue('ui/splitter_state', self.splitter.saveState())
            self.settings.setValue(
                'ui/tree_header', self.result_tree.header().saveState()
            )
            self.settings.setValue('ui/preview_visible', self.preview_visible)
        except Exception:
            logging.exception("保存界面偏好失败")

    def _refresh_index_status_label(self):
        """刷新索引覆盖率提示。"""
        status = self.index_manager.get_index_status()
        sheet_count = status.get('sheet_count', 0) or 0
        indexed = status.get('indexed_cell_sheet_count', 0) or 0
        pending = status.get('pending_deep_index_count', 0) or 0
        coverage = round(indexed * 100 / sheet_count) if sheet_count else 0
        self.index_status_label.setText(
            f"索引：{status.get('file_count', 0)} 文件 · "
            f"{sheet_count} 子表 · 深索引 {coverage}%"
        )
        if pending:
            self.index_status_label.setToolTip(f"{pending} 个子表尚未深度索引")
        else:
            self.index_status_label.setToolTip("所有子表都已完成深度索引")

    def _restore_action_buttons(self):
        has_selection = self.result_tree.currentItem() is not None
        busy = getattr(self, '_busy', False)
        has_dir = bool(self.scan_directory)
        for btn in [self.btn_open, self.btn_locate, self.btn_copy]:
            btn.setEnabled(has_selection and not busy)
        self.btn_export.setEnabled(bool(self.search_results) and not busy)
        self.btn_select_dir.setEnabled(not busy)
        self.btn_clear_search.setEnabled(not busy)
        self.btn_empty_select.setEnabled(not busy)
        self.btn_empty_rescan.setEnabled(has_dir and not busy)
        self.btn_empty_clear.setEnabled(not busy)
        self.btn_rescan.setEnabled(has_dir and not busy)
        self.btn_deep_index.setEnabled(has_dir and not busy)
        self.btn_clear_index.setEnabled(not busy)
        self.act_select_dir.setEnabled(not busy)
        self.act_rescan.setEnabled(has_dir and not busy)
        self.act_deep_index.setEnabled(has_dir and not busy)
        self.act_import_aliases.setEnabled(not busy)
        self.act_vcs_update.setEnabled(has_dir and not busy)
        self.act_clear_index.setEnabled(not busy)
        self.act_export.setEnabled(bool(self.search_results) and not busy)
        self.btn_vcs_update.setEnabled(has_dir and not busy)
        self.btn_import_aliases.setEnabled(not busy)

    def _set_busy(self, busy, message=''):
        """统一进入/退出长任务状态，避免扫描期间还能触发写操作。"""
        self._busy = bool(busy)
        self.is_scanning = self._busy
        self.scan_progress.setVisible(self._busy)
        if self._busy:
            self.scan_progress.setRange(0, 0)
            self.status_bar.showMessage(message or "处理中...")
        self._restore_action_buttons()

    def _update_empty_state(self):
        """结果为空时显示引导页，否则显示结果树。"""
        if not hasattr(self, 'result_stack'):
            return
        if self.search_results:
            self.result_stack.setCurrentWidget(self.result_tree)
            self.btn_empty_select.setVisible(False)
            self.btn_empty_rescan.setVisible(False)
            self.btn_empty_clear.setVisible(False)
            return
        has_index = self.index_manager.get_stats().get('file_count', 0) > 0
        if not self.scan_directory:
            self.empty_title.setText("还没有选择扫描目录")
            self.empty_text.setText("选择一个包含 Excel 文件的目录，建立索引后即可搜索子表与单元格内容。")
            self.btn_empty_select.setText("选择目录")
            self.btn_empty_select.setVisible(True)
            self.btn_empty_rescan.setVisible(False)
            self.btn_empty_clear.setVisible(False)
        elif not has_index:
            self.empty_title.setText("目录尚未建立索引")
            self.empty_text.setText(f"当前目录：{self.scan_directory}\n点击“重新扫描”建立索引。")
            self.btn_empty_select.setText("更换目录")
            self.btn_empty_select.setVisible(True)
            self.btn_empty_rescan.setVisible(True)
            self.btn_empty_clear.setVisible(False)
        else:
            self.empty_title.setText("没有匹配的结果")
            self.empty_text.setText("试着减少关键词、切换到模糊匹配，或为单元格内容建立深度索引。")
            self.btn_empty_select.setText("更换目录")
            self.btn_empty_select.setVisible(True)
            self.btn_empty_rescan.setVisible(True)
            self.btn_empty_clear.setVisible(True)
        self.result_stack.setCurrentWidget(self.result_empty)

    def _reset_preview_state(self):
        """清空当前预览和命中定位状态。"""
        self.preview_state = {
            'filepath': '',
            'sheet_name': '',
            'start_row': 1,
            'start_col': 1,
            'hits': [],
            'current_hit_index': -1,
            'active_keyword': '',
        }
        self._update_preview_controls()

    def _clear_preview(self, message="预览：请选择一个结果项"):
        """重置预览表格与命中状态。"""
        self._reset_preview_state()
        self.preview_label.setText(message)
        self.preview_table.clear()
        self.preview_table.setRowCount(0)
        self.preview_table.setColumnCount(0)
        self.preview_hit_label.setText("命中: 0")
        self._preview_render_args = None
        if hasattr(self, 'preview_stack'):
            self.preview_placeholder.setText(message)
            self.preview_stack.setCurrentWidget(self.preview_placeholder)
        if hasattr(self, 'preview_search_entry'):
            self.preview_search_entry.setEnabled(False)

    def _update_preview_controls(self):
        """根据当前命中状态刷新预览控件可用性和提示。"""
        has_sheet = bool(self.preview_state.get('filepath') and self.preview_state.get('sheet_name'))
        hits = self.preview_state.get('hits', [])
        current_index = self.preview_state.get('current_hit_index', -1)
        self.preview_search_entry.setEnabled(has_sheet)
        self.btn_preview_prev.setEnabled(len(hits) > 1)
        self.btn_preview_next.setEnabled(len(hits) > 1)
        self.btn_preview_prev.setToolTip("上一个命中 (Shift+F3)")
        self.btn_preview_next.setToolTip("下一个命中 (F3)")

        if hits and current_index >= 0:
            self.preview_hit_label.setText(f"命中: {current_index + 1}/{len(hits)}")
        else:
            self.preview_hit_label.setText(f"命中: {len(hits)}")

    def _compute_preview_start(self, hit):
        """根据命中坐标计算预览窗口左上角。"""
        row = max(int(hit.get('row', 1)) - 3, 1)
        col = max(int(hit.get('col', 1)) - 2, 1)
        return row, col

    def _build_preview_label(self, filepath, sheet_name):
        """拼接预览标题和命中定位信息。"""
        base = f"预览：{sheet_name} · {self._display_path(filepath)}"
        hits = self.preview_state.get('hits', [])
        current_index = self.preview_state.get('current_hit_index', -1)
        if not hits:
            return base

        current_hit = hits[current_index] if 0 <= current_index < len(hits) else hits[0]
        from openpyxl.utils import get_column_letter
        coord = f"{get_column_letter(current_hit['col'])}{current_hit['row']}"
        return f"{base} | 命中 {len(hits)} 处 | 当前 {coord}"

    def _get_window_hit_positions(self, num_rows, num_cols):
        """返回当前预览窗口内所有命中的相对坐标。"""
        positions = set()
        start_row = self.preview_state.get('start_row', 1)
        start_col = self.preview_state.get('start_col', 1)
        end_row = start_row + num_rows - 1
        end_col = start_col + num_cols - 1

        for hit in self.preview_state.get('hits', []):
            row = hit.get('row', 0)
            col = hit.get('col', 0)
            if start_row <= row <= end_row and start_col <= col <= end_col:
                positions.add((row - start_row, col - start_col))

        return positions

    def _get_current_window_hit_position(self):
        """返回当前选中命中在预览窗口中的相对坐标。"""
        hits = self.preview_state.get('hits', [])
        current_index = self.preview_state.get('current_hit_index', -1)
        if not hits or current_index < 0 or current_index >= len(hits):
            return None

        hit = hits[current_index]
        start_row = self.preview_state.get('start_row', 1)
        start_col = self.preview_state.get('start_col', 1)
        return hit['row'] - start_row, hit['col'] - start_col

    def _save_scan_directory(self):
        """保存当前扫描目录"""
        if self.scan_directory:
            self.settings.setValue('scan/last_directory', self.scan_directory)

    def _import_sheet_aliases(self):
        """导入英文配置名到子表名的映射文件。"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            '选择映射文件',
            self.scan_directory or os.path.expanduser('~'),
            'Mapping Files (*.bat *.cmd *.txt);;All Files (*)'
        )
        if not file_path:
            return

        try:
            mappings = parse_sheet_alias_file(file_path)
            if not mappings:
                _msgbox(
                    self, 'warn', '提示',
                    '未在该文件中解析到有效映射。\n'
                    '标准格式: 英文配置名 子表名1 子表名2 ...\n'
                    '示例: TextConfig 界面文本 UI Text\n'
                    '也兼容旧格式: call do_conv.bat TextConfig 界面文本'
                )
                return

            imported_count = self.index_manager.replace_sheet_aliases(file_path, mappings)
            stats = self.index_manager.get_sheet_alias_stats()
            self.status_bar.showMessage(
                f"已导入映射：{imported_count} 条，当前共 {stats['alias_count']} 个英文名 / {stats['mapping_count']} 条映射"
            )
            _msgbox(
                self, 'info', '导入成功',
                f'已从以下文件导入映射:\n{file_path}\n\n'
                f'本次导入 {imported_count} 条映射。\n'
                f'现在可以直接用英文配置名搜索对应子表。'
            )
            self._do_search()
        except UnicodeDecodeError:
            _msgbox(self, 'error', '错误', '文件编码无法识别，请先保存为 UTF-8 编码后再导入')
        except Exception as e:
            _msgbox(self, 'error', '错误', f'导入映射失败: {e}')

    def _select_directory(self):
        """选择扫描目录"""
        directory = QFileDialog.getExistingDirectory(
            self, "选择要扫描的目录", os.path.expanduser("~")
        )
        if directory:
            self.scan_directory = directory
            self.dir_label.setText(self._truncate_path(directory))
            self.dir_label.setToolTip(directory)
            self._save_scan_directory()
            self._start_scan()

    def _rescan(self):
        """重新扫描"""
        if self.scan_directory:
            self._start_scan()
        else:
            _msgbox(self, 'info', '提示', '请先选择要扫描的目录')

    def _vcs_update(self):
        """对当前扫描目录执行 svn up 或 git pull"""
        if self.is_scanning:
            return
        if not self.scan_directory:
            _msgbox(self, 'info', '提示', '请先选择要扫描的目录')
            return

        svn_dir = os.path.join(self.scan_directory, '.svn')
        git_dir = os.path.join(self.scan_directory, '.git')
        if not os.path.isdir(svn_dir) and not os.path.isdir(git_dir):
            _msgbox(self, 'info', '提示',
                    f'目录 "{self.scan_directory}" 下未检测到 .svn 或 .git，请确认该目录受版本控制')
            return

        self._operation = 'vcs'
        self._set_busy(True, "正在更新代码...")

        self.vcs_worker = VcsUpdateWorker(self.scan_directory)
        self.vcs_worker.finished.connect(self._on_vcs_update_complete)
        self.vcs_worker.error.connect(self._on_vcs_update_error)
        self.vcs_worker.start()

    def _on_vcs_update_complete(self, output, duration):
        """代码更新完成"""
        self._set_busy(False)

        time_str = f"{duration:.1f}秒" if duration >= 1 else f"{duration * 1000:.0f}毫秒"
        self.status_bar.showMessage(f"更新完成，耗时 {time_str}")

        # 裁剪过长输出，仅显示末尾关键信息
        lines = output.rstrip().splitlines()
        display = lines[-20:] if len(lines) > 20 else lines
        text = '\n'.join(display)
        if len(lines) > 20:
            text = f"... (共 {len(lines)} 行，仅显示最后 20 行)\n\n{text}"

        _msgbox(self, 'info', f'代码更新完成（{time_str}）', text)

    def _on_vcs_update_error(self, error_msg):
        """代码更新出错"""
        self._set_busy(False)
        self.status_bar.showMessage("更新出错", 4000)
        _msgbox(self, 'error', '更新失败', error_msg)

    def _start_scan(self):
        """开始扫描（在线程中执行）"""
        if self.is_scanning:
            return
        if not self.scan_directory:
            _msgbox(self, 'warn', '提示', '请先选择要扫描的目录')
            return

        self._operation = 'scan'
        self._set_busy(True, "正在扫描...")
        self.scan_progress.setRange(0, 0)

        self.scan_worker = ScanWorker(
            self.scan_directory, self.scanner, self.index_manager
        )
        self.scan_worker.finished.connect(self._on_scan_complete)
        self.scan_worker.error.connect(self._on_scan_error)
        self.scan_worker.progress.connect(self._on_scan_progress)
        self.scan_worker.start()

    def _on_scan_progress(self, current, total):
        """扫描 / 深度索引进度回调。"""
        label = "正在深度索引" if getattr(self, '_operation', 'scan') == 'deep' else "正在扫描"
        if total > 0:
            self.scan_progress.setRange(0, total)
            self.scan_progress.setValue(current)
            self.status_bar.showMessage(f"{label}... {current}/{total}")
        else:
            self.scan_progress.setRange(0, 0)
            self.status_bar.showMessage(f"{label}...")

    def _on_scan_complete(self, added, updated, deleted, duration):
        """扫描完成回调"""
        self._set_busy(False)
        self.scan_progress.setVisible(False)

        # 格式化耗时
        if duration >= 60:
            time_str = f"{duration / 60:.1f}分钟"
        elif duration >= 1:
            time_str = f"{duration:.1f}秒"
        else:
            time_str = f"{duration * 1000:.0f}毫秒"

        self._do_search()
        self._refresh_index_status_label()
        self._pending_status_prefix = (
            f"索引完成：新增 {added}，更新 {updated}，移除 {deleted}，耗时 {time_str}"
        )

    def _on_scan_error(self, error_msg):
        """扫描/深度索引错误回调"""
        self._set_busy(False)
        self.scan_progress.setVisible(False)
        self._refresh_index_status_label()
        self.status_bar.showMessage("操作出错")
        log_path = globals().get('LOG_PATH', '')
        detail = f"{error_msg}\n\n日志：{log_path}" if log_path else error_msg
        _msgbox(self, 'error', '操作失败', detail)

    def _start_deep_index(self):
        """启动深度索引（提取单元格内容）"""
        if self.is_scanning:
            return
        self._operation = 'deep'
        self._set_busy(True, "正在提取单元格内容...")
        self.scan_progress.setRange(0, 0)

        self.deep_worker = DeepIndexWorker(self.index_manager, self.scanner)
        self.deep_worker.finished.connect(self._on_deep_index_complete)
        self.deep_worker.error.connect(self._on_scan_error)
        self.deep_worker.progress.connect(self._on_scan_progress)
        self.deep_worker.start()

    def _on_deep_index_complete(self, processed, total, duration):
        """深度索引完成回调"""
        self._set_busy(False)
        self.scan_progress.setVisible(False)

        # 格式化耗时（与扫描一致，通过 _pending_status_prefix 传递到最终状态栏）
        if duration >= 60:
            time_str = f"{duration / 60:.1f}分钟"
        elif duration >= 1:
            time_str = f"{duration:.1f}秒"
        else:
            time_str = f"{duration * 1000:.0f}毫秒"

        if total == 0:
            self._pending_status_prefix = "深度索引已是最新"
        else:
            self._pending_status_prefix = (
                f"深度索引完成：已处理 {processed}/{total} 个子表，耗时 {time_str}"
            )
            warning_summary = getattr(self.deep_worker, 'warning_summary', '')
            if warning_summary:
                self._pending_status_prefix += "；部分文件处理失败，详见日志"
        self._refresh_index_status_label()
        self._do_search()

    def _clear_index(self):
        """清空索引"""
        if self.is_scanning:
            _msgbox(self, 'warn', '请稍候', '正在扫描或深度索引，请等待当前任务结束。')
            return
        reply = _msgbox(self, 'question', '清空所有索引？',
                        '索引缓存会被删除，下次需要重新扫描。\n不会删除任何 Excel 文件。',
                        buttons=QMessageBox.Yes | QMessageBox.No,
                        default_button=QMessageBox.No,
                        confirm_text='清空索引', destructive=True)
        if reply == QMessageBox.Yes:
            self.index_manager.clear_index()
            self.search_results = []
            self.result_tree.clear()
            self._pending_status_prefix = ''
            self._reset_preview_state()
            self._clear_preview()
            self._refresh_index_status_label()
            self._update_empty_state()
            self._update_status_summary(prefix='索引已清空')
            self._restore_action_buttons()

    def _schedule_search(self):
        """防抖：延迟 180ms 后执行搜索，避免每次按键都触发查询"""
        self.search_timer.start(180)

    def _do_search(self):
        """在后台线程执行搜索，避免阻塞 UI"""
        # 取消上一次未完成的搜索（协作式：旧线程自行结束，不阻塞 UI）
        if self.search_worker and self.search_worker.isRunning():
            self.search_worker.finished.disconnect(self._on_search_finished)
            self.search_worker.error.disconnect(self._on_search_error)
            self.search_worker.cancel()

        name_keyword = self.name_entry.text().strip()
        cell_keyword = self.cell_entry.text().strip()
        match_mode = self.match_mode_combo.currentData()

        self.search_worker = SearchWorker(
            self.searcher, self.index_manager,
            name_keyword, cell_keyword, match_mode,
            self.current_sort_mode
        )
        self.search_worker.finished.connect(self._on_search_finished)
        self.search_worker.error.connect(self._on_search_error)
        self.search_worker.start()

    def _on_search_finished(self, results):
        """后台搜索完成，在 UI 线程更新结果"""
        self.search_results = results
        self._sort_results()
        self._update_results()
        self._refresh_index_status_label()

    def _on_search_error(self, error_msg):
        """后台搜索出错"""
        _msgbox(self, 'error', '搜索错误', f'搜索失败: {error_msg}')

    def _on_search_committed(self):
        """回车立即搜索，不等待防抖计时器。"""
        self.search_timer.stop()
        self._do_search()

    def _update_results(self, status_prefix=None):
        """更新搜索结果并同步空状态、列表和状态栏。"""
        if self.preview_worker is not None:
            self.preview_worker.cancel()
        self._preview_token += 1
        self.result_tree.clear()
        self._reset_preview_state()
        self._clear_preview()

        self.result_tree.setUpdatesEnabled(False)
        try:
            if self.current_view_mode == 'flat':
                self._update_flat_results()
            else:
                self._update_grouped_results()
        finally:
            self.result_tree.setUpdatesEnabled(True)

        self._apply_tree_column_layout()
        self._update_empty_state()
        self._restore_action_buttons()

        if self.search_results:
            matched_sheet_count = sum(
                len(result.get('sheet_names') or []) for result in self.search_results
            )
            view_label = '分组视图' if self.current_view_mode == 'grouped' else '列表视图'
            self.result_summary_label.setText(
                f"{view_label} · {len(self.search_results)} 个文件 · {matched_sheet_count} 个子表"
            )
        else:
            self.result_summary_label.setText("没有匹配结果")

        effective_prefix = status_prefix if status_prefix is not None else self._pending_status_prefix
        self._pending_status_prefix = ''
        self._update_status_summary(prefix=effective_prefix)

    def _apply_tree_column_layout(self):
        """按视图类型设置列宽，路径列自动拉伸，避免出现横向滚动条。"""
        if not hasattr(self, 'result_tree'):
            return
        header = self.result_tree.header()
        width = self.result_tree.viewport().width()
        if width < 120:
            width = max(self.result_tree.width(), 880)
        if self.current_view_mode == 'flat':
            ratios = (0.30, 0.24, 0.18)
        else:
            ratios = (0.34, 0.12, 0.16)
        for index, ratio in enumerate(ratios):
            header.setSectionResizeMode(index, QHeaderView.Interactive)
            self.result_tree.setColumnWidth(index, max(72, int(width * ratio)))
        header.setStretchLastSection(True)
        header.setSectionResizeMode(3, QHeaderView.Stretch)

    def _display_path(self, path):
        """优先显示相对扫描目录的路径，便于快速扫读。"""
        base = self.scan_directory
        if base:
            try:
                relative = os.path.relpath(path, base)
                if relative and not relative.startswith('..'):
                    return relative
            except Exception:
                pass
        return os.path.basename(path) or path

    @staticmethod
    def _sheet_alias_text(result, sheet_name):
        """取子表对应的别名，多个别名用逗号拼接。"""
        aliases = result.get('sheet_aliases', {}).get(sheet_name, [])
        return ', '.join(aliases)

    def _update_grouped_results(self):
        """按文件分组展示结果：路径只出现在文件行，子表行保持干净。"""
        self.result_tree.setRootIsDecorated(True)
        self.result_tree.setHeaderLabels(["文件 / 子表", "子表数", "别名", "路径"])
        first_file = True

        for result in self.search_results:
            filepath = result['filepath']
            display_path = self._display_path(filepath)
            top_item = QTreeWidgetItem([
                result['filename'],
                str(result.get('sheet_count', 0)),
                '',
                display_path,
            ])
            top_item.setData(0, Qt.UserRole, filepath)
            top_item.setData(0, Qt.UserRole + 1, 'file')
            top_item.setData(0, Qt.UserRole + 2, '')
            top_item.setToolTip(0, filepath)
            top_item.setToolTip(3, filepath)
            top_item.setTextAlignment(1, Qt.AlignCenter)
            self.result_tree.addTopLevelItem(top_item)

            for sheet_name in result.get('sheet_names', []):
                child_item = QTreeWidgetItem([
                    sheet_name,
                    '',
                    self._sheet_alias_text(result, sheet_name),
                    '',
                ])
                child_item.setData(0, Qt.UserRole, filepath)
                child_item.setData(0, Qt.UserRole + 1, 'sheet')
                child_item.setData(0, Qt.UserRole + 2, sheet_name)
                child_item.setToolTip(0, f"{sheet_name}\n{filepath}")
                child_item.setToolTip(3, filepath)
                top_item.addChild(child_item)

            if first_file:
                top_item.setExpanded(True)
                first_file = False

    def _update_flat_results(self):
        """平铺列表：每行一个子表，路径相对扫描目录显示。"""
        self.result_tree.setRootIsDecorated(False)
        self.result_tree.setHeaderLabels(["文件名", "子表名称", "别名", "路径"])

        for result in self.search_results:
            filepath = result['filepath']
            display_path = self._display_path(filepath)
            sheet_names = result.get('sheet_names', [])
            if sheet_names:
                for sheet_name in sheet_names:
                    item = QTreeWidgetItem([
                        result['filename'],
                        sheet_name,
                        self._sheet_alias_text(result, sheet_name),
                        display_path,
                    ])
                    item.setData(0, Qt.UserRole, filepath)
                    item.setData(0, Qt.UserRole + 1, 'flat')
                    item.setData(0, Qt.UserRole + 2, sheet_name)
                    item.setToolTip(0, filepath)
                    item.setToolTip(3, filepath)
                    self.result_tree.addTopLevelItem(item)
                continue

            item = QTreeWidgetItem([
                result['filename'],
                '',
                '',
                display_path,
            ])
            item.setData(0, Qt.UserRole, filepath)
            item.setData(0, Qt.UserRole + 1, 'flat')
            item.setData(0, Qt.UserRole + 2, '')
            item.setToolTip(0, filepath)
            item.setToolTip(3, filepath)
            self.result_tree.addTopLevelItem(item)

    def _on_current_item_changed(self, current, previous):
        """键盘/鼠标切换当前项时同步预览与操作按钮。"""
        if current is None:
            self._restore_action_buttons()
            return
        self._on_select(current, 0)

    def _on_select(self, item, column):
        """选中结果项：重置预览内搜索，避免上一次预览关键词串到新结果。"""
        if item is None:
            return
        self._restore_action_buttons()

        filepath = item.data(0, Qt.UserRole)
        item_type = item.data(0, Qt.UserRole + 1)
        sheet_name = item.data(0, Qt.UserRole + 2) or ''

        if item_type == 'file' and not sheet_name:
            for result in self.search_results:
                if result['filepath'] == filepath:
                    sheets = result.get('sheet_names', [])
                    sheet_name = sheets[0] if sheets else ''
                    break
        elif item_type == 'flat' and not sheet_name:
            sheet_name = item.text(1)

        if not filepath or not sheet_name:
            self._reset_preview_state()
            self._clear_preview("预览：请选择一个子表")
            return

        self.preview_search_entry.blockSignals(True)
        self.preview_search_entry.setText(self.cell_entry.text().strip())
        self.preview_search_entry.blockSignals(False)

        search_keyword = self.cell_entry.text().strip() or None
        self._request_preview(
            filepath, sheet_name,
            keyword=search_keyword,
            match_mode=self.match_mode_combo.currentData(),
            navigation=False,
        )

    def _show_result_context_menu(self, pos):
        """结果树右键菜单：打开、定位、复制路径/子表名。"""
        item = self.result_tree.itemAt(pos)
        if item is None:
            return
        self.result_tree.setCurrentItem(item)
        filepath = item.data(0, Qt.UserRole) or ''
        sheet_name = item.data(0, Qt.UserRole + 2) or ''

        menu = QMenu(self)
        open_action = menu.addAction("打开文件")
        locate_action = menu.addAction("在文件管理器中定位")
        menu.addSeparator()
        copy_path_action = menu.addAction("复制文件路径")
        copy_sheet_action = menu.addAction("复制子表名称")
        copy_sheet_action.setEnabled(bool(sheet_name))
        menu.addSeparator()
        copy_all_action = menu.addAction("复制所有结果路径")

        chosen = menu.exec_(self.result_tree.viewport().mapToGlobal(pos))
        if chosen is open_action:
            self._open_file()
        elif chosen is locate_action:
            self._locate_file()
        elif chosen is copy_path_action:
            self._copy_path()
        elif chosen is copy_sheet_action:
            if copy_to_clipboard(sheet_name):
                self.status_bar.showMessage(f"已复制子表名：{sheet_name}", 2500)
        elif chosen is copy_all_action:
            paths = '\n'.join(result['filepath'] for result in self.search_results)
            if paths and copy_to_clipboard(paths):
                self.status_bar.showMessage("已复制所有结果路径", 2500)

    def _preview_selection_text(self):
        """把预览表格中选中的单元格导出为 TSV，便于直接粘贴回 Excel。"""
        indexes = self.preview_table.selectedIndexes()
        if not indexes:
            return ''
        if len(indexes) == 1:
            item = self.preview_table.item(indexes[0].row(), indexes[0].column())
            return item.text() if item is not None else ''
        rows = sorted({index.row() for index in indexes})
        cols = sorted({index.column() for index in indexes})
        lines = []
        for row in rows:
            values = []
            for col in cols:
                item = self.preview_table.item(row, col)
                values.append(item.text() if item is not None else '')
            lines.append('\t'.join(values))
        return '\n'.join(lines)

    def _show_preview_context_menu(self, pos):
        """预览表格右键菜单：复制选中单元格/整行。"""
        item = self.preview_table.itemAt(pos)
        if item is None:
            return
        if not self.preview_table.selectedItems():
            self.preview_table.setCurrentItem(item)
        menu = QMenu(self)
        copy_cells = menu.addAction("复制选中单元格")
        copy_row = menu.addAction("复制当前行")
        chosen = menu.exec_(self.preview_table.viewport().mapToGlobal(pos))
        if chosen is copy_cells:
            text = self._preview_selection_text()
            if text and copy_to_clipboard(text):
                self.status_bar.showMessage("已复制选中单元格", 2500)
        elif chosen is copy_row:
            row = item.row()
            values = []
            for col in range(self.preview_table.columnCount()):
                cell = self.preview_table.item(row, col)
                values.append(cell.text() if cell is not None else '')
            if copy_to_clipboard('\t'.join(values)):
                self.status_bar.showMessage("已复制当前行", 2500)

    @staticmethod
    def _is_numeric_text(value):
        if not value:
            return False
        try:
            float(value.replace(',', '').replace('%', '').strip())
            return True
        except (TypeError, ValueError):
            return False

    def _render_preview_table(self, filepath, sheet_name, data, header_row,
                               data_start_row, start_col):
        """将已加载的数据渲染到预览表格（不读文件）。"""
        self.preview_state['start_row'] = data_start_row
        self.preview_state['start_col'] = start_col
        self._preview_render_args = (
            filepath, sheet_name, data, header_row, data_start_row, start_col
        )
        self.preview_label.setText(self._build_preview_label(filepath, sheet_name))
        self.preview_stack.setCurrentWidget(self.preview_table)

        if not data:
            self._clear_preview(message=f"预览：{sheet_name}（空表）")
            return

        num_rows = len(data)
        num_cols = max((len(row) for row in data), default=0)

        self.preview_table.setRowCount(num_rows)
        self.preview_table.setColumnCount(num_cols)
        self.preview_table.clearContents()

        header = self.preview_table.horizontalHeader()
        for col in range(num_cols):
            header.setSectionResizeMode(col, QHeaderView.Interactive)
        header.setStretchLastSection(False)

        from openpyxl.utils import get_column_letter
        headers = []
        for i in range(num_cols):
            if header_row and i < len(header_row) and (header_row[i] or '').strip():
                headers.append(header_row[i])
            else:
                headers.append(get_column_letter(start_col + i))
        self.preview_table.setHorizontalHeaderLabels(headers)
        self.preview_table.setVerticalHeaderLabels(
            [str(data_start_row + i) for i in range(num_rows)]
        )

        colors = getattr(self, '_colors', LIGHT_THEME)
        hit_color = QColor(colors.get('hit', '#FFF3C4'))
        current_color = QColor(colors.get('hit_current', '#FFD98A'))
        hit_text_color = QColor(colors.get('hit_text') or colors.get('text', '#1F2937'))

        window_hits = self._get_window_hit_positions(num_rows, num_cols)
        current_hit_position = self._get_current_window_hit_position()
        for r, row_data in enumerate(data):
            for c, cell_val in enumerate(row_data):
                if cell_val is None:
                    value = ''
                elif isinstance(cell_val, float) and cell_val.is_integer():
                    value = str(int(cell_val))
                else:
                    value = str(cell_val)
                    if '.' in value:
                        integer, fraction = value.split('.', 1)
                        if fraction and set(fraction) == {'0'} and integer.lstrip('-').isdigit():
                            value = integer
                item = QTableWidgetItem(value)
                if value:
                    item.setToolTip(value)
                if self._is_numeric_text(value):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                hit_key = (r, c)
                if hit_key in window_hits:
                    item.setBackground(QBrush(hit_color))
                    item.setForeground(QBrush(hit_text_color))
                if current_hit_position == hit_key:
                    item.setBackground(QBrush(current_color))
                self.preview_table.setItem(r, c, item)

        self._apply_preview_column_widths(num_cols)
        self._update_preview_controls()
        self.preview_label.setText(self._build_preview_label(filepath, sheet_name))

    def _request_preview(self, filepath, sheet_name, *, keyword=None,
                          match_mode='fuzzy', start_row=None, start_col=None,
                          navigation=False):
        """异步加载预览。navigation=True 表示仅刷新窗口、保留现有命中列表。"""
        if not filepath or not sheet_name:
            return
        if not os.path.exists(filepath):
            self._clear_preview(message="预览：文件不存在或已被移动")
            return

        # 取消上一个未完成的预览请求（结果仍会返回，但被 token 判定为过期而丢弃）
        if self.preview_worker is not None:
            self.preview_worker.cancel()

        self._preview_token += 1
        token = self._preview_token
        if not navigation:
            self.preview_placeholder.setText(f"正在加载「{sheet_name}」的预览...")
            self.preview_stack.setCurrentWidget(self.preview_placeholder)

        worker = PreviewWorker(
            self.scanner, filepath, sheet_name, keyword, match_mode,
            start_row, start_col
        )
        worker.token = token
        request = {
            'filepath': filepath,
            'sheet_name': sheet_name,
            'keyword': keyword,
            'start_row': start_row,
            'start_col': start_col,
            'navigation': navigation,
        }
        worker.finished.connect(
            lambda hits, data, header: self._on_preview_ready(token, request, hits, data, header, worker)
        )
        worker.error.connect(
            lambda msg: self._on_preview_error(token, msg, worker)
        )
        self.preview_worker = worker
        worker.start()

    def _on_preview_ready(self, token, request, hits, data, header_row, worker):
        """后台预览读取完成，在 UI 线程更新状态并渲染。"""
        if worker is self.preview_worker:
            self.preview_worker = None
        worker.deleteLater()
        if token != self._preview_token:
            return  # 已被更新的请求取代

        filepath = request['filepath']
        sheet_name = request['sheet_name']

        if request['navigation']:
            # 仅刷新窗口，保留现有命中与当前命中索引
            start_row = request['start_row']
            start_col = request['start_col']
        else:
            current_hit_index = 0 if hits else -1
            if hits:
                start_row, start_col = self._compute_preview_start(hits[0])
            else:
                start_row, start_col = 2, 1
            self.preview_state.update({
                'filepath': filepath,
                'sheet_name': sheet_name,
                'hits': hits,
                'current_hit_index': current_hit_index,
                'active_keyword': request['keyword'],
            })

        if start_row <= 1:
            # 窗口从第 1 行开始时，预览数据包含表头行；表头已单独渲染，避免重复显示。
            if data:
                data = data[1:]
            data_start_row = 2
        else:
            data_start_row = start_row
        self._render_preview_table(filepath, sheet_name, data, header_row,
                                   data_start_row, start_col)

    def _on_preview_error(self, token, msg, worker):
        if worker is self.preview_worker:
            self.preview_worker = None
        worker.deleteLater()
        if token != self._preview_token:
            return
        self._clear_preview(message=f"预览：读取失败 - {msg}")
        self.status_bar.showMessage("预览加载失败", 4000)

    def _update_preview(self, filepath, sheet_name, start_row=1, start_col=1):
        """加载预览面板（异步）。用于命中跳转等已有 hits 的场景，保留命中列表。"""
        self._request_preview(
            filepath, sheet_name,
            keyword=None,
            start_row=start_row,
            start_col=start_col,
            navigation=True,
        )

    def _search_within_preview(self):
        """在当前预览的 sheet 内重新搜索并跳到首个命中（异步）。"""
        filepath = self.preview_state.get('filepath')
        sheet_name = self.preview_state.get('sheet_name')
        if not filepath or not sheet_name:
            return

        keyword = self.preview_search_entry.text().strip()
        match_mode = self.match_mode_combo.currentData()

        self._request_preview(
            filepath, sheet_name,
            keyword=keyword or None,
            match_mode=match_mode,
            navigation=False,
        )

    def _goto_prev_preview_hit(self):
        """跳到上一个命中。"""
        self._goto_preview_hit(-1)

    def _goto_next_preview_hit(self):
        """跳到下一个命中。"""
        self._goto_preview_hit(1)

    def _goto_preview_hit(self, step):
        """在命中列表中跳转。"""
        hits = self.preview_state.get('hits', [])
        if not hits:
            return

        current_index = self.preview_state.get('current_hit_index', -1)
        if current_index < 0:
            current_index = 0
        else:
            current_index = (current_index + step) % len(hits)

        self.preview_state['current_hit_index'] = current_index
        start_row, start_col = self._compute_preview_start(hits[current_index])
        self._update_preview(
            self.preview_state['filepath'],
            self.preview_state['sheet_name'],
            start_row=start_row,
            start_col=start_col,
        )

    def _apply_preview_column_widths(self, num_cols):
        """按内容确定基础宽度，再把剩余空间尽量均分到所有列。"""
        if num_cols <= 0:
            return

        min_width = 80
        max_width = 240

        self.preview_table.resizeColumnsToContents()

        widths = []
        for col in range(num_cols):
            content_width = self.preview_table.columnWidth(col)
            widths.append(min(max(content_width, min_width), max_width))

        available_width = max(self.preview_table.viewport().width() - 20, 0)
        total_width = sum(widths)

        if available_width > total_width:
            extra_width = available_width - total_width
            add_per_col, remainder = divmod(extra_width, num_cols)
            widths = [
                width + add_per_col + (1 if index < remainder else 0)
                for index, width in enumerate(widths)
            ]

        for col, width in enumerate(widths):
            self.preview_table.setColumnWidth(col, width)

    def _get_selected_filepath(self):
        """获取选中的文件路径"""
        selected_items = self.result_tree.selectedItems()
        if selected_items:
            return selected_items[0].data(0, Qt.UserRole)
        return None

    def _on_sort_mode_changed(self):
        """切换排序模式"""
        self.current_sort_mode = self.sort_mode_combo.currentData()
        self._save_ui_preferences()
        self._sort_results()
        self._update_results()

    def _on_view_mode_changed(self):
        """切换结果视图模式"""
        self.current_view_mode = self.view_mode_combo.currentData()
        self._save_ui_preferences()
        self._update_results()

    def _sort_results(self):
        """按当前规则排序结果（filename 模式已由 SQL 排序，跳过 Python 重排）"""
        sort_mode = self.current_sort_mode or 'filename_asc'

        if sort_mode.startswith('sheet_count'):
            self.search_results.sort(
                key=lambda item: (item.get('sheet_count', 0), item['filename'].lower(), item['filepath'].lower())
            )
            if sort_mode == 'sheet_count_desc':
                self.search_results.reverse()

    def _update_status_summary(self, prefix: str = None):
        """更新结果统计"""
        file_count = len(self.search_results)
        matched_sheet_count = sum(len(result.get('sheet_names', [])) for result in self.search_results)
        view_label = '分组视图' if self.current_view_mode == 'grouped' else '列表视图'
        if hasattr(self, 'result_summary_label'):
            self.result_summary_label.setText(
                f"{view_label} · {file_count} 个文件 · {matched_sheet_count} 个子表"
            )
        if self.is_scanning:
            return

        index_status = self.index_manager.get_index_status()
        summary = f"{view_label}：找到 {file_count} 个文件，{matched_sheet_count} 个子表命中"

        cell_keyword = self.cell_entry.text().strip() if hasattr(self, 'cell_entry') else ''
        name_keyword = self.name_entry.text().strip() if hasattr(self, 'name_entry') else ''
        match_mode = self.match_mode_combo.currentData() if hasattr(self, 'match_mode_combo') else 'fuzzy'

        if index_status['file_count'] == 0:
            summary += " | 提示：请先选择目录并扫描建立索引"
        elif file_count == 0:
            if cell_keyword and index_status['pending_deep_index_count'] > 0:
                summary += (
                    " | 提示：未找到结果，且还有 "
                    f"{index_status['pending_deep_index_count']} 个子表未完成深度索引"
                )
            elif match_mode == 'exact' and (name_keyword or cell_keyword):
                summary += " | 提示：当前为精确匹配，可尝试切换到模糊匹配"
            else:
                summary += (
                    " | 提示：当前索引中共有 "
                    f"{index_status['file_count']} 个文件 / {index_status['sheet_count']} 个子表，可尝试放宽关键词"
                )
        elif cell_keyword and index_status['pending_deep_index_count'] > 0:
            summary += (
                " | 提示：仍有 "
                f"{index_status['pending_deep_index_count']} 个子表未完成深度索引，单元格搜索可能不完整"
            )

        if prefix:
            self.status_bar.showMessage(f"{prefix}；{summary}")
            return
        self.status_bar.showMessage(summary)

    def _open_file(self):
        """打开文件"""
        filepath = self._get_selected_filepath()
        if filepath and os.path.exists(filepath):
            try:
                open_file(filepath)
            except Exception as e:
                _msgbox(self, 'error', '错误', f'无法打开文件: {e}')
        else:
            _msgbox(self, 'warn', '警告', '文件不存在或已被移动')

    def _locate_file(self):
        """在资源管理器中定位文件"""
        filepath = self._get_selected_filepath()
        if filepath and os.path.exists(filepath):
            try:
                open_in_explorer(filepath)
            except Exception as e:
                _msgbox(self, 'error', '错误', f'无法定位文件: {e}')
        else:
            _msgbox(self, 'warn', '警告', '文件不存在或已被移动')

    def _copy_path(self):
        """复制文件路径"""
        filepath = self._get_selected_filepath()
        if filepath:
            if copy_to_clipboard(filepath):
                self.status_bar.showMessage('路径已复制到剪贴板', 2500)
            else:
                _msgbox(self, 'error', '错误', '复制失败')
        else:
            _msgbox(self, 'warn', '警告', '请先选择文件')

    def _export_results(self):
        """导出当前搜索结果为 CSV"""
        if not self.search_results:
            _msgbox(self, 'info', '提示', '当前没有可导出的搜索结果')
            return

        default_path = os.path.join(os.path.expanduser('~'), 'xlsx_search_results.csv')
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            '导出搜索结果',
            default_path,
            'CSV Files (*.csv)'
        )
        if not file_path:
            return

        try:
            with open(file_path, 'w', newline='', encoding='utf-8-sig') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(['文件名', '子表名称', '别名', '文件路径', '命中子表数'])

                for result in self.search_results:
                    sheet_names = result.get('sheet_names', [])
                    if sheet_names:
                        for sheet_name in sheet_names:
                            writer.writerow([
                                result['filename'],
                                sheet_name,
                                self._sheet_alias_text(result, sheet_name),
                                result['filepath'],
                                result.get('sheet_count', 0)
                            ])
                        continue

                    writer.writerow([
                        result['filename'],
                        '',
                        '',
                        result['filepath'],
                        result.get('sheet_count', 0)
                    ])

            self.status_bar.showMessage(f'已导出 {len(self.search_results)} 个文件到 {file_path}', 5000)
        except Exception as e:
            _msgbox(self, 'error', '错误', f'导出失败: {e}')

    def _truncate_path(self, path, max_length=50):
        """截断路径显示"""
        if len(path) <= max_length:
            return path
        return "..." + path[-max_length:]

    def closeEvent(self, event):
        """窗口关闭：保存偏好；启用托盘时隐藏到托盘而非退出。"""
        self._save_ui_preferences()
        self._save_scan_directory()

        if (self.tray_icon is not None and self._close_to_tray
                and not self._really_quit):
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self.tray_icon.showMessage(
                    "XlsxSearcher",
                    "已最小化到托盘，右键图标可退出",
                    QSystemTrayIcon.Information,
                    3000,
                )
            return

        self._really_quit = True
        if self.tray_icon is not None:
            self.tray_icon.hide()
        event.accept()
        # 托盘模式下 quitOnLastWindowClosed 为 False，需显式结束事件循环
        QApplication.instance().quit()

    def event(self, event):
        """macOS 点击 Dock 图标时，把隐藏到托盘的窗口重新显示出来。"""
        if event.type() == QEvent.ApplicationActivate and self.isHidden():
            self._restore_from_tray()
        return super().event(event)

    def eventFilter(self, obj, event):
        """顶部区域拖拽窗口 + 双击放大（macOS 统一标题栏）"""
        if sys.platform != 'darwin':
            return super().eventFilter(obj, event)

        if event.type() == event.MouseButtonDblClick:
            if self.isMaximized():
                self.showNormal()
            else:
                self.showMaximized()
            return True

        if event.type() == event.MouseButtonPress and event.button() == Qt.LeftButton:
            try:
                self.windowHandle().startSystemMove()
                return True
            except Exception:
                pass

        return super().eventFilter(obj, event)

    def run(self):
        """运行应用"""
        self.show()


def _get_icon_path():
    return os.path.join(_APP_ROOT, ICON_REL)


def _fix_macos_cfbundle_name():
    """在 QApplication 创建前修改 CFBundleName，防止 Qt 读取到 'Python'"""
    if sys.platform != 'darwin':
        return
    try:
        import ctypes
        import ctypes.util

        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library('objc'))
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]

        def msg(restype, *argtypes):
            objc.objc_msgSend.restype = restype
            objc.objc_msgSend.argtypes = list(argtypes)
            return objc.objc_msgSend

        # 获取 NSBundle.mainBundle
        NSBundle = objc.objc_getClass(b'NSBundle')
        sel_main = objc.sel_registerName(b'mainBundle')
        bundle = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(NSBundle, sel_main)

        # 获取 infoDictionary
        sel_info = objc.sel_registerName(b'infoDictionary')
        info = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(bundle, sel_info)
        if not info:
            return

        # 造 NSString
        NSString = objc.objc_getClass(b'NSString')
        sel_str = objc.sel_registerName(b'stringWithUTF8String:')
        key = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)(
            NSString, sel_str, b'CFBundleName'
        )
        val = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)(
            NSString, sel_str, b'XlsxSearcher'
        )

        # 尝试通过 setValue:forKey: 直接修改 info dict（可能 immutable 则静默失败）
        sel_setValue = objc.sel_registerName(b'setValue:forKey:')
        msg(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
            info, sel_setValue, val, key
        )
    except Exception:
        pass


def _apply_macos_unified_titlebar(window):
    """将 macOS 标题栏设置为透明统一样式（类似微信 macOS 端）"""
    if sys.platform != 'darwin':
        return
    try:
        import ctypes
        import ctypes.util

        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library('objc'))
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]

        def msg(restype, *argtypes):
            objc.objc_msgSend.restype = restype
            objc.objc_msgSend.argtypes = list(argtypes)
            return objc.objc_msgSend

        # winId() -> NSView* -> [view window] -> NSWindow*
        view_ptr = int(window.winId())
        view = ctypes.c_void_p(view_ptr)
        sel_window = objc.sel_registerName(b'window')
        ns_window = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(view, sel_window)
        if not ns_window:
            return

        # 1. titlebarAppearsTransparent = YES
        sel_transparent = objc.sel_registerName(b'setTitlebarAppearsTransparent:')
        msg(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_byte)(ns_window, sel_transparent, True)

        # 2. styleMask |= NSWindowStyleMaskFullSizeContentView (1 << 15)
        sel_styleMask = objc.sel_registerName(b'styleMask')
        current_mask = msg(ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p)(ns_window, sel_styleMask)
        NSWindowStyleMaskFullSizeContentView = 1 << 15
        sel_setStyleMask = objc.sel_registerName(b'setStyleMask:')
        msg(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong)(
            ns_window, sel_setStyleMask, current_mask | NSWindowStyleMaskFullSizeContentView
        )

        # 3. 保持 movableByWindowBackground = NO：macOS 下若开启，
        #    QHeaderView 的列拖动/调宽会被 AppKit 误判成拖动整个窗口；
        #    顶部区域的窗口拖拽已由 eventFilter 中的 startSystemMove() 负责

        # 4. 隐藏原生标题文字，避免与控件重叠
        # NSWindowTitleHidden = 1
        sel_setTitleVisibility = objc.sel_registerName(b'setTitleVisibility:')
        msg(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(ns_window, sel_setTitleVisibility, 1)

    except Exception:
        pass


def _fix_macos_app_title(retry=0):
    """重命名 NSApplication 主菜单中的 App 菜单标题"""
    if sys.platform != 'darwin':
        return
    try:
        import ctypes
        import ctypes.util

        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library('objc'))
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]

        def msg(restype, *argtypes):
            objc.objc_msgSend.restype = restype
            objc.objc_msgSend.argtypes = list(argtypes)
            return objc.objc_msgSend

        NSApp_cls = objc.objc_getClass(b'NSApplication')
        sel_shared = objc.sel_registerName(b'sharedApplication')
        shared = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(NSApp_cls, sel_shared)

        sel_mainMenu = objc.sel_registerName(b'mainMenu')
        main_menu = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(shared, sel_mainMenu)

        # 菜单可能还没创建好，重试
        if not main_menu:
            if retry < 10:
                QTimer.singleShot(100, lambda: _fix_macos_app_title(retry + 1))
            return

        sel_item = objc.sel_registerName(b'itemAtIndex:')
        app_item = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(
            main_menu, sel_item, 0
        )
        if not app_item:
            return

        sel_submenu = objc.sel_registerName(b'submenu')
        app_menu = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(app_item, sel_submenu)
        if not app_menu:
            return

        NSString = objc.objc_getClass(b'NSString')
        sel_str = objc.sel_registerName(b'stringWithUTF8String:')
        title = msg(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)(
            NSString, sel_str, b'XlsxSearcher'
        )

        sel_setTitle = objc.sel_registerName(b'setTitle:')
        msg(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(app_menu, sel_setTitle, title)

    except Exception:
        pass


_SINGLE_INSTANCE_KEY = 'XlsxSearcher.instance.v1'


def _notify_running_instance(timeout_ms=1500):
    """如果已有实例在运行，通知它显示窗口并返回 True。"""
    deadline = time.monotonic() + max(0, timeout_ms) / 1000.0
    while True:
        socket = QLocalSocket()
        socket.connectToServer(_SINGLE_INSTANCE_KEY)
        if socket.waitForConnected(400):
            try:
                socket.write(b'show')
                socket.flush()
                socket.waitForBytesWritten(300)
            finally:
                socket.disconnectFromServer()
            return True
        if time.monotonic() >= deadline:
            return False
        QThread.msleep(80)


def _acquire_instance_lock():
    """跨平台单实例锁；失败说明已有实例持锁。"""
    lock_path = os.path.join(tempfile.gettempdir(), 'XlsxSearcher.instance.lock')
    lock = QLockFile(lock_path)
    lock.setStaleLockTime(10_000)
    if lock.tryLock(100):
        return lock
    return None


def _install_single_instance_server(window):
    """注册单实例监听；已有实例占用时返回 None。"""
    QLocalServer.removeServer(_SINGLE_INSTANCE_KEY)
    server = QLocalServer(window)
    if not server.listen(_SINGLE_INSTANCE_KEY):
        return None

    def _on_new_connection():
        while server.hasPendingConnections():
            connection = server.nextPendingConnection()
            try:
                connection.waitForReadyRead(80)
                connection.readAll()
            except Exception:
                pass
            window.show()
            if window.isMinimized():
                window.showNormal()
            window.raise_()
            window.activateWindow()
            connection.disconnectFromServer()

    server.newConnection.connect(_on_new_connection)
    return server


def run_app():
    """启动应用程序"""
    _fix_macos_cfbundle_name()
    QApplication.setApplicationName("XlsxSearcher")
    if hasattr(Qt, 'AA_EnableHighDpiScaling'):
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    if hasattr(Qt, 'AA_UseHighDpiPixmaps'):
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)

    # 所有平台的重复启动都收敛到同一个实例；已有实例会把窗口唤到前台。
    instance_lock = _acquire_instance_lock()
    if instance_lock is None:
        _notify_running_instance()
        return

    icon_path = _get_icon_path()
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = XlsxSearcherApp()
    window._instance_lock = instance_lock

    # 让终端里的 Ctrl+C / SIGTERM 也走正常退出流程，而不是在 Qt
    # 事件处理函数里抛出 KeyboardInterrupt 导致 abort。
    # 信号处理函数只记录标记，真正退出交给 Qt 定时器，避免在 C 调用
    # （例如启动阶段的 ctypes）里直接操作 Qt 对象。
    termination_requested = [False]

    def _handle_termination_signal(signum, frame):
        termination_requested[0] = True

    def _check_termination():
        if termination_requested[0]:
            termination_requested[0] = False
            window._quit_app()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _handle_termination_signal)
        except (ValueError, OSError):
            pass
    signal_timer = QTimer()
    signal_timer.setInterval(150)
    signal_timer.timeout.connect(_check_termination)
    signal_timer.start()
    window._signal_timer = signal_timer

    instance_server = _install_single_instance_server(window)
    if instance_server is None:
        logging.warning("无法注册单实例监听，继续以普通模式启动")
    else:
        window._instance_server = instance_server

    # 托盘可用时，关闭窗口只隐藏，不因“最后窗口关闭”而退出应用
    if window.tray_icon is not None:
        app.setQuitOnLastWindowClosed(False)

    if sys.platform == 'darwin':
        # 提前创建原生窗口句柄，在 show() 之前应用透明标题栏，避免闪烁
        _ = window.winId()
        _apply_macos_unified_titlebar(window)
        QTimer.singleShot(50, _fix_macos_app_title)

    window.show()
    QTimer.singleShot(0, window._deferred_startup)
    sys.exit(app.exec_())
