# -*- coding: utf-8 -*-
"""树行内三样的开关与省略（130/131 的 T-A、T-B、T-C）。

130 口径：状态、重要性、活动各自一个开关，关掉后行尾宽度要回收，名称跟着变长；
131 又给了 T-C：树收窄到 170 时，长名必须 elide 收尾，不切半截字。

这里的判据是「名称区实际拿到多宽」——行画出来时由 projrow 记在
`ProjectRowDelegate.lastNameW`，不靠像素比对，也不调内部槽。
"""
from __future__ import annotations

from PyQt6.QtGui import QFontMetrics

from novelwriter import CONFIG
from novelwriter.gui.projrow import ProjectRowDelegate

from .cases_tree import _chapterIndex


def _cardIndex(ctx):
    """第一条卡片行（重要性竖条只画在卡片行上）。

    章节行不画重要性——船长 2026-12-29「章节只有2种属性，却有3个图标」，
    所以章节行的名称宽度跟重要性开关无关，用它量 T-B 会永远是 174→174。
    """
    model = ctx.tree.model()
    root = model.index(-1, -1)

    def walk(parent):
        for row in range(model.rowCount(parent)):
            index = model.index(row, 0, parent)
            if ctx.tree._rowDelegate.kindOf(index) == "card":  # noqa: SLF001
                return index
            found = walk(index)
            if found is not None:
                return found
        return None

    index = walk(root)
    if index is None:
        raise AssertionError("测试工程里没有卡片行")
    return index


def _paint(ctx, index) -> None:
    """把行滚进视野并逼着它重画一次。"""
    ctx.tree.scrollTo(index)
    ctx.tree.viewport().update()
    ctx.pump(10)


def _nameW(ctx, index) -> int:
    node = ctx.tree.model().node(index)
    width = ProjectRowDelegate.lastNameW.get(node.item.itemName)
    if width is None:
        raise AssertionError(f"这一行没画出来：{node.item.itemName}")
    return width


def case_status_switch_off(ctx) -> None:
    """T-A：关掉状态开关后，行尾不再画「大纲/初稿…」，名称吃满右侧。"""
    index = _chapterIndex(ctx)
    _paint(ctx, index)
    before = _nameW(ctx, index)
    try:
        CONFIG.showStatusColumn = False
        _paint(ctx, index)
        after = _nameW(ctx, index)
    finally:
        CONFIG.showStatusColumn = True
        ctx.tree.viewport().update()
        ctx.pump(6)
    if after <= before:
        raise AssertionError(f"关掉状态后名称没有变宽：{before} → {after}")


def case_importance_switch_off(ctx) -> None:
    """T-B：关掉重要性开关后，竖条消失、名称变长，不留空白。

    量的是**卡片行**：重要性竖条只画在卡片行上（章节行按 12-29 口径不画），
    拿章节行量等于量一个本来就没竖条的行，宽度当然一像素不动。
    """
    index = _cardIndex(ctx)
    model = ctx.tree.model()
    node = model.node(index)
    if not node.item.itemImport:
        raise AssertionError(f"卡片「{node.item.itemName}」没设重要性，量不出回收的宽度")
    parent = model.parent(index)
    ctx.tree.expand(parent)
    _paint(ctx, index)
    before = _nameW(ctx, index)
    try:
        CONFIG.showImportanceColumn = False
        _paint(ctx, index)
        after = _nameW(ctx, index)
    finally:
        CONFIG.showImportanceColumn = True
        ctx.tree.viewport().update()
        ctx.pump(6)
    if after <= before:
        raise AssertionError(
            f"关掉重要性后名称没有变宽：{node.item.itemName} {before} → {after}"
        )


def case_name_elides_when_narrow(ctx) -> None:
    """T-C：树宽收到 170 时，长名在尾部出省略号，名称区不越过行右缘。"""
    model = ctx.tree.model()
    index = _chapterIndex(ctx)
    node = model.node(index)
    name = node.item.itemName

    # 挑一条比收窄后的名称区更长的名字来测，短名本来就不用省略
    root = model.index(-1, -1)
    longest = index
    for row in range(model.rowCount(root)):
        parent = model.index(row, 0)
        for sub in range(model.rowCount(parent)):
            sub_index = model.index(sub, 0, parent)
            sub_node = model.node(sub_index)
            if sub_node and len(sub_node.item.itemName) > len(name):
                longest, name = sub_index, sub_node.item.itemName

    oldWidth = ctx.tree.width()
    try:
        ctx.tree.setFixedWidth(170)
        _paint(ctx, longest)
        nameW = _nameW(ctx, longest)
    finally:
        ctx.tree.setFixedWidth(oldWidth)
        ctx.tree.viewport().update()
        ctx.pump(6)

    metrics = QFontMetrics(ctx.tree.font())
    if nameW >= metrics.horizontalAdvance(name):
        raise AssertionError(f"「{name}」在 170 宽下没有触发省略：名称区 {nameW}px")
    if nameW <= 0:
        raise AssertionError("收窄后名称区宽度归零")
