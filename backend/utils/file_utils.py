"""
NightGuard AI — File and directory utilities.

Helpers for directory bootstrapping, file listing, human-readable sizes,
old-file cleanup, and storage statistics.
"""

import os
import time
from datetime import datetime
from typing import Optional


# ------------------------------------------------------------------
# Directory bootstrapping
# ------------------------------------------------------------------

def ensure_directories() -> None:
    """Create the standard NightGuard data directories if they do not exist."""
    dirs = [
        os.path.join("data", "alerts"),
        os.path.join("data", "processed"),
        os.path.join("data", "uploads"),
    ]
    for d in dirs:
        os.makedirs(d, exist_ok=True)


# ------------------------------------------------------------------
# File listing
# ------------------------------------------------------------------

def list_files(
    directory: str,
    extensions: Optional[list[str]] = None,
) -> list[dict]:
    """Return metadata dicts for every file in *directory*.

    Parameters
    ----------
    directory:
        Path to the directory to scan.
    extensions:
        Optional whitelist of extensions (e.g. ``[".jpg", ".png"]``).
        Matching is case-insensitive.  When *None*, all files are returned.

    Returns
    -------
    list[dict]
        Each dict contains ``name``, ``path``, ``size`` (bytes),
        ``modified`` (ISO-8601), and ``extension``.
    """
    if not os.path.isdir(directory):
        return []

    # Normalise extensions for case-insensitive matching
    if extensions is not None:
        extensions = [ext.lower() for ext in extensions]

    result: list[dict] = []
    for name in os.listdir(directory):
        filepath = os.path.join(directory, name)
        if not os.path.isfile(filepath):
            continue

        ext = os.path.splitext(name)[1].lower()
        if extensions is not None and ext not in extensions:
            continue

        stat = os.stat(filepath)
        result.append(
            {
                "name": name,
                "path": filepath,
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(
                    stat.st_mtime
                ).isoformat(),
                "extension": ext,
            }
        )

    return result


# ------------------------------------------------------------------
# Human-readable file sizes
# ------------------------------------------------------------------

def get_file_size_str(size_bytes: int) -> str:
    """Convert *size_bytes* into a human-readable string.

    Examples: ``"0 B"``, ``"1.5 KB"``, ``"23.4 MB"``, ``"1.1 GB"``.
    """
    if size_bytes < 0:
        size_bytes = 0

    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{size_bytes} B"
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0

    # Fallback (should never reach here)
    return f"{size_bytes:.1f} TB"


# ------------------------------------------------------------------
# Old-file cleanup
# ------------------------------------------------------------------

def clean_old_files(directory: str, max_age_days: int = 30) -> int:
    """Delete files in *directory* older than *max_age_days*.

    Returns the number of files removed.
    """
    if not os.path.isdir(directory):
        return 0

    cutoff = time.time() - (max_age_days * 86_400)
    removed = 0

    for name in os.listdir(directory):
        filepath = os.path.join(directory, name)
        if not os.path.isfile(filepath):
            continue
        try:
            if os.path.getmtime(filepath) < cutoff:
                os.remove(filepath)
                removed += 1
        except OSError:
            pass

    return removed


# ------------------------------------------------------------------
# Data-directory statistics
# ------------------------------------------------------------------

def get_data_dir_stats() -> dict:
    """Return per-directory file count and total size for the data tree.

    Returns a dict keyed by directory name with ``file_count``,
    ``total_size`` (bytes), and ``total_size_str`` (human-readable).
    """
    dirs = {
        "alerts": os.path.join("data", "alerts"),
        "processed": os.path.join("data", "processed"),
        "uploads": os.path.join("data", "uploads"),
    }

    stats: dict = {}
    for label, dirpath in dirs.items():
        if not os.path.isdir(dirpath):
            stats[label] = {
                "file_count": 0,
                "total_size": 0,
                "total_size_str": get_file_size_str(0),
            }
            continue

        file_count = 0
        total_size = 0
        for name in os.listdir(dirpath):
            filepath = os.path.join(dirpath, name)
            if os.path.isfile(filepath):
                file_count += 1
                total_size += os.path.getsize(filepath)

        stats[label] = {
            "file_count": file_count,
            "total_size": total_size,
            "total_size_str": get_file_size_str(total_size),
        }

    return stats
