"""Release-notes HTML rendering for the update dialog."""

import html
from datetime import datetime

from src.core.releases import ReleaseEntry

# --------------------------------------------------------------------------------------------------
# Release notes
# --------------------------------------------------------------------------------------------------
def format_release_entries_html(releases: list[ReleaseEntry]) -> str:
    """Format release entries as HTML, newest first."""
    parts = []
    for release in reversed(releases):
        created_at = datetime.fromisoformat(release["created_at_utc"]).astimezone()
        parts.append(f"<h2>Version {html.escape(release['version'])}</h2>")
        parts.append(f"<p><code>{created_at:%Y-%m-%d %H:%M:%S %Z}</code></p>")
        parts.append("<ul>")
        parts.extend(f"<li>{html.escape(change)}</li>" for change in release["changes"])
        parts.append("</ul>")
    return "\n".join(parts)
