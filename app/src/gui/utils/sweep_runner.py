"""Timed execution of sweep steps on the GUI thread."""

from enum import Enum

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

from src.core.gcode_controller import GCodeController, MovementMode
from src.core.logging import logger
from src.core.sweep import SweepPlan, SweepStep

# --------------------------------------------------------------------------------------------------
# States
# --------------------------------------------------------------------------------------------------
class SweepState(Enum):
    """Sweep run states, valued by the text shown to the user."""

    IDLE = "Idle"
    RUNNING = "Running"
    PAUSED = "Paused"
    FINISHED = "Finished"
    STOPPED = "Stopped"

    @property
    def is_active(self) -> bool:
        """Return whether a sweep is in progress, running or paused."""
        return self in (SweepState.RUNNING, SweepState.PAUSED)

# --------------------------------------------------------------------------------------------------
# Runner
# --------------------------------------------------------------------------------------------------
class SweepRunner(QObject):
    """Send each step's absolute movement, then wait the step's time before the next one.

    ``move`` returns once the command is written, so a single-shot GUI-thread timer is enough.
    Pausing and stopping only hold back the next movement; a movement already sent still finishes.
    """

    step_started = Signal(int)  # Index of the step whose movement was just sent
    state_changed = Signal(object)  # SweepState

    def __init__(self, gcode_controller: GCodeController, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._gcode_controller = gcode_controller
        self._steps: tuple[SweepStep, ...] = ()
        self._speed_mm_s = 0.0
        self._step_index = -1
        self._paused_remaining_ms = 0
        self._state = SweepState.IDLE
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._next_step)

    @property
    def state(self) -> SweepState:
        """Return the current run state."""
        return self._state

    @property
    def step_count(self) -> int:
        """Return the number of steps of the last sweep started."""
        return len(self._steps)

    @property
    def step_index(self) -> int:
        """Return the index of the step in progress, or -1 before the first one."""
        return self._step_index

    def remaining_time_s(self) -> float:
        """Return the estimated time left, including the rest of the current step."""
        later_steps = self._steps[self._step_index + 1 :]
        return self._current_step_remaining_ms() / 1000 + sum(step.wait_s for step in later_steps)

    def start(self, plan: SweepPlan) -> None:
        """Start a sweep from its first step."""
        if self._state.is_active:
            return
        self._steps = plan.steps
        self._speed_mm_s = plan.speed_mm_s
        self._step_index = -1
        logger.info(f"Sweep started: {len(plan.steps)} points at {plan.speed_mm_s:g} mm/s")
        self._set_state(SweepState.RUNNING)
        self._next_step()

    def reset(self) -> None:
        """Return to idle after a finished or stopped sweep, so no step counts as reached."""
        if self._state not in (SweepState.FINISHED, SweepState.STOPPED):
            return
        self._step_index = -1
        self._set_state(SweepState.IDLE)

    @Slot()
    def pause(self) -> None:
        """Hold back the next movement and keep the rest of the current wait."""
        if self._state is not SweepState.RUNNING:
            return
        self._paused_remaining_ms = self._current_step_remaining_ms()
        self._timer.stop()
        logger.info(f"Sweep paused at point {self._step_index + 1}")
        self._set_state(SweepState.PAUSED)

    @Slot()
    def resume(self) -> None:
        """Wait the rest of the paused step, then continue."""
        if self._state is not SweepState.PAUSED:
            return
        logger.info(f"Sweep resumed at point {self._step_index + 1}")
        self._timer.start(self._paused_remaining_ms)
        self._set_state(SweepState.RUNNING)

    @Slot()
    def stop(self) -> None:
        """Send no more movements."""
        if not self._state.is_active:
            return
        self._timer.stop()
        logger.info(f"Sweep stopped at point {self._step_index + 1}")
        self._set_state(SweepState.STOPPED)

    @Slot()
    def _next_step(self) -> None:
        self._step_index += 1
        if self._step_index >= len(self._steps):
            logger.info("Sweep finished")
            self._set_state(SweepState.FINISHED)
            return
        step = self._steps[self._step_index]
        try:
            self._gcode_controller.move(MovementMode.ABSOLUTE, *step.target, self._speed_mm_s)
        except Exception:
            logger.exception(f"Sweep stopped: point {self._step_index + 1} could not be sent")
            self._set_state(SweepState.STOPPED)
            return
        # Started first so the time left shown for the new step includes its own wait
        self._timer.start(round(step.wait_s * 1000))
        self.step_started.emit(self._step_index)

    def _current_step_remaining_ms(self) -> int:
        if self._state is SweepState.PAUSED:
            return self._paused_remaining_ms
        return max(self._timer.remainingTime(), 0)  # -1 once the timer is no longer running

    def _set_state(self, state: SweepState) -> None:
        self._state = state
        self.state_changed.emit(state)
