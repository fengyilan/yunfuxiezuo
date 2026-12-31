"""
novelWriter - GUI Document Header
=================================

This file is a part of novelWriter.

Copyright (C) 2020 Veronica Berglyd Olsen and novelWriter contributors.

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

from enum import Enum
from time import time

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QColor, QFont, QPainter, QPalette, QPen, QPolygonF
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QMenu,
    QStyleOptionToolButton,
    QToolButton,
    QWidget,
)

from novelwriter import CONFIG, SHARED
from novelwriter.common import elide, qtAddAction
from novelwriter.enum import nwDocAction, nwDocMode, nwState
from novelwriter.extensions.configlayout import NPathColorLabel
from novelwriter.extensions.modified import NFlatIconButton
from novelwriter.types import (
    QtAlignCenterTop,
    QtAlignMiddle,
    QtIconDisabled,
    QtIconNormal,
    QtIconOff,
    QtIconOn,
    QtMouseOver,
)

logger = logging.getLogger(__name__)

# Custom: 编辑区顶条这一条横带的高度，跟左栏书名行（项目工具栏 rowStack）
# 的 30 取齐，两边文字才能在同一条水平带里上下居中；带子压到 30 是为了
# 让正文标题离顶部近一点（船长 2026-12-29「标题要上去」）。
_TOPBAND_HEIGHT = 30


class _TopIconButton(NFlatIconButton):
    """Custom: 顶条上的图标键（样式 / 大纲 / 搜索）。

    NFlatIconButton 的悬停与选中底取主题的 activeBase / activeButton，深色下
    是偏青蓝的一块，船长口径是顶条上不许出现蓝。这里只把底换成墨色透明度：
    悬停 0.08、按下 0.14、选中只 0.04 极淡底 + 1px 0.24 描边，不做整块色。
    图标绘制与基类一致，别的行为（图标、可勾选、尺寸）都不动。
    """

    def paintEvent(self, event) -> None:  # noqa: N802, ANN001
        opt = QStyleOptionToolButton()
        opt.initFrom(self)

        rect = self.rect()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        checked = self.isCheckable() and self.isChecked()

        wash = QColor(ink)
        if self.isDown():
            wash.setAlphaF(0.14)
        elif checked:
            wash.setAlphaF(0.04)
        elif opt.state & QtMouseOver == QtMouseOver:
            wash.setAlphaF(0.08)
        else:
            wash.setAlphaF(0.0)

        if wash.alphaF() > 0.0:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(wash)
            painter.drawRoundedRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), 5.0, 5.0)

        if checked:
            pen = QPen(QColor(ink.red(), ink.green(), ink.blue(), 61))
            pen.setWidth(1)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), 5.0, 5.0)

        icon = self.icon()
        if not icon.isNull():
            size = self.iconSize()
            x = rect.x() + (rect.width() - size.width()) // 2
            y = rect.y() + (rect.height() - size.height()) // 2
            mode = QtIconNormal if self.isEnabled() else QtIconDisabled
            state = QtIconOn if self.isChecked() else QtIconOff
            # Custom: 与左栏格式条同一档淡色（常态 0.38、悬停/按下/选中 0.62），
            # 整条顶带不再有「一个灰白、一个蓝、一个红」。船长 2026-12-29「都用淡颜色」。
            if self._dim:
                hot = (opt.state & QtMouseOver == QtMouseOver) or checked or self.isDown()
                painter.setOpacity(self._dimHover if hot else self._dim)
            icon.paint(
                painter, x, y, size.width(), size.height(), QtAlignMiddle, mode, state
            )

        painter.end()


class NFmtButton(QToolButton):
    """Custom: 顶条上的格式小钮（22×22，纯字形，没有图标资源）。

    稿八/稿九上的 B I U Aa ⟲ ⟳ A⁺ A⁻ ▤ 都是字形，不是图标；字体里没有
    ⟲/⟳/▤ 这几个码位，所以撤销、重做、▤ 用画笔画，其余直接用文字。
    """

    WIDTH = 22

    def __init__(self, parent: QWidget, label: str, kind: str = "text") -> None:
        super().__init__(parent=parent)
        self._label = label
        self._kind = kind
        self.setFixedSize(self.WIDTH, self.WIDTH)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._hover = False

    def setToolTip(self, text: str) -> None:  # noqa: N802
        super().setToolTip(text)
        self.setAccessibleName(text)

    ##
    #  Paint
    ##

    def enterEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802, ANN001
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        base = self.palette().color(QPalette.ColorRole.WindowText)
        colour = QColor(base)
        colour.setAlphaF(0.62 if self._hover else 0.38)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)

        if self._hover:
            wash = QColor(base)
            wash.setAlphaF(0.07)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(wash)
            painter.drawRoundedRect(rect, 3.0, 3.0)

        if self._kind == "undo":
            self._paintTurn(painter, colour, rect, back=True)
        elif self._kind == "redo":
            self._paintTurn(painter, colour, rect, back=False)
        elif self._kind == "lines":
            self._paintLines(painter, colour, rect)
        elif self._kind == "panel":
            self._paintPanel(painter, colour, rect)
        else:
            font = QFont(self.font())
            font.setPixelSize(11)
            font.setBold(self._kind == "bold")
            font.setItalic(self._kind == "italic")
            font.setUnderline(self._kind == "underline")
            painter.setFont(font)
            painter.setPen(colour)
            painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), self._label)

        painter.end()

    @staticmethod
    def _paintTurn(painter: QPainter, colour: QColor, rect: QRectF, *, back: bool) -> None:
        """画一个环形箭头：撤销往左回，重做往右去。"""
        pen = QPen(colour)
        pen.setWidthF(1.3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        arc = rect.adjusted(4.0, 4.5, -4.0, -4.5)
        # Qt 的角度单位是 1/16 度，0 度在三点钟方向，正方向逆时针
        painter.drawArc(arc, 60 * 16, 250 * 16)
        cx = arc.center().x()
        cy = arc.center().y()
        tipX = cx + arc.width() / 2.0 * 0.94
        tipY = cy - arc.height() / 2.0 * 0.30
        if back:
            head = QPolygonF([
                QPointF(tipX - 2.4, tipY - 1.2),
                QPointF(tipX + 1.4, tipY - 2.4),
                QPointF(tipX - 0.2, tipY + 2.2),
            ])
        else:
            head = QPolygonF([
                QPointF(tipX + 2.4, tipY - 1.2),
                QPointF(tipX - 1.4, tipY - 2.4),
                QPointF(tipX + 0.2, tipY + 2.2),
            ])
        painter.setBrush(colour)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(head)

    @staticmethod
    def _paintPanel(painter: QPainter, colour: QColor, rect: QRectF) -> None:
        """▤：一块面板——外框 + 标题线 + 三行内容。

        以前这里画的是四条等长短横线，看着就是"无序列表"，跟 0.3.1 的
        格式面板图标（一个框里有分隔和行）完全是两回事。
        """
        pen = QPen(colour)
        pen.setWidthF(1.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        box = rect.adjusted(4.6, 4.2, -4.6, -4.2)
        painter.drawRoundedRect(box, 2.2, 2.2)
        painter.drawLine(
            QPointF(box.left(), box.top() + 3.4),
            QPointF(box.right(), box.top() + 3.4),
        )
        for i in range(3):
            y = box.top() + 6.1 + i * 2.5
            painter.drawLine(
                QPointF(box.left() + 2.4, y),
                QPointF(box.right() - 2.4, y),
            )

    @staticmethod
    def _paintLines(painter: QPainter, colour: QColor, rect: QRectF) -> None:
        """▤：四条短横线。"""
        pen = QPen(colour)
        pen.setWidthF(1.3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        cy = rect.center().y()
        cx = rect.center().x()
        for i, offset in enumerate((-3.5, -1.2, 1.2, 3.5)):
            half = 4.2 if i % 2 == 0 else 3.2
            painter.drawLine(QPointF(cx - half, cy + offset), QPointF(cx + half, cy + offset))


class NFormatStrip(QWidget):
    """Custom: 编辑区顶条的格式组（0.4，锚 116 §3）。

    常显九项：B I U Aa ⟲ ⟳ A⁺ A⁻ ▤。左缘那条竖排样式器里多出来的
    删除线、高亮、链接、无序/有序列表、左中右对齐，全部收进 ▤ 的浮层。
    """

    requestDocAction = pyqtSignal(nwDocAction)
    requestFormatMenu = pyqtSignal(int, int)
    requestZoom = pyqtSignal(int)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        self.tbBold = NFmtButton(self, "B", "bold")
        self.tbBold.setToolTip(self.tr("加粗"))
        self.tbBold.clicked.connect(lambda: self.requestDocAction.emit(nwDocAction.SC_BOLD))

        self.tbItalic = NFmtButton(self, "I", "italic")
        self.tbItalic.setToolTip(self.tr("斜体"))
        self.tbItalic.clicked.connect(lambda: self.requestDocAction.emit(nwDocAction.SC_ITALIC))

        self.tbUnderline = NFmtButton(self, "U", "underline")
        self.tbUnderline.setToolTip(self.tr("下划线"))
        self.tbUnderline.clicked.connect(lambda: self.requestDocAction.emit(nwDocAction.SC_ULINE))

        self.tbHead = NFmtButton(self, "Aa")
        self.tbHead.setToolTip(self.tr("段落级别"))
        self.mHead = QMenu(self.tbHead)
        for label, action in (
            (self.tr("一级标题"), nwDocAction.BLOCK_H1),
            (self.tr("二级标题"), nwDocAction.BLOCK_H2),
            (self.tr("三级标题"), nwDocAction.BLOCK_H3),
            (self.tr("正文"), nwDocAction.BLOCK_TXT),
            (self.tr("注释"), nwDocAction.BLOCK_COM),
        ):
            item = qtAddAction(self.mHead, label, data=action)
            item.triggered.connect(self._emitHeadAction)
        self.tbHead.setMenu(self.mHead)
        self.tbHead.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        self.tbUndo = NFmtButton(self, "", "undo")
        self.tbUndo.setToolTip(self.tr("撤销"))
        self.tbUndo.clicked.connect(lambda: self.requestDocAction.emit(nwDocAction.UNDO))

        self.tbRedo = NFmtButton(self, "", "redo")
        self.tbRedo.setToolTip(self.tr("重做"))
        self.tbRedo.clicked.connect(lambda: self.requestDocAction.emit(nwDocAction.REDO))

        self.tbBigger = NFmtButton(self, "A+")
        self.tbBigger.setToolTip(self.tr("放大正文字号"))
        self.tbBigger.clicked.connect(lambda: self.requestZoom.emit(1))

        self.tbSmaller = NFmtButton(self, "A-")
        self.tbSmaller.setToolTip(self.tr("缩小正文字号"))
        self.tbSmaller.clicked.connect(lambda: self.requestZoom.emit(-1))

        # Custom: ▤ 已撤（2026-12-29 格式条改常显），这里只是保留属性给旧引用，
        # 但不进布局、也不显示——否则它会盖住第一个 B 键。
        self.tbMore = NFmtButton(self, "", "panel")
        self.tbMore.setToolTip(self.tr("格式浮层"))
        self.tbMore.clicked.connect(self._toggleMore)
        self.tbMore.setVisible(False)

        box = QHBoxLayout()
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(1)
        # Custom: ▤ 这一键撤掉（2026-12-29）：格式条改成标题条下方常显的一行，
        # 不再需要「点开一层看剩下的」这个入口。
        for widget in (
            self.tbBold,
            self.tbItalic,
            self.tbUnderline,
            self.tbHead,
            self.tbUndo,
            self.tbRedo,
            self.tbBigger,
            self.tbSmaller,
        ):
            box.addWidget(widget, 0)

        self.setLayout(box)
        self.setFixedHeight(NFmtButton.WIDTH)

    def updateTheme(self, *, init: bool = False) -> None:
        """Refresh the glyph colours after a theme switch."""
        for widget in self.findChildren(NFmtButton):
            widget.update()

    @pyqtSlot()
    def _emitHeadAction(self) -> None:
        """Forward the paragraph-level action picked from the Aa menu."""
        action = self.sender()
        if isinstance(action, QAction) and isinstance(data := action.data(), nwDocAction):
            self.requestDocAction.emit(data)

    @pyqtSlot()
    def _toggleMore(self) -> None:
        """Ask the editor to show the format popup just under the ▤."""
        self.requestFormatMenu.emit(self.tbMore.x(), self.tbMore.y() + self.tbMore.height())



class GuiDocHeaderBase(QWidget):
    """The Embedded Document Header Base Class.

    Holds the title, outline and close elements shared by the editor
    and viewer headers.
    """

    closeDocumentRequest = pyqtSignal()
    requestProjectItemSelected = pyqtSignal(str, bool)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        self._docHandle: str | None = None
        self._state = nwState.NORMAL

        iSz = SHARED.theme.baseIconSize
        fPx = SHARED.theme.fontPixelSize

        # Main Widget Settings
        self.setAutoFillBackground(True)

        # Title Label
        self.itemTitle = NPathColorLabel("", self)
        self.itemTitle.setMargin(0)
        self.itemTitle.setContentsMargins(0, 0, 0, 0)
        self.itemTitle.setAutoFillBackground(True)
        self.itemTitle.setAlignment(QtAlignCenterTop)
        self.itemTitle.setFixedHeight(fPx)
        # Custom: 窗口一窄，两侧的伸缩先让位，QLabel 还能被继续压到 0 宽，
        # 于是标题整条消失、只剩 ▤ 和格式组挤在左边。给一个底线宽度，
        # 压到 120 就停，文字由 elide 自己收尾。
        self.itemTitle.setMinimumWidth(120)
        self.itemTitle.linkActivated.connect(self._processLabelLink)

        # Outline
        self.outlineMenu = QMenu(self)

        self.outlineButton = _TopIconButton(self, iSz, "list:tool")
        self.outlineButton.setVisible(False)
        self.outlineButton.setToolTip(self.tr("Outline"))
        self.outlineButton.setMenu(self.outlineMenu)

        # Close
        self.closeButton = _TopIconButton(self, iSz, "close:tool")
        self.closeButton.setVisible(False)
        self.closeButton.setToolTip(self.tr("Close"))
        self.closeButton.clicked.connect(self._closeDocument)

        # Layout
        self.outerBox = QHBoxLayout()
        self.outerBox.setContentsMargins(4, 4, 4, 4)
        self.outerBox.setSpacing(0)

    ##
    #  Setters
    ##

    def setHandle(self, tHandle: str) -> None:
        """Set the document title from the handle, or alternatively, set
        the whole document path within the project.
        """
        self._docHandle = tHandle
        if CONFIG.showFullPath:
            self.itemTitle.setText(SHARED.project.tree.itemPath(tHandle, withName=True))
        elif item := SHARED.project.tree[tHandle]:
            self.itemTitle.setText([(item.itemHandle, item.itemName)])

    ##
    #  Methods
    ##

    def clearHeader(self) -> None:
        """Clear the header."""
        self._docHandle = None
        self.itemTitle.setText("")
        self.outlineMenu.clear()
        self.outlineButton.setVisible(False)
        self.closeButton.setVisible(False)

    def heightHint(self) -> int:
        """Return the height to reserve for the header."""
        if self.isHidden():
            return 0
        # Custom: 顶条高度对齐左栏书名行（GuiProjectToolBar 的 rowStack 也是
        # 36），这样面包屑和书名在同一个水平带里上下居中（船长 2026-12-29
        # 「小说 > 新文档 应该和小说名字那里上下居中对齐」）。
        return max(self.sizeHint().height(), _TOPBAND_HEIGHT)

    def updateFont(self) -> None:
        """Update the font settings."""
        self.setFont(SHARED.theme.guiFont)
        self.itemTitle.setFont(SHARED.theme.guiFontSmall)

    def updateTheme(self, *, init: bool = False) -> None:
        """Update theme elements."""
        if not init:
            self.outlineButton.refreshTheme()
            self.closeButton.refreshTheme()
        self.matchColors()

    def matchColors(self) -> None:
        """Update the colours of the widget to match those of the syntax
        theme rather than the main GUI.
        """
        syntax = SHARED.theme.syntaxTheme
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, syntax.back)
        palette.setColor(QPalette.ColorRole.WindowText, syntax.text)
        palette.setColor(QPalette.ColorRole.Text, syntax.text)
        self.setPalette(palette)
        self.itemTitle.setTextColors(
            color=palette.windowText().color(),
            faded=SHARED.theme.fadedText,
            error=SHARED.theme.errorText,
        )

    def changeFocusState(self, state: bool) -> None:
        """Toggle focus state."""
        self._state = nwState.NORMAL if state else nwState.INACTIVE
        self.itemTitle.setColorState(self._state)

    def flashError(self) -> None:
        """Flash a red colour for the header for a moment."""
        self.itemTitle.setColorState(nwState.ERROR)
        QTimer.singleShot(250, self._resetColourState)

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _closeDocument(self) -> None:
        """Clear the header and forward the close request."""
        self.clearHeader()
        self.closeDocumentRequest.emit()

    @pyqtSlot()
    def _resetColourState(self) -> None:
        """Reset the colour state of the header title."""
        self.itemTitle.setColorState(self._state)

    @pyqtSlot(str)
    def _processLabelLink(self, link: str) -> None:
        """Process an activated link in the label."""
        if link.startswith("#"):
            self.requestProjectItemSelected.emit(link.lstrip("#"), True)

    ##
    #  Internal Functions
    ##

    def _retainSizeWhenHidden(self, widget: QWidget) -> None:
        """Make a widget keep its layout space when hidden."""
        policy = widget.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        widget.setSizePolicy(policy)


class GuiDocEditHeader(GuiDocHeaderBase):
    """The Embedded Document Header.

    Only used by DocEditor, and is at a fixed position in the
    QTextEdit's viewport.
    """

    gotoLineRequest = pyqtSignal(int)
    toggleFocusModeRequest = pyqtSignal()
    toggleSearchRequest = pyqtSignal()
    toggleToolBarRequest = pyqtSignal()
    # Custom: 0.4 顶条格式组
    requestDocAction = pyqtSignal(nwDocAction)
    requestZoom = pyqtSignal(int)
    requestFormatMenu = pyqtSignal(int, int)
    # Custom: 样式键改为「开合标题条下方那条常显格式条」
    toggleFormatBar = pyqtSignal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)

        logger.debug("Create: GuiDocEditHeader")

        self._docOutline: dict[int, str] = {}

        iPx = SHARED.theme.baseIconHeight
        iSz = SHARED.theme.baseIconSize

        # Keep as spacer in focus mode
        self._retainSizeWhenHidden(self.itemTitle)

        # Custom: Outline button restored (user request 2026-12-24).
        self.outlineMenu.triggered.connect(self._gotoBlock)

        # Buttons
        self.tbButton = NFlatIconButton(self, iSz, "fmt_toolbar:tool")
        self.tbButton.setVisible(False)
        self.tbButton.setToolTip(self.tr("Toggle Tool Bar"))
        self.tbButton.clicked.connect(self.toggleToolBarRequest)

        self.searchButton = _TopIconButton(self, iSz, "search:tool")
        self.searchButton.setVisible(False)
        self.searchButton.setToolTip(self.tr("Search"))
        self.searchButton.clicked.connect(self.toggleSearchRequest)

        self.minmaxButton = _TopIconButton(self, iSz, "maximise:tool")
        self.minmaxButton.setVisible(False)
        self.minmaxButton.setToolTip(self.tr("Toggle Focus Mode"))
        self.minmaxButton.clicked.connect(self.toggleFocusModeRequest)

        # Keep the header height stable when no document is open
        self._retainSizeWhenHidden(self.minmaxButton)

        # Custom: 0.4 顶条从左到右只有三块——样式按钮、标题索引、搜索
        # （船长 2026-12-29 口径）。样式不常显：点样式键才展开那九项，
        # 展开面板里还是 B I U Aa ⟲ ⟳ A⁺ A⁻ ▤，一项不少。
        iPx = SHARED.theme.fontPixelSize
        self.fmtStrip = NFormatStrip(self)
        self.fmtStrip.requestDocAction.connect(self.requestDocAction)
        self.fmtStrip.requestZoom.connect(self.requestZoom)
        self.fmtStrip.requestFormatMenu.connect(self.requestFormatMenu)

        self.styleButton = _TopIconButton(self, iSz, "fmt_toolbar:tool")
        self.styleButton.setToolTip(self.tr("样式"))
        self.styleButton.setCheckable(True)
        self.styleButton.clicked.connect(self._toggleStylePanel)

        self.stylePanel = QFrame(self, Qt.WindowType.Popup)
        self._panelBox = QHBoxLayout(self.stylePanel)
        self._panelBox.setContentsMargins(8, 5, 8, 5)
        self._panelBox.setSpacing(0)
        self.fmtStrip.setParent(self.stylePanel)
        self._panelBox.addWidget(self.fmtStrip)
        # Custom: ▤ 的那八项（删除线/高亮/链接/无序有序列表/左中右对齐）
        # 并进同一个面板，展开态就是贴着顶条的一整行，不再另弹一层。
        # 船长 2026-12-29「展开不是应该固定在顶部嘛 一行不是两行」。
        self.extSlot = QWidget(self.stylePanel)
        self.extSlot.setVisible(False)
        self._panelBox.addWidget(self.extSlot)
        self._extAttached = False
        # Custom: 面板得有自己的底和一圈细边，不然九项字符像是浮在顶条上。
        # 选择器必须钉死到本面板：写成裸 QFrame 会连带把面板里的分隔线和
        # 并进来的工具条也画上圆角边框，展开态看着像套了两层框。
        _ink = self.palette().color(QPalette.ColorRole.WindowText)
        _base = self.palette().color(QPalette.ColorRole.Base)
        self.stylePanel.setObjectName("fmtPanel")
        self.stylePanel.setStyleSheet(
            "QFrame#fmtPanel { background: %s; border: 1px solid rgba(%d,%d,%d,0.24);"
            " border-radius: 8px; }"
            % (_base.name(), _ink.red(), _ink.green(), _ink.blue())
        )
        self.stylePanel.hide()

        # Custom: 面包屑左距 24 → 36（锚 116 §3）
        self.outerBox.setContentsMargins(36, 4, 4, 4)

        # Assemble
        # Custom: 顶条只留三块：标题索引居中，样式、大纲、搜索三键成簇靠右，
        # 簇内样式在最左（船长 2026-12-29：三个键不该被标题扯散）
        # Custom: 面包屑靠左，把中间让给升上来的格式条（船长 2026-12-29
        # 「顶上去，在一行 左右居中」）。
        self.itemTitle.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.outerBox.addWidget(self.itemTitle, 0, QtAlignMiddle)
        self.outerBox.addStretch(1)
        self.outerBox.addSpacing(8)
        self.outerBox.addWidget(self.styleButton, 0, QtAlignMiddle)
        self.outerBox.addSpacing(10)
        self.outerBox.addWidget(self.outlineButton, 0, QtAlignMiddle)
        self.outlineButton.setVisible(True)  # Custom: restored
        self.outerBox.addSpacing(10)
        self.outerBox.addWidget(self.searchButton, 0, QtAlignMiddle)
        self.outerBox.addSpacing(4)
        self.outerBox.addSpacing(iPx)
        self.outerBox.addWidget(self.minmaxButton, 0, QtAlignMiddle)
        self.outerBox.addWidget(self.closeButton, 0, QtAlignMiddle)

        self.setLayout(self.outerBox)

        # Custom: 顶条四个键统一淡色（常态 0.38、悬停 0.62），和左栏格式条同一档；
        # 图标颜色也统一取主题普通图标色（tool），不再分蓝(大纲/搜索)与红(×)。
        # 船长 2026-12-29「颜色不一致 这两边图标」「都用淡颜色」。
        for _topBtn in (
            self.styleButton,
            self.outlineButton,
            self.searchButton,
            self.minmaxButton,
            self.closeButton,
        ):
            _topBtn.setDimOpacity(0.38, 0.62)

        # Other Signals
        SHARED.focusModeChanged.connect(self._focusModeChanged)

        self.updateFont()
        self.updateTheme(init=True)

        logger.debug("Ready: GuiDocEditHeader")

    ##
    #  Setters
    ##

    def setHandle(self, tHandle: str) -> None:
        """Set the document title and show the buttons."""
        super().setHandle(tHandle)
        self.tbButton.setVisible(True)
        self.minmaxButton.setVisible(False)
        self.setFocusMode(SHARED.focusMode)

    def setFocusMode(self, focusMode: bool) -> None:
        """Update the header when in Focus Mode.

        Custom: with the minimal-header switch in Preferences turned on, the
        whole header row is hidden in Focus Mode so the empty strip above the
        text disappears. With the switch off, the header keeps the same look
        as outside Focus Mode. The editor recomputes its top margin from
        heightHint().
        """
        isShown = not (focusMode and CONFIG.cleanFocusHeader)
        self.setVisible(isShown)
        self.outlineButton.setVisible(isShown)
        self.searchButton.setVisible(isShown)
        self.itemTitle.setVisible(isShown)
        # Custom: 0.4 的样式键跟着顶条一起进出专注模式；展开面板一律收起。
        # 空位子（没打开文档）不显示它，位子腾空就只剩空底色。
        self.styleButton.setVisible(isShown and self._docHandle is not None)
        self.styleButton.setChecked(False)
        self.stylePanel.hide()
        # Custom: the format-toolbar toggle was left visible in Focus Mode.
        self.tbButton.setVisible(False)
        # Custom: × 是「把这个位子腾空」的键，上游本来就有（船长 2026-12-29：
        # 「当我关闭后，点击角色就是角色的位子了」）。位子是平等的，正文位子
        # 不例外，所以它跟着顶条一起进出专注模式，不再一律隐掉。
        self.closeButton.setVisible(isShown and self._docHandle is not None)
        self.minmaxButton.setVisible(False)

    ##
    #  Methods
    ##

    def clearHeader(self) -> None:
        """Clear the header."""
        super().clearHeader()
        self._docOutline = {}
        self.tbButton.setVisible(False)
        self.searchButton.setVisible(False)
        self.minmaxButton.setVisible(False)
        # Custom: 关掉文档后顶条上的样式键也得一起收，浮层跟着关。
        # 原来漏了这两个，空位子上仍挂着一个能点开的样式键（134 C-003）。
        # 合并注（锚 2026-12-30）：锚侧只写了 setVisible(False)，帆侧多出
        # setChecked(False) 与 stylePanel.hide()，以后者为全，取帆版。
        self.styleButton.setChecked(False)
        self.styleButton.setVisible(False)
        self.stylePanel.hide()

    def setOutline(self, data: dict[int, str]) -> None:
        """Set the document outline dataset."""
        if data != self._docOutline:
            tStart = time()
            self.outlineMenu.clear()
            for number, text in data.items():
                qtAddAction(self.outlineMenu, elide(text, 50), data=number)
            self._docOutline = data
            logger.debug("Document outline updated in %.3f ms", 1000 * (time() - tStart))

    def updateTheme(self, *, init: bool = False) -> None:
        """Update theme elements."""
        logger.debug("Theme Update: GuiDocEditHeader")
        if not init:
            self.tbButton.refreshTheme()
            self.searchButton.refreshTheme()
            self.minmaxButton.refreshTheme()
        self.fmtStrip.updateTheme(init=init)
        super().updateTheme(init=init)

    ##
    #  Private Slots
    ##

    @pyqtSlot(QAction)
    def _gotoBlock(self, action: QAction) -> None:
        """Move cursor to a specific heading."""
        if isinstance(blockNumber := action.data(), int):
            self.gotoLineRequest.emit(blockNumber + 1)

    @pyqtSlot(bool)
    def _focusModeChanged(self, focusMode: bool) -> None:
        """Update minimise/maximise icon of the Focus Mode button."""
        self.minmaxButton.setThemeIcon("minimise:action" if focusMode else "maximise:action")

    def attachExtPanel(self, widget: QWidget) -> None:
        """Custom: 把 ▤ 的扩展项并进样式面板，只并一次。

        并进来之后整个展开态是「九项 + 一竖线 + 八项」的一行，贴着
        顶条走，不再从下面另弹一个框。
        """
        if self._extAttached:
            return
        self._extAttached = True
        line = QFrame(self.stylePanel)
        line.setFrameShape(QFrame.Shape.VLine)
        line.setFrameShadow(QFrame.Shadow.Plain)
        line.setFixedHeight(16)
        self._panelBox.addSpacing(6)
        self._panelBox.addWidget(line)
        self._panelBox.addWidget(widget)
        widget.setVisible(True)
        self.extSlot.setVisible(False)

    def placeStylePanel(self) -> None:
        """Custom: 面板右缘钉在样式键右缘，向左展开，并被屏幕夹住。

        三键成簇靠在最右，若从左缘向右展开，面板会顶出窗口右边被裁掉
        （船长 2026-12-29「这里还是不对」）。
        """
        self.stylePanel.adjustSize()
        anchor = self.styleButton.mapToGlobal(self.styleButton.rect().bottomRight())
        left = anchor.x() - self.stylePanel.width()
        top = anchor.y()
        screen = self.styleButton.screen()
        if screen is not None:
            avail = screen.availableGeometry()
            left = max(avail.left() + 8, min(left, avail.right() - self.stylePanel.width() - 8))
        self.stylePanel.move(left, top)

    @pyqtSlot()
    def _toggleStylePanel(self) -> None:
        """Custom: 样式键改为开合标题条下方那条常显格式条。

        船长 2026-12-29「是鼠标离开后依然显示，就像 word 顶部……格式点一下
        就生效」：格式条常驻，键只负责收起/展开，不再弹浮层。
        """
        self.toggleFormatBar.emit()

    def hideEvent(self, event) -> None:  # noqa: ANN001, N802
        """关掉顶条时顺手收面板。"""
        self.stylePanel.hide()
        self.styleButton.setChecked(False)
        super().hideEvent(event)


class GuiDocViewHeader(GuiDocHeaderBase):
    """The Embedded Document Header.

    Only used by DocViewer, and is at a fixed position in the
    QTextBrowser's viewport.
    """

    navBackwardRequest = pyqtSignal()
    navForwardRequest = pyqtSignal()
    navigateRequest = pyqtSignal(str)
    openDocumentRequest = pyqtSignal(str, Enum, str, bool)
    reloadDocumentRequest = pyqtSignal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)

        logger.debug("Create: GuiDocViewHeader")

        self._docOutline: dict[str, tuple[str, int]] = {}

        iSz = SHARED.theme.baseIconSize

        self.outlineMenu.triggered.connect(self._gotoHeader)

        # Buttons
        self.backButton = NFlatIconButton(self, iSz, "chevron_left:action")
        self.backButton.setVisible(False)
        self.backButton.setToolTip(self.tr("Go Backward"))
        self.backButton.clicked.connect(self.navBackwardRequest)

        self.forwardButton = NFlatIconButton(self, iSz, "chevron_right:action")
        self.forwardButton.setVisible(False)
        self.forwardButton.setToolTip(self.tr("Go Forward"))
        self.forwardButton.clicked.connect(self.navForwardRequest)

        self.editButton = NFlatIconButton(self, iSz, "edit:change")
        self.editButton.setVisible(False)
        self.editButton.setToolTip(self.tr("Open in Editor"))
        self.editButton.clicked.connect(self._editDocument)

        self.refreshButton = NFlatIconButton(self, iSz, "refresh:change")
        self.refreshButton.setVisible(False)
        self.refreshButton.setToolTip(self.tr("Reload"))
        self.refreshButton.clicked.connect(self.reloadDocumentRequest)

        # Keep the header height stable when no document is open
        self._retainSizeWhenHidden(self.closeButton)

        # Assemble
        self.outerBox.addWidget(self.outlineButton, 0, QtAlignMiddle)
        self.outerBox.addWidget(self.backButton, 0, QtAlignMiddle)
        self.outerBox.addWidget(self.forwardButton, 0, QtAlignMiddle)
        self.outerBox.addSpacing(4)
        self.outerBox.addWidget(self.itemTitle, 1, QtAlignMiddle)
        self.outerBox.addSpacing(4)
        self.outerBox.addWidget(self.editButton, 0, QtAlignMiddle)
        self.outerBox.addWidget(self.refreshButton, 0, QtAlignMiddle)
        self.outerBox.addWidget(self.closeButton, 0, QtAlignMiddle)

        self.setLayout(self.outerBox)

        self.updateFont()
        self.updateTheme(init=True)

        logger.debug("Ready: GuiDocViewHeader")

    ##
    #  Setters
    ##

    def setHandle(self, tHandle: str) -> None:
        """Set the document title and show the buttons."""
        super().setHandle(tHandle)
        self.backButton.setVisible(True)
        self.forwardButton.setVisible(True)
        self.outlineButton.setVisible(True)
        self.editButton.setVisible(True)
        self.refreshButton.setVisible(True)
        self.closeButton.setVisible(True)

    ##
    #  Methods
    ##

    def clearHeader(self) -> None:
        """Clear the header."""
        super().clearHeader()
        self._docOutline = {}
        self.backButton.setVisible(False)
        self.forwardButton.setVisible(False)
        self.editButton.setVisible(False)
        self.refreshButton.setVisible(False)

    def setOutline(self, data: dict[str, tuple[str, int]]) -> None:
        """Set the document outline dataset."""
        tHandle = self._docHandle
        if data != self._docOutline and tHandle:
            self.outlineMenu.clear()
            entries = []
            minLevel = 5
            for title, (text, level) in data.items():
                if title != "T0000":
                    entries.append((title, text, level))
                    minLevel = min(minLevel, level)
            for title, text, level in entries[:30]:
                indent = "    " * (level - minLevel)
                qtAddAction(self.outlineMenu, f"{indent}{elide(text, 50)}", data=f"#{tHandle}:{title}")
            self._docOutline = data

    def updateTheme(self, *, init: bool = False) -> None:
        """Update theme elements."""
        logger.debug("Theme Update: GuiDocViewHeader")
        if not init:
            self.backButton.refreshTheme()
            self.forwardButton.refreshTheme()
            self.editButton.refreshTheme()
            self.refreshButton.refreshTheme()
        super().updateTheme(init=init)

    def updateNavButtons(self, firstIdx: int, lastIdx: int, currIdx: int) -> None:
        """Enable and disable nav buttons based on index in history."""
        self.backButton.setEnabled(currIdx > firstIdx)
        self.forwardButton.setEnabled(currIdx < lastIdx)

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _editDocument(self) -> None:
        """Request the document to be opened in the editor."""
        if tHandle := self._docHandle:
            self.openDocumentRequest.emit(tHandle, nwDocMode.EDIT, "", True)

    @pyqtSlot(QAction)
    def _gotoHeader(self, action: QAction) -> None:
        """Navigate to a specific heading."""
        if isinstance(data := action.data(), str):
            self.navigateRequest.emit(data)
