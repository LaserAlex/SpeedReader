"""
Speed Reader (RSVP) - Windows System Tray Application
Rapid Serial Visual Presentation for speed reading
"""

import json
import os
import re
import sys
from typing import List, Dict, Any

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSlider, QSystemTrayIcon, QMenu, QAction, QDialog,
    QComboBox, QCheckBox, QPushButton, QLineEdit, QGroupBox,
    QColorDialog, QProgressBar, QSpinBox
)
from PyQt5.QtCore import Qt, QTimer, QSharedMemory, pyqtSignal, QObject, QEvent, QRectF
from PyQt5.QtGui import QFont, QFontMetrics, QIcon, QPainter, QPixmap, QColor, QPainterPath, QPen

import pyperclip
from pynput import keyboard

try:
    import win32gui
    HAS_WIN32GUI = True
except ImportError:
    HAS_WIN32GUI = False

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False

try:
    import asyncio
    from winocr import recognize_pil
    from PIL import ImageGrab
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

__version__ = "1.0.0"

# Registry key for Windows startup
STARTUP_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_REG_NAME = "SpeedReader"


def get_startup_enabled() -> bool:
    """Check if SpeedReader is set to run on Windows startup."""
    if not HAS_WINREG:
        return False
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY, 0, winreg.KEY_READ)
        try:
            winreg.QueryValueEx(key, STARTUP_REG_NAME)
            return True
        except FileNotFoundError:
            return False
        finally:
            winreg.CloseKey(key)
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> bool:
    """Set whether SpeedReader runs on Windows startup. Returns success."""
    if not HAS_WINREG:
        return False
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY, 0, winreg.KEY_SET_VALUE)
        try:
            if enabled:
                # Get the executable path
                exe_path = sys.executable
                if exe_path.endswith('python.exe') or exe_path.endswith('pythonw.exe'):
                    # Running as script - use script path
                    script_path = os.path.abspath(__file__)
                    value = f'"{exe_path}" "{script_path}"'
                else:
                    # Running as frozen exe
                    value = f'"{exe_path}"'
                winreg.SetValueEx(key, STARTUP_REG_NAME, 0, winreg.REG_SZ, value)
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_REG_NAME)
                except FileNotFoundError:
                    pass  # Already doesn't exist
            return True
        finally:
            winreg.CloseKey(key)
    except OSError:
        return False

# Virtual key codes for supported trigger keys
KEY_CODES = {
    'Z': 0x5A, 'X': 0x58, 'A': 0x41, 'S': 0x53,
    'C': 0x43, 'D': 0x44, 'Q': 0x51, 'W': 0x57
}

# Dark theme stylesheet for settings dialog
DARK_STYLE = """
    QDialog {
        background-color: transparent;
    }
    QWidget {
        background-color: transparent;
    }
    QLabel {
        color: #F0F0F0;
        font-size: 13px;
        background-color: transparent;
    }
    QComboBox {
        background-color: #2d2d2d;
        color: #F0F0F0;
        border: 1px solid #404040;
        border-radius: 4px;
        padding: 6px 12px;
        min-width: 100px;
    }
    QComboBox:hover {
        border-color: #606060;
    }
    QComboBox::drop-down {
        border: none;
        width: 24px;
    }
    QComboBox::down-arrow {
        image: none;
        border-left: 5px solid transparent;
        border-right: 5px solid transparent;
        border-top: 6px solid #808080;
        margin-right: 8px;
    }
    QComboBox QAbstractItemView {
        background-color: #2d2d2d;
        color: #F0F0F0;
        selection-background-color: #404040;
        border: 1px solid #404040;
    }
    QSlider::groove:horizontal {
        height: 6px;
        background: #2d2d2d;
        border-radius: 3px;
    }
    QSlider::handle:horizontal {
        background: #F0F0F0;
        width: 16px;
        margin: -5px 0;
        border-radius: 8px;
    }
    QSlider::sub-page:horizontal {
        background: #4a90d9;
        border-radius: 3px;
    }
    QCheckBox {
        color: #F0F0F0;
        spacing: 8px;
        background-color: transparent;
    }
    QCheckBox::indicator {
        width: 18px;
        height: 18px;
        border-radius: 4px;
        border: 1px solid #404040;
        background-color: #2d2d2d;
    }
    QCheckBox::indicator:checked {
        background-color: #4a90d9;
        border-color: #4a90d9;
    }
    QLineEdit {
        background-color: #2d2d2d;
        color: #F0F0F0;
        border: 1px solid #404040;
        border-radius: 4px;
        padding: 6px 8px;
    }
    QLineEdit:focus {
        border-color: #4a90d9;
    }
    QGroupBox {
        color: #A0A0A0;
        font-size: 13px;
        font-weight: bold;
        border: 1px solid #353535;
        border-radius: 6px;
        margin-top: 12px;
        padding-top: 8px;
        background-color: transparent;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 12px;
        padding: 0 6px;
        background-color: #1a1a1a;
    }
"""


class Settings:
    """Manages application settings stored in JSON file."""

    DEFAULT_SETTINGS = {
        "hotkey": {
            "modifiers": "alt+shift",
            "key": "Z"
        },
        "appearance": {
            "font_size": 72,
            "text_color": "#F0F0F0"
        },
        "orp": {
            "enabled": False,
            "color": "#FF2B2B",
            "fixed_position": True,
            "show_guide": False
        },
        "playback": {
            "wpm": 250,
            "autoplay": False,
            "autoplay_delay": 0.5,
            "comma_pause": 1.5,
            "sentence_pause": 2.0,
            "paragraph_pause": 2.5,
            "progress_bar_threshold": 15,
            "resume_rewind": "start_of_sentence"
        }
    }

    def __init__(self):
        self.settings_dir = os.path.join(os.environ.get('APPDATA', ''), 'SpeedReader')
        self.settings_file = os.path.join(self.settings_dir, 'settings.json')
        self.data = self._load()
        self._migrate_old_settings()

    def _load(self) -> Dict[str, Any]:
        """Load settings from JSON file."""
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    return self._merge_defaults(loaded)
        except (json.JSONDecodeError, IOError, KeyError):
            pass
        return self._deep_copy(self.DEFAULT_SETTINGS)

    def _deep_copy(self, d: Dict) -> Dict:
        """Create a deep copy of nested dict."""
        result = {}
        for k, v in d.items():
            if isinstance(v, dict):
                result[k] = self._deep_copy(v)
            else:
                result[k] = v
        return result

    def _merge_defaults(self, loaded: Dict) -> Dict:
        """Merge loaded settings with defaults to fill missing keys."""
        result = self._deep_copy(self.DEFAULT_SETTINGS)
        for key, value in loaded.items():
            if key in result:
                if isinstance(value, dict) and isinstance(result[key], dict):
                    result[key] = {**result[key], **value}
                else:
                    result[key] = value
            else:
                result[key] = value
        return result

    def _migrate_old_settings(self):
        """Migrate old 'wpm' key to playback.wpm."""
        if "wpm" in self.data and not isinstance(self.data["wpm"], dict):
            old_wpm = self.data.pop("wpm")
            if "playback" not in self.data:
                self.data["playback"] = {}
            self.data["playback"]["wpm"] = old_wpm
            self.save()

    def save(self):
        """Save settings to JSON file."""
        try:
            os.makedirs(self.settings_dir, exist_ok=True)
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2)
        except IOError as e:
            print(f"Error saving settings: {e}")

    def get(self, *keys, default=None):
        """Get a nested setting value."""
        value = self.data
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value

    def set(self, *keys, value):
        """Set a nested setting value."""
        if len(keys) == 1:
            self.data[keys[0]] = value
        elif len(keys) == 2:
            if keys[0] not in self.data:
                self.data[keys[0]] = {}
            self.data[keys[0]][keys[1]] = value


class ColorButton(QPushButton):
    """Button that displays and allows selecting a color."""

    color_changed = pyqtSignal(str)

    def __init__(self, color: str = "#FFFFFF", parent=None):
        super().__init__(parent)
        self._color = color
        self.setFixedSize(30, 30)
        self._update_style()
        self.clicked.connect(self._pick_color)

    @property
    def color(self) -> str:
        return self._color

    @color.setter
    def color(self, value: str):
        self._color = value
        self._update_style()

    def _update_style(self):
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {self._color};
                border: 2px solid #505050;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                border-color: #707070;
            }}
        """)

    def _pick_color(self):
        color = QColorDialog.getColor(QColor(self._color), self, "Select Color")
        if color.isValid():
            self._color = color.name().upper()
            self._update_style()
            self.color_changed.emit(self._color)


class DraggableTitleBar(QWidget):
    """Custom title bar that supports window dragging."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_pos = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.window().frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() == Qt.LeftButton:
            self.window().move(event.globalPos() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


class SettingsDialog(QDialog):
    """Settings configuration dialog with dark theme."""

    MODIFIER_OPTIONS = ["Alt+Shift", "Ctrl+Shift", "Ctrl+Alt"]
    KEY_OPTIONS = ["Z", "X", "A", "S", "C", "D", "Q", "W"]
    TEXT_COLOR_PRESETS = [
        ("Off-white", "#F0F0F0"),
        ("Pure white", "#FFFFFF"),
        ("Cream", "#FFFDD0"),
        ("Light gray", "#C0C0C0"),
    ]
    ORP_COLOR_PRESETS = [
        ("Red", "#FF2B2B"),
        ("Orange", "#FF6B35"),
        ("Yellow", "#FFD700"),
    ]
    RESUME_REWIND_OPTIONS = [
        ("Continue where paused", "none"),
        ("Start of sentence", "start_of_sentence"),
        ("Start of paragraph", "start_of_paragraph"),
        ("1 sentence back", "1_sentence_back"),
        ("2 sentences back", "2_sentences_back"),
    ]

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(700)  # Wider for two-column layout
        self.setModal(True)

        self._setup_ui()
        self._load_current_settings()

        # Center on screen
        screen = QApplication.primaryScreen().geometry()
        self.adjustSize()
        self.move(
            (screen.width() - self.width()) // 2,
            (screen.height() - self.height()) // 2
        )

    def paintEvent(self, event):
        """Draw rounded rectangle background with border."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        path = QPainterPath()
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path.addRoundedRect(rect, 12, 12)

        painter.fillPath(path, QColor("#1a1a1a"))
        painter.setPen(QPen(QColor("#404040"), 2))
        painter.drawPath(path)

    def _setup_ui(self):
        """Set up the dialog UI with two-column layout."""
        self.setStyleSheet(DARK_STYLE)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(2, 2, 2, 2)
        main_layout.setSpacing(0)

        # Title bar
        title_bar = DraggableTitleBar()
        title_bar.setFixedHeight(44)
        title_bar_layout = QHBoxLayout(title_bar)
        title_bar_layout.setContentsMargins(16, 0, 8, 0)

        title_label = QLabel(f"Settings - v{__version__}")
        title_label.setStyleSheet("color: #F0F0F0; font-size: 16px; font-weight: bold;")
        title_bar_layout.addWidget(title_label)
        title_bar_layout.addStretch()

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(28, 28)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #808080;
                font-size: 16px;
                border: none;
                border-radius: 14px;
            }
            QPushButton:hover {
                background-color: #ff4444;
                color: white;
            }
        """)
        close_btn.clicked.connect(self.reject)
        title_bar_layout.addWidget(close_btn)

        main_layout.addWidget(title_bar)

        # Content area
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(16, 6, 16, 12)
        content_layout.setSpacing(8)

        # Two-column layout for settings groups
        columns_widget = QWidget()
        columns_layout = QHBoxLayout(columns_widget)
        columns_layout.setContentsMargins(0, 0, 0, 0)
        columns_layout.setSpacing(12)

        # LEFT COLUMN: Playback only
        left_column = QWidget()
        left_layout = QVBoxLayout(left_column)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        # Playback group
        playback_group = QGroupBox("Playback")
        playback_layout = QVBoxLayout(playback_group)
        playback_layout.setContentsMargins(12, 16, 12, 8)
        playback_layout.setSpacing(8)

        # Autoplay checkbox and delay
        autoplay_row = QWidget()
        autoplay_row_layout = QHBoxLayout(autoplay_row)
        autoplay_row_layout.setContentsMargins(0, 0, 0, 0)
        autoplay_row_layout.setSpacing(8)

        self.autoplay_checkbox = QCheckBox("Auto-play")
        self.autoplay_checkbox.stateChanged.connect(self._on_autoplay_changed)
        autoplay_row_layout.addWidget(self.autoplay_checkbox)

        autoplay_row_layout.addStretch()

        self.autoplay_delay_label = QLabel("Delay:")
        self.autoplay_delay_label.setStyleSheet("color: #A0A0A0;")
        autoplay_row_layout.addWidget(self.autoplay_delay_label)

        self.autoplay_delay_slider = QSlider(Qt.Horizontal)
        self.autoplay_delay_slider.setMinimum(0)
        self.autoplay_delay_slider.setMaximum(20)
        self.autoplay_delay_slider.setValue(5)
        self.autoplay_delay_slider.setFixedWidth(60)
        self.autoplay_delay_slider.valueChanged.connect(
            lambda v: self.autoplay_delay_value.setText(f"{v/10:.1f}s")
        )
        autoplay_row_layout.addWidget(self.autoplay_delay_slider)

        self.autoplay_delay_value = QLabel("0.5s")
        self.autoplay_delay_value.setStyleSheet("color: #F0F0F0;")
        self.autoplay_delay_value.setFixedWidth(28)
        autoplay_row_layout.addWidget(self.autoplay_delay_value)

        playback_layout.addWidget(autoplay_row)

        # WPM slider
        wpm_container = QWidget()
        wpm_layout = QVBoxLayout(wpm_container)
        wpm_layout.setContentsMargins(0, 0, 0, 0)
        wpm_layout.setSpacing(4)

        wpm_header = QHBoxLayout()
        wpm_label = QLabel("Words per minute")
        wpm_label.setStyleSheet("color: #A0A0A0;")
        wpm_header.addWidget(wpm_label)
        wpm_header.addStretch()
        self.wpm_value_label = QLabel("250")
        self.wpm_value_label.setStyleSheet("color: #F0F0F0;")
        wpm_header.addWidget(self.wpm_value_label)
        wpm_layout.addLayout(wpm_header)

        self.wpm_slider = QSlider(Qt.Horizontal)
        self.wpm_slider.setMinimum(60)
        self.wpm_slider.setMaximum(900)
        self.wpm_slider.setValue(250)
        self.wpm_slider.valueChanged.connect(self._on_settings_wpm_changed)
        wpm_layout.addWidget(self.wpm_slider)

        playback_layout.addWidget(wpm_container)

        # Comma pause slider
        comma_container = QWidget()
        comma_layout = QVBoxLayout(comma_container)
        comma_layout.setContentsMargins(0, 0, 0, 0)
        comma_layout.setSpacing(4)

        comma_header = QHBoxLayout()
        comma_label = QLabel("Comma pause")
        comma_label.setStyleSheet("color: #A0A0A0;")
        comma_header.addWidget(comma_label)
        comma_header.addStretch()
        self.comma_value_label = QLabel("1.5×")
        self.comma_value_label.setStyleSheet("color: #F0F0F0;")
        comma_header.addWidget(self.comma_value_label)
        comma_layout.addLayout(comma_header)

        self.comma_slider = QSlider(Qt.Horizontal)
        self.comma_slider.setMinimum(10)
        self.comma_slider.setMaximum(30)
        self.comma_slider.setValue(15)
        self.comma_slider.valueChanged.connect(
            lambda v: self.comma_value_label.setText(f"{v/10:.1f}×")
        )
        comma_layout.addWidget(self.comma_slider)

        playback_layout.addWidget(comma_container)

        # Sentence pause slider
        sentence_container = QWidget()
        sentence_layout = QVBoxLayout(sentence_container)
        sentence_layout.setContentsMargins(0, 0, 0, 0)
        sentence_layout.setSpacing(4)

        sentence_header = QHBoxLayout()
        sentence_label = QLabel("Sentence pause (. ! ?)")
        sentence_label.setStyleSheet("color: #A0A0A0;")
        sentence_header.addWidget(sentence_label)
        sentence_header.addStretch()
        self.sentence_value_label = QLabel("2.0×")
        self.sentence_value_label.setStyleSheet("color: #F0F0F0;")
        sentence_header.addWidget(self.sentence_value_label)
        sentence_layout.addLayout(sentence_header)

        self.sentence_slider = QSlider(Qt.Horizontal)
        self.sentence_slider.setMinimum(10)
        self.sentence_slider.setMaximum(40)
        self.sentence_slider.setValue(20)
        self.sentence_slider.valueChanged.connect(
            lambda v: self.sentence_value_label.setText(f"{v/10:.1f}×")
        )
        sentence_layout.addWidget(self.sentence_slider)

        playback_layout.addWidget(sentence_container)

        # Paragraph pause slider
        paragraph_container = QWidget()
        paragraph_layout = QVBoxLayout(paragraph_container)
        paragraph_layout.setContentsMargins(0, 0, 0, 0)
        paragraph_layout.setSpacing(4)

        paragraph_header = QHBoxLayout()
        paragraph_label = QLabel("Paragraph pause")
        paragraph_label.setStyleSheet("color: #A0A0A0;")
        paragraph_header.addWidget(paragraph_label)
        paragraph_header.addStretch()
        self.paragraph_value_label = QLabel("2.5×")
        self.paragraph_value_label.setStyleSheet("color: #F0F0F0;")
        paragraph_header.addWidget(self.paragraph_value_label)
        paragraph_layout.addLayout(paragraph_header)

        self.paragraph_slider = QSlider(Qt.Horizontal)
        self.paragraph_slider.setMinimum(10)
        self.paragraph_slider.setMaximum(50)
        self.paragraph_slider.setValue(25)
        self.paragraph_slider.valueChanged.connect(
            lambda v: self.paragraph_value_label.setText(f"{v/10:.1f}×")
        )
        paragraph_layout.addWidget(self.paragraph_slider)

        playback_layout.addWidget(paragraph_container)

        # Progress bar threshold
        progress_row = QWidget()
        progress_row_layout = QHBoxLayout(progress_row)
        progress_row_layout.setContentsMargins(0, 2, 0, 0)
        progress_row_layout.setSpacing(6)

        progress_label = QLabel("Progress bar threshold:")
        progress_label.setStyleSheet("color: #A0A0A0;")
        progress_row_layout.addWidget(progress_label)

        progress_row_layout.addStretch()

        self.progress_threshold_spin = QSpinBox()
        self.progress_threshold_spin.setMinimum(0)
        self.progress_threshold_spin.setMaximum(60)
        self.progress_threshold_spin.setValue(15)
        self.progress_threshold_spin.setSuffix(" sec")
        self.progress_threshold_spin.setFixedWidth(75)
        self.progress_threshold_spin.setStyleSheet("""
            QSpinBox {
                background-color: #2d2d2d;
                color: #F0F0F0;
                border: 1px solid #404040;
                border-radius: 4px;
                padding: 4px 6px;
            }
            QSpinBox::up-button, QSpinBox::down-button {
                width: 14px;
                background-color: #404040;
                border: none;
            }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover {
                background-color: #505050;
            }
        """)
        progress_row_layout.addWidget(self.progress_threshold_spin)

        playback_layout.addWidget(progress_row)

        # Resume rewind setting
        resume_row = QWidget()
        resume_row_layout = QHBoxLayout(resume_row)
        resume_row_layout.setContentsMargins(0, 2, 0, 0)
        resume_row_layout.setSpacing(6)

        resume_label = QLabel("On resume:")
        resume_label.setStyleSheet("color: #A0A0A0;")
        resume_row_layout.addWidget(resume_label)

        resume_row_layout.addStretch()

        self.resume_rewind_combo = QComboBox()
        self.resume_rewind_combo.addItems([
            "Continue where paused",
            "Start of sentence",
            "Start of paragraph",
            "1 sentence back",
            "2 sentences back"
        ])
        self.resume_rewind_combo.setFixedWidth(145)
        resume_row_layout.addWidget(self.resume_rewind_combo)

        playback_layout.addWidget(resume_row)

        left_layout.addWidget(playback_group)
        left_layout.addStretch()

        columns_layout.addWidget(left_column)

        # RIGHT COLUMN: Hotkey + Text Appearance + ORP
        right_column = QWidget()
        right_layout = QVBoxLayout(right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        # Hotkey group
        hotkey_group = QGroupBox("Hotkey")
        hotkey_layout = QHBoxLayout(hotkey_group)
        hotkey_layout.setContentsMargins(12, 16, 12, 8)

        self.modifier_combo = QComboBox()
        self.modifier_combo.addItems(self.MODIFIER_OPTIONS)
        hotkey_layout.addWidget(self.modifier_combo)

        plus_label = QLabel("+")
        plus_label.setStyleSheet("color: #808080; font-size: 16px;")
        hotkey_layout.addWidget(plus_label)

        self.key_combo = QComboBox()
        self.key_combo.addItems(self.KEY_OPTIONS)
        hotkey_layout.addWidget(self.key_combo)

        hotkey_layout.addStretch()
        right_layout.addWidget(hotkey_group)

        # Text Appearance group
        appearance_group = QGroupBox("Text Appearance")
        appearance_layout = QVBoxLayout(appearance_group)
        appearance_layout.setContentsMargins(12, 16, 12, 8)
        appearance_layout.setSpacing(8)

        # Font size slider
        size_container = QWidget()
        size_layout = QVBoxLayout(size_container)
        size_layout.setContentsMargins(0, 0, 0, 0)
        size_layout.setSpacing(4)

        size_header = QHBoxLayout()
        size_label = QLabel("Font size")
        size_label.setStyleSheet("color: #A0A0A0;")
        size_header.addWidget(size_label)
        size_header.addStretch()
        self.font_size_label = QLabel("72pt")
        self.font_size_label.setStyleSheet("color: #F0F0F0;")
        size_header.addWidget(self.font_size_label)
        size_layout.addLayout(size_header)

        self.font_size_slider = QSlider(Qt.Horizontal)
        self.font_size_slider.setMinimum(48)
        self.font_size_slider.setMaximum(120)
        self.font_size_slider.setValue(72)
        self.font_size_slider.valueChanged.connect(self._on_font_size_changed)
        size_layout.addWidget(self.font_size_slider)

        appearance_layout.addWidget(size_container)

        # Text color
        color_container = QWidget()
        color_layout = QHBoxLayout(color_container)
        color_layout.setContentsMargins(0, 0, 0, 0)
        color_layout.setSpacing(6)

        color_label = QLabel("Color:")
        color_label.setStyleSheet("color: #A0A0A0;")
        color_layout.addWidget(color_label)

        self.text_color_input = QLineEdit("#F0F0F0")
        self.text_color_input.setFixedWidth(75)
        self.text_color_input.textChanged.connect(self._on_text_color_input_changed)
        color_layout.addWidget(self.text_color_input)

        self.text_color_button = ColorButton("#F0F0F0")
        self.text_color_button.color_changed.connect(self._on_text_color_button_changed)
        color_layout.addWidget(self.text_color_button)

        self.text_color_preset = QComboBox()
        self.text_color_preset.addItem("Presets...")
        for name, _ in self.TEXT_COLOR_PRESETS:
            self.text_color_preset.addItem(name)
        self.text_color_preset.currentIndexChanged.connect(self._on_text_color_preset_changed)
        color_layout.addWidget(self.text_color_preset)

        color_layout.addStretch()
        appearance_layout.addWidget(color_container)

        right_layout.addWidget(appearance_group)

        # ORP group
        orp_group = QGroupBox("Focus Anchor (ORP)")
        orp_layout = QVBoxLayout(orp_group)
        orp_layout.setContentsMargins(12, 16, 12, 8)
        orp_layout.setSpacing(8)

        self.orp_enabled = QCheckBox("Enable anchor highlight")
        self.orp_enabled.stateChanged.connect(self._on_orp_enabled_changed)
        orp_layout.addWidget(self.orp_enabled)

        self.orp_fixed_position = QCheckBox("Fixed anchor position")
        self.orp_fixed_position.setToolTip("Keep the highlighted letter at a fixed screen position")
        orp_layout.addWidget(self.orp_fixed_position)

        self.orp_show_guide = QCheckBox("Show guide marks")
        self.orp_show_guide.setToolTip("Display subtle vertical lines at the anchor position")
        orp_layout.addWidget(self.orp_show_guide)

        orp_color_container = QWidget()
        orp_color_layout = QHBoxLayout(orp_color_container)
        orp_color_layout.setContentsMargins(0, 0, 0, 0)
        orp_color_layout.setSpacing(6)

        orp_color_label = QLabel("Color:")
        orp_color_label.setStyleSheet("color: #A0A0A0;")
        orp_color_layout.addWidget(orp_color_label)

        self.orp_color_input = QLineEdit("#FF2B2B")
        self.orp_color_input.setFixedWidth(75)
        self.orp_color_input.textChanged.connect(self._on_orp_color_input_changed)
        orp_color_layout.addWidget(self.orp_color_input)

        self.orp_color_button = ColorButton("#FF2B2B")
        self.orp_color_button.color_changed.connect(self._on_orp_color_button_changed)
        orp_color_layout.addWidget(self.orp_color_button)

        self.orp_color_preset = QComboBox()
        self.orp_color_preset.addItem("Presets...")
        for name, _ in self.ORP_COLOR_PRESETS:
            self.orp_color_preset.addItem(name)
        self.orp_color_preset.currentIndexChanged.connect(self._on_orp_color_preset_changed)
        orp_color_layout.addWidget(self.orp_color_preset)

        orp_color_layout.addStretch()
        orp_layout.addWidget(orp_color_container)

        right_layout.addWidget(orp_group)

        # System group
        system_group = QGroupBox("System")
        system_layout = QVBoxLayout(system_group)
        system_layout.setContentsMargins(12, 16, 12, 8)
        system_layout.setSpacing(8)

        self.startup_checkbox = QCheckBox("Launch on Windows startup")
        self.startup_checkbox.setToolTip("Start SpeedReader automatically when Windows starts")
        system_layout.addWidget(self.startup_checkbox)

        right_layout.addWidget(system_group)
        right_layout.addStretch()

        columns_layout.addWidget(right_column)

        content_layout.addWidget(columns_widget)

        # Preview - full width at bottom
        preview_group = QGroupBox("Preview")
        preview_layout = QVBoxLayout(preview_group)
        preview_layout.setContentsMargins(12, 16, 12, 8)

        self.preview_container = QWidget()
        self.preview_container.setFixedHeight(210)  # 50% taller than original
        preview_inner_layout = QVBoxLayout(self.preview_container)
        preview_inner_layout.setContentsMargins(0, 0, 0, 0)

        preview_inner_layout.addStretch()
        self.preview_label = QLabel("Speed")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setTextFormat(Qt.RichText)
        preview_inner_layout.addWidget(self.preview_label)
        preview_inner_layout.addStretch()

        preview_layout.addWidget(self.preview_container)
        content_layout.addWidget(preview_group)

        # Connect preview updates
        self.font_size_slider.valueChanged.connect(self._update_preview)
        self.text_color_button.color_changed.connect(self._update_preview)
        self.orp_enabled.stateChanged.connect(self._update_preview)
        self.orp_color_button.color_changed.connect(self._update_preview)

        main_layout.addWidget(content)

        # Buttons
        button_container = QWidget()
        button_container.setStyleSheet("background-color: #1a1a1a;")
        button_layout = QHBoxLayout(button_container)
        button_layout.setContentsMargins(20, 10, 20, 16)
        button_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #2d2d2d;
                color: #F0F0F0;
                border: 1px solid #404040;
                border-radius: 6px;
                padding: 8px 20px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #3d3d3d;
                border-color: #606060;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        ok_btn = QPushButton("OK")
        ok_btn.setStyleSheet("""
            QPushButton {
                background-color: #4a90d9;
                color: #FFFFFF;
                border: 1px solid #4a90d9;
                border-radius: 6px;
                padding: 8px 24px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #5a9fe9;
                border-color: #5a9fe9;
            }
        """)
        ok_btn.clicked.connect(self._on_ok)
        button_layout.addWidget(ok_btn)

        main_layout.addWidget(button_container)

    def _load_current_settings(self):
        """Load current settings into the UI."""
        # Hotkey
        modifiers = self.settings.get("hotkey", "modifiers", default="alt+shift")
        key = self.settings.get("hotkey", "key", default="Z")

        modifier_display = modifiers.replace("+", "+").title().replace("alt", "Alt").replace("shift", "Shift").replace("ctrl", "Ctrl")
        modifier_index = self.modifier_combo.findText(modifier_display, Qt.MatchFixedString)
        if modifier_index >= 0:
            self.modifier_combo.setCurrentIndex(modifier_index)

        key_index = self.key_combo.findText(key.upper())
        if key_index >= 0:
            self.key_combo.setCurrentIndex(key_index)

        # Playback
        autoplay = self.settings.get("playback", "autoplay", default=False)
        autoplay_delay = self.settings.get("playback", "autoplay_delay", default=0.5)
        wpm = self.settings.get("playback", "wpm", default=250)
        comma_pause = self.settings.get("playback", "comma_pause", default=1.5)
        sentence_pause = self.settings.get("playback", "sentence_pause", default=2.0)

        self.autoplay_checkbox.setChecked(autoplay)
        self.autoplay_delay_slider.setValue(int(autoplay_delay * 10))
        self.autoplay_delay_value.setText(f"{autoplay_delay:.1f}s")
        self._update_autoplay_delay_enabled(autoplay)
        rounded_wpm = round(wpm / 10) * 10
        self.wpm_slider.setValue(wpm)
        self.wpm_value_label.setText(str(rounded_wpm))
        self.comma_slider.setValue(int(comma_pause * 10))
        self.comma_value_label.setText(f"{comma_pause:.1f}×")
        self.sentence_slider.setValue(int(sentence_pause * 10))
        self.sentence_value_label.setText(f"{sentence_pause:.1f}×")
        paragraph_pause = self.settings.get("playback", "paragraph_pause", default=2.5)
        self.paragraph_slider.setValue(int(paragraph_pause * 10))
        self.paragraph_value_label.setText(f"{paragraph_pause:.1f}×")
        progress_threshold = self.settings.get("playback", "progress_bar_threshold", default=15)
        self.progress_threshold_spin.setValue(progress_threshold)
        resume_rewind = self.settings.get("playback", "resume_rewind", default="start_of_sentence")
        for i, (_, value) in enumerate(self.RESUME_REWIND_OPTIONS):
            if value == resume_rewind:
                self.resume_rewind_combo.setCurrentIndex(i)
                break

        # Appearance
        font_size = self.settings.get("appearance", "font_size", default=72)
        text_color = self.settings.get("appearance", "text_color", default="#F0F0F0")

        self.font_size_slider.setValue(font_size)
        self.text_color_input.setText(text_color)
        self.text_color_button.color = text_color

        # ORP
        orp_enabled = self.settings.get("orp", "enabled", default=False)
        orp_color = self.settings.get("orp", "color", default="#FF2B2B")
        orp_fixed = self.settings.get("orp", "fixed_position", default=True)
        orp_guide = self.settings.get("orp", "show_guide", default=False)

        self.orp_enabled.setChecked(orp_enabled)
        self.orp_color_input.setText(orp_color)
        self.orp_color_button.color = orp_color
        self.orp_fixed_position.setChecked(orp_fixed)
        self.orp_show_guide.setChecked(orp_guide)
        self._update_orp_fixed_enabled(orp_enabled)

        # System
        startup_enabled = get_startup_enabled()
        self.startup_checkbox.setChecked(startup_enabled)

        self._update_preview()

    def _on_font_size_changed(self, value: int):
        self.font_size_label.setText(f"{value}pt")

    def _on_autoplay_changed(self, state: int):
        """Handle autoplay checkbox state change."""
        enabled = state == Qt.Checked
        self._update_autoplay_delay_enabled(enabled)

    def _update_autoplay_delay_enabled(self, enabled: bool):
        """Enable/disable autoplay delay controls based on autoplay state."""
        self.autoplay_delay_label.setEnabled(enabled)
        self.autoplay_delay_slider.setEnabled(enabled)
        self.autoplay_delay_value.setEnabled(enabled)
        opacity = "1.0" if enabled else "0.5"
        self.autoplay_delay_label.setStyleSheet(f"color: #A0A0A0; opacity: {opacity};")
        self.autoplay_delay_value.setStyleSheet(f"color: #F0F0F0; opacity: {opacity};")

    def _on_settings_wpm_changed(self, value: int):
        """Handle WPM slider change - display rounded to nearest 10."""
        rounded = round(value / 10) * 10
        self.wpm_value_label.setText(str(rounded))

    def _on_text_color_input_changed(self, text: str):
        if len(text) == 7 and text.startswith('#'):
            self.text_color_button.color = text
            self._update_preview()

    def _on_text_color_button_changed(self, color: str):
        self.text_color_input.setText(color)

    def _on_text_color_preset_changed(self, index: int):
        if index > 0:
            _, color = self.TEXT_COLOR_PRESETS[index - 1]
            self.text_color_input.setText(color)
            self.text_color_button.color = color
            self.text_color_preset.setCurrentIndex(0)
            self._update_preview()

    def _on_orp_color_input_changed(self, text: str):
        if len(text) == 7 and text.startswith('#'):
            self.orp_color_button.color = text
            self._update_preview()

    def _on_orp_color_button_changed(self, color: str):
        self.orp_color_input.setText(color)

    def _on_orp_color_preset_changed(self, index: int):
        if index > 0:
            _, color = self.ORP_COLOR_PRESETS[index - 1]
            self.orp_color_input.setText(color)
            self.orp_color_button.color = color
            self.orp_color_preset.setCurrentIndex(0)
            self._update_preview()

    def _on_orp_enabled_changed(self, state: int):
        """Handle ORP enabled checkbox state change."""
        enabled = state == Qt.Checked
        self._update_orp_fixed_enabled(enabled)

    def _update_orp_fixed_enabled(self, enabled: bool):
        """Enable/disable fixed position and guide checkboxes based on ORP enabled state."""
        self.orp_fixed_position.setEnabled(enabled)
        self.orp_show_guide.setEnabled(enabled)
        opacity = "1.0" if enabled else "0.5"
        self.orp_fixed_position.setStyleSheet(f"opacity: {opacity};")
        self.orp_show_guide.setStyleSheet(f"opacity: {opacity};")

    def _update_preview(self):
        """Update the preview label."""
        font_size = self.font_size_slider.value()
        text_color = self.text_color_button.color
        orp_enabled = self.orp_enabled.isChecked()
        orp_color = self.orp_color_button.color

        self.preview_container.setStyleSheet("""
            QWidget {
                background-color: #000000;
                border: none;
                border-radius: 8px;
            }
        """)

        word = "Speed"
        if orp_enabled:
            orp_index = calculate_orp_index(word)
            html = format_word_with_orp(word, orp_index, text_color, orp_color)
        else:
            html = f'<span style="color:{text_color}">{word}</span>'

        # Use actual font size in preview
        self.preview_label.setText(
            f'<span style="font-size:{font_size}pt; font-family:Segoe UI;">{html}</span>'
        )

    def _on_ok(self):
        """Save settings and close."""
        self._save_settings()
        self.accept()

    def _save_settings(self):
        """Save settings to the settings object."""
        # Hotkey
        modifiers = self.modifier_combo.currentText().lower().replace("+", "+")
        key = self.key_combo.currentText().upper()
        self.settings.set("hotkey", "modifiers", value=modifiers)
        self.settings.set("hotkey", "key", value=key)

        # Playback
        self.settings.set("playback", "autoplay", value=self.autoplay_checkbox.isChecked())
        self.settings.set("playback", "autoplay_delay", value=self.autoplay_delay_slider.value() / 10.0)
        rounded_wpm = round(self.wpm_slider.value() / 10) * 10
        self.settings.set("playback", "wpm", value=rounded_wpm)
        self.settings.set("playback", "comma_pause", value=self.comma_slider.value() / 10.0)
        self.settings.set("playback", "sentence_pause", value=self.sentence_slider.value() / 10.0)
        self.settings.set("playback", "paragraph_pause", value=self.paragraph_slider.value() / 10.0)
        self.settings.set("playback", "progress_bar_threshold", value=self.progress_threshold_spin.value())
        resume_index = self.resume_rewind_combo.currentIndex()
        _, resume_value = self.RESUME_REWIND_OPTIONS[resume_index]
        self.settings.set("playback", "resume_rewind", value=resume_value)

        # Appearance
        self.settings.set("appearance", "font_size", value=self.font_size_slider.value())
        self.settings.set("appearance", "text_color", value=self.text_color_button.color)

        # ORP
        self.settings.set("orp", "enabled", value=self.orp_enabled.isChecked())
        self.settings.set("orp", "color", value=self.orp_color_button.color)
        self.settings.set("orp", "fixed_position", value=self.orp_fixed_position.isChecked())
        self.settings.set("orp", "show_guide", value=self.orp_show_guide.isChecked())

        # System - update registry directly
        set_startup_enabled(self.startup_checkbox.isChecked())

        self.settings.save()


def calculate_orp_index(word: str) -> int:
    """Calculate the ORP (Optimal Recognition Point) index for a word."""
    length = len(word)
    if length <= 1:
        return 0
    orp = length // 3
    max_orp = (length - 1) // 2
    return min(orp, max_orp)


def format_word_with_orp(word: str, orp_index: int, text_color: str, orp_color: str) -> str:
    """Format a word with ORP highlighting using HTML."""
    if not word:
        return ""

    before = word[:orp_index]
    orp_char = word[orp_index]
    after = word[orp_index + 1:]

    parts = []
    if before:
        parts.append(f'<span style="color:{text_color}">{before}</span>')
    parts.append(f'<span style="color:{orp_color}">{orp_char}</span>')
    if after:
        parts.append(f'<span style="color:{text_color}">{after}</span>')

    return ''.join(parts)


class HotkeyListener(QObject):
    """Global hotkey listener running in separate thread."""
    hotkey_pressed = pyqtSignal()

    def __init__(self, modifiers: str = "alt+shift", key: str = "Z"):
        super().__init__()
        self.listener = None
        self.current_keys = set()
        self.modifiers = modifiers.lower()
        self.key = key.upper()

    def start(self):
        """Start listening for global hotkeys."""
        self.listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release
        )
        self.listener.start()

    def stop(self):
        """Stop the hotkey listener."""
        if self.listener:
            self.listener.stop()
            self.listener = None

    def update_hotkey(self, modifiers: str, key: str):
        """Update the hotkey configuration."""
        self.modifiers = modifiers.lower()
        self.key = key.upper()

    def _on_press(self, key):
        """Handle key press events."""
        self.current_keys.add(key)

        alt_pressed = (
            keyboard.Key.alt_l in self.current_keys or
            keyboard.Key.alt_r in self.current_keys
        )
        shift_pressed = (
            keyboard.Key.shift_l in self.current_keys or
            keyboard.Key.shift_r in self.current_keys
        )
        ctrl_pressed = (
            keyboard.Key.ctrl_l in self.current_keys or
            keyboard.Key.ctrl_r in self.current_keys
        )

        if self.modifiers == "alt+shift":
            modifiers_ok = alt_pressed and shift_pressed and not ctrl_pressed
        elif self.modifiers == "ctrl+shift":
            modifiers_ok = ctrl_pressed and shift_pressed and not alt_pressed
        elif self.modifiers == "ctrl+alt":
            modifiers_ok = ctrl_pressed and alt_pressed and not shift_pressed
        else:
            modifiers_ok = False

        key_pressed = False
        try:
            if hasattr(key, 'vk') and key.vk == KEY_CODES.get(self.key, 0):
                key_pressed = True
        except AttributeError:
            pass

        if modifiers_ok and key_pressed:
            self.hotkey_pressed.emit()

    def _on_release(self, key):
        """Handle key release events."""
        self.current_keys.discard(key)


class ORPGuideWidget(QWidget):
    """Widget that draws subtle guide marks at the ORP anchor position."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._anchor_ratio = 0.35
        self._visible = False
        self._guide_color = QColor(80, 80, 80)  # Subtle gray

    def set_anchor_ratio(self, ratio: float):
        self._anchor_ratio = ratio
        self.update()

    def set_visible(self, visible: bool):
        self._visible = visible
        self.update()

    def paintEvent(self, event):
        if not self._visible:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        anchor_x = int(self.width() * self._anchor_ratio)
        height = self.height()

        # Draw subtle vertical guide lines (top and bottom brackets)
        pen = QPen(self._guide_color)
        pen.setWidth(1)
        painter.setPen(pen)

        # Top bracket
        bracket_height = 20
        painter.drawLine(anchor_x, 0, anchor_x, bracket_height)
        painter.drawLine(anchor_x - 8, 0, anchor_x + 8, 0)

        # Bottom bracket
        painter.drawLine(anchor_x, height - bracket_height, anchor_x, height)
        painter.drawLine(anchor_x - 8, height, anchor_x + 8, height)


class SpeedReaderWindow(QMainWindow):
    """Main RSVP display window."""

    settings_requested = pyqtSignal()

    def __init__(self, settings: Settings):
        super().__init__()

        self.settings = settings
        self.words: List[str] = []
        self.current_index: int = 0
        self.is_playing: bool = False
        self.finished: bool = False
        self.settings_dialog_open: bool = False
        self._fading: bool = False
        self._fade_step: int = 0
        self._fade_steps: int = 20  # Number of steps in fade animation

        self.timer = QTimer()
        self.timer.timeout.connect(self._advance_word)

        self.fade_timer = QTimer()
        self.fade_timer.timeout.connect(self._fade_step_tick)

        self._setup_ui()
        self._apply_settings()

    def paintEvent(self, event):
        """Draw rounded rectangle background with border."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        path = QPainterPath()
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path.addRoundedRect(rect, 12, 12)

        painter.fillPath(path, QColor("#000000"))
        painter.setPen(QPen(QColor("#404040"), 2))
        painter.drawPath(path)

    def _setup_ui(self):
        """Set up the user interface."""
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        screen = QApplication.primaryScreen().geometry()
        width = int(screen.width() * 0.6)
        height = int(screen.height() * 0.6)
        x = (screen.width() - width) // 2
        y = (screen.height() - height) // 2
        self.setGeometry(x, y, width, height)
        self.setFixedSize(width, height)

        central = QWidget()
        central.setStyleSheet("background-color: transparent;")
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(24, 24, 24, 24)

        # Word display container - uses absolute positioning for fixed ORP
        self.word_container = QWidget()
        self.word_container.setStyleSheet("background-color: transparent;")
        # No layout - we'll position the label manually for fixed ORP mode

        self.word_label = QLabel("", self.word_container)
        self.word_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.word_label.setTextFormat(Qt.RichText)
        self.word_label.setWordWrap(False)
        self.word_label.setStyleSheet("background-color: transparent;")

        # ORP anchor position (35% from left of display area)
        self._orp_anchor_ratio = 0.35

        # ORP guide marks overlay
        self.orp_guide = ORPGuideWidget(self.word_container)
        self.orp_guide.set_anchor_ratio(self._orp_anchor_ratio)

        layout.addWidget(self.word_container, stretch=1)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #333333;
                border: none;
                border-radius: 2px;
            }
            QProgressBar::chunk {
                background-color: #4a90d9;
                border-radius: 2px;
            }
        """)
        self.progress_bar.hide()
        layout.addWidget(self.progress_bar)

        # Bottom bar container
        bottom_bar = QWidget()
        bottom_bar.setStyleSheet("background-color: transparent;")
        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(30, 0, 30, 10)

        # WPM label
        self.wpm_label = QLabel("250 WPM")
        self.wpm_label.setStyleSheet("color: #808080; font-size: 14px; background-color: transparent;")
        self.wpm_label.setFixedWidth(80)
        bottom_layout.addWidget(self.wpm_label)

        # Slider
        self.wpm_slider = QSlider(Qt.Horizontal)
        self.wpm_slider.setMinimum(60)
        self.wpm_slider.setMaximum(900)
        self.wpm_slider.setValue(250)
        self.wpm_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 8px;
                background: #333333;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #F0F0F0;
                width: 18px;
                margin: -5px 0;
                border-radius: 9px;
            }
            QSlider::sub-page:horizontal {
                background: #555555;
                border-radius: 4px;
            }
        """)
        self.wpm_slider.valueChanged.connect(self._on_wpm_changed)
        bottom_layout.addWidget(self.wpm_slider, stretch=1)

        # Gear/settings button
        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setFixedSize(32, 32)
        self.settings_btn.setFocusPolicy(Qt.NoFocus)
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #808080;
                font-size: 20px;
                border: none;
            }
            QPushButton:hover {
                color: #F0F0F0;
            }
        """)
        self.settings_btn.clicked.connect(self._on_settings_clicked)
        bottom_layout.addWidget(self.settings_btn)

        layout.addWidget(bottom_bar)

    def _on_settings_clicked(self):
        """Handle settings button click."""
        self.settings_requested.emit()

    def _apply_settings(self, skip_display: bool = False):
        """Apply settings to the window."""
        wpm = self.settings.get("playback", "wpm", default=250)
        self.wpm_slider.setValue(wpm)
        self._on_wpm_changed(wpm)

        font_size = self.settings.get("appearance", "font_size", default=72)
        font = QFont("Segoe UI", font_size)
        font.setWeight(QFont.Normal)
        self.word_label.setFont(font)

        if not skip_display and self.words and self.current_index < len(self.words):
            self._display_word(self.words[self.current_index])

    def _on_wpm_changed(self, value: int):
        """Handle WPM slider value change."""
        rounded = round(value / 10) * 10
        self.wpm_label.setText(f"{rounded} WPM")
        self.settings.set("playback", "wpm", value=rounded)
        self.settings.save()
        self._update_progress_bar_visibility()

    def _update_progress_bar_visibility(self):
        """Show or hide progress bar based on estimated reading time."""
        if not self.words:
            self.progress_bar.hide()
            return

        threshold = self.settings.get("playback", "progress_bar_threshold", default=15)
        if threshold == 0:
            self.progress_bar.hide()
            return

        wpm = round(self.wpm_slider.value() / 10) * 10
        word_count = len(self.words)
        estimated_seconds = (word_count / wpm) * 60

        if estimated_seconds > threshold:
            self.progress_bar.show()
        else:
            self.progress_bar.hide()

    def _update_progress(self):
        """Update progress bar value."""
        if not self.words or not self.progress_bar.isVisible():
            return

        total = len(self.words)
        progress = int((self.current_index / total) * 100) if total > 0 else 0
        self.progress_bar.setValue(progress)

    def _display_word(self, word):
        """Display a word with optional ORP highlighting. None = paragraph break (blank)."""
        # Handle paragraph break marker
        if word is None:
            self.word_label.setText("")
            self._position_word_label(None, 0)
            return

        text_color = self.settings.get("appearance", "text_color", default="#F0F0F0")
        orp_enabled = self.settings.get("orp", "enabled", default=False)
        orp_color = self.settings.get("orp", "color", default="#FF2B2B")
        fixed_position = self.settings.get("orp", "fixed_position", default=True)

        if orp_enabled and word:
            orp_index = calculate_orp_index(word)
            html = format_word_with_orp(word, orp_index, text_color, orp_color)
        else:
            orp_index = 0
            html = f'<span style="color:{text_color}">{word}</span>'

        self.word_label.setText(html)

        # Position the label based on ORP settings
        if orp_enabled and fixed_position:
            self._position_word_label(word, orp_index)
        else:
            self._position_word_label_centered()

        # Update guide visibility
        show_guide = self.settings.get("orp", "show_guide", default=False)
        self.orp_guide.set_visible(orp_enabled and fixed_position and show_guide)

    def _position_word_label(self, word, orp_index):
        """Position word label so ORP character aligns with fixed anchor point."""
        container_width = self.word_container.width()
        container_height = self.word_container.height()

        if word is None or not word:
            # Center empty/blank
            self.word_label.setGeometry(0, 0, container_width, container_height)
            self.word_label.setAlignment(Qt.AlignCenter)
            return

        # Get font metrics for accurate character width calculation
        font_size = self.settings.get("appearance", "font_size", default=72)
        font = QFont("Segoe UI", font_size)
        fm = QFontMetrics(font)

        # Calculate width of text before the ORP character
        prefix = word[:orp_index]
        prefix_width = fm.horizontalAdvance(prefix)

        # Calculate width of ORP character (to center on it)
        orp_char = word[orp_index] if orp_index < len(word) else ""
        orp_char_width = fm.horizontalAdvance(orp_char)

        # Calculate total word width
        word_width = fm.horizontalAdvance(word)

        # Anchor point in the container (35% from left)
        anchor_x = int(container_width * self._orp_anchor_ratio)

        # Position label so ORP character center aligns with anchor
        # label_x = anchor_x - prefix_width - (orp_char_width / 2)
        label_x = anchor_x - prefix_width - (orp_char_width // 2)

        # Clamp to prevent overflow on left (very long words)
        min_x = 10  # Small margin from left edge
        if label_x < min_x:
            label_x = min_x

        # Make label wide enough to contain the word with some margin
        label_width = word_width + 50

        # Clamp to prevent overflow on right
        max_right = container_width - 10
        if label_x + label_width > max_right:
            label_width = max_right - label_x

        # Set label geometry - vertically centered
        label_y = (container_height - fm.height()) // 2
        self.word_label.setGeometry(int(label_x), label_y, int(label_width), fm.height() + 20)
        self.word_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

    def _position_word_label_centered(self):
        """Position word label centered (non-fixed ORP mode)."""
        container_width = self.word_container.width()
        container_height = self.word_container.height()
        self.word_label.setGeometry(0, 0, container_width, container_height)
        self.word_label.setAlignment(Qt.AlignCenter)

    def load_text(self, text: str):
        """Load new text for reading with paragraph detection."""
        # Split by paragraph breaks (double newlines), collapsing multiple breaks
        paragraphs = re.split(r'\n\s*\n', text.strip())

        self.words = []
        for i, para in enumerate(paragraphs):
            # Split paragraph into words, filtering empty strings
            words = para.split()
            if words:
                self.words.extend(words)
                # Add paragraph break marker (except after last paragraph)
                if i < len(paragraphs) - 1:
                    self.words.append(None)  # None = paragraph break

        self.current_index = 0
        self.finished = False
        self.is_playing = False
        self.timer.stop()

        if self.words:
            self._display_word(self.words[0])
            self._update_progress_bar_visibility()
            self._update_progress()
        else:
            self.word_label.setText("")
            self.progress_bar.hide()

    def _calculate_delay(self, word) -> int:
        """Calculate display time for a word in milliseconds. None = paragraph break."""
        wpm = round(self.wpm_slider.value() / 10) * 10
        base_delay = 60000 / wpm

        # Handle paragraph break marker
        if word is None:
            paragraph_pause = self.settings.get("playback", "paragraph_pause", default=2.5)
            return int(base_delay * paragraph_pause)

        word_length = len(word)
        if word_length > 6:
            extra_chars = word_length - 6
            base_delay *= (1 + 0.1 * extra_chars)

        comma_pause = self.settings.get("playback", "comma_pause", default=1.5)
        sentence_pause = self.settings.get("playback", "sentence_pause", default=2.0)

        if word.endswith(','):
            base_delay *= comma_pause
        elif word.rstrip().endswith(('.', '!', '?')):
            base_delay *= sentence_pause

        return int(base_delay)

    def _advance_word(self):
        """Move to the next word."""
        self.current_index += 1

        if self.current_index >= len(self.words):
            self.timer.stop()
            self.is_playing = False
            self.finished = True
            self._update_progress()
            return

        word = self.words[self.current_index]
        self._display_word(word)
        self._update_progress()

        # Check if this is the last word - trigger extended display + fade
        if self.current_index == len(self.words) - 1 and word is not None:
            self.timer.stop()  # Stop the regular timer
            delay = self._calculate_delay(word)
            # Display for 2× normal duration, then start fade
            QTimer.singleShot(delay * 2, self._start_fade)
            return

        delay = self._calculate_delay(word)
        self.timer.start(delay)

    def _start_fade(self):
        """Start the fade-out animation for the last word."""
        if not self.is_playing:
            return

        self._fading = True
        self._fade_step = 0

        # Calculate fade interval: 2× normal delay spread across fade steps
        word = self.words[self.current_index]
        delay = self._calculate_delay(word)
        fade_duration = delay * 2
        self._fade_interval = fade_duration // self._fade_steps

        # Store the starting color
        self._fade_start_color = QColor(self.settings.get("appearance", "text_color", default="#F0F0F0"))
        self._fade_end_color = QColor("#000000")

        self.fade_timer.start(self._fade_interval)

    def _fade_step_tick(self):
        """Process one step of the fade animation."""
        self._fade_step += 1

        if self._fade_step >= self._fade_steps:
            # Fade complete
            self.fade_timer.stop()
            self._fading = False
            self.is_playing = False
            self.finished = True
            self._update_progress()
            # Auto-hide if window doesn't have focus
            if not self.isActiveWindow():
                self.hide()
            return

        # Interpolate color
        progress = self._fade_step / self._fade_steps
        r = int(self._fade_start_color.red() * (1 - progress) + self._fade_end_color.red() * progress)
        g = int(self._fade_start_color.green() * (1 - progress) + self._fade_end_color.green() * progress)
        b = int(self._fade_start_color.blue() * (1 - progress) + self._fade_end_color.blue() * progress)

        faded_color = QColor(r, g, b).name()

        # Re-display the word with the faded color
        word = self.words[self.current_index]
        orp_enabled = self.settings.get("orp", "enabled", default=False)

        if orp_enabled and word:
            # Fade ORP color proportionally too
            orp_start = QColor(self.settings.get("orp", "color", default="#FF2B2B"))
            orp_r = int(orp_start.red() * (1 - progress))
            orp_g = int(orp_start.green() * (1 - progress))
            orp_b = int(orp_start.blue() * (1 - progress))
            faded_orp_color = QColor(orp_r, orp_g, orp_b).name()

            orp_index = calculate_orp_index(word)
            html = format_word_with_orp(word, orp_index, faded_color, faded_orp_color)
        else:
            html = f'<span style="color:{faded_color}">{word}</span>'

        self.word_label.setText(html)

    def _is_sentence_end(self, word) -> bool:
        """Check if a word ends a sentence (ignoring trailing quotes/parens)."""
        if word is None:
            return False
        # Strip trailing quotes, parentheses, brackets
        stripped = word.rstrip('"\')]}')
        return stripped.endswith(('.', '!', '?'))

    def _find_rewind_position(self) -> int:
        """Calculate the position to rewind to based on settings."""
        rewind_mode = self.settings.get("playback", "resume_rewind", default="start_of_sentence")

        if rewind_mode == "none" or self.current_index == 0:
            return self.current_index

        if rewind_mode == "start_of_paragraph":
            # Find the previous paragraph break (None) or start
            for i in range(self.current_index - 1, -1, -1):
                if self.words[i] is None:
                    return i + 1  # Position after the paragraph break
            return 0

        if rewind_mode == "start_of_sentence":
            # Find the previous sentence end or paragraph break
            for i in range(self.current_index - 1, -1, -1):
                if self.words[i] is None or self._is_sentence_end(self.words[i]):
                    return i + 1  # Position after the boundary
            return 0

        if rewind_mode == "1_sentence_back":
            # Find 1 sentence boundary before current position
            count = 0
            for i in range(self.current_index - 1, -1, -1):
                if self.words[i] is None or self._is_sentence_end(self.words[i]):
                    count += 1
                    if count == 1:
                        # Find the start of this sentence
                        for j in range(i - 1, -1, -1):
                            if self.words[j] is None or self._is_sentence_end(self.words[j]):
                                return j + 1
                        return 0
            return 0

        if rewind_mode == "2_sentences_back":
            # Find 2 sentence boundaries before current position
            count = 0
            for i in range(self.current_index - 1, -1, -1):
                if self.words[i] is None or self._is_sentence_end(self.words[i]):
                    count += 1
                    if count == 2:
                        # Find the start of this sentence
                        for j in range(i - 1, -1, -1):
                            if self.words[j] is None or self._is_sentence_end(self.words[j]):
                                return j + 1
                        return 0
            return 0

        return self.current_index

    def toggle_playback(self):
        """Toggle between play and pause states."""
        if not self.words:
            return

        if self.finished:
            # Restart from beginning - no rewind
            self.current_index = 0
            self.finished = False
            self._fading = False
            self.fade_timer.stop()
            self._display_word(self.words[0])
            self._update_progress()

        if self.is_playing:
            self.timer.stop()
            self.fade_timer.stop()
            self._fading = False
            self.is_playing = False
        else:
            # Resuming from pause - apply rewind if configured
            if self.current_index > 0:
                new_pos = self._find_rewind_position()
                if new_pos != self.current_index:
                    self.current_index = new_pos
                    self._display_word(self.words[self.current_index])
                    self._update_progress()

            self.is_playing = True
            delay = self._calculate_delay(self.words[self.current_index])
            self.timer.start(delay)

    def keyPressEvent(self, event):
        """Handle key press events."""
        if event.key() == Qt.Key_Space:
            self.toggle_playback()
            event.accept()
        elif event.key() == Qt.Key_Escape:
            self.hide()
            event.accept()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        """Handle mouse press events - click to play/pause."""
        if event.button() == Qt.LeftButton:
            # Dead zone at bottom 120px for slider and settings button
            dead_zone_height = 120
            click_y = event.pos().y()
            window_height = self.height()

            if click_y < window_height - dead_zone_height:
                # Click is in the word display area - toggle playback
                self.toggle_playback()
                event.accept()
                return

        super().mousePressEvent(event)

    def changeEvent(self, event):
        """Handle window state changes."""
        if event.type() == QEvent.ActivationChange:
            print(f"DEBUG: ActivationChange - isActiveWindow={self.isActiveWindow()}")
            if not self.isActiveWindow():
                QTimer.singleShot(100, self._check_focus)
        super().changeEvent(event)

    def _check_focus(self):
        """Check if window should be hidden."""
        print(f"DEBUG: _check_focus - settings_dialog_open={self.settings_dialog_open}, isActiveWindow={self.isActiveWindow()}, slider_focus={self.wpm_slider.hasFocus()}")
        if self.settings_dialog_open:
            return
        if not self.isActiveWindow() and not self.wpm_slider.hasFocus():
            print("DEBUG: Hiding window due to focus loss")
            self.hide()

    def hideEvent(self, event):
        """Handle window hide event."""
        self.timer.stop()
        self.fade_timer.stop()
        self._fading = False
        self.is_playing = False
        super().hideEvent(event)

    def resizeEvent(self, event):
        """Handle window resize - update guide widget size."""
        super().resizeEvent(event)
        # Ensure guide widget fills the word container
        QTimer.singleShot(0, self._update_guide_geometry)

    def _update_guide_geometry(self):
        """Update the ORP guide widget geometry to match container."""
        self.orp_guide.setGeometry(0, 0, self.word_container.width(), self.word_container.height())

    def position_on_screen(self, screen):
        """Position and size the window centered on the given screen."""
        geom = screen.geometry()
        width = int(geom.width() * 0.6)
        height = int(geom.height() * 0.6)
        x = geom.x() + (geom.width() - width) // 2
        y = geom.y() + (geom.height() - height) // 2
        print(f"DEBUG: position_on_screen - screen={screen.name()}, geom={geom}, window=({x}, {y}, {width}, {height})")
        self.setFixedSize(width, height)
        self.setGeometry(x, y, width, height)

    def showEvent(self, event):
        """Handle window show event."""
        super().showEvent(event)
        self.activateWindow()
        self.setFocus()
        # Update guide geometry and refresh word position after layout is complete
        QTimer.singleShot(0, self._on_show_complete)

    def _on_show_complete(self):
        """Called after window is fully shown and laid out."""
        self._update_guide_geometry()
        # Refresh the current word display to fix initial positioning
        if self.words and self.current_index < len(self.words):
            self._display_word(self.words[self.current_index])


class SpeedReaderApp(QApplication):
    """Main application class."""

    def __init__(self, argv):
        super().__init__(argv)

        self.shared_memory = QSharedMemory("SpeedReaderRSVP_SingleInstance")
        if not self.shared_memory.create(1):
            print("Speed Reader is already running.")
            sys.exit(0)

        self.setQuitOnLastWindowClosed(False)

        self.settings = Settings()

        self.window = SpeedReaderWindow(self.settings)
        self.window.settings_requested.connect(self._show_settings)

        self._target_screen = None

        self._setup_tray()

        modifiers = self.settings.get("hotkey", "modifiers", default="alt+shift")
        key = self.settings.get("hotkey", "key", default="Z")
        self.hotkey_listener = HotkeyListener(modifiers, key)
        self.hotkey_listener.hotkey_pressed.connect(self._on_hotkey)
        self.hotkey_listener.start()

    def _create_tray_icon(self) -> QIcon:
        """Create a simple tray icon."""
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setBrush(QColor("#4A90D9"))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(4, 4, 56, 56)

        painter.setPen(QColor("white"))
        font = QFont("Segoe UI", 32, QFont.Bold)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignCenter, "R")

        painter.end()

        return QIcon(pixmap)

    def _get_hotkey_display(self) -> str:
        """Get display string for current hotkey."""
        modifiers = self.settings.get("hotkey", "modifiers", default="alt+shift")
        key = self.settings.get("hotkey", "key", default="Z")
        return f"{modifiers.replace('+', '+').title()}+{key}".replace("alt", "Alt").replace("shift", "Shift").replace("ctrl", "Ctrl")

    def _setup_tray(self):
        """Set up system tray icon and menu."""
        self.tray_icon = QSystemTrayIcon(self._create_tray_icon(), self)

        menu = QMenu()

        settings_action = QAction("Settings...", self)
        settings_action.triggered.connect(self._show_settings)
        menu.addAction(settings_action)

        menu.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self._quit)
        menu.addAction(exit_action)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self._update_tray_tooltip()
        self.tray_icon.show()

    def _update_tray_tooltip(self):
        """Update the tray icon tooltip with current hotkey."""
        hotkey = self._get_hotkey_display()
        self.tray_icon.setToolTip(f"Speed Reader ({hotkey})")

    def _show_settings(self):
        """Show the settings dialog."""
        # Pause playback if currently playing
        was_playing = self.window.is_playing
        if was_playing:
            self.window.timer.stop()
            self.window.fade_timer.stop()
            self.window._fading = False
            self.window.is_playing = False

        self.window.settings_dialog_open = True
        dialog = SettingsDialog(self.settings)
        result = dialog.exec_()
        self.window.settings_dialog_open = False

        if result == QDialog.Accepted:
            modifiers = self.settings.get("hotkey", "modifiers", default="alt+shift")
            key = self.settings.get("hotkey", "key", default="Z")
            self.hotkey_listener.update_hotkey(modifiers, key)
            self._update_tray_tooltip()

            # Don't redraw if playback was finished (faded out)
            self.window._apply_settings(skip_display=self.window.finished)

    def _on_tray_activated(self, reason):
        """Handle tray icon activation."""
        if reason == QSystemTrayIcon.Trigger:
            if self.window.isVisible():
                self.window.hide()
            else:
                self.window.show()
                self.window.activateWindow()

    def _get_screen_for_foreground_window(self):
        """Get the screen containing the currently active/foreground window.

        Returns the screen where the foreground window is located, or primary screen as fallback.
        """
        target_screen = self.primaryScreen()
        primary_screen = self.primaryScreen()

        print(f"DEBUG: Primary screen: {primary_screen.name()} geometry={primary_screen.geometry()}")
        print(f"DEBUG: All screens: {[(s.name(), s.geometry()) for s in self.screens()]}")

        if HAS_WIN32GUI:
            try:
                hwnd = win32gui.GetForegroundWindow()
                if hwnd:
                    rect = win32gui.GetWindowRect(hwnd)
                    # Get center point of the foreground window
                    center_x = (rect[0] + rect[2]) // 2
                    center_y = (rect[1] + rect[3]) // 2
                    print(f"DEBUG: Foreground window rect={rect}, center=({center_x}, {center_y})")

                    # Find which screen contains this point
                    for screen in self.screens():
                        geom = screen.geometry()
                        if geom.contains(center_x, center_y):
                            target_screen = screen
                            print(f"DEBUG: Found matching screen: {screen.name()}")
                            break
            except Exception as e:
                print(f"DEBUG: Exception in screen detection: {e}")

        is_primary = (target_screen == primary_screen)
        print(f"DEBUG: Target screen: {target_screen.name()} geometry={target_screen.geometry()} is_primary={is_primary}")

        return target_screen

    def _capture_via_ocr(self) -> str:
        """Capture text from the active window using OCR.

        Returns the extracted text, or empty string if OCR fails or is unavailable.
        """
        if not HAS_OCR:
            print("DEBUG: OCR not available (winocr/Pillow not installed)")
            return ""

        if not HAS_WIN32GUI:
            print("DEBUG: OCR requires win32gui for window detection")
            return ""

        try:
            # Get the foreground window bounds
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                print("DEBUG: No foreground window found for OCR")
                return ""

            rect = win32gui.GetWindowRect(hwnd)
            left, top, right, bottom = rect
            print(f"DEBUG: OCR - capturing window rect=({left}, {top}, {right}, {bottom})")

            # Screenshot the window region
            screenshot = ImageGrab.grab(bbox=(left, top, right, bottom))

            # Run OCR using winocr (uses Windows built-in OCR)
            # winocr is async, so we need to run it in an event loop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(recognize_pil(screenshot, lang='en'))
            finally:
                loop.close()

            # Extract text from OCR result
            text = result.text if result else ""
            print(f"DEBUG: OCR extracted {len(text)} characters")

            return text.strip()

        except Exception as e:
            print(f"DEBUG: OCR failed with error: {e}")
            return ""

    def _on_hotkey(self):
        """Handle global hotkey press."""
        # Detect which screen has the foreground window BEFORE clipboard capture
        self._target_screen = self._get_screen_for_foreground_window()
        QTimer.singleShot(100, self._process_hotkey)

    def _process_hotkey(self):
        """Process the hotkey after delay."""
        import keyboard as kb_sim

        try:
            # Release all modifier keys first to prevent stuck keys
            # This is critical - the hotkey combo may leave modifiers pressed
            for key in ['ctrl', 'alt', 'shift', 'win']:
                try:
                    kb_sim.release(key)
                except Exception:
                    pass

            self._old_clipboard = pyperclip.paste()
            print(f"DEBUG: Clipboard BEFORE Ctrl+C: {repr(self._old_clipboard[:100] if self._old_clipboard else None)}")

            # Use keyboard library for Ctrl+C simulation
            # Use press/release instead of send for more reliable behavior
            kb_sim.press('ctrl')
            kb_sim.press('c')
            kb_sim.release('c')
            kb_sim.release('ctrl')
            print("DEBUG: Ctrl+C simulated")

            # Longer delay for clipboard to update (400ms)
            QTimer.singleShot(400, self._check_clipboard)

        except Exception as e:
            print(f"Error capturing text: {e}")
            # Ensure modifiers are released even on error
            for key in ['ctrl', 'alt', 'shift', 'win']:
                try:
                    kb_sim.release(key)
                except Exception:
                    pass
            self.window.show()
            self.window.activateWindow()

    def _check_clipboard(self):
        """Check clipboard after Ctrl+C simulation."""
        try:
            new_text = pyperclip.paste()
            print(f"DEBUG: Clipboard AFTER Ctrl+C: {repr(new_text[:100] if new_text else None)}")
            print(f"DEBUG: Changed? {new_text != self._old_clipboard}")

            text_loaded = False
            clipboard_changed = new_text != self._old_clipboard

            if clipboard_changed and new_text and new_text.strip():
                # Clipboard changed - use new text
                self.window.load_text(new_text)
                text_loaded = True
            elif not clipboard_changed:
                # Clipboard unchanged - try OCR fallback
                print("DEBUG: Clipboard unchanged, attempting OCR fallback")
                ocr_text = self._capture_via_ocr()
                if ocr_text:
                    self.window.load_text(ocr_text)
                    text_loaded = True
                else:
                    print("DEBUG: OCR fallback returned no text")

            # TODO: Clipboard restore disabled - was causing capture to fail
            # if self._old_clipboard is not None:
            #     try:
            #         pyperclip.copy(self._old_clipboard)
            #     except Exception:
            #         pass

            # Position window on the screen where the hotkey was triggered
            if hasattr(self, '_target_screen') and self._target_screen:
                self.window.position_on_screen(self._target_screen)

            self.window.show()
            self.window.activateWindow()

            # Check autoplay setting
            if text_loaded and self.settings.get("playback", "autoplay", default=False):
                autoplay_delay = self.settings.get("playback", "autoplay_delay", default=0.5)
                delay_ms = 100 + int(autoplay_delay * 1000)
                QTimer.singleShot(delay_ms, self.window.toggle_playback)

        except Exception as e:
            print(f"Error reading clipboard: {e}")
            self.window.show()
            self.window.activateWindow()

    def _quit(self):
        """Clean up and quit application."""
        self.hotkey_listener.stop()
        self.tray_icon.hide()
        self.quit()


def main():
    """Main entry point."""
    app = SpeedReaderApp(sys.argv)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
