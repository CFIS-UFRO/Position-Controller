"""Top-level window helpers."""

import sys

from PySide6.QtWidgets import QWidget

# --------------------------------------------------------------------------------------------------
# Window activation
# --------------------------------------------------------------------------------------------------
def bring_to_front(window: QWidget) -> None:
    """Show, restore, raise, and activate a top-level window."""
    if window.isMinimized():
        window.showNormal()
    else:
        window.show()
    window.raise_()
    if sys.platform != "darwin":
        window.activateWindow()
