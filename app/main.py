"""Position Controller application entry point."""

import sys

from src.core.services import init_core
from src.gui.app import run_gui

# --------------------------------------------------------------------------------------------------
# Application
# --------------------------------------------------------------------------------------------------
def main() -> int:
    """Initialize the core services, then run the GUI on top of them."""
    services = init_core()
    try:
        return run_gui(services)
    finally:
        services.shutdown()

# --------------------------------------------------------------------------------------------------
# Entrypoint
# --------------------------------------------------------------------------------------------------
if __name__ == "__main__":
    sys.exit(main())
