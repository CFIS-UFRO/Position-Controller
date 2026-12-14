"""Sweep tab: grid settings, 3D view, step list and run controls."""

import math
from collections.abc import Iterable
from typing import Any

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QPersistentModelIndex,
    QRect,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QFontMetricsF,
    QPainter,
    QPalette,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListView,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from src.core.gcode_controller import GCodeController
from src.core.serial_port_monitor import SerialPortMonitor
from src.core.sweep import (
    Point,
    SweepGrid,
    SweepStep,
    generate_points,
    plan_sweep,
    total_duration_s,
)
from src.gui.utils.colors import ACCENT_TEXT_COLOR, AccentColor
from src.gui.utils.spin_boxes import (
    create_coordinate_spin_box,
    create_speed_spin_box,
    create_spin_box,
)
from src.gui.utils.sweep_runner import SweepRunner, SweepState
from src.gui.widgets.badge_widget import ProgressBadgeWidget
from src.gui.widgets.sweep_view import SweepView
from src.gui.widgets.titled_widget import TitledWidget

# --------------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------------
def format_duration(seconds: float) -> str:
    """Format seconds as 1h02m05s without leading zero units, rounded up so a countdown never
    shows 0s early."""
    hours, remainder = divmod(math.ceil(seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}h{minutes:02d}m{seconds:02d}s"
    if minutes:
        return f"{minutes}m{seconds:02d}s"
    return f"{seconds}s"


def format_step_time(seconds: float) -> str:
    """Format a step time with hundredths below a minute, such as 1.14s, and as 1m02s above."""
    return f"{seconds:.2f}s" if seconds < 60 else format_duration(seconds)


def format_millimetres(value: float) -> str:
    """Format a length with up to three decimals and no trailing zeros, such as 12.5."""
    return f"{value:.3f}".rstrip("0").rstrip(".")

def format_axis_position(point: Point) -> str:
    """Format a point as X 50  Y 0  Z 2.5 mm."""
    x, y, z = (format_millimetres(value) for value in point)
    return f"X {x}  Y {y}  Z {z} mm"

# --------------------------------------------------------------------------------------------------
# Step list
# --------------------------------------------------------------------------------------------------
class _SweepStepModel(QAbstractListModel):
    """One row per step, written out only when the view asks for it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._steps: list[SweepStep] = []
        self.current_step = -1

    def set_steps(self, steps: list[SweepStep]) -> None:
        """Replace the steps and clear the progress."""
        self.beginResetModel()
        self._steps = steps
        self.current_step = -1
        self.endResetModel()

    def set_current_step(self, step_index: int) -> None:
        """Mark a step as current and the steps before it as visited."""
        self.current_step = step_index
        # The view repaints only the visible rows, so refreshing them all costs nothing extra
        if self.rowCount():
            self.dataChanged.emit(self.index(0), self.index(self.rowCount() - 1))

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._steps)

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if not index.isValid():
            return None
        step = self._steps[index.row()]
        if role == Qt.ItemDataRole.UserRole:
            return step
        if role == Qt.ItemDataRole.ToolTipRole:
            origin_note = " from the origin" if step.travel_from_origin else ""
            return (
                f"{format_axis_position(step.target)}\n"
                f"Travel {step.travel_s:.2f} s{origin_note} + extra wait {step.extra_wait_s:.2f} s"
            )
        return None


class _SweepStepDelegate(QStyledItemDelegate):
    """Draw each step as its number and a badge with its position and its whole time, colored
    like its point in the 3D view. The badge fills the row so the times line up."""

    BADGE_HEIGHT = 24
    BADGE_PADDING = 12
    SPACING = 8
    ROW_PADDING = 3
    DIVIDER_GAP = 10  # Between the divider and the texts on each side
    DIVIDER_INSET = 6  # Between the divider ends and the badge edges
    LABEL_ALPHA = 150  # Axis names and unit are fainter than the values
    LABEL_GAP = 4  # Between an axis name or the unit and its value
    AXIS_GAP = 12  # Between one axis and the next

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._badge_font = QFont()
        self._badge_font.setPixelSize(12)
        self._badge_font.setWeight(QFont.Weight.DemiBold)

    def sizeHint(
        self,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QSize:
        return QSize(0, self.BADGE_HEIGHT + 2 * self.ROW_PADDING)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        row = index.row()
        current_step = index.model().current_step
        if row == current_step:
            color = AccentColor.GREEN
        elif row < current_step:
            color = AccentColor.GRAY
        else:
            color = AccentColor.BLUE
        step: SweepStep = index.data(Qt.ItemDataRole.UserRole)
        rect = option.rect.adjusted(
            self.ROW_PADDING, self.ROW_PADDING, -self.ROW_PADDING, -self.ROW_PADDING
        )
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Step number, right-aligned in a column wide enough for the last one
        number_font = QFont(option.font)
        number_font.setBold(True)
        number_width = QFontMetrics(number_font).horizontalAdvance(
            str(index.model().rowCount())
        )
        number_font.setBold(row == current_step)
        painter.setFont(number_font)
        color_group = (
            QPalette.ColorGroup.Disabled if row < current_step else QPalette.ColorGroup.Normal
        )
        painter.setPen(option.palette.color(color_group, QPalette.ColorRole.Text))
        painter.drawText(
            QRect(rect.left(), rect.top(), number_width, rect.height()),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            str(row + 1),
        )
        # One badge filling the row: the position on the left, a divider, the time on the right
        badge = rect.adjusted(number_width + self.SPACING, 0, 0, 0)
        radius = self.BADGE_HEIGHT / 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(badge, radius, radius)
        painter.setFont(self._badge_font)
        content = badge.adjusted(self.BADGE_PADDING, 0, -self.BADGE_PADDING, 0)
        time_text = format_step_time(step.wait_s)
        # Fractional advance rounded up, so the time is never clipped
        time_width = math.ceil(QFontMetricsF(self._badge_font).horizontalAdvance(time_text))
        divider_x = content.right() + 1 - time_width - self.DIVIDER_GAP
        divider_color = QColor(ACCENT_TEXT_COLOR)
        divider_color.setAlpha(110)
        painter.setPen(divider_color)
        top, bottom = badge.top() + self.DIVIDER_INSET, badge.bottom() - self.DIVIDER_INSET
        painter.drawLine(divider_x, top, divider_x, bottom)
        painter.setPen(QColor(ACCENT_TEXT_COLOR))
        alignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        painter.drawText(content, alignment, time_text)
        position = QRectF(content)
        position.setRight(divider_x - self.DIVIDER_GAP)
        self._draw_position(painter, position, step.target)
        painter.restore()

    def _draw_position(self, painter: QPainter, area: QRectF, point: Point) -> None:
        """Draw a point as X 50  Y 0  Z 2.5 mm, with fainter axis names and unit.

        Only whole axes are drawn, so no number is cut short: the first axis that does not fit
        becomes an ellipsis. Room is kept for that ellipsis and for the unit, which always ends the
        text.
        """
        metrics = QFontMetricsF(self._badge_font)
        baseline = area.center().y() + (metrics.ascent() - metrics.descent()) / 2
        label_color = QColor(ACCENT_TEXT_COLOR)
        label_color.setAlpha(self.LABEL_ALPHA)
        value_color = QColor(ACCENT_TEXT_COLOR)
        right = area.right() - self.LABEL_GAP - metrics.horizontalAdvance("mm")
        ellipsis_room = self.AXIS_GAP + metrics.horizontalAdvance("…")
        x = area.left()

        def draw(text: str, color: QColor) -> None:
            nonlocal x
            painter.setPen(color)
            painter.drawText(QPointF(x, baseline), text)
            x += metrics.horizontalAdvance(text)

        for axis_index, (axis, value) in enumerate(zip(("X", "Y", "Z"), point)):
            value_text = format_millimetres(value)
            width = (
                metrics.horizontalAdvance(axis)
                + self.LABEL_GAP
                + metrics.horizontalAdvance(value_text)
            )
            # Every axis but the last leaves room for the ellipsis of the axes after it
            if x + width + (ellipsis_room if axis_index < 2 else 0) > right:
                draw("…", value_color)
                break
            draw(axis, label_color)
            x += self.LABEL_GAP
            draw(value_text, value_color)
            x += self.AXIS_GAP
        else:
            x -= self.AXIS_GAP
        x += self.LABEL_GAP
        draw("mm", label_color)

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class SweepControl(QWidget):
    """Define a grid of points and visit them one by one, waiting at each point."""

    running_changed = Signal(bool)  # True while a sweep is running or paused

    SPACING = 16
    MAXIMUM_POINTS_PER_AXIS = 1_000
    MAXIMUM_EXTRA_WAIT_S = 3_600.0
    DEFAULT_EXTRA_WAIT_S = 1.0
    DEFAULT_START_MM = (0.0, 0.0, 0.0)
    DEFAULT_END_MM = (10.0, 10.0, 0.0)
    DEFAULT_COUNTS = (3, 3, 1)
    REPLAN_DELAY_MS = 150
    FAINT_TEXT_WEIGHT = 0.55  # Share of the text color in the summary's faint labels
    _AXES = ("X", "Y", "Z")
    _PROGRESS_COLORS = {
        SweepState.IDLE: AccentColor.GREEN,
        SweepState.RUNNING: AccentColor.GREEN,
        SweepState.PAUSED: AccentColor.BLUE,
        SweepState.FINISHED: AccentColor.GREEN,
        SweepState.STOPPED: AccentColor.RED,
    }

    def __init__(
        self,
        gcode_controller: GCodeController,
        serial_port_monitor: SerialPortMonitor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._gcode_controller = gcode_controller
        self._serial_port_monitor = serial_port_monitor
        self._steps: list[SweepStep] = []
        self._showing_run = False  # Whether the progress shows the last run or the new plan
        self._runner = SweepRunner(gcode_controller, self)
        self._runner.step_started.connect(self._show_step)
        self._runner.state_changed.connect(self._handle_state_changed)
        # Settings changes are planned together once typing pauses
        self._replan_timer = QTimer(self)
        self._replan_timer.setSingleShot(True)
        self._replan_timer.setInterval(self.REPLAN_DELAY_MS)
        self._replan_timer.timeout.connect(self._replan)
        # Settings above their summary, then the view and the steps, which take the spare width
        settings_column = QWidget()
        settings_layout = QVBoxLayout(settings_column)
        settings_layout.setContentsMargins(0, 0, 0, 0)
        settings_layout.setSpacing(self.SPACING)
        settings_layout.addWidget(self._create_settings())
        settings_layout.addWidget(self._create_summary(), 1)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(self.SPACING)
        layout.addWidget(settings_column, 0)
        # The view and the steps share their width equally; dragging the handle between them
        # resizes both
        self._view = SweepView()
        self._view_and_steps = QSplitter(Qt.Orientation.Horizontal)
        self._view_and_steps.setChildrenCollapsible(False)
        self._view_and_steps.setHandleWidth(self.SPACING)
        for index, (title, content) in enumerate(
            (("3D View", self._view), ("Steps", self._create_steps()))
        ):
            box = self._create_titled_box(title, content)
            # Both expand with the same stretch, so a wider window widens them alike
            box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            self._view_and_steps.addWidget(box)
            self._view_and_steps.setStretchFactor(index, 1)
        self._split_equally = True  # Once, when the splitter first gets its width
        layout.addWidget(self._view_and_steps, 1)
        self._replan()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._split_equally:
            self._split_equally = False
            half = self._view_and_steps.width() // 2
            self._view_and_steps.setSizes([half, half])

    @Slot()
    def refresh_serial_connection_state(self) -> None:
        """Stop the sweep after the last disconnection and update the run buttons."""
        if not self._serial_port_monitor.connected_device_ports:
            self._runner.stop()
        self._update_buttons()

    # Layout
    def _create_titled_box(self, title: str, content: QWidget) -> QWidget:
        """Frame a widget under a title like the other control titles."""
        box = TitledWidget(title=title)
        layout = QVBoxLayout(box.content_widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(content)
        return box

    def _create_settings(self) -> QWidget:
        settings = TitledWidget(manual_id="sweep")
        self._settings_form = settings.content_widget
        layout = QGridLayout(self._settings_form)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setHorizontalSpacing(6)
        layout.setVerticalSpacing(8)
        # One row per axis: start and end coordinates and the number of points between them
        for column, header in enumerate(("Start", "End", "Points"), start=1):
            header_label = QLabel(header, self._settings_form)
            header_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(header_label, 0, column)
        self._start_selectors: list[QDoubleSpinBox] = []
        self._end_selectors: list[QDoubleSpinBox] = []
        self._count_selectors: list[QSpinBox] = []
        for row, (axis, start, end, count) in enumerate(
            zip(self._AXES, self.DEFAULT_START_MM, self.DEFAULT_END_MM, self.DEFAULT_COUNTS),
            start=1,
        ):
            axis_label = QLabel(axis, self._settings_form)
            axis_label.setStyleSheet("font-weight: 600;")
            layout.addWidget(axis_label, row, 0)
            start_selector = create_coordinate_spin_box(self._settings_form, start)
            end_selector = create_coordinate_spin_box(self._settings_form, end)
            count_selector = QSpinBox(self._settings_form)
            count_selector.setRange(1, self.MAXIMUM_POINTS_PER_AXIS)
            count_selector.setValue(count)
            for column, selector in enumerate((start_selector, end_selector, count_selector), 1):
                layout.addWidget(selector, row, column)
            self._start_selectors.append(start_selector)
            self._end_selectors.append(end_selector)
            self._count_selectors.append(count_selector)
        # Speed and extra wait under the axis table
        self._speed_selector = create_speed_spin_box(self._settings_form)
        self._extra_wait_selector = create_spin_box(
            self._settings_form,
            0.0,
            self.MAXIMUM_EXTRA_WAIT_S,
            self.DEFAULT_EXTRA_WAIT_S,
            " s",
        )
        for row, (label_text, selector) in enumerate(
            (("Speed", self._speed_selector), ("Extra wait", self._extra_wait_selector)),
            start=len(self._AXES) + 1,
        ):
            layout.addWidget(QLabel(label_text, self._settings_form), row, 0)
            layout.addWidget(selector, row, 1, 1, 3)
        # Any change plans the sweep again
        for selector in (
            *self._start_selectors,
            *self._end_selectors,
            *self._count_selectors,
            self._speed_selector,
            self._extra_wait_selector,
        ):
            selector.valueChanged.connect(self._schedule_replan)
        return settings

    def _create_summary(self) -> QWidget:
        summary = TitledWidget(title="Summary")
        content = summary.content_widget
        layout = QGridLayout(content)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setHorizontalSpacing(6)
        layout.setVerticalSpacing(4)
        layout.setColumnStretch(2, 1)
        # One "name : value" row per item
        self._summary_values: dict[str, QLabel] = {}
        for row, name in enumerate(("Dimension", "Total points", "Total time")):
            layout.addWidget(QLabel(name, content), row, 0)
            layout.addWidget(QLabel(":", content), row, 1)
            self._summary_values[name] = QLabel(content)
            self._summary_values[name].setTextFormat(Qt.TextFormat.RichText)
            self._summary_values[name].setWordWrap(True)
            layout.addWidget(self._summary_values[name], row, 2)
        # Why the grid cannot be swept, shown only then
        self._summary_error = QLabel(content)
        self._summary_error.setWordWrap(True)
        self._summary_error.setStyleSheet(f"color: {AccentColor.RED};")
        layout.addWidget(self._summary_error, layout.rowCount(), 0, 1, 3)
        layout.setRowStretch(layout.rowCount(), 1)
        return summary

    def _create_steps(self) -> QWidget:
        steps = QWidget()
        layout = QVBoxLayout(steps)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        # Read-only list of every step
        self._step_model = _SweepStepModel(steps)
        self._step_list = QListView(steps)
        self._step_list.setModel(self._step_model)
        self._step_list.setItemDelegate(_SweepStepDelegate(self._step_list))
        self._step_list.setUniformItemSizes(True)
        self._step_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._step_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._step_list.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._step_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self._step_list, 1)
        # Points reached out of all points, with the run state and the time left as its text
        self._progress_bar = ProgressBadgeWidget(AccentColor.GREEN, steps)
        layout.addWidget(self._progress_bar)
        # Run controls
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(6)
        self._play_button = QPushButton("Play", steps)
        self._play_button.clicked.connect(self._play)
        self._pause_button = QPushButton("Pause", steps)
        self._pause_button.clicked.connect(self._toggle_pause)
        self._stop_button = QPushButton("Stop", steps)
        self._stop_button.clicked.connect(self._runner.stop)
        for button in (self._play_button, self._pause_button, self._stop_button):
            buttons_layout.addWidget(button)
        layout.addLayout(buttons_layout)
        return steps

    # Planning
    @Slot()
    def _schedule_replan(self) -> None:
        self._replan_timer.start()

    @Slot()
    def _replan(self) -> None:
        """Build the points and steps from the settings and show them."""
        self._replan_timer.stop()
        grid = SweepGrid(
            start=tuple(selector.value() for selector in self._start_selectors),
            end=tuple(selector.value() for selector in self._end_selectors),
            counts=tuple(selector.value() for selector in self._count_selectors),
        )
        try:
            self._steps = plan_sweep(
                generate_points(grid),
                self._speed_selector.value(),
                self._extra_wait_selector.value(),
                self._gcode_controller.last_commanded_position,
            )
        except ValueError as error:
            self._steps = []
            self._summary_error.setText(str(error))
        else:
            self._summary_error.clear()
        self._summary_error.setVisible(not self._steps)
        self._update_summary(grid)
        self._view.set_points([step.target for step in self._steps])
        self._step_model.set_steps(self._steps)
        self._showing_run = False  # The list and the view start over, so the progress does too
        self._update_progress()
        self._update_buttons()

    def _update_summary(self, grid: SweepGrid) -> None:
        """Show the grid size and point count and, when it can be swept, the estimated time.

        Like the step badges, axis names, units and details are fainter than the values, and the
        totals are bold.
        """
        # Text color mixed into the background, so it stays readable on light and dark themes
        palette = self.palette()
        text_rgb = palette.color(QPalette.ColorRole.WindowText).getRgb()[:3]
        background_rgb = palette.color(QPalette.ColorRole.Window).getRgb()[:3]
        faint_color = QColor(
            *(
                round(text * self.FAINT_TEXT_WEIGHT + background * (1 - self.FAINT_TEXT_WEIGHT))
                for text, background in zip(text_rgb, background_rgb)
            )
        )

        def faint(text: str) -> str:
            return f'<span style="color: {faint_color.name()}">{text}</span>'

        # Non-breaking inside a group, so a narrow box wraps only between groups
        gap = "&nbsp;&nbsp; "

        def per_axis(values: Iterable[str]) -> str:
            return gap.join(f"{faint(axis)}&nbsp;{value}" for axis, value in zip("XYZ", values))

        # An axis with one point stays at its start, so it spans nothing
        sizes = (
            format_millimetres(abs(end - start) if count > 1 else 0.0)
            for start, end, count in zip(grid.start, grid.end, grid.counts)
        )
        self._summary_values["Dimension"].setText(f"{per_axis(sizes)}&nbsp; {faint('mm')}")
        counts = per_axis(f"{count:,}" for count in grid.counts)
        self._summary_values["Total points"].setText(
            f"<b>{math.prod(grid.counts):,}</b>{gap}{faint('(')}{counts}{faint(')')}"
        )
        if self._steps:
            moving_s = sum(step.travel_s for step in self._steps)
            waiting_s = sum(step.extra_wait_s for step in self._steps)
            time_text = (
                f"<b>{format_duration(total_duration_s(self._steps))}</b>{gap}"
                f"{faint('moving')}&nbsp;{format_duration(moving_s)}{gap}"
                f"{faint('waiting')}&nbsp;{format_duration(waiting_s)}"
            )
        else:
            time_text = "—"
        self._summary_values["Total time"].setText(time_text)

    # Running
    @Slot()
    def _play(self) -> None:
        # Plan again so the first move starts from the latest commanded position
        self._replan()
        self._showing_run = True
        self._runner.start(self._steps, self._speed_selector.value())

    @Slot()
    def _toggle_pause(self) -> None:
        if self._runner.state is SweepState.PAUSED:
            self._runner.resume()
        else:
            self._runner.pause()

    @Slot(int)
    def _show_step(self, step_index: int) -> None:
        self._view.set_progress(step_index)
        self._step_model.set_current_step(step_index)
        self._step_list.scrollTo(
            self._step_model.index(step_index),
            QAbstractItemView.ScrollHint.PositionAtCenter,
        )
        self._update_progress()

    @Slot(object)
    def _handle_state_changed(self, state: SweepState) -> None:
        self._pause_button.setText("Resume" if state is SweepState.PAUSED else "Pause")
        self._settings_form.setEnabled(not state.is_active)
        if state is SweepState.FINISHED:
            self._show_step(self._runner.step_count)  # Every point visited, none current
        self._update_progress()
        self._update_buttons()
        self.running_changed.emit(state.is_active)

    def _update_buttons(self) -> None:
        is_active = self._runner.state.is_active
        has_connection = bool(self._serial_port_monitor.connected_device_ports)
        self._play_button.setEnabled(has_connection and bool(self._steps) and not is_active)
        self._pause_button.setEnabled(is_active)
        self._stop_button.setEnabled(is_active)

    def _update_progress(self) -> None:
        state = self._runner.state if self._showing_run else SweepState.IDLE
        point_count = len(self._steps)
        # The runner's index passes the last step once it finishes
        reached = min(self._runner.step_index + 1, point_count) if self._showing_run else 0
        text = f"{reached:,} / {point_count:,}"
        if state.is_active:
            text += f"  ·  {format_duration(self._runner.remaining_time_s())} left"
        if state not in (SweepState.IDLE, SweepState.RUNNING):
            text = f"{state.value}  ·  {text}"
        self._progress_bar.setRange(0, max(point_count, 1))
        self._progress_bar.setValue(reached)
        self._progress_bar.setFormat(text)
        self._progress_bar.set_color(self._PROGRESS_COLORS[state])
