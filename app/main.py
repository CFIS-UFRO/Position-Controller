"""Position Controller application entry point."""

import sys

from src.core.main import init_core
from src.gui.main import run_gui

# --------------------------------------------------------------------------------------------------
# Application
# --------------------------------------------------------------------------------------------------
def main() -> int:
    """Initialize the core, then run the GUI on top of it."""
    core = init_core()
    try:
        return run_gui(core)
    finally:
        core.shutdown()

# --------------------------------------------------------------------------------------------------
# Entrypoint
# --------------------------------------------------------------------------------------------------
if __name__ == "__main__":
    sys.exit(main())
