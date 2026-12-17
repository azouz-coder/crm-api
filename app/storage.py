"""Where uploaded files live on disk.

Everything is stored under one folder, STORAGE_DIR, so a single persistent
volume (for example a Railway Volume) keeps all uploads between deploys.

The database stores a path relative to STORAGE_DIR (for example
"uploads/<uuid>.jpg"), never an absolute path, so the volume can be moved
or mounted somewhere else without breaking old records.
"""

import os
import uuid

from app.logger import logger


UPLOADS_SUBDIR = "uploads"
DEFAULT_STORAGE_DIR = "storage"


def storage_dir() -> str:
    """The absolute STORAGE_DIR. Read on every call so tests can change it."""
    return os.path.abspath(os.getenv("STORAGE_DIR", DEFAULT_STORAGE_DIR))


def ensure_storage_dirs() -> None:
    os.makedirs(os.path.join(storage_dir(), UPLOADS_SUBDIR), exist_ok=True)

    if not os.getenv("STORAGE_DIR"):
        logger.warning(
            "STORAGE_DIR is not set, so uploads go to %s. "
            "On a host with a temporary filesystem (such as Railway "
            "without a Volume) these files are lost on every deploy.",
            storage_dir(),
        )


def new_upload_path(extension: str) -> tuple[str, str]:
    """Return (relative_path, absolute_path) for a new uploaded file."""
    relative = f"{UPLOADS_SUBDIR}/{uuid.uuid4()}{extension}"

    return relative, resolve_storage_path(relative)


def resolve_storage_path(relative_path: str) -> str:
    """Turn a stored relative path into an absolute path inside STORAGE_DIR.

    Raises ValueError if the path would point outside STORAGE_DIR.
    """
    base = storage_dir()
    full = os.path.abspath(
        os.path.join(base, *relative_path.replace("\\", "/").split("/"))
    )

    if os.path.commonpath([base, full]) != base:
        raise ValueError("Path is outside the storage directory")

    return full


def remove_stored_file(relative_path: str | None) -> None:
    """Delete a stored file. A missing file or a bad path is only logged."""
    if not relative_path:
        return

    try:
        full = resolve_storage_path(relative_path)

        if os.path.isfile(full):
            os.remove(full)
    except (OSError, ValueError):
        logger.exception("Could not delete a stored file")
