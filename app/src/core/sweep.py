"""Sweep grids and their plans: points in serpentine order, each with a time to stay on it."""

import math
from dataclasses import dataclass
from functools import cached_property

type Point = tuple[float, float, float]

# Highest number of points a sweep may have
MAX_SWEEP_POINTS = 100_000

# --------------------------------------------------------------------------------------------------
# Grid
# --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class SweepGrid:
    """Box between two corners with a number of evenly spaced points per axis.

    An axis with one point stays fixed at its start coordinate, so the same grid describes a single
    point, a line, a plane or a box.
    """

    start: Point
    end: Point
    counts: tuple[int, int, int]

    def validate(self) -> None:
        """Raise ``ValueError`` when the grid cannot be swept."""
        if not all(math.isfinite(value) for value in (*self.start, *self.end)):
            raise ValueError("Sweep coordinates must be finite numbers.")
        if any(count < 1 for count in self.counts):
            raise ValueError("Every axis needs at least one point.")
        point_count = math.prod(self.counts)
        if point_count > MAX_SWEEP_POINTS:
            raise ValueError(
                f"{point_count:,} points. A sweep can have at most {MAX_SWEEP_POINTS:,}."
            )

    @cached_property
    def points(self) -> tuple[Point, ...]:
        """Return the grid points in serpentine order, worked out on first use.

        X changes fastest, then Y, then Z. X reverses on every row and Y on every plane, so each
        point is next to the previous one and the sweep never jumps back across the box.
        """
        self.validate()
        x_values, y_values, z_values = (
            self._axis_values(start, end, count)
            for start, end, count in zip(self.start, self.end, self.counts)
        )
        points: list[Point] = []
        for z in z_values:
            for y in y_values:
                points.extend((x, y, z) for x in x_values)
                x_values.reverse()
            y_values.reverse()
        return tuple(points)

    @staticmethod
    def _axis_values(start: float, end: float, count: int) -> list[float]:
        # One point stays at the start; max() only avoids dividing by zero in that case
        return [start + (end - start) * index / max(count - 1, 1) for index in range(count)]

# --------------------------------------------------------------------------------------------------
# Steps
# --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class SweepStep:
    """Describe one planned sweep step: its target point and how long the sweep stays on it,
    the estimated travel time plus the extra wait."""

    target: Point
    travel_s: float
    extra_wait_s: float
    travel_from_origin: bool  # Start position unknown, so travel is counted from 0

    @property
    def wait_s(self) -> float:
        """Return the whole time spent on this step."""
        return self.travel_s + self.extra_wait_s

# --------------------------------------------------------------------------------------------------
# Plan
# --------------------------------------------------------------------------------------------------
class SweepPlan:
    """Plan one step per grid point, with travel estimated as straight-line distance over speed.

    ``start_position`` is where the device is before the first move. When it is unknown, the first
    travel time is estimated from the origin.
    """

    def __init__(
        self,
        grid: SweepGrid,
        speed_mm_s: float,
        extra_wait_s: float,
        start_position: Point | None,
    ) -> None:
        if not (math.isfinite(speed_mm_s) and speed_mm_s > 0):
            raise ValueError("Sweep speed must be a positive number.")
        if not (math.isfinite(extra_wait_s) and extra_wait_s >= 0):
            raise ValueError("Extra wait must be zero or a positive number.")
        points = grid.points
        previous_points = [start_position or (0.0, 0.0, 0.0), *points[:-1]]
        self.speed_mm_s = speed_mm_s
        self.steps = tuple(
            SweepStep(
                target=point,
                travel_s=math.dist(previous, point) / speed_mm_s,
                extra_wait_s=extra_wait_s,
                travel_from_origin=index == 0 and start_position is None,
            )
            for index, (previous, point) in enumerate(zip(previous_points, points))
        )

    @property
    def total_s(self) -> float:
        """Return the estimated time of the whole sweep."""
        return sum(step.wait_s for step in self.steps)

    @property
    def moving_s(self) -> float:
        """Return the estimated time spent travelling between points."""
        return sum(step.travel_s for step in self.steps)

    @property
    def waiting_s(self) -> float:
        """Return the time spent in extra waits on the points."""
        return sum(step.extra_wait_s for step in self.steps)
