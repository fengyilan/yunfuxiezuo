# -*- coding: utf-8 -*-
"""排版规则用例（对应 _share/07-工程/云桴写作-UI规范-v1.md 第三节）。

规矩的落点是"可断言的几何关系"，不是截图。每条用例先证明自己会红，
再留在这里当门槛——改坏一处对齐，这里必须有人叫。

新建页不依赖项目文件，所以这一组自己造一个离屏窗口，不经过主窗。
"""
from __future__ import annotations

from PyQt6.QtCore import QPoint

from novelwriter.gui.tokens import BTN_W, CTRL_H, FIELD_GAP_X, ROW_FIELD_W


def _form(ctx):
    """离屏造一个新建页，返回 (窗口, 表单)。"""
    from novelwriter.tools.welcome import GuiWelcome

    window = GuiWelcome(None)
    window.resize(900, 640)
    window.show()
    window.mainStack.setCurrentWidget(window.createPage)
    window.createPage.enterForm()
    ctx.pump(12)
    return window, window.createPage.form


def _x(widget, base) -> int:
    return widget.mapTo(base, QPoint(0, 0)).x()


def _right(widget, base) -> int:
    return _x(widget, base) + widget.width()


def case_form_left_edges(ctx) -> None:
    """规则 1：一组字段里的标签与控件，左缘 x 必须相同。"""
    window, form = _form(ctx)
    try:
        left = _x(form.projName, form)
        pairs = [
            ("作者", _x(form.projAuthor, form)),
            ("保存位置", _x(form.projPath, form)),
            ("预填", _x(form.projFill, form)),
            ("章节数", _x(form.numChapters, form)),
            ("场景数", _x(form.numScenes, form)),
        ]
        bad = [f"{name}={x}" for name, x in pairs if x != left]
        if bad:
            raise AssertionError(f"左缘没对齐：小说名称={left}，其余 {'，'.join(bad)}")
        ctx.shotWidget(form, "form_left_edges")
    finally:
        window.close()


def case_form_right_edges(ctx) -> None:
    """规则 2：带键的行，输入框 + 间距 + 键 = 字段右缘，键宽统一。"""
    window, form = _form(ctx)
    try:
        fieldRight = _right(form.projName, form)
        rows = [("保存位置", form.projPath, form.browsePath), ("预填", form.projFill, form.btnSwap)]
        for name, line, button in rows:
            if line.width() != ROW_FIELD_W:
                raise AssertionError(f"{name}：输入框宽 {line.width()}，应为 {ROW_FIELD_W}")
            if button.width() != BTN_W:
                raise AssertionError(f"{name}：键宽 {button.width()}，应为 {BTN_W}")
            gap = _x(button, form) - _right(line, form)
            if gap != FIELD_GAP_X:
                raise AssertionError(f"{name}：输入框与键间距 {gap}，应为 {FIELD_GAP_X}")
            if _right(button, form) != fieldRight:
                raise AssertionError(
                    f"{name}：键右缘 {_right(button, form)} 没跟字段右缘 {fieldRight} 齐"
                )
    finally:
        window.close()


def case_form_row_heights(ctx) -> None:
    """规则 3：同一行的控件高度相等，都等于 CTRL_H。"""
    window, form = _form(ctx)
    try:
        widgets = [
            ("小说名称", form.projName),
            ("作者", form.projAuthor),
            ("保存位置", form.projPath),
            ("选择", form.browsePath),
            ("预填", form.projFill),
            ("换一个", form.btnSwap),
            ("章节数", form.numChapters),
            ("场景数", form.numScenes),
        ]
        bad = [f"{name}={w.height()}" for name, w in widgets if w.height() != CTRL_H]
        if bad:
            raise AssertionError(f"行高不是 {CTRL_H}：{'，'.join(bad)}")
    finally:
        window.close()
