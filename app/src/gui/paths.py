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

# --------------------------------------------------------------------------------------------------
# Getters
# --------------------------------------------------------------------------------------------------
def get_gui_dir_path() -> Path:
    """Return the graphical user interface source directory."""
    return GUI_DIR
# --------------------------------------------------------------------------------------------------
def get_assets_dir_path() -> Path:
    """Return the assets directory."""
    return ASSETS_DIR
# --------------------------------------------------------------------------------------------------
def get_help_dir_path() -> Path:
    """Return the help assets directory."""
    return HELP_DIR
# --------------------------------------------------------------------------------------------------
def get_help_index_file_path() -> Path:
    """Return the help manual index path."""
    return HELP_INDEX_FILE_PATH
# --------------------------------------------------------------------------------------------------
def get_help_icon_file_path(is_dark_mode: bool = False) -> Path:
    """Return the help icon path for the current color theme."""
    return HELP_WHITE_ICON_FILE_PATH if is_dark_mode else HELP_BLACK_ICON_FILE_PATH
# --------------------------------------------------------------------------------------------------
def get_icon_file_path() -> Path:
    """Return the optional application icon path."""
    return ICON_FILE_PATH
