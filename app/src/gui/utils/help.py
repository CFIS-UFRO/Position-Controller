"""Help-manual index loading and validation."""

import json
from dataclasses import dataclass, fields
from functools import lru_cache

from src.gui.paths import HELP_INDEX_FILE_PATH

# --------------------------------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class HelpManual:
    """Indexed help manual metadata."""

    id: str
    title: str
    file: str

# --------------------------------------------------------------------------------------------------
# Manual index
# --------------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def get_help_manuals() -> tuple[HelpManual, ...]:
    """Load and validate the configured help manuals."""
    data = json.loads(HELP_INDEX_FILE_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Help index must contain a list: {HELP_INDEX_FILE_PATH}")
    manuals = []
    for entry in data:
        if not isinstance(entry, dict):
            raise ValueError(f"Help index entries must contain objects: {HELP_INDEX_FILE_PATH}")
        values = {field.name: entry.get(field.name) for field in fields(HelpManual)}
        if not all(isinstance(value, str) and value for value in values.values()):
            raise ValueError(f"Help index entries require id, title, and file strings: {HELP_INDEX_FILE_PATH}")
        manuals.append(HelpManual(**values))
    return tuple(manuals)


def get_help_manual(manual_id: str) -> HelpManual:
    """Return the indexed help manual with the given identifier."""
    for manual in get_help_manuals():
        if manual.id == manual_id:
            return manual
    raise KeyError(f"Unknown help manual: {manual_id}")
