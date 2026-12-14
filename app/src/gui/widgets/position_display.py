"""Display of the last position commanded to the devices."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QResizeEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from src.core.formatting import format_millimetres
from src.core.gcode_controller import GCodeController
from src.core.sweep import Point
from src.gui.utils.colors import BoxColor, TextColor
from src.gui.widgets.titled_widget import TitledWidget

# --------------------------------------------------------------------------------------------------
# Axis box
# --------------------------------------------------------------------------------------------------
class _AxisBox(QFrame):
    """Rounded box with the axis name and unit above a large value, which shrinks to fit."""

    VALUE_PIXEL_SIZE = 24
    MINIMUM_VALUE_PIXEL_SIZE = 12

    def __init__(self, axis: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # Boxes ignore their content width, so the three keep equal widths whatever the values
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        background = BoxColor.BACKGROUND.name(QColor.NameFormat.HexArgb)
        border = BoxColor.BORDER.name(QColor.NameFormat.HexArgb)
        self.setStyleSheet(
            f"_AxisBox {{ background: {background}; border: 1px solid {border}; border-radius: 8px; }}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 8, 6, 8)
        layout.setSpacing(2)
        # Axis name and unit, fainter than the value
        axis_label = QLabel(f"<b>{axis}</b> mm", self)
        axis_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        axis_label.setStyleSheet(f"color: {TextColor.FAINT.name()}; font-size: 11px;")
        layout.addWidget(axis_label)
        # Value, as tall as its largest font so the box keeps its height when the font shrinks
        self._value_label = QLabel(self)
        self._value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._value_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        value_font = QFont()
        value_font.setPixelSize(self.VALUE_PIXEL_SIZE)
        value_font.setWeight(QFont.Weight.DemiBold)
        self._value_label.setFont(value_font)
        self._value_label.setFixedHeight(self._value_label.fontMetrics().height())
        self._value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self._value_label)

    def set_value(self, value_mm: float | None) -> None:
        """Show a value in millimetres, or a dash, grayed out, when unknown."""
        # Typographic minus, as wide as a digit
        self._value_label.setText(
            "—" if value_mm is None else format_millimetres(value_mm).replace("-", "−")
        )
        self._value_label.setEnabled(value_mm is not None)
        self._fit_value()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit_value()

    def _fit_value(self) -> None:
        """Use the largest font, down to the minimum, that fits the value in the box width."""
        font = self._value_label.font()
        font.setPixelSize(self.VALUE_PIXEL_SIZE)
        while (
            font.pixelSize() > self.MINIMUM_VALUE_PIXEL_SIZE
            and QFontMetrics(font).horizontalAdvance(self._value_label.text()) > self._value_label.width()
        ):
            font.setPixelSize(font.pixelSize() - 1)
        self._value_label.setFont(font)

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class PositionDisplay(TitledWidget):
    """Show where the devices should be once they finish the commands sent so far."""

    def __init__(self, gcode_controller: GCodeController, parent: QWidget | None = None) -> None:
        super().__init__(parent, manual_id="position")
        # One box per axis, kept up to date by the controller
        layout = QHBoxLayout(self.content_widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        self._axis_boxes = [_AxisBox(axis, self.content_widget) for axis in "XYZ"]
        for axis_box in self._axis_boxes:
            layout.addWidget(axis_box)
        self._show_position(gcode_controller.last_commanded_position)
        gcode_controller.subscribe(self._show_position)

    def _show_position(self, position: Point | None) -> None:
        values = (None, None, None) if position is None else position
        for axis_box, value_mm in zip(self._axis_boxes, values):
            axis_box.set_value(value_mm)
