"""Rotatable 3D view of the sweep points and the sweep progress."""

import matplotlib
import numpy as np
from matplotlib.backend_bases import MouseEvent
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FixedLocator, MaxNLocator
from PySide6.QtCore import Slot
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from src.core.sweep import Point
from src.gui.utils.colors import AccentColor, PlotColor

# --------------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------------
def _marker_area(point_count: int) -> float:
    """Return the marker area in points squared, smaller as the points get denser."""
    if point_count <= 1_000:
        return 30.0
    if point_count <= 10_000:
        return 10.0
    return 2.0

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class SweepView(QWidget):
    """Show the points in sweep order: pending in blue, visited faded, the current one in green."""

    MINIMUM_SPAN_MM = 1.0
    # An axis is drawn at least this fraction of the longest one, so thin sweeps stay readable
    MINIMUM_AXIS_FRACTION = 0.25
    # The route is drawn only up to this many points; past it, it hides the points
    MAXIMUM_ROUTE_POINTS = 5_000
    # Default zoom leaves room around the box for the tick labels and axis titles
    DEFAULT_ZOOM = 0.7
    ZOOM_STEP = 1.15
    ZOOM_RANGE = (0.4, 4.0)
    RESET_BUTTON_MARGIN = 6  # Between the reset button and the view's top-right corner

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(160, 160)
        # Colors follow the color scheme active when the view is created, as RGBA from 0 to 1
        self._pending_color = PlotColor.PENDING_POINT.getRgbF()
        self._visited_color = PlotColor.VISITED_POINT.getRgbF()
        # Like the current step in the step list
        self._current_color = AccentColor.GREEN.getRgbF()
        background = PlotColor.BACKGROUND.name()
        foreground = PlotColor.TEXT.name()
        guide = PlotColor.GRID.name()
        style = {
            "font.size": max(self.font().pointSizeF() - 1, 7),
            "text.color": foreground,
            "axes.labelcolor": foreground,
            "xtick.color": foreground,
            "ytick.color": foreground,
            "grid.color": guide,
            "axes.edgecolor": guide,
        }
        # Axes take their colors from the style when they are created
        with matplotlib.rc_context(style):
            self._figure = Figure(facecolor=background)
            self._figure.subplots_adjust(left=0, right=1, bottom=0, top=1)
            self._axes = self._figure.add_subplot(projection="3d", facecolor=background)
        self._coordinate_axes = (self._axes.xaxis, self._axes.yaxis, self._axes.zaxis)
        for axis, name in zip(self._coordinate_axes, "XYZ"):
            axis.set_pane_color((0, 0, 0, 0))
            axis.set_label_text(f"{name} (mm)")
        self._canvas = FigureCanvasQTAgg(self._figure)
        self._canvas.mpl_connect("scroll_event", self._zoom)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._canvas)
        # Reset button floating over the view's top-right corner
        self._reset_button = QPushButton("Reset view", self)
        self._reset_button.setToolTip("Fit the points and restore the default angle and zoom.")
        self._reset_button.clicked.connect(self.reset_view)
        self._reset_button.adjustSize()
        self._reset_button.raise_()
        # Route through the points in order, then the points
        (self._route,) = self._axes.plot([], [], [], color=self._pending_color, alpha=0.25, lw=0.8)
        self._points = self._axes.scatter([], [], [], depthshade=False, linewidths=0)
        self.set_points([])

    def set_points(self, points: list[Point]) -> None:
        """Show new points, all pending, and fit the view to them."""
        self._positions = np.array(points, dtype=float).reshape(-1, 3)
        coordinates = tuple(self._positions.T)
        self._points._offsets3d = coordinates  # Matplotlib offers no public setter for 3D offsets
        self._route.set_data_3d(*coordinates)
        self._route.set_visible(len(self._positions) <= self.MAXIMUM_ROUTE_POINTS)
        self._fit_axes()
        self.set_progress(-1)

    @Slot()
    def reset_view(self) -> None:
        """Fit the points and restore the default angle and zoom."""
        self._fit_axes()
        self._canvas.draw_idle()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        margin = self.RESET_BUTTON_MARGIN
        self._reset_button.move(self.width() - self._reset_button.width() - margin, margin)

    def set_progress(self, current_index: int) -> None:
        """Mark the points before ``current_index`` as visited and that one as current, larger.

        -1 marks every point as pending, and an index past the last point marks them all visited.
        """
        point_count = len(self._positions)
        visited_count = min(max(current_index, 0), point_count)
        colors = np.empty((point_count, 4))
        colors[:visited_count] = self._visited_color
        colors[visited_count:] = self._pending_color
        sizes = np.full(point_count, _marker_area(point_count))
        if 0 <= current_index < point_count:
            colors[current_index] = self._current_color
            sizes[current_index] = max(sizes[current_index] * 4, 60)
        self._points.set_facecolor(colors)
        self._points.set_sizes(sizes)
        self._canvas.draw_idle()

    def _fit_axes(self) -> None:
        # Without points, frame the origin
        corners = self._positions if len(self._positions) else np.zeros((1, 3))
        minimum, maximum = corners.min(axis=0), corners.max(axis=0)
        center = (minimum + maximum) / 2
        spans = maximum - minimum
        longest = max(float(spans.max()), self.MINIMUM_SPAN_MM)
        # Each axis has its own scale and is drawn at least a fraction of the longest, so a flat
        # box still shows its layers apart. An axis without spread shows only its one value.
        self._aspect = np.maximum(spans, longest * self.MINIMUM_AXIS_FRACTION)
        half_ranges = np.where(spans > 0, spans * 0.55, self._aspect * 0.5)
        x_limits, y_limits, z_limits = np.column_stack((center - half_ranges, center + half_ranges))
        self._axes.set(xlim=x_limits, ylim=y_limits, zlim=z_limits)
        for axis, middle, span in zip(self._coordinate_axes, center, spans):
            axis.set_major_locator(MaxNLocator(nbins=5) if span > 0 else FixedLocator([middle]))
        self._zoom_factor = self.DEFAULT_ZOOM
        self._axes.set_box_aspect(self._aspect, zoom=self._zoom_factor)
        self._axes.view_init(elev=25, azim=-60)

    def _zoom(self, event: MouseEvent) -> None:
        factor = self.ZOOM_STEP if event.button == "up" else 1 / self.ZOOM_STEP
        self._zoom_factor = float(np.clip(self._zoom_factor * factor, *self.ZOOM_RANGE))
        self._axes.set_box_aspect(self._aspect, zoom=self._zoom_factor)
        self._canvas.draw_idle()
