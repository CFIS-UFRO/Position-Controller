"""Interactive release publisher used by the platform launchers."""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from src.config import APP_NAME, APP_SLUG, RELEASE_REPOSITORY_NAME
from src.core.logging import init_logging, logger
from src.core.paths import (
    PROJECT_DIR,
    PYPROJECT_FILE_PATH,
    RELEASES_FILE_PATH,
    UV_LOCK_FILE_PATH,
)
from src.core.releases import ReleaseEntry, get_current_version, parse_semantic_version
from src.core.tmp import get_tmp_file_path

# --------------------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------------------
UPDATE_TYPE_ALIASES = {
    "1": "major",
    "2": "minor",
    "3": "bugfix",
}
RELEASE_FILE_PATHS = [PYPROJECT_FILE_PATH, UV_LOCK_FILE_PATH, RELEASES_FILE_PATH]
# Hidden files and directories at any depth are left out of the release archive.
ARCHIVE_EXCLUDED_PATHSPECS = [":(exclude,glob)**/.*", ":(exclude,glob)**/.*/**"]
PYPROJECT_VERSION_RE = re.compile(
    r'(?m)^(?P<prefix>version\s*=\s*")(?P<version>\d+\.\d+\.\d+)(?P<suffix>"\s*)$'
)
UV_LOCK_PROJECT_VERSION_RE = re.compile(
    r'(?ms)^(?P<prefix>\[\[package\]\]\nname\s*=\s*"position-controller"\nversion\s*=\s*")'
    r'(?P<version>\d+\.\d+\.\d+)'
    r'(?P<suffix>"\s*)$'
)

# --------------------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------------------
def main() -> int:
    """Run the interactive release workflow."""
    init_logging()
    logger.info("Starting release process...")
    validate_release_requirements()
    validate_clean_worktree()
    validate_github_authentication()
    validate_release_repository()
    update_type = ask_update_type()
    release_changes = ask_release_changes()
    previous_version, new_version = update_project_version(update_type)
    logger.info(f"Updated project version: {previous_version} -> {new_version}")
    releases = append_release_entry(new_version, release_changes)
    commit_release_changes(previous_version, new_version)
    release_file_stem = f"{APP_SLUG}_{new_version}"
    archive_file_path = get_tmp_file_path(f"{release_file_stem}.zip")
    metadata_file_path = get_tmp_file_path(f"{release_file_stem}.json")
    create_release_archive(archive_file_path)
    with archive_file_path.open("rb") as archive_file:
        archive_sha256 = hashlib.file_digest(archive_file, "sha256").hexdigest()
    write_release_metadata(metadata_file_path, new_version, archive_sha256, releases)
    logger.info(f"Created release archive: {archive_file_path}")
    logger.info(f"Created release metadata: {metadata_file_path}")
    run_command(["git", "push"])
    create_github_release(new_version, [archive_file_path, metadata_file_path])
    logger.info(f"Release {new_version} completed")
    return 0
# --------------------------------------------------------------------------------------------------
def validate_release_requirements() -> None:
    """Require the Git and authenticated GitHub command-line tools."""
    missing_commands = [command for command in ("git", "gh") if shutil.which(command) is None]
    if missing_commands:
        raise RuntimeError(f"Missing required command(s): {', '.join(missing_commands)}")
# --------------------------------------------------------------------------------------------------
def validate_clean_worktree() -> None:
    """Prevent the release commit from including unrelated working-tree changes."""
    if run_command(["git", "status", "--porcelain"], capture=True).strip():
        raise RuntimeError("Commit or discard all working-tree changes before creating a release.")
# --------------------------------------------------------------------------------------------------
def validate_github_authentication() -> None:
    """Ensure the GitHub CLI has an authenticated account."""
    logger.info("Checking GitHub CLI authentication...")
    if subprocess.run(["gh", "auth", "status"], check=False).returncode == 0:
        return
    logger.info("GitHub CLI is not authenticated. Starting interactive login...")
    run_command(["gh", "auth", "login"])
    run_command(["gh", "auth", "status"])
# --------------------------------------------------------------------------------------------------
def validate_release_repository() -> None:
    """Require the configured GitHub release repository to exist and be accessible."""
    result = subprocess.run(
        ["gh", "repo", "view", RELEASE_REPOSITORY_NAME],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Release repository {RELEASE_REPOSITORY_NAME} is unavailable. "
            "Create it or update src/config.py before publishing."
        )
# --------------------------------------------------------------------------------------------------
def ask_update_type() -> str:
    """Ask which semantic-version component should be incremented."""
    while True:
        answer = ask_console_input("Update type [1 major, 2 minor, 3 bugfix]: ").strip().lower()
        update_type = UPDATE_TYPE_ALIASES.get(answer)
        if update_type is not None:
            return update_type
        print("Please choose 1 for major, 2 for minor, or 3 for bugfix.")
# --------------------------------------------------------------------------------------------------
def ask_release_changes() -> list[str]:
    """Collect one or more human-readable release notes."""
    print("Release description. Enter one change per line and use an empty line to finish.")
    print("Start a line with [c] to mark it as a code-only change.")
    changes = []
    while True:
        change = normalize_release_change(input())
        if change:
            changes.append(change)
            continue
        if changes:
            return changes
        print("Add at least one release change.")
# --------------------------------------------------------------------------------------------------
def ask_console_input(prompt: str) -> str:
    """Display a prompt through the original terminal stream."""
    print(prompt, end="", flush=True, file=sys.__stdout__)
    return input()
# --------------------------------------------------------------------------------------------------
def normalize_release_change(change: str) -> str:
    """Remove common pasted list prefixes from a release note."""
    normalized_change = change.strip()
    for prefix in ("- ", "* ", "• "):
        if normalized_change.startswith(prefix):
            return normalized_change[len(prefix):].strip()
    return normalized_change

# --------------------------------------------------------------------------------------------------
# Versioning
# --------------------------------------------------------------------------------------------------
def increment_version(version: str, update_type: str) -> str:
    """Increment a semantic version using major, minor, or bugfix update types."""
    major, minor, bugfix = parse_semantic_version(version)
    if update_type == "major":
        return f"{major + 1}.0.0"
    if update_type == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{bugfix + 1}"
# --------------------------------------------------------------------------------------------------
def update_project_version(update_type: str) -> tuple[str, str]:
    """Increment the project version in pyproject.toml and uv.lock and return (previous, new)."""
    previous_version = get_current_version()
    new_version = increment_version(previous_version, update_type)
    updated_files = []
    for file_path, version_re in (
        (PYPROJECT_FILE_PATH, PYPROJECT_VERSION_RE),
        (UV_LOCK_FILE_PATH, UV_LOCK_PROJECT_VERSION_RE),
    ):
        content, count = version_re.subn(
            rf"\g<prefix>{new_version}\g<suffix>",
            file_path.read_text(encoding="utf-8"),
            count=1,
        )
        if count == 0:
            raise ValueError(f"Could not find the project version in {file_path}.")
        updated_files.append((file_path, content))
    # Write only after both files were updated in memory so they never diverge.
    for file_path, content in updated_files:
        file_path.write_text(content, encoding="utf-8")
    return previous_version, new_version
# --------------------------------------------------------------------------------------------------
def append_release_entry(version: str, changes: list[str]) -> list[ReleaseEntry]:
    """Append a release entry to the release-history file and return all entries."""
    releases: list[ReleaseEntry] = []
    if RELEASES_FILE_PATH.exists():
        releases = json.loads(RELEASES_FILE_PATH.read_text(encoding="utf-8"))["releases"]
    releases.append(
        {
            "version": version,
            "created_at_utc": datetime.now(UTC).isoformat(),
            "changes": changes,
        }
    )
    RELEASES_FILE_PATH.write_text(json.dumps({"releases": releases}, indent=2) + "\n", encoding="utf-8")
    return releases

# --------------------------------------------------------------------------------------------------
# Release files
# --------------------------------------------------------------------------------------------------
def create_release_archive(archive_file_path: Path) -> None:
    """Create a maximum-compression zip archive of the committed project files."""
    run_command(
        [
            "git",
            "archive",
            "--format=zip",
            "-9",
            "-o",
            str(archive_file_path),
            "HEAD",
            "--",
            ".",
            *ARCHIVE_EXCLUDED_PATHSPECS,
        ]
    )
# --------------------------------------------------------------------------------------------------
def write_release_metadata(
    metadata_file_path: Path,
    version: str,
    archive_sha256: str,
    releases: list[ReleaseEntry],
) -> None:
    """Write the updater metadata JSON published alongside the archive."""
    metadata = {
        "version": version,
        "archive_sha256": archive_sha256,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "releases": releases,
    }
    metadata_file_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8", newline="\n")

# --------------------------------------------------------------------------------------------------
# GitHub release
# --------------------------------------------------------------------------------------------------
def create_github_release(version: str, asset_file_paths: list[Path]) -> None:
    """Publish the archive and metadata as a GitHub release tagged on the release commit."""
    run_command(
        [
            "gh",
            "release",
            "create",
            f"v{version}",
            *[str(path) for path in asset_file_paths],
            "--repo",
            RELEASE_REPOSITORY_NAME,
            "--target",
            run_command(["git", "rev-parse", "HEAD"], capture=True).strip(),
            "--title",
            f"{APP_NAME} {version}",
            "--notes",
            f"Application update for {APP_NAME} {version}.",
        ]
    )

# --------------------------------------------------------------------------------------------------
# Source repository update
# --------------------------------------------------------------------------------------------------
def commit_release_changes(previous_version: str, new_version: str) -> None:
    """Commit the version and release-history changes."""
    run_command(["git", "add", "--", *[str(path) for path in RELEASE_FILE_PATHS]])
    run_command(["git", "commit", "-m", f"Upgrade version from {previous_version} to {new_version}"])
# --------------------------------------------------------------------------------------------------
def run_command(command: list[str], capture: bool = False) -> str:
    """Run a command in the project directory, fail on non-zero exit, and return captured stdout."""
    logger.info(f"Running command: {' '.join(command)}")
    result = subprocess.run(command, cwd=PROJECT_DIR, check=True, capture_output=capture, text=True)
    return result.stdout or ""

# --------------------------------------------------------------------------------------------------
# Entrypoint
# --------------------------------------------------------------------------------------------------
if __name__ == "__main__":
    sys.exit(main())
