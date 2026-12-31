"""
novelWriter - Changelog Reader
==============================

Custom: 读随包的版本记录 `assets/text/changelog_zh.md`。

文件是一份手写的 Markdown，结构固定为「二级标题=版本、三级标题=分类、列表项=
条目」，所以不引第三方解析器，按行扫一遍即可。这份解析给两处用：

* 「版本说明」窗口里的本版摘要；
* 「历次更新」窗口，整份文件原样交给 Markdown 阅读器。

解析失败一律不抛异常。缺文件、编码坏掉、结构认不出，都只返回空列表，让界面
显示一句「没有找到」，不让一个记录文件挡住启动。
"""

from __future__ import annotations

import logging

from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

#: 标题里带这个字样的段落属于下一次发布，不显示给用户。
UNRELEASED = "未发布"

#: 版本号与日期之间的分隔符。文件里用的是长破折号，兼容短横。
_VER_SEPS = (" — ", " – ", " - ")

#: 分类标题前的三级标题前缀。
_H3 = "### "


@dataclass
class LogEntry:
    """一版的变化记录。"""

    version: str = ""
    date: str = ""
    intro: str = ""
    groups: list[tuple[str, list[str]]] = field(default_factory=list)

    @property
    def isUnreleased(self) -> bool:
        """Whether this entry belongs to a version not released yet."""
        return UNRELEASED in self.version

    @property
    def count(self) -> int:
        """Total number of bullet items in this entry."""
        return sum(len(items) for _, items in self.groups)


def readChangelog(path: Path) -> list[LogEntry]:
    """Parse the changelog file into a list of entries, newest first."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        logger.warning("Could not read the changelog '%s': %s", path, exc)
        return []

    entries: list[LogEntry] = []
    entry: LogEntry | None = None
    group: tuple[str, list[str]] | None = None

    for raw in text.splitlines():
        line = raw.rstrip()
        if not line:
            continue

        if line.startswith("## "):
            entry = _startEntry(line[3:].strip())
            group = None
            entries.append(entry)
            continue

        if entry is None:
            continue  # 文档标题与导言在第一个版本之前，不进摘要

        if line.startswith(_H3):
            name = line[len(_H3):].strip()
            group = (name, [])
            entry.groups.append(group)
            continue

        if line.startswith("- ") or line.startswith("  - "):
            item = line.strip()[2:].strip()
            if group is None:
                # 没有分类标题的列表项，归到一个无名组，不丢内容
                group = ("", [])
                entry.groups.append(group)
            group[1].append(item)
            continue

        if group is None and not line.startswith("#"):
            # 版本号下面、第一个分类之前的那段话，是这一版的导言
            entry.intro = (entry.intro + " " + line).strip() if entry.intro else line

    return entries


def _startEntry(heading: str) -> LogEntry:
    """Split a version heading into version and date."""
    for sep in _VER_SEPS:
        if sep in heading:
            version, date = heading.split(sep, 1)
            return LogEntry(version=version.strip(), date=date.strip())
    return LogEntry(version=heading)


def entryFor(entries: list[LogEntry], version: str) -> LogEntry | None:
    """Return the entry matching a running version, else the latest released.

    The lookup is exact on the version string first. A development build whose
    number is ahead of the file still gets something to show: the newest
    released entry, so the window is never blank.
    """
    released = [e for e in entries if not e.isUnreleased]
    for entry in released:
        if entry.version == version:
            return entry
    return released[0] if released else None
