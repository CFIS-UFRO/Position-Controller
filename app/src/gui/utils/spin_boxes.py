"""Spin-box helpers shared by the movement and sweep controls."""

from PySide6.QtWidgets import QDoubleSpinBox, QWidget

# --------------------------------------------------------------------------------------------------
# Spin boxes
# --------------------------------------------------------------------------------------------------
def create_spin_box(
    parent: QWidget,
    minimum: float,
    maximum: float,
    value: float,
    suffix: str,
) -> QDoubleSpinBox:
    """Return a spin box with three decimals, unit steps and a unit suffix."""
    spin_box = QDoubleSpinBox(parent)
    spin_box.setRange(minimum, maximum)
    spin_box.setDecimals(3)
    spin_box.setSingleStep(1.0)
    spin_box.setSuffix(suffix)
    spin_box.setValue(value)
    return spin_box

# --------------------------------------------------------------------------------------------------
# Movement spin boxes
# --------------------------------------------------------------------------------------------------
# Limits shared by every movement form
COORDINATE_RANGE_MM = (-100_000.0, 100_000.0)
SPEED_RANGE_MM_S = (0.1, 1_000.0)
DEFAULT_SPEED_MM_S = 50.0
DISTANCE_RANGE_MM = (0.001, 100_000.0)
DEFAULT_DISTANCE_MM = 1.0


def create_coordinate_spin_box(parent: QWidget, value: float = 0.0) -> QDoubleSpinBox:
    """Return a spin box for a coordinate in millimetres."""
    return create_spin_box(parent, *COORDINATE_RANGE_MM, value, " mm")


def create_distance_spin_box(parent: QWidget) -> QDoubleSpinBox:
    """Return a spin box for a relative movement distance in millimetres."""
    return create_spin_box(parent, *DISTANCE_RANGE_MM, DEFAULT_DISTANCE_MM, " mm")


def create_speed_spin_box(parent: QWidget) -> QDoubleSpinBox:
    """Return a spin box for a movement speed in millimetres per second."""
    return create_spin_box(parent, *SPEED_RANGE_MM_S, DEFAULT_SPEED_MM_S, " mm/s")
