"""GitHub-based application updates."""

import hashlib
import json
import shutil
import tomllib
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict
from urllib.request import Request, urlopen

from src.config import RELEASE_HTTP_USER_AGENT, RELEASE_REPOSITORY_NAME
from src.core.logging import logger
from src.core.paths import PROJECT_DIR, PYPROJECT_FILE_PATH
from src.core.tmp import get_tmp_file_path

# --------------------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------------------
GITHUB_LATEST_RELEASE_API_URL = (
    f"https://api.github.com/repos/{RELEASE_REPOSITORY_NAME}/releases/latest"
)

# --------------------------------------------------------------------------------------------------
# Data models
# --------------------------------------------------------------------------------------------------
class ReleaseEntry(TypedDict):
    """Release-history entry as written by the release script."""

    version: str
    created_at_utc: str  # ISO 8601 timestamp with UTC offset
    changes: list[str]

# --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class UpdateCheckResult:
    """Latest published release compared against the installed version."""

    current_version: str
    latest_version: str
    archive_sha256: str
    archive_url: str
    releases: list[ReleaseEntry]

    @property
    def is_update_available(self) -> bool:
        """Return whether the published release is newer than the installed version."""
        return parse_semantic_version(self.latest_version) > parse_semantic_version(self.current_version)

# --------------------------------------------------------------------------------------------------
# Versions
# --------------------------------------------------------------------------------------------------
def parse_semantic_version(version: str) -> tuple[int, int, int]:
    """Parse a three-part semantic version into a comparable tuple."""
    major, minor, bugfix = map(int, version.split("."))
    return major, minor, bugfix
# --------------------------------------------------------------------------------------------------
def get_current_version() -> str:
    """Return the version of the running application from pyproject.toml."""
    with PYPROJECT_FILE_PATH.open("rb") as pyproject_file:
        return tomllib.load(pyproject_file)["project"]["version"]

# --------------------------------------------------------------------------------------------------
# Application updates
# --------------------------------------------------------------------------------------------------
def check_for_updates() -> UpdateCheckResult:
    """Fetch the latest release metadata and resolve available update information."""
    logger.info("Checking for updates...")
    current_version = get_current_version()
    logger.info(f"Current version: {current_version}")
    release = _fetch_json(GITHUB_LATEST_RELEASE_API_URL, "application/vnd.github+json")
    asset_urls = {
        Path(asset["name"]).suffix: asset["browser_download_url"] for asset in release["assets"]
    }
    metadata = _fetch_json(asset_urls[".json"], "application/octet-stream")
    logger.info(f"Latest published version: {metadata['version']}")
    return UpdateCheckResult(
        current_version=current_version,
        latest_version=metadata["version"],
        archive_sha256=metadata["archive_sha256"],
        archive_url=asset_urls[".zip"],
        releases=metadata["releases"],
    )
# --------------------------------------------------------------------------------------------------
def install_update(check_result: UpdateCheckResult) -> None:
    """Download, verify, and extract the selected update into the project root."""
    logger.info(
        f"Installing release update: {check_result.current_version} -> "
        f"{check_result.latest_version}"
    )
    archive_file_path = get_tmp_file_path(check_result.archive_url.rsplit("/", 1)[-1])
    logger.info(f"Downloading release archive: {archive_file_path.name}")
    try:
        with (
            _open_url(check_result.archive_url, "application/octet-stream", timeout=120) as response,
            archive_file_path.open("wb") as output_file,
        ):
            shutil.copyfileobj(response, output_file)
    except OSError as exc:
        raise RuntimeError(f"Could not download release archive: {archive_file_path.name}") from exc
    with archive_file_path.open("rb") as archive_file:
        actual_sha256 = hashlib.file_digest(archive_file, "sha256").hexdigest()
    if actual_sha256 != check_result.archive_sha256:
        raise ValueError("Downloaded release archive failed SHA-256 verification.")
    _extract_archive(archive_file_path)
    logger.info(f"Installed release update: {check_result.latest_version}")

# --------------------------------------------------------------------------------------------------
# Internal helpers
# --------------------------------------------------------------------------------------------------
def _open_url(url: str, accept: str, timeout: float):
    request = Request(url, headers={"Accept": accept, "User-Agent": RELEASE_HTTP_USER_AGENT})
    return urlopen(request, timeout=timeout)
# --------------------------------------------------------------------------------------------------
def _fetch_json(url: str, accept: str) -> dict:
    try:
        with _open_url(url, accept, timeout=60) as response:
            return json.load(response)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not fetch release data from {url}") from exc
# --------------------------------------------------------------------------------------------------
def _extract_archive(archive_file_path: Path) -> None:
    """Extract an update archive into the project root, preserving file permissions."""
    logger.info(f"Extracting release archive: {archive_file_path} -> {PROJECT_DIR}")
    try:
        with zipfile.ZipFile(archive_file_path) as archive:
            for member in archive.infolist():
                # ZipFile.extract strips absolute paths and ".." components.
                target_path = Path(archive.extract(member, PROJECT_DIR))
                permissions = member.external_attr >> 16
                if permissions and not member.is_dir():
                    target_path.chmod(permissions)
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Invalid release archive: {archive_file_path}") from exc
