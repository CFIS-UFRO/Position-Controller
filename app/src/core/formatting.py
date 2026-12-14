"""Text formatting of durations, lengths and positions shown to the user."""

import math

from src.core.sweep import Point

# --------------------------------------------------------------------------------------------------
# Durations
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

# --------------------------------------------------------------------------------------------------
# Lengths and positions
# --------------------------------------------------------------------------------------------------
def format_millimetres(value: float) -> str:
    """Format a length with up to three decimals and no trailing zeros, such as 12.5."""
    return f"{value:.3f}".rstrip("0").rstrip(".")


def format_axis_position(point: Point) -> str:
    """Format a point as X 50  Y 0  Z 2.5 mm."""
    x, y, z = (format_millimetres(value) for value in point)
    return f"X {x}  Y {y}  Z {z} mm"
