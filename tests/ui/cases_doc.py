# -*- coding: utf-8 -*-
"""文档打开态用例（134 C-001、C-003）。

C-001 树两态：单击行是「刚点过」，双击打开的是「就在这里写」——两者底色
不能一样重，打开的行还得有条竖条钉住。判据取「这一行的底色离树底色有多远」：
浅色主题下离得远就是更暗，深色主题下就是更亮，一种式子两边都成立。

C-003 空位子：关掉文档后，顶条不该再挂着样式键，格式浮层必须收起来。
"""
from __future__ import annotations

from PyQt6.QtGui import QColor

from . import harness
from .cases_tree import _chapterIndex


def _bandDistance(colour: QColor, base: QColor) -> int:
    """两色三通道差的和（0–765）。"""
    return (
        abs(colour.red() - base.red())
        + abs(colour.green() - base.green())
        + abs(colour.blue() - base.blue())
    )


def _sample(image, x: int, y: int) -> QColor:
    x = max(0, min(image.width() - 1, x))
    y = max(0, min(image.height() - 1, y))
    return image.pixelColor(x, y)


def case_single_vs_opened_row(ctx) -> None:
    """C-001：打开行的底色要比单击行更轻，且带 2px 左侧竖条。"""
    from PyQt6.QtWidgets import QApplication

    view = ctx.tree
    index = _chapterIndex(ctx)
    view.scrollTo(index)
    ctx.pump(6)

    base = QApplication.palette().color(QApplication.palette().ColorRole.Window)

    # 单击：只选中，不打开
    harness.click(view, harness.rowCenterPoint(view, index))
    view.viewport().update()
    ctx.pump(8)
    rect = view.visualRect(index)
    img = view.viewport().grab().toImage()
    selBand = _sample(img, rect.right() - 6, rect.center().y())

    # 双击：打开这一章
    harness.doubleClick(view, harness.rowCenterPoint(view, index))
    ctx.pump(20)
    if ctx.main.docEditor.docHeader._docHandle in (None, ""):  # noqa: SLF001
        raise AssertionError("双击章节行没有打开文档")
    rect = view.visualRect(index)
    img = view.viewport().grab().toImage()
    openBand = _sample(img, rect.right() - 6, rect.center().y())
    stem = _sample(img, rect.left() + 1, rect.center().y())

    dSel = _bandDistance(selBand, base)
    dOpen = _bandDistance(openBand, base)
    dStem = _bandDistance(stem, base)
    ctx.shotWidget(view, "c001_two_states")

    if dSel <= dOpen:
        raise AssertionError(
            f"单击行底色没有比打开行更重：单击 {dSel} ≤ 打开 {dOpen}"
            f"（单击 {selBand.name()} / 打开 {openBand.name()}）"
        )
    if dStem <= dOpen:
        raise AssertionError(
            f"打开行左侧没有竖条：竖条离底色 {dStem} ≤ 行底 {dOpen}（{stem.name()}）"
        )


def case_strip_hides_when_no_doc(ctx) -> None:
    """C-003：关掉文档后，顶条无样式键、格式条从画面上收走。

    判据改成**窗口级可见性**：格式条 `fmtStrip` 构造时挂在顶条样式浮层里，
    但 editor.py 第 397 行会把它 `setParent` 到编辑器自己的 `fmtBar` 上，
    所以 `header.fmtStrip` 早已不是浮层的孩子，查它的 `isVisible()` 量到的
    是个被搬走的控件（永远 True）。真正管显隐的是 `docEditor.fmtBar`，
    它一起收走画面才是干净的。
    """
    if ctx.main.docEditor.docHeader._docHandle in (None, ""):  # noqa: SLF001
        harness.doubleClick(ctx.tree, harness.rowCenterPoint(ctx.tree, _chapterIndex(ctx)))
        ctx.pump(20)

    editor = ctx.main.docEditor
    if not editor.fmtBar.isVisible():
        raise AssertionError("前置：打开文档后格式条没挂出来，这一条量不出效果")

    ctx.main.docPanes.closeDocument()
    ctx.pump(20)

    header = editor.docHeader
    handle = header._docHandle  # noqa: SLF001
    barShown = editor.fmtBar.isVisible()
    styleShown = header.styleButton.isVisible()
    panelShown = header.stylePanel.isVisible()

    if handle not in (None, ""):
        raise AssertionError(f"关掉文档后顶条还挂着文档：{handle!r}")
    if barShown:
        raise AssertionError(
            f"关掉文档后格式条还在位子上：fmtBar 可见，位置 {editor.fmtBar.geometry().getRect()}"
        )
    if styleShown:
        raise AssertionError("关掉文档后顶条还挂着样式键")
    if panelShown:
        raise AssertionError("关掉文档后样式浮层没收")
    ctx.shotWidget(ctx.main.docEditor, "c003_closed")
