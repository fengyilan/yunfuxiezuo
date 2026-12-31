# -*- coding: utf-8 -*-
"""项目树用例。

每条对一条验收缺陷，编号写在函数 docstring 里，方便和验收单互查。
"""
from __future__ import annotations

from PyQt6.QtCore import Qt

from . import harness


def _groupIndex(ctx):
    """第一个有子项的分组行。"""
    model = ctx.tree.model()
    for row in range(model.rowCount(model.index(-1, -1))):
        index = model.index(row, 0)
        node = model.node(index)
        if node is not None and node.children:
            if ctx.tree._rowDelegate.kindOf(index) == "group":  # noqa: SLF001
                return index
    raise AssertionError("测试工程里没有带子项的分组行")


def _chapterIndex(ctx):
    """第一个章节行（有状态尾的那种）。"""
    model = ctx.tree.model()
    for row in range(model.rowCount(model.index(-1, -1))):
        parent = model.index(row, 0)
        for sub in range(model.rowCount(parent)):
            index = model.index(sub, 0, parent)
            if ctx.tree._rowDelegate.kindOf(index) == "chapter":  # noqa: SLF001
                return index
    raise AssertionError("测试工程里没有章节行")


def case_arrow_toggles(ctx) -> None:
    """验收 01：点分组行的折叠三角，展开状态要反一次。"""
    index = _groupIndex(ctx)
    ctx.tree.setExpanded(index, True)
    ctx.pump()

    before = ctx.tree.isExpanded(index)
    harness.click(ctx.tree, harness.arrowPoint(ctx.tree, index))
    ctx.pump()
    after = ctx.tree.isExpanded(index)

    if after == before:
        raise AssertionError(f"点三角没反应：{before} → {after}")
    ctx.shotWidget(ctx.tree, "tree_arrow_toggled")


def case_arrow_click_does_not_select(ctx) -> None:
    """验收 01 附带：点三角不该顺带把行选中（那次点的是三角，不是行）。"""
    index = _groupIndex(ctx)
    ctx.tree.setExpanded(index, False)
    ctx.pump()
    ctx.tree.clearSelection()

    harness.click(ctx.tree, harness.arrowPoint(ctx.tree, index))
    ctx.pump()

    if ctx.tree.selectionModel().isSelected(index):
        raise AssertionError("点三角时行被选中了")


def case_collapse_from_index_includes_self(ctx) -> None:
    """验收 05/08：右键「全部折叠」要连自身一起收，不能只收子孙。"""
    index = _groupIndex(ctx)
    ctx.tree.expandRecursively(index)
    ctx.pump()

    ctx.tree.collapseFromIndex(index)
    ctx.pump()

    if ctx.tree.isExpanded(index):
        raise AssertionError("全部折叠后自身仍是展开的")


def case_double_click_expands_branch(ctx) -> None:
    """验收 07 附带：双击分组行整枝展开。"""
    index = _groupIndex(ctx)
    ctx.tree.collapseFromIndex(index)
    ctx.pump()

    harness.doubleClick(ctx.tree, harness.rowCenterPoint(ctx.tree, index))
    ctx.pump()

    if not ctx.tree.isExpanded(index):
        raise AssertionError("双击后分组行没有展开")


def case_active_mark_is_visible(ctx) -> None:
    """验收 03：切换活动状态后，那一行要有可见变化。"""
    index = _chapterIndex(ctx)
    node = ctx.tree.model().node(index)
    rect = ctx.tree.visualRect(index)

    node.item.setActive(False)
    ctx.tree.viewport().update()
    ctx.pump()
    before = ctx.tree.viewport().grab(rect).toImage()

    node.item.setActive(True)
    ctx.tree.viewport().update()
    ctx.pump()
    after = ctx.tree.viewport().grab(rect).toImage()

    diff = harness.imageDiff(before, after)
    node.item.setActive(False)
    ctx.tree.viewport().update()
    ctx.pump()

    if diff < 6:
        raise AssertionError(f"活动标记画不出来：只有 {diff} 个像素变了")
