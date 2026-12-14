"""Bounded terminal-style serial communication display."""

import html

from PySide6.QtCore import QDateTime, Slot
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QPlainTextEdit, QVBoxLayout, QWidget

from src.core.serial_port_monitor import SerialActivity
from src.gui.utils.colors import TerminalColor
from src.gui.widgets.titled_widget import TitledWidget

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class TerminalWidget(TitledWidget):
    """Display timestamped serial-port activity in a bounded terminal view."""

    MAXIMUM_LINE_COUNT = 500
    INITIAL_HEIGHT = 250
    MINIMUM_HEIGHT = 96
    _ACTIVITY_TEXT_COLORS = {
        SerialActivity.FAILED: TerminalColor.FAILED,
        SerialActivity.TX: TerminalColor.TX,
        SerialActivity.RX: TerminalColor.RX,
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, manual_id="terminal", framed=False)
        self.setMinimumHeight(self.MINIMUM_HEIGHT)
        # Read-only, unwrapped monospace output that keeps only the newest lines, filling the
        # unframed content right below the header
        layout = QVBoxLayout(self.content_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        self._output = QPlainTextEdit(self.content_widget)
        self._output.setReadOnly(True)
        self._output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._output.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self._output.document().setMaximumBlockCount(self.MAXIMUM_LINE_COUNT)
        # Always-dark terminal with rounded corners, whatever the application theme
        self._output.setStyleSheet(
            "QPlainTextEdit {"
            f"background-color: {TerminalColor.BACKGROUND.name()};"
            f"selection-background-color: {TerminalColor.SELECTION_BACKGROUND.name()};"
            f"selection-color: {TerminalColor.SELECTION_TEXT.name()};"
            "border: none;"
            "border-radius: 6px;"
            "padding: 4px;"
            "}"
        )
        layout.addWidget(self._output)

    @Slot(object, str, str)
    def append_serial_activity(self, activity: SerialActivity, device_port: str, text: str) -> None:
        """Append one serial-port activity as timestamped lines, scrolling only if at the end."""
        timestamp = QDateTime.currentDateTime().toString("HH:mm:ss")
        color = self._ACTIVITY_TEXT_COLORS.get(activity, TerminalColor.EVENT)
        # Each line is its own colored paragraph, with its spaces kept as they are
        for line in self._format_activity(activity, device_port, text):
            self._output.appendHtml(
                f'<span style="color: {color.name()}; white-space: pre;">'
                f"{html.escape(f'[{timestamp}] {line}')}</span>"
            )

    @staticmethod
    def _format_activity(activity: SerialActivity, device_port: str, text: str) -> list[str]:
        match activity:
            case SerialActivity.TX:
                return [f"[Sent] [{device_port}] {line}" for line in text.splitlines()]
            case SerialActivity.RX:
                return [f"[Received] [{device_port}] {line}" for line in text.splitlines()]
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
