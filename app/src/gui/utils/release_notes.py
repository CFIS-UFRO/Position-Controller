"""Release-notes HTML rendering for the update dialog."""

import html
from datetime import datetime

from src.core.releases import ReleaseEntry

# --------------------------------------------------------------------------------------------------
# Release notes
# --------------------------------------------------------------------------------------------------
def format_release_entries_html(releases: list[ReleaseEntry]) -> str:
    """Format release entries as HTML, newest first, with code-only changes in their own list."""
    parts = []
    for release in reversed(releases):
        created_at = datetime.fromisoformat(release["created_at_utc"]).astimezone()
        parts.append(f"<h2>Version {html.escape(release['version'])}</h2>")
        parts.append(f"<p><code>{created_at:%Y-%m-%d %H:%M:%S %Z}</code></p>")
        user_changes, code_changes = split_release_changes(release["changes"])
        if user_changes:
            parts.append(format_change_list_html(user_changes))
        if code_changes:
            parts.append("<h3>Code changes</h3>")
            parts.append(format_change_list_html(code_changes))
    return "\n".join(parts)
# --------------------------------------------------------------------------------------------------
def split_release_changes(changes: list[str]) -> tuple[list[str], list[str]]:
    """Split changes into user-facing ones and code-only ones marked with [c]."""
    user_changes = []
    code_changes = []
    for change in changes:
        if change.startswith("[c]"):
            code_changes.append(change.removeprefix("[c]").strip())
        else:
            user_changes.append(change)
    return user_changes, code_changes
# --------------------------------------------------------------------------------------------------
def format_change_list_html(changes: list[str]) -> str:
    """Format changes as an HTML bulleted list."""
    items = "".join(f"<li>{html.escape(change)}</li>" for change in changes)
    return f"<ul>{items}</ul>"
