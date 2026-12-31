"""
novelWriter - GUI Welcome Dialog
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

from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import (
    QColor,
    QCloseEvent,
    QFont,
    QFontMetrics,
    QIcon,
    QKeyEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPalette,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from novelwriter import CONFIG, SHARED
from novelwriter.common import formatInt, makeFileNameSafe, qtAddAction, safeIsFile
from novelwriter.constants import nwFiles
from novelwriter.core.coretools import ProjectBuilder
from novelwriter.enum import nwItemClass, nwStandardButton
from novelwriter.extensions.configlayout import NColorLabel
from novelwriter.extensions.modified import NDialog
from novelwriter.extensions.switch import NSwitch
from novelwriter.gui.tokens import (
    A_BORDER,
    A_BORDER_FOCUS,
    A_BORDER_HOVER,
    A_FILL,
    A_HOVER_BG,
    A_PRESS_BG,
    A_TEXT_BODY,
    A_TEXT_LABEL,
    A_TEXT_TITLE,
    BTN_W,
    CTRL_H,
    CTRL_PAD_X,
    CTRL_RADIUS,
    FIELD_GAP_X,
    FIELD_INDENT,
    FIELD_W,
    FS_INPUT,
    FS_LABEL,
    FS_NOTE,
    LABEL_GAP,
    ROW_FIELD_W,
    ROW_GAP,
    SECTION_GAP,
)
from novelwriter.types import QtAlignHCenter, QtAlignLeft, QtScrollAsNeeded

logger = logging.getLogger(__name__)

# Custom: 0.4 进场页（锚 114、图纸 骨架-进场页/sketch-01/02/03）。
# 三个页面共用一套数值，改版式只动这里。

# 页面左右留白：图纸 900 宽画布上内容从 56 起，到 844 收。
PAGE_PAD = 56
# 动作卡：四张一行（船长 2026-12-29「不是一行嘛」）。宽度不再钉死，
# 卡随可用宽均分，窗口变宽卡片一起变宽；这里只留最小宽和间距。
CARD_W = 170
CARD_H = 86
CARD_GAP = 16
CARD_RADIUS = 10
# 作品条目：横排一条（跟动作卡同一族），左边一块小书脊，右边书名与副行。
# Custom: 原来是一格方形里立着 145×230 的竖封面，比例不像书、右侧还空一半。
# 2026-12-29 船长定「就横排就行」，改成横条，两列并排。
COVER_W = 44
COVER_H = 56
TILE_W = 382
TILE_H = 88
TILE_GAP_X = 24
TILE_GAP_Y = 16
# 书架视图：照番茄、七猫那种书封瀑布流（船长 2026-12-29「现在都是瀑布流」）。
# 列表那条不删，两套共用一份数据，右上角一个键让用户自己切。
SHELF_W = 152  # 封面宽
SHELF_H = 216  # 封面高，约 1:1.42，照 32 开的比例
SHELF_RADIUS = 8
SHELF_GAP_X = 24
SHELF_GAP_Y = 34
SHELF_FOOT_H = 46  # 封面下面书名与时间那一条
SHELF_SPINE_W = 5.0  # 左侧书脊暗边
SHELF_TEXT_PAD = 14  # 书名在封面内的左右留白
# 程序生成的假封面配色：六本一组，按书名取，同屏不撞色，都在墨色这一档里。
# 每组给浅色主题、深色主题两个底色，深色主题亮一档才分得开。
SHELF_TONES = (
    (0x2A231F, 0x3B2A20),  # 墨褐
    (0x25333A, 0x22333F),  # 墨蓝
    (0x33302A, 0x3E3423),  # 赭石
    (0x2B3027, 0x2C3526),  # 橄榄
    (0x32262C, 0x3A2A32),  # 酱紫
    (0x242728, 0x23302C),  # 墨绿
)
SHELF_COVER_NAME = "cover.png"
# 新建页：栅格、行高、字级、透明度全部取自 gui/tokens.py，这一页不写死数值。
# 带右侧键的行，输入框让出「键宽 + 间距」（ROW_FIELD_W），右缘自动对齐。
FORM_W = 620
# 新建页整块内容（标题 + 字段 + 底部两键）的宽度：字段左缩进 + 字段宽。
# 块宽定死后，字段右缘与底部两键右缘天然成一条线，不再事后校正。
CONTENT_W = FIELD_INDENT + FIELD_W
LABEL_W = 64
NUM_W = 88
SPIN_BTN_W = 22
PILL_W = 92
PILL_H = 34
# 开关组：左缘与其它字段同源（FIELD_INDENT），左列宽度定死，右列起点不随文字长度漂。
NOTES_COL_W = 176
NOTES_COL_GAP = 48
NOTES_ROW_GAP = 12

SAMPLE_KEY = "%CREATE_SAMPLE%"
# 示例小说的名字会同时用于小说名和文件夹名，因此直接写中文常量
SAMPLE_NAME = "示例小说"


def _fade(colour: QColor, alpha: float) -> QColor:
    """Return a copy of the colour with an alpha."""
    out = QColor(colour)
    out.setAlphaF(alpha)
    return out


def _outlineButton(widget: QWidget, height: int = 30) -> None:
    """Custom: 把系统原生按钮换成描边次键，跟主窗口那套外观一致。"""
    ink = widget.palette().color(QPalette.ColorRole.WindowText)
    r, g, b = ink.red(), ink.green(), ink.blue()
    widget.setStyleSheet(
        "QPushButton { background: transparent; color: rgba(%d,%d,%d,%s);"
        " border: 1px solid rgba(%d,%d,%d,0.24); border-radius: 6px;"
        " padding: 0 14px; font-size: 12px; min-height: %dpx; }"        "QPushButton:hover { background: rgba(%d,%d,%d,%s);"
        " border-color: rgba(%d,%d,%d,0.38); }"
        "QPushButton:pressed { background: rgba(%d,%d,%d,%s); }"
        % (
            r, g, b, A_TEXT_BODY, r, g, b, height - 2,
            r, g, b, A_HOVER_BG, r, g, b,
            r, g, b, A_PRESS_BG,
        )
    )
    widget.setCursor(Qt.CursorShape.PointingHandCursor)


def _coverColour(light: QColor, dark: QColor) -> tuple[QColor, QColor]:
    """封面底色与它上面的字色，按当前是浅色还是深色主题给。"""
    window = QApplication.palette().window().color()
    if window.lightnessF() < 0.5:
        return QColor(dark), QColor(0xF0, 0xE6, 0xD6)
    return QColor(light), QColor(0xF2, 0xEA, 0xDC)


def _bookTone(index: int) -> tuple[QColor, QColor]:
    """Custom: 给第几本书配一组书封底色与字色。

    假封面要有书架感，四本同色就成了复印。按位次轮转取色，相邻两本一定
    不同；换主题只换明度那一档，色相不动。
    """
    light, dark = SHELF_TONES[index % len(SHELF_TONES)]
    window = QApplication.palette().window().color()
    back = QColor(dark) if window.lightnessF() < 0.5 else QColor(light)
    return back, QColor(0xF2, 0xEA, 0xDC)


def _coverFile(projectPath: str) -> Path | None:
    """Custom: 用户自己放的书封。项目目录下 cover.png 就贴图，没有才画。"""
    if not projectPath:
        return None
    folder = Path(projectPath).parent
    for name in (SHELF_COVER_NAME, "cover.jpg", "cover.jpeg"):
        candidate = folder / name
        if candidate.is_file():
            return candidate
    return None


class GuiWelcome(NDialog):
    """GUI: 云桴写作 进场页（0.4）。

    打开程序的第一屏。空态只给三个动作，有作品后动作变成一条卡、
    作品变成封面网格；新建入口按锚 114 的口径，空白小说与按模板新建并列。
    """

    openProjectRequest = pyqtSignal(Path)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        logger.debug("Create: GuiWelcome")
        self.setObjectName("GuiWelcome")
        self.setWindowTitle(self.tr("云桴写作"))
        self.setMinimumSize(860, 560)
        self.resize(900, 640)

        # Pages
        # =====

        self.shelfPage = _ShelfPage(self)
        self.shelfPage.openProjectRequest.connect(self._openProjectPath)
        self.shelfPage.blankRequested.connect(self._showCreatePage)
        self.shelfPage.templateRequested.connect(self._showCreatePageTemplate)
        self.shelfPage.copyRequested.connect(self._showCreatePageCopy)
        self.shelfPage.browseRequested.connect(self._browseForProject)

        self.createPage = _CreatePage(self)
        self.createPage.openProjectRequest.connect(self._openProjectPath)
        self.createPage.cancelRequested.connect(self._showShelfPage)

        self.mainStack = QStackedWidget(self)
        self.mainStack.addWidget(self.shelfPage)
        self.mainStack.addWidget(self.createPage)

        self.outerBox = QVBoxLayout()
        self.outerBox.setContentsMargins(0, 0, 0, 0)
        self.outerBox.setSpacing(0)
        self.outerBox.addWidget(self.mainStack)

        self.setLayout(self.outerBox)
        self.setSizeGripEnabled(True)

        logger.debug("Ready: GuiWelcome")

    def __del__(self) -> None:  # pragma: no cover
        """Class destructor."""
        logger.debug("Delete: GuiWelcome")

    ##
    #  Events
    ##

    def paintEvent(self, event: QPaintEvent) -> None:
        """Fill the window with the theme background colour."""
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().color(QPalette.ColorRole.Window))
        painter.end()
        super().paintEvent(event)

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        """Esc closes the window; there is no close button on the page."""
        if event and event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Capture the user closing the window and save settings."""
        CONFIG.setWelcomeWinSize(self.geometry())
        event.accept()
        self.softDelete()

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _showShelfPage(self) -> None:
        """Back to the shelf (empty state or with books)."""
        self.shelfPage.reload()
        self.mainStack.setCurrentWidget(self.shelfPage)

    @pyqtSlot()
    def _showCreatePage(self) -> None:
        """Show the create page in blank mode."""
        self.mainStack.setCurrentWidget(self.createPage)
        self.createPage.enterForm(template=False)

    @pyqtSlot()
    def _showCreatePageTemplate(self) -> None:
        """Show the create page in template mode."""
        self.mainStack.setCurrentWidget(self.createPage)
        self.createPage.enterForm(template=True)

    @pyqtSlot()
    def _showCreatePageCopy(self) -> None:
        """Show the create page and go straight to picking a project to copy."""
        self.mainStack.setCurrentWidget(self.createPage)
        self.createPage.enterForm(copy=True)

    @pyqtSlot()
    def _browseForProject(self) -> None:
        """Browse for a project folder to open."""
        if path := SHARED.getProjectFolder(self, CONFIG.homePath()):
            self._openProjectPath(path)

    @pyqtSlot(Path)
    def _openProjectPath(self, path: Path) -> None:
        """Emit a project open signal and close the window."""
        if isinstance(path, Path):
            # Hide before emitting so any close/backup dialogs don't pop over it
            self.hide()
            self.openProjectRequest.emit(path)
        self.close()


class _NumBox(QSpinBox):
    """Custom: 新建页里的数字框，上下两个三角自己画。

    为什么要自己画：QSpinBox 一旦套上边框和内边距，系统那两个步进钮就在
    40 高的框里挤成一坨、还偏到上边（船长 2026-12-29 红圈标过）。与其
    跟 QSS 的子控件规则较劲，不如把系统钮关掉，右侧留一条 22 宽的两半，
    上半加、下半减，滚轮和键盘照旧。
    """

    def __init__(self, parent: QWidget, minVal: int = 0, maxVal: int = 200) -> None:
        super().__init__(parent=parent)
        self.setRange(minVal, maxVal)
        self.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._hot = 0  # 0 无，1 上，2 下

    def _splitX(self) -> int:
        return self.width() - SPIN_BTN_W - 4

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        x0 = self._splitX()
        top, bottom = 8.0, self.height() - 8.0
        mid = (top + bottom) / 2.0

        pen = QPen(_fade(ink, 0.12))
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.drawLine(int(x0), int(top), int(x0), int(bottom))

        painter.setPen(Qt.PenStyle.NoPen)
        half = 4.0
        cx = x0 + (SPIN_BTN_W + 4) / 2.0
        for kind, cy in ((1, top + (mid - top) / 2.0), (2, mid + (bottom - mid) / 2.0)):
            painter.setBrush(_fade(ink, 0.62 if self._hot == kind else 0.38))
            tri = QPolygonF(
                [
                    QPointF(cx - half, cy + half * 0.6 if kind == 1 else cy - half * 0.6),
                    QPointF(cx + half, cy + half * 0.6 if kind == 1 else cy - half * 0.6),
                    QPointF(cx, cy - half if kind == 1 else cy + half),
                ]
            )
            painter.drawPolygon(tri)
        painter.end()

    def _hotAt(self, pos) -> int:
        if pos.x() < self._splitX():
            return 0
        return 1 if pos.y() < self.height() / 2 else 2

    def mousePressEvent(self, event) -> None:  # noqa: N802, ANN001
        if event.button() == Qt.MouseButton.LeftButton and self._hotAt(event.position()):
            hot = self._hotAt(event.position())
            if hot == 1:
                self.stepUp()
            else:
                self.stepDown()
            self.update()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802, ANN001
        hot = self._hotAt(event.position())
        if hot != self._hot:
            self._hot = hot
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hot = 0
        self.update()
        super().leaveEvent(event)


class _ActionCard(QWidget):
    """One of the three action cards: 空白小说 / 按模板新建 / 打开小说."""

    clicked = pyqtSignal()

    def __init__(self, parent: QWidget, title: str, desc: str, icon: str = "") -> None:
        super().__init__(parent=parent)

        self._title = title
        self._desc = desc
        self._icon = icon
        # Custom: 图标在构造时就取好。paintEvent 里再去查主题，一旦抛异常
        # PyQt 会直接 abort 整个进程（帆在封面那处踩过），不带 traceback。
        self._qIcon = SHARED.theme.getIcon(f"{icon}:default") if icon else QIcon()
        self._hover = False
        # Custom: 宽度不钉死——四张卡一行放下，卡随窗口一起变宽（船长 2026-12-29
        # 「不是一行嘛」）。高度仍固定，卡片在一行里才对得齐。
        self.setMinimumWidth(CARD_W)
        self.setFixedHeight(CARD_H)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Custom: 卡上已经写了描述，再挂一个同样的 tooltip 只会盖住那行字
        self.setToolTip("")

        self._fTitle = QFont(self.font())
        self._fTitle.setPixelSize(13)
        self._fTitle.setWeight(QFont.Weight.DemiBold)
        self._fDesc = QFont(self.font())
        self._fDesc.setPixelSize(11)

    def enterEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802, ANN001
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the card: light panel, soft border, icon block, two lines."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        pal = self.palette()
        base = pal.color(QPalette.ColorRole.Base)
        ink = pal.color(QPalette.ColorRole.WindowText)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        pen = QPen(_fade(ink, 0.22 if self._hover else 0.10))
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(base)
        painter.drawRoundedRect(rect, CARD_RADIUS, CARD_RADIUS)

        # Icon block（图纸 44×44，垂直居中，左缩 16）
        box = QRectF(16.0, (CARD_H - 44) / 2, 44.0, 44.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_fade(ink, 0.10 if self._hover else 0.07))
        painter.drawRoundedRect(box, 8.0, 8.0)

        # Custom: 图标本体。这块以前只铺了底色，三张卡在界面上就是三个空灰块。
        if not self._qIcon.isNull():
            painter.setOpacity(0.92 if self._hover else 0.80)
            self._qIcon.paint(
                painter,
                box.adjusted(11.0, 11.0, -11.0, -11.0).toRect(),
                Qt.AlignmentFlag.AlignCenter,
                QIcon.Mode.Normal,
                QIcon.State.Off,
            )
            painter.setOpacity(1.0)

        # Two lines of text。四张一行后卡变窄，文字统一走 elidedText，
        # 宁可结尾省略号，也不要截半个字。
        metrics = QFontMetrics(self._fTitle)
        textW = self.width() - 82.0
        painter.setFont(self._fTitle)
        painter.setPen(_fade(ink, 0.92))
        painter.drawText(
            QRectF(70.0, 25.0, textW, 20.0),
            int(QtAlignLeft),
            metrics.elidedText(self._title, Qt.TextElideMode.ElideRight, int(textW)),
        )
        metrics = QFontMetrics(self._fDesc)
        painter.setFont(self._fDesc)
        painter.setPen(_fade(ink, 0.45))
        painter.drawText(
            QRectF(70.0, 46.0, textW, 18.0),
            int(QtAlignLeft),
            metrics.elidedText(self._desc, Qt.TextElideMode.ElideRight, int(textW)),
        )
        painter.end()


class _ActionRow(QWidget):
    """The action cards: 空白小说 / 按模板新建 / 复制小说 / 打开小说."""

    blankRequested = pyqtSignal()
    templateRequested = pyqtSignal()
    copyRequested = pyqtSignal()
    browseRequested = pyqtSignal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        self.cardBlank = _ActionCard(self, self.tr("空白小说"), self.tr("从零开始"), "document_add")
        self.cardBlank.clicked.connect(self.blankRequested)

        self.cardTemplate = _ActionCard(self, self.tr("按模板新建"), self.tr("用现成的骨架"), "cls_template")
        self.cardTemplate.clicked.connect(self.templateRequested)

        # Custom: 复制现有小说原来只藏在新建页的下拉框里，进场页看不到这个入口
        self.cardCopy = _ActionCard(self, self.tr("复制小说"), self.tr("拿现成的复制"), "copy")
        self.cardCopy.clicked.connect(self.copyRequested)

        self.cardBrowse = _ActionCard(self, self.tr("打开小说"), self.tr("打开已有的"), "folder")
        self.cardBrowse.clicked.connect(self.browseRequested)

        # Custom: 四张卡一行放（船长 2026-12-29「不是一行嘛」）。以前怕 860 宽
        # 窗口裁掉右边那张，改成了两列两行；现在卡片宽度不再钉死，四张按
        # 可用宽均分，窗口再窄也不会掉到第二行。
        self.box = QHBoxLayout()
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(CARD_GAP)
        self.box.addWidget(self.cardBlank, 1)
        self.box.addWidget(self.cardTemplate, 1)
        self.box.addWidget(self.cardCopy, 1)
        self.box.addWidget(self.cardBrowse, 1)
        self.setLayout(self.box)


class _ShelfPage(QWidget):
    """The first page: empty state, or the shelf with recent books."""

    openProjectRequest = pyqtSignal(Path)
    blankRequested = pyqtSignal()
    templateRequested = pyqtSignal()
    copyRequested = pyqtSignal()
    browseRequested = pyqtSignal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        self._entries: list[_RecentEntry] = []

        # Custom: 书架会往上长，多了必须能滚。用和新建页同一套做法：
        # body 装内容，外面套一个无边框的滚动区，横条永远不出。
        self.body = QWidget(self)
        self.body.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea(self)
        self.scroll.setWidget(self.body)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(QtScrollAsNeeded)

        self.rootBox = QVBoxLayout(self.body)
        self.rootBox.setContentsMargins(PAGE_PAD, 0, PAGE_PAD, 0)
        self.rootBox.setSpacing(0)

        self.outerBox = QVBoxLayout(self)
        self.outerBox.setContentsMargins(0, 0, 0, 0)
        self.outerBox.setSpacing(0)
        self.outerBox.addWidget(self.scroll)
        self.setLayout(self.outerBox)

        self.reload()

    ##
    #  Public
    ##

    def reload(self) -> None:
        """Rebuild the page from the recent projects list."""
        self._entries = [
            _RecentEntry(path=path, title=title, count=count, time=time)
            for path, title, count, time in sorted(
                CONFIG.recentProjects.listEntries(), key=lambda x: x[3], reverse=True
            )
        ]
        self._clear()
        if self._entries:
            self._buildShelf()
        else:
            self._buildEmpty()

    ##
    #  Internal
    ##

    def _clear(self) -> None:
        while self.rootBox.count():
            item = self.rootBox.takeAt(0)
            if (widget := item.widget()) is not None:
                widget.setParent(None)
                widget.deleteLater()
            elif (layout := item.layout()) is not None:
                self._clearLayout(layout)

    @staticmethod
    def _clearLayout(layout) -> None:  # noqa: ANN001
        while layout.count():
            item = layout.takeAt(0)
            if (widget := item.widget()) is not None:
                widget.setParent(None)
                widget.deleteLater()
            elif (child := item.layout()) is not None:
                _ShelfPage._clearLayout(child)

    def _newActionRow(self) -> _ActionRow:
        row = _ActionRow(self)
        row.blankRequested.connect(self.blankRequested)
        row.templateRequested.connect(self.templateRequested)
        row.copyRequested.connect(self.copyRequested)
        row.browseRequested.connect(self.browseRequested)
        return row

    def _buildEmpty(self) -> None:
        """空态：整块略偏上居中，只有一行字和三个动作。"""
        self.rootBox.addStretch(3)

        section = QLabel(self.tr("作品"), self)
        section.setFont(_px(self, 11))
        section.setAlignment(QtAlignHCenter)
        self._fadeLabel(section, 0.42)

        title = QLabel(self.tr("还没有小说"), self)
        title.setFont(_px(self, 34, bold=True))
        title.setAlignment(QtAlignHCenter)
        self._fadeLabel(title, 0.92)

        lead = QLabel(self.tr("写小说，从云桴写作开始"), self)
        lead.setFont(_px(self, 13))
        lead.setAlignment(QtAlignHCenter)
        self._fadeLabel(lead, 0.50)

        self.rootBox.addWidget(section, 0, QtAlignHCenter)
        self.rootBox.addSpacing(14)
        self.rootBox.addWidget(title, 0, QtAlignHCenter)
        self.rootBox.addSpacing(18)
        self.rootBox.addWidget(lead, 0, QtAlignHCenter)
        self.rootBox.addSpacing(32)
        self.rootBox.addWidget(self._newActionRow(), 0, QtAlignHCenter)
        self.rootBox.addStretch(4)

    def _buildShelf(self) -> None:
        """有书态：动作收成一行，下面按当前视图列作品——书架或列表。

        Custom: 这一层不再挂大标题（船长 2026-12-29「那就 C，我本来也想
        不要的，上下一致」）。上下两个区块都只用 11px 小标签起头，上面
        「作品」带四张动作卡，下面「小说」带书架，两边左右缘一致。
        """
        section = QLabel(self.tr("作品"), self)
        section.setFont(_px(self, 11))
        self._fadeLabel(section, 0.42)

        # 下面这块叫书架不叫小说：「小说」在四张卡里已经用过三次，区块名再叫它重复；书架跟右上角那个切换图标的说法也一致
        books = QLabel(self.tr("书架"), self)
        books.setFont(_px(self, 11))
        self._fadeLabel(books, 0.42)

        # 视图键：一个图标，点一下在两套排法之间换，选择记在配置里
        self.viewBtn = _ViewToggle(self, toList=CONFIG.shelfView != "list")
        self.viewBtn.clicked.connect(self._toggleView)
        headRow = QHBoxLayout()
        headRow.setContentsMargins(0, 0, 0, 0)
        headRow.setSpacing(8)
        headRow.addWidget(books, 0, QtAlignLeft)
        headRow.addStretch(1)
        headRow.addWidget(self.viewBtn, 0, Qt.AlignmentFlag.AlignRight)

        self.rootBox.addSpacing(36)
        self.rootBox.addWidget(section, 0, QtAlignLeft)
        self.rootBox.addSpacing(14)
        self.rootBox.addWidget(self._newActionRow(), 0)
        self.rootBox.addSpacing(34)
        self.rootBox.addLayout(headRow)
        self.rootBox.addSpacing(14)

        if CONFIG.shelfView == "list":
            self.rootBox.addLayout(self._listView())
        else:
            self.rootBox.addWidget(self._coverView())
        self.rootBox.addStretch(1)

    def _listView(self) -> QGridLayout:
        """列表视图：一条横排，字与时间都在一行里，原来那套不删。"""
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(TILE_GAP_X)
        grid.setVerticalSpacing(TILE_GAP_Y)
        perRow = max(1, (900 - 2 * PAGE_PAD + TILE_GAP_X) // (TILE_W + TILE_GAP_X))
        for idx, entry in enumerate(self._entries):
            tile = _ProjectTile(self, entry, index=idx)
            tile.openRequested.connect(self.openProjectRequest)
            tile.removeRequested.connect(self._removeEntry)
            grid.addWidget(tile, idx // perRow, idx % perRow)
        grid.setColumnStretch(perRow, 1)
        return grid

    def _coverView(self) -> _ShelfGrid:
        """封面视图：书封瀑布流，最近打开的那本标成当前作品。"""
        books: list[_ShelfBook] = []
        for idx, entry in enumerate(self._entries):
            book = _ShelfBook(self, entry, index=idx, active=idx == 0)
            book.openRequested.connect(self.openProjectRequest)
            book.removeRequested.connect(self._removeEntry)
            books.append(book)
        return _ShelfGrid(self, books)

    @pyqtSlot()
    def _toggleView(self) -> None:
        """封面视图 / 列表视图互换，选择写回配置，下次打开照旧。"""
        CONFIG.shelfView = "list" if CONFIG.shelfView != "list" else "shelf"
        CONFIG.saveConfig()
        self.reload()

    def _fadeLabel(self, label: QLabel, alpha: float) -> None:
        """Give a label the ink colour at a given alpha."""
        colour = _fade(self.palette().color(QPalette.ColorRole.WindowText), alpha)
        label.setStyleSheet("color: rgba({0},{1},{2},{3});".format(
            colour.red(), colour.green(), colour.blue(), colour.alpha()
        ))

    @pyqtSlot(str)
    def _removeEntry(self, path: str) -> None:
        """Drop a project from the recent list and rebuild the page."""
        CONFIG.recentProjects.remove(path)
        self.reload()


class _RecentEntry(NamedTuple):
    path: str
    title: str
    count: int
    time: int


class _ProjectTile(QWidget):
    """一个作品：横排一条，左边书脊块，右边书名、字数与上次打开。"""

    openRequested = pyqtSignal(Path)
    removeRequested = pyqtSignal(str)

    def __init__(self, parent: QWidget, entry: _RecentEntry, index: int = 0) -> None:
        super().__init__(parent=parent)
        self.entry = entry
        self._index = index
        self._hover = False
        self.setFixedSize(TILE_W, TILE_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(entry.title)

        # Custom: 「进入写作」不再单挂一个按钮——点整条就进同一处，同一个
        # 动作只留一个入口；悬停时在右侧画一行小字提示就够了。

        self.moreBtn = QPushButton("\u2026", self)
        self.moreBtn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.moreBtn.setFixedSize(26, 20)
        self.moreBtn.setGeometry(TILE_W - 26 - 14, (TILE_H - 20) // 2, 26, 20)
        self.moreBtn.setToolTip(self.tr("更多"))
        # Custom: 这里原来是硬编码的黑色 alpha，浅色下是个看得见的灰圆块，
        # 深色底上黑色 alpha 等于没画。改成按 palette 的墨色现算，换主题跟着走
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        r, g, b = ink.red(), ink.green(), ink.blue()
        self.moreBtn.setStyleSheet(
            "QPushButton { border: none; border-radius: 6px;"
            " background: rgba(%d,%d,%d,0.07); color: rgba(%d,%d,%d,0.50); }"
            "QPushButton:hover { background: rgba(%d,%d,%d,0.13); }"
            % (r, g, b, r, g, b, r, g, b)
        )
        self.moreBtn.clicked.connect(self._openMoreMenu)

        when = CONFIG.localDate(datetime.fromtimestamp(entry.time))
        self._meta = self.tr("{0} 字 · 上次打开 {1}").format(formatInt(entry.count), when)

    ##
    #  Events
    ##

    def enterEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802, ANN001
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.pos()):
            self.openRequested.emit(Path(self.entry.path))
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw one row: panel, spine block, title, and the meta line."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        pal = self.palette()
        base = pal.color(QPalette.ColorRole.Base)
        ink = pal.color(QPalette.ColorRole.WindowText)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        pen = QPen(_fade(ink, 0.22 if self._hover else 0.10))
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(base)
        painter.drawRoundedRect(rect, CARD_RADIUS, CARD_RADIUS)

        # 书脊：跟深色封面同一套底色，中间放一个字
        # Custom: 跟书架用同一套书封色，两个视图里同一本书颜色一致
        back, coverInk = _bookTone(self._index)
        spine = QRectF(16.0, (TILE_H - COVER_H) / 2.0, COVER_W, COVER_H)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(back)
        painter.drawRoundedRect(spine, 5.0, 5.0)
        chars = list(self.entry.title) or ["书"]
        font = QFont(self.font())
        font.setPixelSize(18)
        font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)
        painter.setPen(coverInk)
        painter.drawText(
            spine,
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
            chars[0],
        )

        # 书名：横排单行，超长加省略号
        x = 16.0 + COVER_W + 16.0
        width = TILE_W - x - 46.0
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(ink)
        name = QFontMetrics(font).elidedText(
            self.entry.title, Qt.TextElideMode.ElideRight, int(width)
        )
        painter.drawText(
            QRectF(x, 20.0, width, 22.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            name,
        )

        # 副行：字数与上次打开
        font = QFont(self.font())
        font.setPixelSize(11)
        painter.setFont(font)
        painter.setPen(_fade(ink, 0.55))
        painter.drawText(
            QRectF(x, 44.0, width, 18.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self._meta,
        )

        # 悬停提示：整条可点，进写作
        if self._hover:
            painter.setFont(font)
            painter.setPen(_fade(ink, 0.50))
            painter.drawText(
                QRectF(TILE_W - 26 - 14 - 8 - 70, 0, 70, TILE_H),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                self.tr("进入写作 ›"),
            )
        painter.end()

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _emitOpen(self) -> None:
        self.openRequested.emit(Path(self.entry.path))

    @pyqtSlot()
    def _openMoreMenu(self) -> None:
        """打开 / 从最近列表移除。"""
        menu = QMenu(self)
        actOpen = qtAddAction(menu, self.tr("打开"))
        actOpen.triggered.connect(self._emitOpen)
        actRemove = qtAddAction(menu, self.tr("从最近列表移除"))
        actRemove.triggered.connect(lambda: self.removeRequested.emit(self.entry.path))
        menu.exec(self.moreBtn.mapToGlobal(self.moreBtn.rect().bottomLeft()))
        menu.setParent(None)


class _ViewToggle(QPushButton):
    """Custom: 作品区右上角那个两态小键——一格切书架、一格切列表。

    船长 2026-12-29：「有个小图标 让他自己切换，类似商品列表」。图标画的是
    切过去之后的样子：现在在书架，画三条横线；现在在列表，画四个小格。
    """

    def __init__(self, parent: QWidget, toList: bool) -> None:
        super().__init__(parent=parent)
        self._toList = toList
        self._hover = False
        self.setFixedSize(26, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("QPushButton { border: none; background: transparent; }")
        self._syncTip()

    def setTarget(self, toList: bool) -> None:
        self._toList = toList
        self._syncTip()
        self.update()

    def _syncTip(self) -> None:
        # Custom: 两种排法叫「封面视图」和「列表视图」——切的是"怎么看"，
        # 不是"放哪儿"，所以不跟区块标签「书架」抢词（船长 2026-12-29 定）。
        self.setToolTip(
            self.tr("切到列表视图") if self._toList else self.tr("切到封面视图")
        )

    def enterEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        if self._hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_fade(ink, 0.07))
            painter.drawRoundedRect(QRectF(self.rect()), 5.0, 5.0)

        pen = QPen(_fade(ink, 0.55 if self._hover else 0.38))
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        if self._toList:
            for dy in (-4.0, 0.0, 4.0):
                painter.drawLine(QPointF(cx - 6.0, cy + dy), QPointF(cx + 6.0, cy + dy))
        else:
            for dx in (-5.5, 0.5):
                for dy in (-5.5, 0.5):
                    painter.drawRect(QRectF(cx + dx, cy + dy, 5.0, 5.0))
        painter.end()


class _ShelfBook(QWidget):
    """书架里的一本：上面一张书封，下面书名一行、时间一行。

    封面优先贴项目目录里的 cover.png；没有就按书名生成一张假封面——深色
    纸底、左侧书脊、横排一行书名超出省略。船长 2026-12-29 定：这就是
    「在 APP 里的假效果」，以后用户上传封面直接换图，结构不动。
    """

    openRequested = pyqtSignal(Path)
    removeRequested = pyqtSignal(str)

    def __init__(
        self, parent: QWidget, entry: _RecentEntry, index: int = 0, active: bool = False
    ) -> None:
        super().__init__(parent=parent)
        self.entry = entry
        self._index = index
        self._active = active
        self._hover = False
        self._coverPath = _coverFile(entry.path)
        self._pix: QPixmap | None = None
        if self._coverPath is not None:
            pix = QPixmap(str(self._coverPath))
            if not pix.isNull():
                self._pix = pix

        self.setFixedSize(SHELF_W, SHELF_H + SHELF_FOOT_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(entry.title)

        self.moreBtn = QPushButton("\u2026", self)
        self.moreBtn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.moreBtn.setFixedSize(26, 20)
        self.moreBtn.setGeometry(SHELF_W - 26, SHELF_H + 4, 26, 20)
        self.moreBtn.setToolTip(self.tr("更多"))
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        r, g, b = ink.red(), ink.green(), ink.blue()
        self.moreBtn.setStyleSheet(
            "QPushButton { border: none; border-radius: 6px;"
            " background: rgba(%d,%d,%d,0.07); color: rgba(%d,%d,%d,0.50); }"
            "QPushButton:hover { background: rgba(%d,%d,%d,0.13); }"
            % (r, g, b, r, g, b, r, g, b)
        )
        self.moreBtn.clicked.connect(self._openMoreMenu)

        self._when = CONFIG.localDate(datetime.fromtimestamp(entry.time))
        self._words = self.tr("{0} 字").format(formatInt(entry.count))

    ##
    #  Events
    ##

    def enterEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802, ANN001
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802, ANN001
        if event.button() == Qt.MouseButton.LeftButton and event.pos().y() < SHELF_H:
            if self.rect().contains(event.pos()):
                self.openRequested.emit(Path(self.entry.path))
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        pal = self.palette()
        ink = pal.color(QPalette.ColorRole.WindowText)

        cover = QRectF(0.0, 0.0, SHELF_W, SHELF_H)
        if self._hover:
            cover.translate(0.0, -1.0)

        # 底下一层薄影，悬停时深一档，书才像立着
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_fade(QColor(0, 0, 0), 0.16 if self._hover else 0.11))
        painter.drawRoundedRect(
            cover.adjusted(1.5, 3.0, -1.5, 2.5), SHELF_RADIUS, SHELF_RADIUS
        )

        back, face = _bookTone(self._index)
        path = QPainterPath()
        path.addRoundedRect(cover, SHELF_RADIUS, SHELF_RADIUS)

        painter.save()
        painter.setClipPath(path)
        painter.fillPath(path, back)

        if self._pix is not None:
            scaled = self._pix.scaled(
                int(SHELF_W), int(SHELF_H),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawPixmap(
                int((SHELF_W - scaled.width()) / 2),
                int((SHELF_H - scaled.height()) / 2),
                scaled,
            )
        else:
            # 书脊：左侧一条暗边 + 一条更深的折线
            painter.fillRect(
                QRectF(0.0, 0.0, SHELF_SPINE_W, SHELF_H), _fade(QColor(0, 0, 0), 0.26)
            )
            painter.fillRect(
                QRectF(SHELF_SPINE_W - 1.0, 0.0, 1.0, SHELF_H), _fade(QColor(0, 0, 0), 0.42)
            )
            # 右侧一道 1px 高光，切口反光
            painter.fillRect(
                QRectF(SHELF_W - 1.0, 0.0, 1.0, SHELF_H),
                _fade(QColor(255, 255, 255), 0.10),
            )

            left = SHELF_TEXT_PAD + SHELF_SPINE_W
            width = SHELF_W - left - SHELF_TEXT_PAD

            # 书名：横排一行，超出封面就省略，不换行、不竖排
            font = QFont(self.font())
            font.setPixelSize(15)
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(face)
            name = QFontMetrics(font).elidedText(
                self.entry.title, Qt.TextElideMode.ElideRight, int(width)
            )
            painter.drawText(
                QRectF(left, 44.0 if self._active else 20.0, width, 24.0),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                name,
            )

            # 扉页那一行小字：字数，落在底部
            font = QFont(self.font())
            font.setPixelSize(10)
            painter.setFont(font)
            painter.setPen(_fade(face, 0.62))
            painter.drawText(
                QRectF(left, SHELF_H - 34.0, width, 18.0),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                self._words,
            )

        painter.restore()

        # 当前作品：封面左上角挂一枚小标签。一圈描边试过，深色书封外面
        # 那圈在浅色主题下是米灰、几乎看不见，标签直接写在封面上更清楚。
        if self._active:
            font = QFont(self.font())
            font.setPixelSize(10)
            painter.setFont(font)
            text = self.tr("当前作品")
            tagW = float(QFontMetrics(font).horizontalAdvance(text)) + 16.0
            tag = QRectF(cover.left() + 10.0, cover.top() + 10.0, tagW, 18.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_fade(face, 0.90))
            painter.drawRoundedRect(tag, 4.0, 4.0)
            painter.setPen(back)
            painter.drawText(tag, int(Qt.AlignmentFlag.AlignCenter), text)

        # 封面下面：书名一行（超长省略）、时间一行
        foot = SHELF_H + 4.0
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(ink)
        name = QFontMetrics(font).elidedText(
            self.entry.title, Qt.TextElideMode.ElideRight, SHELF_W - 30
        )
        painter.drawText(
            QRectF(0.0, foot, SHELF_W - 30, 20.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            name,
        )

        font = QFont(self.font())
        font.setPixelSize(11)
        painter.setFont(font)
        painter.setPen(_fade(ink, 0.55))
        painter.drawText(
            QRectF(0.0, foot + 20.0, SHELF_W, 18.0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self._when,
        )
        painter.end()

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _emitOpen(self) -> None:
        self.openRequested.emit(Path(self.entry.path))

    @pyqtSlot()
    def _openMoreMenu(self) -> None:
        menu = QMenu(self)
        actOpen = qtAddAction(menu, self.tr("打开"))
        actOpen.triggered.connect(self._emitOpen)
        actRemove = qtAddAction(menu, self.tr("从最近列表移除"))
        actRemove.triggered.connect(lambda: self.removeRequested.emit(self.entry.path))
        menu.exec(self.moreBtn.mapToGlobal(self.moreBtn.rect().bottomLeft()))
        menu.setParent(None)


class _ShelfGrid(QWidget):
    """书架容器：按可用宽度排瀑布流，窗口变宽就多排一本。"""

    def __init__(self, parent: QWidget, books: list[_ShelfBook]) -> None:
        super().__init__(parent=parent)
        self._books = books
        self._cols = 0
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(SHELF_GAP_X)
        self.grid.setVerticalSpacing(SHELF_GAP_Y)
        self._relayout(force=True)

    def resizeEvent(self, event) -> None:  # noqa: N802, ANN001
        self._relayout()
        super().resizeEvent(event)

    def _relayout(self, force: bool = False) -> None:
        cols = max(1, (self.width() + SHELF_GAP_X) // (SHELF_W + SHELF_GAP_X))
        if cols == self._cols and not force:
            return
        self._cols = cols
        while self.grid.count():
            self.grid.takeAt(0)
        for col in range(24):
            self.grid.setColumnStretch(col, 0)
        for idx, book in enumerate(self._books):
            self.grid.addWidget(book, idx // cols, idx % cols)
        self.grid.setColumnStretch(cols, 1)
        # Custom: 容器得自己报出真实高度，否则多出来的行没地方站，会跟
        # 上一行叠在一起画（第一版就是书摞书上）。
        rows = max(1, (len(self._books) + cols - 1) // cols)
        height = rows * (SHELF_H + SHELF_FOOT_H) + (rows - 1) * SHELF_GAP_Y
        self.setMinimumHeight(height)
        self.grid.invalidate()
        self.updateGeometry()


class _CreatePage(QWidget):
    """第三页：新建小说。标题 + 三组字段 + 右下两个按钮。"""

    openProjectRequest = pyqtSignal(Path)
    cancelRequested = pyqtSignal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        self.form = _NewProjectForm(self)

        self.body = QWidget(self)
        self.body.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea(self)
        self.scroll.setWidget(self.body)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(QtScrollAsNeeded)

        self.title = QLabel(self.tr("新建小说"), self.body)
        self.title.setFont(_px(self, 22, bold=True))
        self.lead = QLabel(self.tr("起一个名字，选好存在哪儿；下面两组决定这本小说建出来是什么骨架。"), self.body)
        self.lead.setFont(_px(self, 12))

        self.btnCancel = SHARED.theme.getStandardButton(nwStandardButton.CANCEL, self.body)
        self.btnCancel.setText(self.tr("取消"))
        # Custom: 图纸上这两个键是纯文字，不带标准按钮自带的图标
        self.btnCancel.setIcon(QIcon())
        self.btnCancel.clicked.connect(self.cancelRequested)

        self.btnCreate = SHARED.theme.getStandardButton(nwStandardButton.CREATE, self.body)
        self.btnCreate.setText(self.tr("创建小说"))
        self.btnCreate.setIcon(QIcon())
        self.btnCreate.clicked.connect(self.createNewProject)

        # Custom: 这两个键原来是系统原生样式（灰底、方角、带边线），图纸上
        # 是一个描边次键 + 一个实心主键，这里按 palette 现算，换主题跟着走
        pal = self.palette()
        ink = pal.color(QPalette.ColorRole.WindowText)
        r, g, b = ink.red(), ink.green(), ink.blue()
        self.btnCancel.setStyleSheet(
            "QPushButton { background: transparent; color: rgba(%d,%d,%d,0.80);"
            " border: 1px solid rgba(%d,%d,%d,0.26); border-radius: 6px;"
            " padding: 0 20px; min-height: 33px; font-size: 13px; }"
            "QPushButton:hover { background: rgba(%d,%d,%d,0.07);"
            " border-color: rgba(%d,%d,%d,0.40); }"
            % (r, g, b, r, g, b, r, g, b, r, g, b)
        )
        # Custom: 实心主键的字色原来硬编码成米白（浅色下正好是深底浅字），
        # 到深色主题就变成米白底米白字、字看不见。跟设置页/小说设置同一套口径：
        # 底取墨色、字取 palette 的 Base，浅色深色都成立
        base = pal.color(QPalette.ColorRole.Base)
        self.btnCreate.setStyleSheet(
            "QPushButton { background: rgb(%d,%d,%d); color: %s;"
            " border: none; border-radius: 6px; padding: 0 22px;"
            " min-height: 33px; font-size: 13px; font-weight: 600; }"
            "QPushButton:hover { background: rgba(%d,%d,%d,0.86); }"
            % (r, g, b, base.name(), r, g, b)
        )

        # Custom: 整块内容（标题 + 三组字段 + 底部两键）作为一个整体，
        # 在页面里上下左右居中——船长 2026-12-29「作为整体，在一个页面或者弹窗里」。
        # 内容块宽度定死 = 字段左缩进 + 字段宽，字段右缘因此落在块右缘上，
        # 底部两个键的右缘也跟着自然对齐，不再需要事后校正。
        self.content = QWidget(self.body)
        self.content.setFixedWidth(CONTENT_W)

        self.box = QVBoxLayout()
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.box.addWidget(self.title, 0, QtAlignLeft)
        self.box.addSpacing(10)
        self.box.addWidget(self.lead, 0, QtAlignLeft)
        self.box.addSpacing(20)
        self.box.addWidget(self.form, 0)
        self.box.addStretch(1)
        self.box.addSpacing(14)

        self.btnRow = QHBoxLayout()
        self.btnRow.setContentsMargins(0, 0, 0, 0)
        self.btnRow.setSpacing(10)
        self.btnRow.addStretch(1)
        self.btnRow.addWidget(self.btnCancel)
        self.btnRow.addWidget(self.btnCreate)
        self.box.addLayout(self.btnRow)

        self.content.setLayout(self.box)

        self.outer = QVBoxLayout()
        self.outer.setContentsMargins(PAGE_PAD, 25, PAGE_PAD, 18)
        self.outer.addStretch(1)
        self.outer.addWidget(self.content, 0, Qt.AlignmentFlag.AlignHCenter)
        self.outer.addStretch(1)

        self.body.setLayout(self.outer)

        self.rootBox = QVBoxLayout()
        self.rootBox.setContentsMargins(0, 0, 0, 0)
        self.rootBox.addWidget(self.scroll)
        self.setLayout(self.rootBox)

    ##
    #  Public
    ##

    def enterForm(self, template: bool = False, copy: bool = False) -> None:
        """Prepare the form and focus the name box."""
        self.form.setFillMode(template=template, copy=copy)
        self.form.enterForm()

    @pyqtSlot()
    def createNewProject(self) -> None:
        """Create a new project from the form data."""
        data = self.form.getProjectData()
        if not data.get("name"):
            # Custom: 原来这句是英文且只弹窗，现在中文提示，并把焦点送回名字框
            SHARED.error(self.tr("还没填小说名称。"))
            self.form.enterForm()
            return
        if self.form.needsTemplate():
            SHARED.error(
                self.tr(
                    "还没有选择模板文件夹。点「换一个」选成「模板文件夹…」挑一个，"
                    "或改用「空白小说」。"
                )
            )
            return
        builder = ProjectBuilder()
        if builder.buildProject(data) and (path := builder.projPath):
            self.openProjectRequest.emit(path)


class _NewProjectForm(QWidget):
    """新建小说的字段区。字段语义与 0.2 版完全一致，只重排版式。"""

    FILL_BLANK = 0
    FILL_SAMPLE = 1
    FILL_COPY = 2

    IDX_BLANK = 0
    IDX_SAMPLE = 1
    IDX_TEMPLATE = 2
    IDX_COPY = 3

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        self._basePath = CONFIG.lastPath("project")
        self._fillMode = self.FILL_BLANK
        self._copyPath = None
        self._copyIsTemplate = False
        self._comboIndex = self.IDX_BLANK

        iPx = SHARED.theme.baseIconHeight

        # 一 这是哪本书
        # =============

        self.projName = QLineEdit(self)
        self.projName.setMaxLength(200)
        self.projName.setPlaceholderText(self.tr("如：雨夜列车"))
        self.projName.setFixedWidth(FIELD_W)
        self.projName.textChanged.connect(self._updateProjPath)

        self.projAuthor = QLineEdit(self)
        self.projAuthor.setMaxLength(200)
        self.projAuthor.setPlaceholderText(self.tr("如：冯逸飞"))
        self.projAuthor.setText(CONFIG.lastAuthor)
        self.projAuthor.setFixedWidth(FIELD_W)

        self.projPath = QLineEdit(self)
        self.projPath.setReadOnly(True)
        self.projPath.setFixedWidth(ROW_FIELD_W)

        self.browsePath = SHARED.theme.getStandardButton(nwStandardButton.BROWSE, self)
        self.browsePath.setText(self.tr("选择"))
        # Custom: 键与输入框右边缘对齐——宽 96，输入框让出 96+10
        self.browsePath.setFixedWidth(BTN_W)
        self.browsePath.setIcon(QIcon())
        self.browsePath.setToolTip(self.tr("选择保存位置"))
        self.browsePath.clicked.connect(self._doBrowse)
        _outlineButton(self.browsePath, CTRL_H)

        # 二 骨架怎么搭
        # =============

        self.projFill = QLineEdit(self)
        self.projFill.setReadOnly(True)
        self.projFill.setFixedWidth(ROW_FIELD_W)

        self.btnSwap = QPushButton(self.tr("换一个"), self)
        self.btnSwap.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnSwap.setFixedWidth(BTN_W)
        self.btnSwap.clicked.connect(self._openSwapMenu)
        _outlineButton(self.btnSwap, CTRL_H)

        # 隐藏的预填选择器：状态仍由它驱动，只是不再画在表单上
        from PyQt6.QtWidgets import QComboBox

        self.projFillCombo = QComboBox(self)
        self.projFillCombo.addItem(self.tr("空白小说（不用模板）"))  # IDX_BLANK
        self.projFillCombo.addItem(self.tr("示例小说"))  # IDX_SAMPLE
        self.projFillCombo.addItem(self.tr("模板文件夹…"))  # IDX_TEMPLATE
        self.projFillCombo.addItem(self.tr("复制现有小说…"))  # IDX_COPY
        self.projFillCombo.currentIndexChanged.connect(self._fillChanged)
        self.projFillCombo.hide()

        self.numChapters = _NumBox(self, minVal=0, maxVal=200)
        self.numChapters.setValue(0)
        self.numChapters.setFixedWidth(NUM_W)

        self.numScenes = _NumBox(self, minVal=0, maxVal=200)
        self.numScenes.setValue(0)
        self.numScenes.setFixedWidth(NUM_W)

        # 三 顺手建文件夹
        # ===============

        self.addPlot = NSwitch(self, height=iPx)
        self.addPlot.setChecked(True)
        self.addPlot.clicked.connect(self._syncSwitches)

        self.addChar = NSwitch(self, height=iPx)
        self.addChar.setChecked(True)
        self.addChar.clicked.connect(self._syncSwitches)

        self.addWorld = NSwitch(self, height=iPx)
        self.addWorld.setChecked(False)
        self.addWorld.clicked.connect(self._syncSwitches)

        self.addNotes = NSwitch(self, height=iPx)
        self.addNotes.setChecked(False)

        # Assemble
        # ========

        self.secOne = self._sectionLabel(self.tr("一　这是哪本书"))
        self.secTwo = self._sectionLabel(self.tr("二　骨架怎么搭"))
        self.secThree = self._sectionLabel(self.tr("三　顺手建文件夹"))

        self.body = QWidget(self)
        self.body.setMaximumWidth(FORM_W)

        self.box = QVBoxLayout()
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.box.addWidget(self.secOne, 0, QtAlignLeft)
        self.box.addSpacing(8)
        self.box.addLayout(self._stackedField(self.tr("小说名称"), self.projName))
        self.box.addSpacing(ROW_GAP)
        self.box.addLayout(self._stackedField(self.tr("作者"), self.projAuthor))
        self.box.addSpacing(ROW_GAP)
        self.box.addLayout(self._stackedRow(self.tr("保存位置"), self.projPath, self.browsePath))
        self.box.addSpacing(SECTION_GAP)
        self.box.addWidget(self.secTwo, 0, QtAlignLeft)
        self.box.addSpacing(8)
        self.box.addLayout(self._stackedRow(self.tr("预填"), self.projFill, self.btnSwap))
        self.box.addSpacing(ROW_GAP)
        self.box.addLayout(self._numRow(self.tr("章节数"), self.numChapters, self.tr("个章节文档")))
        self.box.addSpacing(ROW_GAP)
        self.box.addLayout(
            self._numRow(self.tr("场景数"), self.numScenes, self.tr("个场景文档（每个章节各一份）"))
        )
        self.box.addSpacing(SECTION_GAP)
        self.box.addWidget(self.secThree, 0, QtAlignLeft)
        self.box.addSpacing(10)
        self.box.addLayout(self._notesRow())
        self.box.addStretch(1)

        self.body.setLayout(self.box)

        self.rootBox = QHBoxLayout()
        self.rootBox.setContentsMargins(0, 0, 0, 0)
        self.rootBox.addWidget(self.body, 0)
        self.rootBox.addStretch(1)
        self.setLayout(self.rootBox)

        self._updateProjPath()
        self._updateFillInfo()
        self._applyFormSkin()

    def _applyFormSkin(self) -> None:
        """Custom: 输入框照设置页那套——淡底、1px 细框、圆角、行高 40。

        数值全部取 gui/tokens.py，颜色由 palette 现算；换主题、调规范都只改一处。
        """
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        r, g, b = ink.red(), ink.green(), ink.blue()

        def _rgba(alpha: float) -> str:
            return "rgba(%d,%d,%d,%.2f)" % (r, g, b, alpha)

        css = (
            "QLineEdit, QComboBox, QAbstractSpinBox {"
            " background: %s; color: %s;"
            " border: 1px solid %s; border-radius: %dpx;"
            " padding: 0 %dpx; min-height: %dpx; font-size: %dpx; }"
            "QLineEdit:hover, QComboBox:hover, QAbstractSpinBox:hover {"
            " border-color: %s; }"
            "QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus {"
            " border-color: %s; }"
            # Custom: 数字框右侧要给自绘的上下三角留位（见 _NumBox）
            "QAbstractSpinBox { padding: 0 %dpx 0 %dpx; }"
        ) % (
            _rgba(A_FILL),
            _rgba(A_TEXT_TITLE),
            _rgba(A_BORDER),
            CTRL_RADIUS,
            CTRL_PAD_X,
            CTRL_H - 2,
            FS_INPUT,
            _rgba(A_BORDER_HOVER),
            _rgba(A_BORDER_FOCUS),
            SPIN_BTN_W + 4,
            CTRL_PAD_X,
        )
        self.setStyleSheet(css)

    ##
    #  Public
    ##

    def enterForm(self) -> None:
        """Focus the project name field when entering the form."""
        self.projName.setFocus()
        self.projName.selectAll()

    def setFillMode(self, template: bool = False, copy: bool = False) -> None:
        """Reset the form to blank mode, or start the template/copy flow."""
        if copy:
            if self.projFillCombo.currentIndex() != self.IDX_COPY:
                self.projFillCombo.setCurrentIndex(self.IDX_COPY)
            else:  # pragma: no cover
                self._pickCopy()
        elif template:
            if self.projFillCombo.currentIndex() != self.IDX_TEMPLATE:
                self.projFillCombo.setCurrentIndex(self.IDX_TEMPLATE)
            else:  # pragma: no cover
                self._pickTemplate()
        else:
            self.projFillCombo.setCurrentIndex(self.IDX_BLANK)
            self._applyBlank()

    def needsTemplate(self) -> bool:
        """Check if template mode is selected without a template path."""
        return self._fillMode == self.FILL_COPY and self._copyPath is None

    def getProjectData(self) -> dict:
        """Collect form data and return it as a dictionary."""
        roots = []
        if self.addPlot.isChecked():
            roots.append(nwItemClass.PLOT)
        if self.addChar.isChecked():
            roots.append(nwItemClass.CHARACTER)
        if self.addWorld.isChecked():
            roots.append(nwItemClass.WORLD)
        return {
            "name": self.projName.text().strip(),
            "author": self.projAuthor.text().strip(),
            "path": self.projPath.text(),
            "blank": self._fillMode == self.FILL_BLANK,
            "sample": self._fillMode == self.FILL_SAMPLE,
            "template": self._copyPath if self._fillMode == self.FILL_COPY else None,
            "chapters": self.numChapters.value(),
            "scenes": self.numScenes.value(),
            "roots": roots,
            "notes": self.addNotes.isChecked(),
        }

    ##
    #  Internal
    ##

    def _sectionLabel(self, text: str) -> NColorLabel:
        """The 「一 这是哪本书」 style group heading."""
        label = NColorLabel(text, self, scale=0.92)
        label.setStyleSheet("color: rgba(120,120,120,0.9);")
        return label

    def _label(self, text: str) -> QLabel:
        label = QLabel(text, self)
        label.setFixedWidth(LABEL_W)
        label.setFont(_px(self, 12))
        label.setAlignment(QtAlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return label

    def _stackLabel(self, text: str) -> QLabel:
        """Custom: 上面是名字，下面是输入框——标签单独一行，12px 半透明。"""
        label = QLabel(text, self)
        label.setFont(_px(self, FS_LABEL))
        pale = self.palette().color(QPalette.ColorRole.WindowText)
        label.setStyleSheet(
            "color: rgba({0},{1},{2},{3});".format(
                pale.red(), pale.green(), pale.blue(), A_TEXT_LABEL
            )
        )
        return label

    def _stackedField(self, text: str, widget: QWidget) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setContentsMargins(FIELD_INDENT, 0, 0, 0)
        col.setSpacing(LABEL_GAP)
        col.addWidget(self._stackLabel(text))
        col.addWidget(widget)
        return col

    def _stackedRow(self, text: str, widget: QWidget, extra: QWidget) -> QVBoxLayout:
        """Custom: 带右侧键的一行。宽度由栅格算出来，不手填数字——
        输入框占 ROW_FIELD_W（= 字段宽 − 键宽 − 间距），键占 BTN_W，
        两行右缘永远对齐。
        """
        widget.setFixedWidth(ROW_FIELD_W)
        extra.setFixedWidth(BTN_W)

        col = QVBoxLayout()
        col.setContentsMargins(FIELD_INDENT, 0, 0, 0)
        col.setSpacing(LABEL_GAP)
        col.addWidget(self._stackLabel(text))
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(FIELD_GAP_X)
        row.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(extra, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)
        col.addLayout(row)
        return col

    def _numRow(self, text: str, spin: QSpinBox, suffix: str) -> QVBoxLayout:
        """Custom: 数字行也照字段行——名字在上、框在下。

        早先这里是「标签 + 数字框」横排，左缘落在 114 而不是 40，整页扫一遍
        就看得出错位。改成叠放后左缘跟其它字段同源（UI-1 判据）。
        """
        col = QVBoxLayout()
        col.setContentsMargins(FIELD_INDENT, 0, 0, 0)
        col.setSpacing(LABEL_GAP)
        col.addWidget(self._stackLabel(text))
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(FIELD_GAP_X)
        row.addWidget(spin, 0, Qt.AlignmentFlag.AlignVCenter)
        tail = QLabel(suffix, self)
        tail.setFont(_px(self, FS_NOTE))
        row.addWidget(tail, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)
        col.addLayout(row)
        return col

    def _notesRow(self) -> QHBoxLayout:
        """四个开关：开关在前、文字在后，两列。"""

        def _item(text: str, switch: NSwitch) -> QHBoxLayout:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            row.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)
            label = QLabel(text, self)
            label.setFont(_px(self, 12))
            row.addWidget(label, 0, Qt.AlignmentFlag.AlignVCenter)
            return row

        colA = QVBoxLayout()
        colA.setContentsMargins(0, 0, 0, 0)
        colA.setSpacing(NOTES_ROW_GAP)
        colA.addLayout(_item(self.tr("情节笔记建文件夹"), self.addPlot))
        colA.addLayout(_item(self.tr("章节笔记建文件夹"), self.addChar))

        colB = QVBoxLayout()
        colB.setContentsMargins(0, 0, 0, 0)
        colB.setSpacing(NOTES_ROW_GAP)
        colB.addLayout(_item(self.tr("位置笔记建文件夹"), self.addWorld))
        colB.addLayout(_item(self.tr("在建好的文件夹里放示例注释"), self.addNotes))

        # 左列宽度定死：右列起点由这个宽度决定，不跟着文字长度漂
        leftCol = QWidget(self)
        leftCol.setLayout(colA)
        leftCol.setFixedWidth(NOTES_COL_W)

        row = QHBoxLayout()
        row.setContentsMargins(FIELD_INDENT, 0, 0, 0)
        row.setSpacing(NOTES_COL_GAP)
        row.addWidget(leftCol, 0, Qt.AlignmentFlag.AlignTop)
        row.addLayout(colB)
        row.addStretch(1)
        return row

    @pyqtSlot()
    def _openSwapMenu(self) -> None:
        """「换一个」：四种预填方式，选中后回到表单。"""
        menu = QMenu(self)
        for label, index in (
            (self.tr("空白小说（不用模板）"), self.IDX_BLANK),
            (self.tr("示例小说"), self.IDX_SAMPLE),
            (self.tr("模板文件夹…"), self.IDX_TEMPLATE),
            (self.tr("复制现有小说…"), self.IDX_COPY),
        ):
            action = qtAddAction(menu, label, data=index)
            action.triggered.connect(self._swapTo)
        menu.exec(self.btnSwap.mapToGlobal(self.btnSwap.rect().bottomLeft()))
        menu.setParent(None)

    @pyqtSlot()
    def _swapTo(self) -> None:
        action = self.sender()
        if action is not None and isinstance(index := action.data(), int):
            self.projFillCombo.setCurrentIndex(index)

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _doBrowse(self) -> None:
        """Select a project folder."""
        if path := SHARED.getProjectFolder(self, self._basePath):
            self._basePath = path
            self._updateProjPath()
            CONFIG.setLastPath("project", path)

    @pyqtSlot()
    def _updateProjPath(self) -> None:
        """Update the path box to show the full project path."""
        projName = makeFileNameSafe(self.projName.text().strip())
        self.projPath.setText(str(self._basePath / projName))

    @pyqtSlot()
    def _syncSwitches(self) -> None:
        """Check if the add notes option should also be switched off."""
        if not (self.addPlot.isChecked() or self.addChar.isChecked() or self.addWorld.isChecked()):
            self.addNotes.setChecked(False)

    @pyqtSlot(int)
    def _fillChanged(self, index: int) -> None:
        """Dispatch a change of the prefill selector."""
        if index == self.IDX_BLANK:
            self._applyBlank()
        elif index == self.IDX_SAMPLE:
            self._applySample()
        elif index == self.IDX_TEMPLATE:
            self._pickTemplate()
        elif index == self.IDX_COPY:
            self._pickCopy()
        else:  # pragma: no cover
            self._syncCombo()

    ##
    #  Internal Functions
    ##

    def _applyBlank(self) -> None:
        """Apply the blank project mode."""
        self._fillMode = self.FILL_BLANK
        self._copyPath = None
        self._copyIsTemplate = False
        self._comboIndex = self.IDX_BLANK
        self._updateFillInfo()

    def _applySample(self) -> None:
        """Apply the example project mode."""
        self._fillMode = self.FILL_SAMPLE
        self._copyPath = None
        self._copyIsTemplate = False
        self._comboIndex = self.IDX_SAMPLE
        self._updateFillInfo()

    def _pickCopy(self) -> None:
        """Pick an existing project file or archive."""
        if copyPath := SHARED.getProjectPath(self, allowZip=True):
            self._applyCopyPath(copyPath, template=False)
        else:
            self._syncCombo()

    def _pickTemplate(self) -> None:
        """Pick a template folder: a project folder kept outside the package."""
        if folder := SHARED.getProjectFolder(self, self._basePath):
            conf = Path(folder) / nwFiles.PROJ_FILE
            if safeIsFile(conf):
                self._applyCopyPath(conf, template=True)
                return
            SHARED.error(
                self.tr("这个文件夹里没有 {0}，不能当模板用。").format(nwFiles.PROJ_FILE)
            )
        self._syncCombo()

    def _applyCopyPath(self, copyPath: Path, template: bool) -> None:
        """Store the picked source path and refresh the fill box."""
        self._fillMode = self.FILL_COPY
        self._copyIsTemplate = template
        self._copyPath = copyPath
        self._comboIndex = self.IDX_TEMPLATE if template else self.IDX_COPY
        self._updateFillInfo()

    def _syncCombo(self) -> None:
        """Move the selector back to the mode that is actually active."""
        self.projFillCombo.blockSignals(True)
        self.projFillCombo.setCurrentIndex(self._comboIndex)
        self.projFillCombo.blockSignals(False)

    def _updateFillInfo(self) -> None:
        """Update the prefill text."""
        text = ""
        if self._fillMode == self.FILL_BLANK:
            text = self.tr("空白 · 不套模板")
        elif self._fillMode == self.FILL_SAMPLE:
            text = self.tr("示例小说 · 带一份引导")
        elif self._fillMode == self.FILL_COPY:
            if self._copyPath is None:
                text = self.tr("还没选模板，点「换一个」挑一个")
            elif self._copyIsTemplate:
                folder = self._copyPath.parent
                text = self.tr("模板：{0}").format(folder.name or str(folder))
            else:
                text = self.tr("复制自：{0}").format(str(self._copyPath))
        self.projFill.setText(text)
        self.projFill.setToolTip(text)
        self.projFill.setCursorPosition(0)


def _px(widget: QWidget, size: int, *, bold: bool = False) -> QFont:
    """A pixel-sized copy of the widget font."""
    font = QFont(widget.font())
    font.setPixelSize(size)
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return font
