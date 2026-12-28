"""
novelWriter - Config Folder Migration
=====================================

Custom (3.1-09): the build used to put its prefs and data in
``%LOCALAPPDATA%\\novelwriter-dev`` and ``%APPDATA%\\novelwriter-dev`` — a
name picked back when the aim was only to stay clear of the stock novelWriter
install. The product is called 云桴写作 now, so the folders are called
``yunfuxiezuo`` too, and whatever the old ones hold is carried over once.

The old folders are **never deleted**, and on a name clash the old copy wins:
the new folder may already hold half-finished files from a trial run, while
the old one holds the settings the author has actually been using.

This module must not import anything from novelWriter at module level — it
runs during startup, before the config is initialised, and before a logger
file exists.
"""

from __future__ import annotations

import logging
import shutil

from datetime import datetime

from pathlib import Path

__all__ = ["migrateOldDirs"]

logger = logging.getLogger(__name__)

# Folder name used by this build before 3.1-09
OLD_DIR_NAME = "novelwriter-dev"

# Items to carry over from the prefs folder (%LOCALAPPDATA%)
CONF_ITEMS = ("novelwriter.toml",)

# Items to carry over from the data folder (%APPDATA%)
DATA_ITEMS = ("theme_order.json", "recentProjects.json", "themes", "cache", "icons")

# The prefs file that tells whether a folder has been used at all
CONF_FILE = "novelwriter.toml"

# Our own marker: written into the new prefs folder after a migration, so it is
# not run twice. A plain "does the new folder have novelwriter.toml" test is not
# enough: the new folders may already hold a file written by a trial run, and
# then the author's real settings would never be carried over.
MARKER_FILE = ".migrated-from-novelwriter-dev"


def migrateOldDirs(confPath: Path, dataPath: Path) -> list[str]:
    """Copy prefs and data from the old folders into the new ones.

    Returns the list of items copied. Any error is swallowed and logged: a
    failure here must never stop the program from starting.
    """
    copied: list[str] = []
    if (confPath / MARKER_FILE).is_file():
        return copied  # Already carried over once, leave the new folders alone

    oldConf = confPath.parent / OLD_DIR_NAME
    oldData = dataPath.parent / OLD_DIR_NAME
    if not (oldConf / CONF_FILE).is_file():
        return copied  # Nothing to carry over

    try:
        confPath.mkdir(parents=True, exist_ok=True)
        dataPath.mkdir(parents=True, exist_ok=True)
        _copyItems(oldConf, confPath, CONF_ITEMS, copied)
        _copyItems(oldData, dataPath, DATA_ITEMS, copied)
        (confPath / MARKER_FILE).write_text(
            f"Copied from {OLD_DIR_NAME} on {datetime.now():%Y-%m-%d %H:%M:%S}\n",
            encoding="utf-8",
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Config folder migration failed: %s", exc)
        return copied

    if copied:
        logger.info("Config folders migrated from '%s': %s", OLD_DIR_NAME, ", ".join(copied))
    return copied


def _copyItems(srcRoot: Path, dstRoot: Path, items: tuple[str, ...], copied: list[str]) -> None:
    """Copy the listed items, folders included, old copy overwriting."""
    for name in items:
        src = srcRoot / name
        dst = dstRoot / name
        if not src.exists():
            continue
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
            copied.append(f"{name}/")
        else:
            shutil.copy2(src, dst)
            copied.append(name)
