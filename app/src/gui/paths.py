"""Filesystem paths for graphical user interface assets."""

from pathlib import Path

# --------------------------------------------------------------------------------------------------
# Directories
# --------------------------------------------------------------------------------------------------
GUI_DIR: Path = Path(__file__).resolve().parent
ASSETS_DIR: Path = GUI_DIR / "assets"
HELP_DIR: Path = ASSETS_DIR / "help"
ICONS_DIR: Path = ASSETS_DIR / "icons"

# --------------------------------------------------------------------------------------------------
# Files
# --------------------------------------------------------------------------------------------------
ICON_FILE_PATH: Path = ASSETS_DIR / "icon.png"
HELP_INDEX_FILE_PATH: Path = HELP_DIR / "index.json"
HELP_BLACK_ICON_FILE_PATH: Path = ICONS_DIR / "help_black.svg"
HELP_WHITE_ICON_FILE_PATH: Path = ICONS_DIR / "help_white.svg"
