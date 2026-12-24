"""
SPADE release download and caching.

Downloads versioned SPADE datasets from GitHub Releases.
"""

import hashlib
import json
import shutil
import tempfile
import urllib.request
import zipfile

from pathlib import Path

from qgis.PyQt.QtCore import QStandardPaths


REPOSITORY = "remi-daigle/SPADE_data"
VERSION = "v0.2.0"

ASSET_NAME = f"SPADE_data_{VERSION}.zip"

RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/tags/{VERSION}"

REQUIRED_FILES = {
    "spade_ecoregions.gpkg",
    "spade_similarity_components.parquet",
    "spade_environment.parquet",
    "spade_similarity_equal.parquet",
    "spade_ecoregion_countries.parquet",
}


def get_cache_directory():
    """Return the SPADE application cache directory."""

    base = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppLocalDataLocation
    )

    return Path(base) / "SPADE" / VERSION


def get_release_asset():
    """Retrieve the published SPADE release asset metadata."""

    request = urllib.request.Request(
        RELEASE_API,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "SPADE-QGIS"},
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        release = json.load(response)

    for asset in release.get("assets", []):
        if asset["name"] == ASSET_NAME:
            return asset

    raise RuntimeError(f"Could not find {ASSET_NAME} in GitHub release.")


def download_spade_data():
    """Download, verify and cache SPADE data."""

    destination = get_cache_directory()

    # Reuse a complete existing cache.
    if all((destination / name).is_file() for name in REQUIRED_FILES):
        return destination

    asset = get_release_asset()

    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=destination.parent) as temp_dir:
        temp_dir = Path(temp_dir)
        archive = temp_dir / ASSET_NAME
        extracted = temp_dir / "extracted"
        extracted.mkdir()

        request = urllib.request.Request(
            asset["browser_download_url"], headers={"User-Agent": "SPADE-QGIS"}
        )

        # Stream the download to disk.
        with (
            urllib.request.urlopen(request, timeout=120) as response,
            open(archive, "wb") as output,
        ):
            shutil.copyfileobj(response, output)

        # Verify file size.
        if archive.stat().st_size != asset["size"]:
            raise RuntimeError("Downloaded archive size does not match GitHub.")

        # Verify SHA-256 when provided.
        digest = asset.get("digest")

        if digest and digest.startswith("sha256:"):
            sha256 = hashlib.sha256()

            with open(archive, "rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    sha256.update(chunk)

            if sha256.hexdigest() != digest.split(":", 1)[1]:
                raise RuntimeError("Downloaded archive failed SHA-256 verification.")

        # Validate archive contents before extraction.
        with zipfile.ZipFile(archive) as zf:
            members = zf.infolist()

            names = [member.filename for member in members]

            if set(names) != REQUIRED_FILES:
                raise RuntimeError("Unexpected SPADE archive contents: " + str(names))

            if any(
                member.is_dir() or member.filename != Path(member.filename).name
                for member in members
            ):
                raise RuntimeError("Unsafe archive structure.")

            zf.extractall(extracted)

        # Validate extracted files.
        for name in REQUIRED_FILES:
            path = extracted / name

            if not path.is_file() or path.stat().st_size == 0:
                raise RuntimeError(f"Missing or empty SPADE product: {name}")

        # Replace an incomplete cache only after validation.
        if destination.exists():
            shutil.rmtree(destination)

        extracted.rename(destination)

    return destination
