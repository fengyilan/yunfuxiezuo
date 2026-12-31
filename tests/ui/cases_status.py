# -*- coding: utf-8 -*-
"""状态列与默认四档用例（134 C-004 与 132 的四档改名）。

C-004 两半：
1. 没设状态的行，右侧状态两字是空的，不能凭空写个默认档；
2. 字数按字符计（分组行写「N 字 / N 万字」，不是「N 词」）。

S-4 是 132 派的四档改名验收：默认表必须是 大纲 / 初稿 / 编辑 / 完稿，
配色 faded / blue / yellow / green，形状 STAR / TRIANGLE / CIRCLE_T / SQUARE。
"""
from __future__ import annotations

from novelwriter.core.status import ItemStatus
from novelwriter.gui.projrow import STATUS_NONE, ProjectRowDelegate

from .cases_tree import _chapterIndex, _groupIndex


def _paint(ctx, index) -> None:
    ctx.tree.scrollTo(index)
    ctx.tree.viewport().update()
    ctx.pump(10)


def _tailOf(ctx, index) -> str:
    node = ctx.tree.model().node(index)
    text = ProjectRowDelegate.lastStatusText.get(node.item.itemName)
    if text is None:
        raise AssertionError(f"这一行没画出来：{node.item.itemName}")
    return text


def case_status_column_empty(ctx) -> None:
    """C-004：未设状态的行状态列为空；分组行按字符计字数。"""
    model = ctx.tree.model()
    root = model.index(-1, -1)

    # 测试工程里每章都设过状态，所以挑第一行临时摘掉状态再画一次；
    # 不改工程文件（用例进程结束即丢），画完立刻还回去。
    target = None
    for row in range(model.rowCount(root)):
        parent = model.index(row, 0)
        for sub in range(model.rowCount(parent)):
            index = model.index(sub, 0, parent)
            if ctx.tree._rowDelegate.kindOf(index) == "chapter":  # noqa: SLF001
                target = index
                break
        if target is not None:
            break
    if target is None:
        raise AssertionError("测试工程里没有章节行")

    node = model.node(target)
    oldStatus = node.item._status  # noqa: SLF001
    try:
        node.item._status = None  # noqa: SLF001
        _paint(ctx, target)
        tail = _tailOf(ctx, target)
    finally:
        node.item._status = oldStatus  # noqa: SLF001
        ctx.tree.viewport().update()
        ctx.pump(6)
    if tail:
        raise AssertionError(f"未设状态的行写出了状态字：{node.item.itemName} → {tail!r}")

    # 字数按字符计：小说分组行的数量文案必须带「字」，不能是「词」
    groupIndex = _groupIndex(ctx)
    _paint(ctx, groupIndex)
    groupTail = _tailOf(ctx, groupIndex)
    if "词" in groupTail:
        raise AssertionError(f"分组计数写成了词数：{groupTail!r}")
    if "字" not in groupTail:
        raise AssertionError(f"分组计数不是字数：{groupTail!r}")


def case_four_status_defaults(ctx) -> None:
    """S-4（132）：新建小说的默认状态四档与配色形状。"""
    from novelwriter.core.status import StatusEntry
    from novelwriter import SHARED

    data = SHARED.project.data
    saved = [(key, StatusEntry.duplicate(entry)) for key, entry in data.itemStatus._store.items()]  # noqa: SLF001
    savedImport = [(key, StatusEntry.duplicate(entry)) for key, entry in data.itemImport._store.items()]  # noqa: SLF001
    try:
        data.itemStatus.update([])
        SHARED.project.setDefaultStatusImport()
        got = [(entry.name, entry.theme, entry.shape.name) for entry in data.itemStatus._store.values()]  # noqa: SLF001
    finally:
        data.itemStatus.update(saved)
        data.itemImport.update(savedImport)

    want = [
        ("大纲", "faded", "STAR"),
        ("初稿", "blue", "TRIANGLE"),
        ("编辑", "yellow", "CIRCLE_T"),
        ("完稿", "green", "SQUARE"),
    ]
    if got != want:
        raise AssertionError(f"默认四档不对：{got} ≠ {want}")

    if len(data.itemStatus._store) != len(saved):  # noqa: SLF001
        raise AssertionError("用例跑完没把状态表还原")
