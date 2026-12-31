"""
novelWriter - GUI Editor Toolbar
================================

This file is a part of novelWriter.

Copyright (C) 2023 Veronica Berglyd Olsen and novelWriter contributors.

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful, but
WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <https://www.gnu.org/licenses/>.
"""  # noqa

from __future__ import annotations

import logging

from typing import TYPE_CHECKING

from PyQt6.QtCore import QRectF, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QPainter, QPalette, QPen
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QWidget

from novelwriter import SHARED
from novelwriter.common import qtWeakLambda
from novelwriter.enum import nwDocAction
from novelwriter.extensions.modified import NFlatIconButton

if TYPE_CHECKING:
    from novelwriter.editor.editor import GuiDocEditor

logger = logging.getLogger(__name__)


class GuiDocToolBar(QWidget):
    """The Formatting and Options Fold Out Menu.

    Only used by DocEditor, and is opened by the first button in the
    header.
    """

    requestDocAction = pyqtSignal(nwDocAction)

    def __init__(self, docEditor: GuiDocEditor) -> None:
        super().__init__(parent=docEditor)

        logger.debug("Create: GuiDocToolBar")

        iSz = SHARED.theme.baseIconSize
        self.setContentsMargins(0, 0, 0, 0)

        # General Buttons
        # ===============

        self.tbBoldMD = NFlatIconButton(self, iSz, "fmt_bold:default")
        self.tbBoldMD.setToolTip(self.tr("Markdown Bold"))
        self.tbBoldMD.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_BOLD))

        self.tbItalicMD = NFlatIconButton(self, iSz, "fmt_italic:default")
        self.tbItalicMD.setToolTip(self.tr("Markdown Italic"))
        self.tbItalicMD.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_ITALIC))

        self.tbStrikeMD = NFlatIconButton(self, iSz, "fmt_strike:default")
        self.tbStrikeMD.setToolTip(self.tr("Markdown Strikethrough"))
        self.tbStrikeMD.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_STRIKE))

        self.tbMarkMD = NFlatIconButton(self, iSz, "fmt_mark:default")
        self.tbMarkMD.setToolTip(self.tr("Markdown Highlight"))
        self.tbMarkMD.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_MARK))

        self.tbLinkMD = NFlatIconButton(self, iSz, "fmt_link:default")
        self.tbLinkMD.setToolTip(self.tr("Markdown Link"))
        self.tbLinkMD.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_LINK))

        self.tbBold = NFlatIconButton(self, iSz, "fmt_bold:default")
        self.tbBold.setToolTip(self.tr("Shortcode Bold"))
        self.tbBold.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_BOLD))

        self.tbItalic = NFlatIconButton(self, iSz, "fmt_italic:default")
        self.tbItalic.setToolTip(self.tr("Shortcode Italic"))
        self.tbItalic.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_ITALIC))

        self.tbStrike = NFlatIconButton(self, iSz, "fmt_strike:default")
        self.tbStrike.setToolTip(self.tr("Shortcode Strikethrough"))
        self.tbStrike.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_STRIKE))

        self.tbUnderline = NFlatIconButton(self, iSz, "fmt_underline:default")
        self.tbUnderline.setToolTip(self.tr("Shortcode Underline"))
        self.tbUnderline.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_ULINE))

        self.tbMark = NFlatIconButton(self, iSz, "fmt_mark:default")
        self.tbMark.setToolTip(self.tr("Shortcode Highlight"))
        self.tbMark.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_MARK))

        self.tbSuperscript = NFlatIconButton(self, iSz, "fmt_superscript:default")
        self.tbSuperscript.setToolTip(self.tr("Shortcode Superscript"))
        self.tbSuperscript.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_SUP))

        self.tbSubscript = NFlatIconButton(self, iSz, "fmt_subscript:default")
        self.tbSubscript.setToolTip(self.tr("Shortcode Subscript"))
        self.tbSubscript.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_SUB))

        self.tbListU = NFlatIconButton(self, iSz, "fmt_list_u:default")
        self.tbListU.setToolTip(self.tr("Format as Bullet List"))
        self.tbListU.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_LST_U))

        self.tbListO = NFlatIconButton(self, iSz, "fmt_list_o:default")
        self.tbListO.setToolTip(self.tr("Format as Numbered List"))
        self.tbListO.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_LST_O))

        self.tbAlignLeft = NFlatIconButton(self, iSz, "fmt_align_left:default")
        self.tbAlignLeft.setToolTip(self.tr("Align Left"))
        self.tbAlignLeft.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ALIGN_L))

        self.tbAlignCenter = NFlatIconButton(self, iSz, "fmt_align_center:default")
        self.tbAlignCenter.setToolTip(self.tr("Align Centre"))
        self.tbAlignCenter.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ALIGN_C))

        self.tbAlignRight = NFlatIconButton(self, iSz, "fmt_align_right:default")
        self.tbAlignRight.setToolTip(self.tr("Align Right"))
        self.tbAlignRight.clicked.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ALIGN_R))

        # Assemble
        # ========
        # Custom: 0.4 起这个面板只当 ▤ 的浮层用，内容恰好是顶条上没有的八项：
        # 删除线、高亮、链接、无序列表、有序列表、左/中/右对齐（锚 116 §3）。
        # 左缘那条竖排已经撤掉，所以这里改成横排、两段分隔。
        self.outerBox = QHBoxLayout()
        self.outerBox.addWidget(self.tbStrike)
        self.outerBox.addWidget(self.tbMark)
        self.outerBox.addWidget(self.tbLinkMD)
        self.outerBox.addWidget(self._divider())
        self.outerBox.addWidget(self.tbListU)
        self.outerBox.addWidget(self.tbListO)
        self.outerBox.addWidget(self._divider())
        self.outerBox.addWidget(self.tbAlignLeft)
        self.outerBox.addWidget(self.tbAlignCenter)
        self.outerBox.addWidget(self.tbAlignRight)
        self.outerBox.setContentsMargins(6, 2, 6, 2)
        self.outerBox.setSpacing(2)

        # markdown 那一排与 shortcode 里重复的几项不再出现在浮层里
        for widget in (
            self.tbBoldMD,
            self.tbItalicMD,
            self.tbStrikeMD,
            self.tbMarkMD,
            self.tbBold,
            self.tbItalic,
            self.tbUnderline,
            self.tbSuperscript,
            self.tbSubscript,
        ):
            widget.setVisible(False)

        self.setLayout(self.outerBox)
        # Custom: 右段图标与左段字形统一同一档淡色（常态 0.38、悬停 0.62），
        # 否则一条格式条一半亮一半暗。船长 2026-12-29「颜色不一致 这两边图标」「都用淡颜色」。
        for _btn in (
            self.tbStrike,
            self.tbMark,
            self.tbLinkMD,
            self.tbListU,
            self.tbListO,
            self.tbAlignLeft,
            self.tbAlignCenter,
            self.tbAlignRight,
        ):
            _btn.setDimOpacity(0.38, 0.62)
        self.updateTheme(init=True)
        self._flatCard = False

        # Starts as Invisible
        self.setVisible(False)

        logger.debug("Ready: GuiDocToolBar")

    def _divider(self) -> QWidget:
        """A thin vertical rule between format groups."""
        line = QFrame(self)
        line.setFrameShape(QFrame.Shape.VLine)
        line.setFrameShadow(QFrame.Shadow.Plain)
        line.setFixedHeight(16)
        # Custom: 分隔线也压淡，否则一条淡图标里戳着一条亮线（船长 2026-12-29「都用淡颜色」）。
        _pal = line.palette()
        _edge = _pal.color(QPalette.ColorRole.WindowText)
        _edge.setAlphaF(0.28)
        _pal.setColor(QPalette.ColorRole.WindowText, _edge)
        line.setPalette(_pal)
        return line

    def updateTheme(self, *, init: bool = False) -> None:
        """Initialise GUI elements that depend on specific settings."""
        logger.debug("Theme Update: GuiDocToolBar")

        syntax = SHARED.theme.syntaxTheme
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, syntax.back)
        palette.setColor(QPalette.ColorRole.WindowText, syntax.text)
        palette.setColor(QPalette.ColorRole.Text, syntax.text)
        self.setPalette(palette)

        if not init:
            self.tbBoldMD.refreshTheme()
            self.tbItalicMD.refreshTheme()
            self.tbStrikeMD.refreshTheme()
            self.tbMarkMD.refreshTheme()
            self.tbLinkMD.refreshTheme()
            self.tbBold.refreshTheme()
            self.tbItalic.refreshTheme()
            self.tbStrike.refreshTheme()
            self.tbUnderline.refreshTheme()
            self.tbMark.refreshTheme()
            self.tbSuperscript.refreshTheme()
            self.tbSubscript.refreshTheme()
            self.tbListU.refreshTheme()
            self.tbListO.refreshTheme()
            self.tbAlignLeft.refreshTheme()
            self.tbAlignCenter.refreshTheme()
            self.tbAlignRight.refreshTheme()

    ##
    #  Events
    ##

    def setFlatCard(self, flat: bool) -> None:
        """Custom: 并进样式面板后不再自绘卡片，免得套出第二层框。

        船长 2026-12-29「展开不是应该固定在顶部嘛 一行不是两行」：▤ 的
        八项现在和九项同处一条面板，这一层不需要自己的底和边。
        """
        self._flatCard = bool(flat)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802, ANN001
        """Custom: draw the popup as a floating card with a 1px border."""
        if getattr(self, "_flatCard", False):
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        palette = self.palette()
        back = palette.color(QPalette.ColorRole.Window)
        edge = QColor(palette.color(QPalette.ColorRole.WindowText))
        edge.setAlphaF(0.18)
        pen = QPen(edge)
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(back)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 4.0, 4.0)
        painter.end()

    def showEvent(self, event) -> None:  # noqa: N802, ANN001
        """Custom: the popup needs its own background; the parent paints nothing."""
        self.setAutoFillBackground(False)
        super().showEvent(event)

    ##
    #  Private Slots
    ##

    @pyqtSlot(nwDocAction)
    def _emitDocAction(self, action: nwDocAction) -> None:
        """Forward a document action request."""
        self.requestDocAction.emit(action)
