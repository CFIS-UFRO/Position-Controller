"""Bounded terminal-style serial communication display."""

from PySide6.QtCore import QDateTime, Slot
from PySide6.QtGui import QColor, QFontDatabase, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QPlainTextEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.core.serial_port_monitor import SerialActivity
from src.gui.utils.colors import TerminalColor
from src.gui.widgets.help_group_box import HelpGroupBox

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class TerminalWidget(HelpGroupBox):
    """Display timestamped serial-port activity in a bounded terminal view."""

    MAXIMUM_LINE_COUNT = 500
    INITIAL_HEIGHT = 250
    MINIMUM_HEIGHT = 96
    ACTIVITY_TEXT_COLORS = {
        SerialActivity.FAILED: TerminalColor.FAILED,
        SerialActivity.TX: TerminalColor.TX,
        SerialActivity.RX: TerminalColor.RX,
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("terminal", parent)
        self.setMinimumHeight(self.MINIMUM_HEIGHT)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        layout = QVBoxLayout(self.content_group_box)
        layout.setContentsMargins(8, 8, 8, 8)
        self._output = QPlainTextEdit(self.content_group_box)
        self._output.setReadOnly(True)
        self._output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._output.setFont(
            QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        )
        self._output.document().setMaximumBlockCount(self.MAXIMUM_LINE_COUNT)
        self._output.setStyleSheet(
            "QPlainTextEdit {"
            f"background-color: {TerminalColor.BACKGROUND};"
            f"color: {TerminalColor.TEXT};"
            f"selection-background-color: {TerminalColor.SELECTION_BACKGROUND};"
            f"selection-color: {TerminalColor.SELECTION_TEXT};"
            "}"
        )
        layout.addWidget(self._output)

    @Slot(object, str, str)
    def append_serial_activity(self, activity: SerialActivity, device_port: str, text: str) -> None:
        """Append one serial-port activity as timestamped lines and scroll to the newest."""
        timestamp = QDateTime.currentDateTime().toString("HH:mm:ss")
        text_format = QTextCharFormat()
        text_format.setForeground(
            QColor(self.ACTIVITY_TEXT_COLORS.get(activity, TerminalColor.EVENT))
        )
        cursor = self._output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        for line in self._format_activity(activity, device_port, text):
            if not self._output.document().isEmpty():
                cursor.insertBlock()
            cursor.insertText(f"[{timestamp}] {line}", text_format)
        vertical_scroll_bar = self._output.verticalScrollBar()
        vertical_scroll_bar.setValue(vertical_scroll_bar.maximum())

    @staticmethod
    def _format_activity(activity: SerialActivity, device_port: str, text: str) -> list[str]:
        match activity:
            case SerialActivity.TX | SerialActivity.RX:
                return [f"[{activity.value}] [{device_port}] {line}" for line in text.splitlines()]
            case SerialActivity.PORT_DETECTED:
                return [f"Port detected: {text}"]
            case SerialActivity.PORT_REMOVED:
                return [f"Port removed: {text}"]
            case SerialActivity.OPENED:
                return [f"Port opened at {text}: {device_port}"]
            case SerialActivity.CLOSED:
                return [f"Port closed: {device_port}"]
            case SerialActivity.FAILED:
                return [f"Port error: {text} ({device_port})"]
