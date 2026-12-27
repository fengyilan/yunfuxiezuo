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

from PyQt6.QtCore import QAbstractListModel, QModelIndex, QObject, QPoint, QRect, QSize, Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import (
    QAction,
    QCloseEvent,
    QKeyEvent,
    QPainter,
    QPaintEvent,
    QPalette,
    QPen,
    QResizeEvent,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QMenu,
    QScrollArea,
    QStackedWidget,
    QSizePolicy,
    QSpacerItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from novelwriter import CONFIG, SHARED
from novelwriter.common import formatInt, makeFileNameSafe, qtAddAction, safeIsFile
from novelwriter.constants import nwFiles
from novelwriter.core.coretools import ProjectBuilder
from novelwriter.enum import nwItemClass, nwStandardButton
from novelwriter.extensions.configlayout import NColorLabel, NWrappedWidgetBox
from novelwriter.extensions.modified import NDialog, NIconButton, NSpinBox
from novelwriter.extensions.switch import NSwitch
from novelwriter.extensions.versioninfo import VersionInfoWidget
from novelwriter.types import (
    QtAccessibleTextRole,
    QtAlignHCenter,
    QtAlignLeft,
    QtAlignRightMiddle,
    QtAlignRightTop,
    QtDisplayRole,
    QtKeyDown,
    QtKeyEnter,
    QtKeyReturn,
    QtKeyUp,
    QtScrollAsNeeded,
    QtSelected,
    QtWidgetShortcut,
)

logger = logging.getLogger(__name__)

PANEL_ALPHA = 178
# Custom: 2026-12-27 船长定欢迎窗版式：新建页的整块内容（含底部按钮行）
# 统一限宽到这一个值、同一个左边界，窗口再宽也不会散成一条带。
FORM_WIDTH = 620
# Custom: 2026-12-27 章节与场景两行缩进量：船长的原型里「添加」不顶到版心左边，
# 而是缩进一格，数字框正好落在上面四行的输入列上。
INFILL_INDENT = 24
# Custom: 2026-12-27 小说笔记两列的下限宽度：两列按各自最长文字取自然宽度，
# 这里只当作最小值兜底，字号变小也不会缩成一条。
NOTES_COL_WIDTH = 180
# Custom: 2026-12-27 船长拿参考图定「上下行间距 40~50 像素」：本机 200% 缩放，
# 20 逻辑像素正好是 40 设备像素。四行表单之间按这个值拉开，改这一处就够。
ROW_GAP = 20
# Custom: 2026-12-27 版心留白：内容不能贴着面板左边/右边，两侧各留这么多，
# 按钮行也贴在这条留白之后的右边界上。
PAGE_PAD = 24
# Custom: 2026-12-27 分组标题与它下面第一行之间的空隙。船长圈图说原来 6 太近，
# 给了 5~10px 的量级，这里取 12 逻辑像素（=24 设备像素），看着不挤也不散。
TITLE_GAP = 8
# Custom: 2026-12-27 船长定「预填小说和它的框之间要有 5 像素」：原标签右边缘正好
# 压在控件左边线上（UIA 实测间距 0），现在表单每行标签与控件之间留这个空隙。
LABEL_GAP = 5
# Custom: 2026-12-27 分组之间的空白。原来 28，800x550 下内容比视口高出约 31 逻辑
# 像素出纵向滚动条，按船长口径收到 20（行距 20 不动）。
GROUP_GAP = 20
SAMPLE_KEY = "%CREATE_SAMPLE%"
# 示例小说的名字会同时用于小说名和文件夹名，因此直接写中文常量
SAMPLE_NAME = "示例小说"


class GuiWelcome(NDialog):
    """GUI: Welcome Dialog.

    This is the main dialog shown when novelWriter launches or when the
    user wants to create or open another project.
    """

    openProjectRequest = pyqtSignal(Path)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        logger.debug("Create: GuiWelcome")
        self.setObjectName("GuiWelcome")

        self.setWindowTitle(self.tr("Welcome"))
        self.setMinimumWidth(650)
        self.setMinimumHeight(450)
        self.resize(*CONFIG.welcomeWinSize)

        # Elements
        # ========

        self.bgImage = SHARED.theme.getDecoration("welcome")
        # Custom: 2026-12-27 船长要求标识块整体收敛：图标 128→88、名称图 36→26，
        # 整块在左列上下左右居中，不再贴左上角抢视线。
        self.nwImage = SHARED.theme.getDecoration("nw-text", h=26)

        self.nwLogo = QLabel(self)
        self.nwLogo.setPixmap(SHARED.theme.getPixmap("novelwriter", 88, 88))

        self.nwLabel = QLabel(self)
        self.nwLabel.setPixmap(self.nwImage)

        self.nwInfo = VersionInfoWidget(self)

        self.tabOpen = _OpenProjectPage(self)
        self.tabOpen.openProjectRequest.connect(self._openProjectPath)

        self.tabNew = _NewProjectPage(self)
        self.tabNew.openProjectRequest.connect(self._openProjectPath)

        self.mainStack = QStackedWidget(self)
        self.mainStack.addWidget(self.tabOpen)
        self.mainStack.addWidget(self.tabNew)

        # Buttons
        # =======

        self.btnList = SHARED.theme.getStandardButton(nwStandardButton.LIST, self)
        # Custom: 2026-12-27 按原型只改字面：这个按钮还是回列表，写「返回」。
        self.btnList.setText(self.tr("返回"))
        self.btnList.clicked.connect(self._showOpenProjectPage)

        self.btnBlank = SHARED.theme.getStandardButton(nwStandardButton.NEW, self)
        self.btnBlank.setText(self.tr("空白小说"))
        self.btnBlank.setIcon(SHARED.theme.getIcon("document:file"))
        self.btnBlank.setToolTip(self.tr("新建一本空白小说，不使用模板"))
        self.btnBlank.clicked.connect(self._showBlankProjectPage)

        self.btnTemplate = SHARED.theme.getStandardButton(nwStandardButton.NEW, self)
        self.btnTemplate.setText(self.tr("按模板新建"))
        self.btnTemplate.setIcon(SHARED.theme.getIcon("project_copy:action"))
        self.btnTemplate.setToolTip(self.tr("用一个模板文件夹新建小说"))
        self.btnTemplate.clicked.connect(self._showTemplateProjectPage)

        self.btnBrowse = SHARED.theme.getStandardButton(nwStandardButton.BROWSE, self)
        self.btnBrowse.clicked.connect(self._browseForProject)

        self.btnCancel = SHARED.theme.getStandardButton(nwStandardButton.CANCEL, self)
        self.btnCancel.clicked.connect(self.closeDialog)

        self.btnCreate = SHARED.theme.getStandardButton(nwStandardButton.CREATE, self)
        self.btnCreate.clicked.connect(self.tabNew.createNewProject)

        self.btnOpen = SHARED.theme.getStandardButton(nwStandardButton.OPEN, self)
        self.btnOpen.clicked.connect(self._openSelectedItem)

        self.btnBox = QHBoxLayout()
        # Custom: 2026-12-27 船长定「三个按钮和版心右对齐」：按钮行整体让出
        # PAGE_PAD，和表单块同一个左边界，右边缘才落在版心右边线上。
        self.btnBox.setContentsMargins(PAGE_PAD, 0, 0, 0)
        self.btnBox.addStretch(1)
        self.btnBox.addWidget(self.btnList)
        self.btnBox.addWidget(self.btnBlank)
        self.btnBox.addWidget(self.btnTemplate)
        self.btnBox.addWidget(self.btnBrowse)
        self.btnBox.addWidget(self.btnCancel)
        self.btnBox.addWidget(self.btnCreate)
        self.btnBox.addWidget(self.btnOpen)
        self._setButtonVisibility()

        # Assemble
        # ========

        # Custom: 2026-12-27 船长定欢迎窗版式：logo 与「云桴写作」一起挪到左列，
        # 右列整块交给表单。表单因此从窗口顶部起排（原来被名称和版本压掉约一百像素），
        # 高度和行间距才放得开。
        # Custom: 2026-12-27 修正按钮行与表单块的关系：原型里三个按钮右对齐在
        # 表单床块的右侧区域内，不是贴窗口右下角。这里让按钮行与新建页表单
        # 同宽（FORM_WIDTH）、同一左边界，弹簧把按钮推到块内右侧。
        # Custom: 2026-12-27 船长圈出左侧那条留白说「上下左右应该都是这个宽度」：
        # 标题到内容区上边、按钮行到内容区下边，都改成和左右同一个 PAGE_PAD，
        # 不再单独给标题一档 5。
        self.innerBox = QVBoxLayout()
        self.innerBox.setSpacing(0)
        # Custom: 2026-12-27 船长圈出按钮行下面那一大块灰底说「下面好大空白，你上下
        # 居中一下」：卡片封顶后剩下的高度上下各分一半 —— 一半在卡片上面、一半在按钮
        # 下面，整块（卡片 + 按钮）就落在窗口中线附近，不再一头沉到底。
        self.topGapItem = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.innerBox.addSpacerItem(self.topGapItem)
        self.innerBox.addSpacing(PAGE_PAD)
        self.innerBox.addWidget(self.mainStack, 1)
        self.innerBox.addSpacing(PAGE_PAD)

        self.btnBody = QWidget(self)
        self.btnBody.setContentsMargins(0, 0, 0, 0)
        self.btnBody.setLayout(self.btnBox)
        self.innerBox.addWidget(self.btnBody, 0, QtAlignLeft)
        # Custom: 2026-12-27 按钮行紧跟卡片下沿，剩下的高度一半在上一半在下（见 topGapItem）。
        self.gapItem = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.innerBox.addSpacerItem(self.gapItem)

        self.leftBox = QVBoxLayout()
        self.leftBox.setContentsMargins(0, 0, 0, 0)
        self.leftBox.addStretch(1)
        self.leftBox.addWidget(self.nwLogo, 0, QtAlignHCenter)
        self.leftBox.addSpacing(8)
        self.leftBox.addWidget(self.nwLabel, 0, QtAlignHCenter)
        self.leftBox.addWidget(self.nwInfo, 0, QtAlignHCenter)
        self.leftBox.addStretch(1)

        # Custom: 2026-12-27 船长定「整个就是表单」，左列标识块整条不进布局，
        # 窗口只留表单和底部按钮。标题栏本身已有图标和「欢迎使用」，
        # 版本号在「帮助 → 版本说明」里看得到，这里不再重复。
        self.outerBox = QHBoxLayout()
        self.outerBox.addLayout(self.innerBox, 1)
        # Custom: 2026-12-27 上下留白从 28 收到 16：内容区四边改成统一 24 之后，
        # 默认窗口高度放不下，先从窗口边到内容区的这段（不是内容区的留白）省出来，
        # 保证 800×550 仍不出滚动条。
        self.outerBox.setContentsMargins(40, 16, 40, 16)

        # 这三个已不进布局，必须显式隐藏：它们仍以本窗为父，不隐藏就留在
        # (0, 0) 叠在列表和表单上方，表现为一块撕不开的残影。
        self.nwLogo.hide()
        self.nwLabel.hide()
        self.nwInfo.hide()

        self.setLayout(self.outerBox)
        self.setSizeGripEnabled(True)

        # Custom: 2026-12-27 构造期间那次 resizeEvent 早于按钮行与表单页建好，
        # 这里补下发一次，按钮行与表单块从一开头就是同一个宽度。
        self._fitBlockWidth()
        # Custom: 2026-12-27 卡片高度也要在构造末尾测一次，否则首帧还是拉满。
        self._fitPanels()
        QTimer.singleShot(0, self._fitPanels)

        logger.debug("Ready: GuiWelcome")

    def __del__(self) -> None:  # pragma: no cover
        """Class destructor."""
        logger.debug("Delete: GuiWelcome")

    ##
    #  Events
    ##

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Keep the button row and the form block on one shared width.

        Custom: 2026-12-27 按钮行与新建页表单要共用一个右边界，两边都限宽
        FORM_WIDTH；窗口窄于 620+左右留白时两者都得跟着缩，所以宽度只在这
        一处算（窗口宽减两侧 40 留白），算完同时下发给按钮行和表单块，
        免得一边 620、一边 570，右边界又错开。
        """
        super().resizeEvent(event)
        self._fitBlockWidth()
        return

    def _fitBlockWidth(self) -> None:
        """Apply the shared widths to the button row and the form block.

        Custom: 2026-12-27 船长在 800 宽那张图上圈了三处：
        一是版心离字太近 —— 内容不能贴着面板左边，左右要各留 PAGE_PAD；
        二是按钮行右侧还空着一大片 —— 按钮要贴到留白后的右边界，别停在
        620 的块边上；
        所以按钮行按「可用宽度减两侧留白」取宽，表单块另外按 FORM_WIDTH
        再限一道（输入框依旧是窄的，跟原型一样）。

        构造过程中就会来一次 resizeEvent，那时表单页还没建出来，只在事件里
        下发会漏掉这一次；所以 __init__ 末尾再主动调一遍。
        """
        avail = max(320, self.width() - 80)
        # Custom: 2026-12-27 船长圈出左侧留白说「上下左右应该都是这个宽度」，
        # 并给创建键画了向右的箭头：内容块不再限宽 FORM_WIDTH，直接铺满
        # 「可用宽度减两侧留白」，按钮行跟着贴到同一条右边线上。
        # Custom: 2026-12-27 留 4 像素保险：块宽按「可用宽度减两侧 PAGE_PAD」算时，
        # 卡片刚好等于视口宽，四舍五入一有零头就冒出横向滚动条（实测 817 宽窗口，
        # 表单 1480 设备像素 vs 视口 1448）。少算 4 就永远有余量。
        blockWidth = max(320, avail - 2 * PAGE_PAD - 4)
        # Custom: 2026-12-27 船长放大看按钮右侧那条空隙说「我看着很宽啊」：按钮行
        # 不再留 PAGE_PAD，右边缘直接顶到内容区右边线（左侧仍从 PAGE_PAD 起）。
        btnWidth = PAGE_PAD + blockWidth + PAGE_PAD
        if hasattr(self, "btnBody"):
            self.btnBody.setFixedWidth(btnWidth)
        # Custom: 2026-12-27 表单块挂在 tabNew.projectForm 上，不是 GuiWelcome 自己的
        # 属性；原先写成 hasattr(self, "projectForm") 永远为假，块宽一直停在初值
        # FORM_WIDTH=620，按钮行却按满宽走，两边右边界差出 180 逻辑像素。
        if hasattr(self, "tabNew") and hasattr(self.tabNew, "projectForm"):
            self.tabNew.projectForm.setBlockWidth(blockWidth)
        self._fitPanels()
        return

    def _fitPanels(self) -> None:
        """Let the content card hug its content instead of filling the window.

        Custom: 2026-12-27 船长在整页图上圈出卡片左下那一大块空白，写「底部和
        小说笔记距离左边的宽度一致，为位置笔记添加文件夹那一行」：卡片下沿不再
        跟着窗口高度走，改成「最后一行底下留一段空白，宽度等于那一行距卡片左边
        的宽度」。窗口再高，多出来的灰底留在卡片外面。
        高度按内容自然高度加这段留白算，但不超过可用高度 —— 800x550 那种小窗
        里放不下就只到视口，宁可下沿留白变小，也不给页面加纵向滚动条。
        """
        page = self.mainStack.currentWidget()
        if page is None:
            return
        pad = PAGE_PAD
        hint = page.sizeHint().height()
        if page is getattr(self, "tabNew", None) and hasattr(page, "projectForm"):
            hint = page.projectForm.contentHeight()
            pad = page.projectForm.bottomPad(page)
        room = self.height() - 32 - 2 * PAGE_PAD - self.btnBody.sizeHint().height()
        # Custom: 2026-12-27 只设上限、不设下限：下限会被布局算进窗口最小尺寸，
        # 而这里的高度又是从窗口高度反推的，一设下限窗口就再也缩不回去了。
        height = max(120, min(room, hint + pad))
        self.mainStack.setMaximumHeight(height)
        # 剩下的高度上下各一半，卡片 + 按钮这一整块就居中了。
        slack = max(0, room - height)
        top = slack // 2
        if hasattr(self, "topGapItem"):
            self.topGapItem.changeSize(
                0, top, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
            )
        if hasattr(self, "gapItem"):
            self.gapItem.changeSize(
                0,
                slack - top,
                QSizePolicy.Policy.Minimum,
                QSizePolicy.Policy.Fixed,
            )
        return

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the window background.

        Custom: 2026-12-27 船长定去掉插画背景，改纯色。原来底部叠一张
        欢迎插画，配上左列 logo 显得花；现在整窗只填主题的窗口底色，
        深浅两套主题都跟着走。
        """
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().color(QPalette.ColorRole.Window))
        painter.end()
        super().paintEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Capture the user closing the window and save settings."""
        self._saveSettings()
        event.accept()
        self.softDelete()

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _showBlankProjectPage(self) -> None:
        """Show the new project page in blank, no-template mode."""
        self._enterNewProjectPage(template=False)

    @pyqtSlot()
    def _showTemplateProjectPage(self) -> None:
        """Show the new project page in template mode."""
        self._enterNewProjectPage(template=True)

    def _enterNewProjectPage(self, template: bool) -> None:
        """Switch to the new project page and set blank or template mode."""
        self.mainStack.setCurrentWidget(self.tabNew)
        self._setButtonVisibility()
        self.tabNew.enterForm(template=template)
        # Custom: 2026-12-27 换页后内容高度变了，卡片要重新量一次。
        self._fitPanels()

    @pyqtSlot()
    def _showOpenProjectPage(self) -> None:
        """Show the open exiting project page."""
        self.mainStack.setCurrentWidget(self.tabOpen)
        self._setButtonVisibility()
        # Custom: 2026-12-27 列表页的卡片同样按内容撑。
        self._fitPanels()

    @pyqtSlot()
    def _browseForProject(self) -> None:
        """Browse for a project to open."""
        if path := SHARED.getProjectFolder(self, CONFIG.homePath()):
            self._openProjectPath(path)

    @pyqtSlot()
    def _openSelectedItem(self) -> None:
        """Open the currently selected project item."""
        if self.mainStack.currentWidget() == self.tabOpen:
            self.tabOpen.openSelectedItem()

    @pyqtSlot(Path)
    def _openProjectPath(self, path: Path) -> None:
        """Emit a project open signal."""
        if isinstance(path, Path):
            # Hide before emitting the open project signal so that any
            # close/backup dialogs don't pop up over it.
            self.hide()
            self.openProjectRequest.emit(path)
        self.close()

    ##
    #  Internal Functions
    ##

    def _saveSettings(self) -> None:
        """Save the user GUI settings."""
        logger.debug("Saving State: GuiWelcome")
        CONFIG.setWelcomeWinSize(self.geometry())

    def _setButtonVisibility(self) -> None:
        """Change the visibility of the dialog buttons."""
        listMode = self.mainStack.currentWidget() == self.tabOpen
        self.btnList.setVisible(not listMode)
        self.btnBlank.setVisible(listMode)
        self.btnTemplate.setVisible(listMode)
        self.btnBrowse.setVisible(listMode)
        self.btnCreate.setVisible(not listMode)
        self.btnOpen.setVisible(listMode)
        if listMode:
            self.btnOpen.setFocus()
        else:
            self.btnCreate.setFocus()


class _OpenProjectPage(QWidget):
    openProjectRequest = pyqtSignal(Path)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        # Panel Background
        baseCol = self.palette().base().color()
        baseCol.setAlpha(PANEL_ALPHA)
        basePalette = self.palette()
        basePalette.setColor(QPalette.ColorRole.Base, baseCol)

        # List View
        self.listModel = _ProjectListModel(self)
        self.itemDelegate = _ProjectListItem(self)

        self.listWidget = QListView(self)
        self.listWidget.setItemDelegate(self.itemDelegate)
        self.listWidget.setModel(self.listModel)
        self.listWidget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.listWidget.setFrameStyle(QFrame.Shape.NoFrame)
        self.listWidget.setPalette(basePalette)
        self.listWidget.clicked.connect(self._projectSelected)
        self.listWidget.doubleClicked.connect(self._projectDoubleClicked)
        self.listWidget.customContextMenuRequested.connect(self._openContextMenu)

        if selectionModel := self.listWidget.selectionModel():  # pragma: no branch
            selectionModel.currentChanged.connect(self._selectionChange)

        # Info / Tool
        self.aMissing = QAction(self)
        self.aMissing.setIcon(SHARED.theme.getIcon("alert_warn:warning"))
        self.aMissing.setToolTip(self.tr("The project path is not reachable."))

        self.selectedPath = QLineEdit(self)
        self.selectedPath.setReadOnly(True)
        self.selectedPath.setFrame(False)
        self.selectedPath.setPalette(basePalette)
        self.selectedPath.setTextMargins(4, 4, 4, 4)
        self.selectedPath.addAction(self.aMissing, QLineEdit.ActionPosition.TrailingPosition)
        self._trPath = self.tr("Path")

        self.keyEnter = QShortcut(self.listWidget)
        self.keyEnter.setKeys([QtKeyEnter, QtKeyReturn])
        self.keyEnter.setContext(QtWidgetShortcut)
        self.keyEnter.activated.connect(self.openSelectedItem)

        self.keyDelete = QShortcut(self)
        self.keyDelete.setKey("Del")
        self.keyDelete.activated.connect(self._deleteSelectedItem)

        # Assemble
        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.listWidget)
        self.outerBox.addWidget(self.selectedPath)
        self.outerBox.setContentsMargins(0, 0, 0, 0)

        self.setLayout(self.outerBox)

        self._selectFirstItem()

    ##
    #  Events
    ##

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        """Capture key press events."""
        if event and event.key() in (QtKeyUp, QtKeyDown):
            self.listWidget.setFocus()
            self.listWidget.keyPressEvent(event)
        else:
            super().keyPressEvent(event)

    ##
    #  Public Slots
    ##

    @pyqtSlot()
    def openSelectedItem(self) -> None:
        """Open the currently selected project item."""
        if (sel := self.listWidget.selectedIndexes()) and (entry := self.listModel.entry(sel[0])):
            self._processOpenProjectRequest(entry.path)

    ##
    #  Private Slots
    ##

    @pyqtSlot(QModelIndex, QModelIndex)
    def _selectionChange(self, current: QModelIndex, previous: QModelIndex) -> None:
        """Process user changing which item is selected."""
        self._projectSelected(current)

    @pyqtSlot(QModelIndex)
    def _projectSelected(self, index: QModelIndex) -> None:
        """Process single click on project item."""
        value = entry.path if (entry := self.listModel.entry(index)) else ""
        value = "" if value == SAMPLE_KEY else value
        text = f"{self._trPath}: {value}"
        self.selectedPath.setText(text)
        self.selectedPath.setToolTip(text)
        self.selectedPath.setCursorPosition(0)
        self.aMissing.setVisible(value != "" and not safeIsFile(Path(value) / nwFiles.PROJ_FILE))

    @pyqtSlot(QModelIndex)
    def _projectDoubleClicked(self, index: QModelIndex) -> None:
        """Process double click on project item."""
        if entry := self.listModel.entry(index):
            self._processOpenProjectRequest(entry.path)

    @pyqtSlot()
    def _deleteSelectedItem(self) -> None:
        """Delete the currently selected project item."""
        if (sel := self.listWidget.selectedIndexes()) and (entry := self.listModel.entry(sel[0])):
            text = self.tr("Remove '{0}' from the recent projects list? The project files will not be deleted.").format(
                entry.title
            )
            if SHARED.question(text):
                self.listModel.removeEntry(sel[0])
            self._selectFirstItem()

    @pyqtSlot("QPoint")
    def _openContextMenu(self, pos: QPoint) -> None:
        """Open the custom context menu."""
        ctxMenu = QMenu(self)
        ctxMenu.setObjectName("ContextMenu")  # Used for testing
        action = qtAddAction(ctxMenu, self.tr("Open Project"))
        action.triggered.connect(self.openSelectedItem)
        action = qtAddAction(ctxMenu, self.tr("Remove Project"))
        action.triggered.connect(self._deleteSelectedItem)
        ctxMenu.exec(self.mapToGlobal(pos))
        ctxMenu.setParent(None)

    ##
    #  Internal Functions
    ##

    def _processOpenProjectRequest(self, path: str) -> None:
        """Process an open project request which may involve create."""
        if path == SAMPLE_KEY:
            if location := SHARED.getProjectFolder(self, CONFIG.homePath()):
                sample = location / SAMPLE_NAME
                data = {
                    "name": SAMPLE_NAME,
                    "path": sample,
                    "sample": True,
                }
                builder = ProjectBuilder()
                if builder.buildProject(data):
                    self.openProjectRequest.emit(sample)
            else:
                SHARED.error(self.tr("You must select a location for the example project."))
                return
        else:
            self.openProjectRequest.emit(Path(path))

    def _selectFirstItem(self) -> None:
        """Select the first item, if any are available."""
        index = self.listModel.index(0)
        self.listWidget.setCurrentIndex(index)
        self._projectSelected(index)


class _ProjectListItem(QStyledItemDelegate):
    __slots__ = ("_dFont", "_dPen", "_hPx", "_icon", "_pPx", "_tFont")

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        fPx = SHARED.theme.fontPixelSize
        tPx = SHARED.theme.fontPixelSizeLarge
        iPx = tPx + fPx

        self._pPx = (iPx + 4, tPx + 4)  # Painter coordinates
        self._hPx = 8 + tPx + fPx  # Fixed height

        self._tFont = SHARED.theme.guiFontLargeB
        self._dFont = SHARED.theme.guiFont
        self._dPen = QPen(SHARED.theme.helpText)

        self._icon = SHARED.theme.getPixmap("proj_nwx", iPx, iPx)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        """Paint a project entry on the canvas."""
        if isinstance(entry := index.data(QtDisplayRole), _ProjectListEntry):  # pragma: no branch
            rect = option.rect
            tFlag = Qt.TextFlag.TextSingleLine
            x, y = self._pPx

            painter.save()
            if bool(option.state & QtSelected):
                painter.setOpacity(0.25)
                painter.fillRect(rect, QApplication.palette().text())
                painter.setOpacity(1.0)

            direction = option.direction
            iconRect = QStyle.visualRect(direction, rect, QRect(QPoint(2, rect.top() + 6), self._icon.size()))
            painter.drawPixmap(iconRect.topLeft(), self._icon)
            painter.setFont(self._tFont)
            painter.drawText(QStyle.visualRect(direction, rect, rect.adjusted(x, 4, 0, 0)), tFlag, entry.title)
            painter.setFont(self._dFont)
            painter.setPen(self._dPen)
            painter.drawText(QStyle.visualRect(direction, rect, rect.adjusted(x, y, 0, 0)), tFlag, entry.details)
            painter.restore()

    def sizeHint(self, opt: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        """Set the size hint to fixed height."""
        return QSize(0, self._hPx)


class _ProjectListEntry(NamedTuple):
    title: str
    path: str
    details: str
    accessible: str


class _ProjectListModel(QAbstractListModel):
    __slots__ = ("_data",)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent=parent)

        self._data: list[_ProjectListEntry] = []

        words = self.tr("Word Count")
        opened = self.tr("Last Opened")
        records = sorted(CONFIG.recentProjects.listEntries(), key=lambda x: x[3], reverse=True)
        for path, title, count, time in records:
            when = CONFIG.localDate(datetime.fromtimestamp(time))
            self._data.append(
                _ProjectListEntry(
                    title=title,
                    path=path,
                    details=f"{opened}: {when}, {words}: {formatInt(count)}",
                    accessible=f"{title}, {opened} {when}, {words} {formatInt(count)}",
                )
            )

        if not self._data:
            details = self.tr("Select to create an example project")
            self._data.append(
                _ProjectListEntry(title=SAMPLE_NAME, path=SAMPLE_KEY, details=details, accessible=details)
            )

    def rowCount(self, parent: QModelIndex | None = None) -> int:
        """Return the size of the model."""
        return len(self._data)

    def entry(self, index: QModelIndex) -> _ProjectListEntry | None:
        """Return an entry in the model."""
        if index.isValid() and 0 <= (idx := index.row()) < len(self._data):
            return self._data[idx]
        return None

    def data(self, index: QModelIndex, role: Qt.ItemDataRole) -> _ProjectListEntry | str | None:
        """Return data for an individual item."""
        if entry := self.entry(index):
            if role == QtDisplayRole:
                return entry
            elif role == QtAccessibleTextRole:
                return entry.accessible
        return None

    def removeEntry(self, index: QModelIndex) -> bool:
        """Remove an entry in the model."""
        if entry := self.entry(index):
            self.beginRemoveRows(index.parent(), index.row(), index.row())
            self._data.pop(index.row())
            self.endRemoveRows()
            CONFIG.recentProjects.remove(entry.path)
            return True
        return False


class _NewProjectPage(QWidget):
    openProjectRequest = pyqtSignal(Path)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        # Main Form
        # =========

        self.projectForm = _NewProjectForm(self)

        self.scrollArea = QScrollArea(self)
        self.scrollArea.setWidget(self.projectForm)
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.setHorizontalScrollBarPolicy(QtScrollAsNeeded)
        self.scrollArea.setVerticalScrollBarPolicy(QtScrollAsNeeded)

        # Assemble
        # ========

        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.scrollArea)
        self.outerBox.setContentsMargins(0, 0, 0, 0)

        self.setLayout(self.outerBox)

        # Styles
        # ======

        base = self.palette().base().color()
        base.setAlpha(PANEL_ALPHA)

        panelPalette = self.palette()
        panelPalette.setColor(QPalette.ColorRole.Base, base)
        panelPalette.setColor(QPalette.ColorRole.Window, base)

        self.scrollArea.setFrameStyle(QFrame.Shape.NoFrame)
        self.scrollArea.setPalette(panelPalette)
        self.projectForm.setPalette(panelPalette)

    ##
    #  Public Functions
    ##

    def enterForm(self, template: bool = False) -> None:
        """Prepare the form for a new project, blank or from a template."""
        self.projectForm.setFillMode(template=template)
        self.projectForm.enterForm()

    ##
    #  Public Slots
    ##

    @pyqtSlot()
    def createNewProject(self) -> None:
        """Create a new project from the data in the form."""
        data = self.projectForm.getProjectData()
        if not data.get("name"):
            SHARED.error(self.tr("A project name is required."))
            return
        if self.projectForm.needsTemplate():
            SHARED.error(
                self.tr(
                    "还没有选择模板文件夹。把上面「预填小说」选成「模板文件夹…」挑一个，"
                    "或回到列表改用「空白小说」。"
                )
            )
            return
        builder = ProjectBuilder()
        if builder.buildProject(data) and (path := builder.projPath):
            self.openProjectRequest.emit(path)
        return


class _NewProjectForm(QWidget):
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
        iSz = SHARED.theme.baseIconSize

        # Project Settings
        # ================

        # Project Name
        self.projName = QLineEdit(self)
        self.projName.setMaxLength(200)
        self.projName.setPlaceholderText(self.tr("你的小说名称"))
        self.projName.textChanged.connect(self._updateProjPath)

        # Custom: 2026-12-27 按船长的原型图标必填。星号在译文之后再加，
        # 不能写成 tr("*项目名称")——整条映射对不上，会掉回英文原文。
        self.projNameLabel = QLabel("*" + self.tr("Project Name"), self)
        self.projNameLabel.setBuddy(self.projName)

        # Author
        self.projAuthor = QLineEdit(self)
        self.projAuthor.setMaxLength(200)
        self.projAuthor.setPlaceholderText(self.tr("作者名称，选填"))
        self.projAuthor.setText(CONFIG.lastAuthor)

        self.projAuthorLabel = QLabel(self.tr("Author"), self)
        self.projAuthorLabel.setBuddy(self.projAuthor)

        # Project Path
        self.projPath = QLineEdit(self)
        self.projPath.setReadOnly(True)

        # Custom: 2026-12-27 按原型把文件夹小图标换成文字按钮「选择存储位置」。
        self.browsePath = SHARED.theme.getStandardButton(nwStandardButton.BROWSE, self)
        self.browsePath.setText(self.tr("选择存储位置"))
        self.browsePath.setToolTip(self.tr("选择存储位置"))
        self.browsePath.clicked.connect(self._doBrowse)

        self.projPathLabel = QLabel(self.tr("Project Path"), self)
        self.projPathLabel.setBuddy(self.projPath)
        self.projPathLabel.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.pathBox = QHBoxLayout()
        self.pathBox.setContentsMargins(0, 0, 0, 0)
        # Custom: 2026-12-27 船长定「选择存储位置距离框 5 像素」：原来按钮左边线
        # 和路径框右边线贴在一起（实测 0 间距），这里给 LABEL_GAP。
        self.pathBox.setSpacing(LABEL_GAP)
        # Custom: 2026-12-27 船长定「存储位置的文本框和作者长度一致」。这一行不用
        # QFormLayout 的标签列：路径框要固定 520，后面还跟一个「选择存储位置」，
        # 两样放进表单字段格时格子按 520 算，按钮会叠到框上（实测重叠 134 设备像素）。
        # 所以这一行整行自己排：手工占位标签（宽度由 _applyBlockWidth 对齐标签列）
        # ＋ 路径框 ＋ 按钮 ＋ 弹簧。
        self.pathBox.addWidget(self.projPathLabel)
        self.pathBox.addWidget(self.projPath)
        self.pathBox.addWidget(self.browsePath)
        self.pathBox.addStretch(1)

        self.pathRowWidget = QWidget(self)
        self.pathRowWidget.setLayout(self.pathBox)

        # Prefill / Template
        self.projFillCombo = QComboBox(self)
        self.projFillCombo.addItem(self.tr("Create a fresh project"))  # IDX_BLANK
        self.projFillCombo.addItem(self.tr("Create an example project"))  # IDX_SAMPLE
        self.projFillCombo.addItem(self.tr("模板文件夹…"))  # IDX_TEMPLATE
        self.projFillCombo.addItem(self.tr("Copy an existing project"))  # IDX_COPY
        self.projFillCombo.currentIndexChanged.connect(self._fillChanged)

        self.projFill = QLineEdit(self)
        self.projFill.setReadOnly(True)
        self.projFill.setVisible(False)

        self.fillBox = QHBoxLayout()
        self.fillBox.addWidget(self.projFillCombo, 1)
        self.fillBox.addWidget(self.projFill, 2)

        self.projFillLabel = QLabel(self.tr("预填小说"), self)
        self.projFillLabel.setBuddy(self.projFillCombo)

        # Project Form
        # Custom: 2026-12-27 一行人压紧，三处标题间距 16→12，表单行距收到 8，
        # 目的是让整页在 820×600 里不出现滚动条。控件与项数一项没动。
        # 船长后来按原型补了一条：标签右对齐、控件限宽，别把输入框拉满整窗。
        self.projectForm = QFormLayout()
        self.projectForm.setAlignment(QtAlignLeft)
        self.projectForm.setLabelAlignment(QtAlignRightMiddle)
        # Custom: 2026-12-27 船长拿参考图定行间距：四行之间要拉开，40~50 设备
        # 像素，本机 200% 缩放即 20 逻辑像素（ROW_GAP）。
        self.projectForm.setVerticalSpacing(ROW_GAP)
        # Custom: 2026-12-27 船长定「标签和框之间 5 像素」：原来标签右边缘和输入框
        # 左边线贴在一起（实测 0 间距），这里给每行留 LABEL_GAP。
        self.projectForm.setHorizontalSpacing(LABEL_GAP)
        self.projectForm.addRow(self.projFillLabel, self.fillBox)
        self.projectForm.addRow(self.projNameLabel, self.projName)
        self.projectForm.addRow(self.projAuthorLabel, self.projAuthor)
        # Custom: 2026-12-27 路径这一行整行铺开（自带标签），理由见 pathBox 处注释。
        self.projectForm.addRow(self.pathRowWidget)

        # Custom: 2026-12-27 按原型把四个输入区限宽到 520，右侧留白，
        # 免得窗口一宽就变成一根长条。
        # Custom: 2026-12-27 船长定「存储位置的文本框和作者长度一致」：路径框和上面
        # 三行同一个限宽 520，宽出来的那截留给「选择存储位置」按钮，不再和它平分。
        for _w in (self.projFillCombo, self.projName, self.projAuthor, self.projPath):
            _w.setMaximumWidth(520)
        self.projPath.setMinimumWidth(520)

        # Chapters and Scenes
        # ===================

        self.numChapters = NSpinBox(self, minVal=0, maxVal=200)
        self.numChapters.setFixedNumbersWidth(3)
        self.numChapters.setValue(0)
        self.numChapters.setToolTip(self.tr("Set to 0 to only add scenes"))

        self.chapterBox = NWrappedWidgetBox(self.tr("Add {0} chapter documents"), self.numChapters)
        self.chapterBox.addStretch(1)

        self.numScenes = NSpinBox(self, minVal=0, maxVal=200)
        self.numScenes.setFixedNumbersWidth(3)
        self.numScenes.setValue(0)

        # Custom: 2026-12-27 按原型把「将」改成「添加」，两行都是「添加…」。
        self.sceneBox = NWrappedWidgetBox(self.tr("添加 {0} 场景文档（到每个章节）"), self.numScenes)
        self.sceneBox.addStretch(1)

        self.novelForm = QVBoxLayout()
        self.novelForm.setContentsMargins(0, 0, 0, 0)
        self.novelForm.setSpacing(10)

        # Custom: 2026-12-27 按原型把这两行缩进一格：船长的图里「添加」不顶版心左边，
        # 数字框要落在上面四行的输入列上。控件不变，两行仍各占一行。
        self.chapterRow = QHBoxLayout()
        self.chapterRow.setContentsMargins(0, 0, 0, 0)
        self.chapterRow.addSpacing(INFILL_INDENT)
        self.chapterRow.addLayout(self.chapterBox)

        self.sceneRow = QHBoxLayout()
        self.sceneRow.setContentsMargins(0, 0, 0, 0)
        self.sceneRow.addSpacing(INFILL_INDENT)
        self.sceneRow.addLayout(self.sceneBox)

        self.novelForm.addLayout(self.chapterRow)
        self.novelForm.addLayout(self.sceneRow)

        # Project Notes
        # =============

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

        # Custom: 2026-12-27 船长看截图指出「左右分列却混着、没对齐」。
        # 网格按内容定列宽，两列宽度不等，开关就没落在一条线上；单靠
        # setColumnStretch 只分剩余空间，改不了列宽本身。现在两列各自
        # 是一个定宽容器、内部是「标签 + 弹簧 + 开关」的行，于是同一列
        # 两行的开关必然同 x，左右两列也等宽。文字仍是上游那四条，一字未改。
        self.notesForm = QHBoxLayout()
        # Custom: 2026-12-27 船长定「为位置笔记添加离版心 5 像素」：两列整体
        # 右移一档，不再压在版心左边线上。
        # Custom: 2026-12-27 船长定「笔记两行和章节场景的『添加』两字左对齐」：
        # 笔记行也从 INFILL_INDENT 起排，后面的开关、右列顺延即可。
        self.notesForm.setContentsMargins(INFILL_INDENT, 0, 0, 0)
        self.notesForm.setSpacing(72)

        def _addNoteRow(col: QVBoxLayout, text: str, switch: NSwitch) -> None:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            row.addWidget(QLabel(text, self))
            row.addStretch(1)
            row.addWidget(switch)
            col.addLayout(row)

        self.notesColA = QVBoxLayout()
        self.notesColA.setContentsMargins(0, 0, 0, 0)
        self.notesColA.setSpacing(8)
        _addNoteRow(self.notesColA, self.tr("Add a folder for plot notes"), self.addPlot)
        _addNoteRow(self.notesColA, self.tr("Add a folder for location notes"), self.addWorld)

        self.notesColB = QVBoxLayout()
        self.notesColB.setContentsMargins(0, 0, 0, 0)
        self.notesColB.setSpacing(8)
        _addNoteRow(self.notesColB, self.tr("Add a folder for character notes"), self.addChar)
        _addNoteRow(self.notesColB, self.tr("Add example notes to the above"), self.addNotes)

        self.notesColAWidget = QWidget(self)
        self.notesColAWidget.setContentsMargins(0, 0, 0, 0)
        self.notesColAWidget.setLayout(self.notesColA)

        self.notesColBWidget = QWidget(self)
        self.notesColBWidget.setContentsMargins(0, 0, 0, 0)
        self.notesColBWidget.setLayout(self.notesColB)

        # Custom: 2026-12-27 两列取同一宽度，取的是两列自然宽度里大的那个，
        # 所以开关紧跟在本列最长那条文字后面（原型就是这个关系：开关贴列右），
        # 又因为两列等宽，左列与右列的开关也落在同一条竖线上。
        # 用最小宽度而不是固定宽度，字号变大时列跟着长，文字不会被挤掉。
        self.colWidth = max(
            NOTES_COL_WIDTH,
            self.notesColAWidget.sizeHint().width(),
            self.notesColBWidget.sizeHint().width(),
        )
        self.notesColAWidget.setMinimumWidth(self.colWidth)
        self.notesColBWidget.setMinimumWidth(self.colWidth)

        self.notesForm.addWidget(self.notesColAWidget)
        self.notesForm.addWidget(self.notesColBWidget)
        self.notesForm.addStretch(1)

        # Assemble
        # ========

        self.lblChSc = NColorLabel(self.tr("Chapters and Scenes"), self, scale=1.15, bold=True)
        # Custom: 2026-12-27 按原型改名，只动字面，功能不变。
        self.lblNotes = NColorLabel(self.tr("小说笔记"), self, scale=1.15, bold=True)
        self.lblNew = NColorLabel(self.tr("Create New Project"), self, scale=1.15, bold=True)

        # Custom: 2026-12-27 间距按原型定节奏：标题与它下面第一行留 TITLE_GAP，
        # 分组之间空一档（28），分组标题贴着自己的内容（TITLE_GAP）。
        # 原来是三处都 12，看着既没有分组感、标题也不贴内容；
        # 后来船长圈图说标题与首行 6 太近，于是单独拆出 TITLE_GAP。
        self.extraBox = QVBoxLayout()
        self.extraBox.setContentsMargins(0, 0, 0, 0)
        self.extraBox.setSpacing(0)
        self.extraBox.addWidget(self.lblChSc)
        self.extraBox.addSpacing(TITLE_GAP)
        self.extraBox.addLayout(self.novelForm)
        self.extraBox.addSpacing(GROUP_GAP)
        self.extraBox.addWidget(self.lblNotes)
        self.extraBox.addSpacing(TITLE_GAP)
        self.extraBox.addLayout(self.notesForm)

        self.extraWidget = QWidget(self)
        self.extraWidget.setLayout(self.extraBox)
        self.extraWidget.setContentsMargins(0, 0, 0, 0)

        self.formBox = QVBoxLayout()
        # Custom: 2026-12-27 船长圈标题说「四个字距版心和左侧距版心一样宽」：内容区
        # 顶部也要留 PAGE_PAD（原来 0，标题几乎贴着卡片上边）。
        self.formBox.setContentsMargins(0, PAGE_PAD, 0, 0)
        self.formBox.setSpacing(0)
        self.formBox.addWidget(self.lblNew)
        self.formBox.addSpacing(TITLE_GAP)
        self.formBox.addLayout(self.projectForm)
        self.formBox.addSpacing(GROUP_GAP)
        self.formBox.addWidget(self.extraWidget)
        self.formBox.addStretch(1)

        # Custom: 2026-12-27 按原型把整块表单限宽并靠左，右侧留白。
        # 不限宽的话窗口一宽，输入框和笔记两列都被拉成一条长带，看着还是散。
        # 底部按钮行用的是同一个 FORM_WIDTH，两者右边界才对得上。
        # 注意：这里不靠「把容器设成定宽」来限宽。容器放在左对齐的布局里时，
        # 布局只按 sizeHint 取宽，setFixedWidth 会被忽略（实测 620 不生效）。
        # 现在容器铺满整页，改用 formBox 的右边距把内容压到 FORM_WIDTH 以内，
        # 块右边界由 setBlockWidth() 每次算出来。
        self.formBody = QWidget(self)
        self.formBody.setContentsMargins(0, 0, 0, 0)
        self.formBody.setLayout(self.formBox)

        self.blockWidth = FORM_WIDTH

        self.rootBox = QHBoxLayout()
        self.rootBox.setContentsMargins(0, 0, 0, 0)
        self.rootBox.addWidget(self.formBody, 1)
        self.setLayout(self.rootBox)

        self._updateProjPath()
        self._updateFillInfo()

    ##
    #  Events
    ##

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Re-apply the block width when the page itself changes size."""
        super().resizeEvent(event)
        self._applyBlockWidth()
        return

    ##
    #  Public Functions
    ##

    def setBlockWidth(self, width: int) -> None:
        """Set the width of the whole form block.

        Custom: 2026-12-27 由欢迎窗统一下发同一个宽度，按钮行与表单块才不会
        各按各的算式取宽、右边界错开。
        """
        self.blockWidth = max(320, width)
        self._applyBlockWidth()
        return

    def contentHeight(self) -> int:
        """Return the natural height of the form content.

        Custom: 2026-12-27 卡片不再拉满窗口，改按内容高度撑；这里给的是
        「标题到最后一行的正文高度」，不含卡片下沿那段留白。
        """
        return max(0, self.formBody.sizeHint().height())

    def bottomPad(self, page: QWidget | None = None) -> int:
        """Return the blank the card must keep below the last row.

        Custom: 2026-12-27 船长定「底部和小说笔记距离左边的宽度一致」：
        这段留白不填死数字，直接量出来 —— 笔记行距卡片左边的距离。
        量的是「页面」坐标（页面本身就是那张白卡片），不是表单自身坐标，
        因为滚动区与卡片之间还有几像素的边框，用自身坐标量会差一点。
        """
        target = page if page is not None else self
        inset = self.notesColAWidget.mapTo(target, QPoint(0, 0)).x()
        return max(PAGE_PAD, inset)

    def _applyBlockWidth(self) -> None:
        """Turn the target width into paddings on the form layout.

        Custom: 2026-12-27 左边统一留 PAGE_PAD（船长圈图：版心离字太近），
        右边按「页宽 − 留白 − 块宽」补足，块右边界才不会跟着窗口乱跑。
        """
        # Custom: 2026-12-27 用父控件（滚动区视口）的宽度算右边距，别用自己的
        # width()：自己的宽度又被最小宽度撑住，一旦变窄就锁死，横向滚动条再也
        # 收不回去。再留 2 像素余量，避免整数化后正好等于视口宽而出条。
        host = self.parentWidget()
        avail = host.width() if host is not None else self.width()
        slack = max(PAGE_PAD, avail - PAGE_PAD - self.blockWidth - 2)
        margins = self.formBox.contentsMargins()
        if margins.right() != slack or margins.left() != PAGE_PAD:
            self.formBox.setContentsMargins(
                PAGE_PAD, margins.top(), slack, margins.bottom()
            )
        self._fitPathRow()
        return

    def _fitPathRow(self) -> None:
        """Line the path row up with the form's label column.

        Custom: 2026-12-27 路径行是自己排的整行，标签宽度要跟三行表单的标签列同宽
        （右对齐），路径框固定 520 和作者框等长，按钮顺延到它右边；窗口太窄时
        路径框按剩余宽度缩，别把按钮挤出内容区。
        """
        labelCol = max(
            self.projFillLabel.sizeHint().width(),
            self.projNameLabel.sizeHint().width(),
            self.projAuthorLabel.sizeHint().width(),
        )
        if self.projPathLabel.width() != labelCol:
            self.projPathLabel.setFixedWidth(labelCol)
        btnW = self.browsePath.sizeHint().width()
        room = self.blockWidth - labelCol - 2 * LABEL_GAP - btnW
        pathW = max(320, min(520, room))
        if self.projPath.width() != pathW:
            self.projPath.setFixedWidth(pathW)
        # Custom: 2026-12-27 窄窗口里路径框得让位给按钮，这时上三行也收到同一个
        # 宽度，否则「等长」只在宽窗口成立。
        for _w in (self.projFillCombo, self.projName, self.projAuthor):
            if _w.maximumWidth() != pathW:
                _w.setMaximumWidth(pathW)
        return

    def enterForm(self) -> None:
        """Focus the project name field when entering the form."""
        self.projName.setFocus()
        self.projName.selectAll()

    def setFillMode(self, template: bool = False) -> None:
        """Reset the form to blank mode, or start the template flow."""
        if template:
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
        addPlot = self.addPlot.isChecked()
        addChar = self.addChar.isChecked()
        addWorld = self.addWorld.isChecked()
        if not (addPlot or addChar or addWorld):
            self.addNotes.setChecked(False)

    @pyqtSlot(int)
    def _fillChanged(self, index: int) -> None:
        """Dispatch a change of the prefill combo."""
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

    @pyqtSlot()
    def _setFillBlank(self) -> None:
        """Set fill mode to blank project."""
        self.projFillCombo.setCurrentIndex(self.IDX_BLANK)

    @pyqtSlot()
    def _setFillSample(self) -> None:
        """Set fill mode to sample project."""
        self.projFillCombo.setCurrentIndex(self.IDX_SAMPLE)

    @pyqtSlot()
    def _setFillCopy(self) -> None:
        """Set fill mode to copy project."""
        self.projFillCombo.setCurrentIndex(self.IDX_COPY)

    @pyqtSlot()
    def _setFillTemplate(self) -> None:
        """Set fill mode to a template folder."""
        self.projFillCombo.setCurrentIndex(self.IDX_TEMPLATE)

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
        """Move the combo back to the mode that is actually active."""
        self.projFillCombo.blockSignals(True)
        self.projFillCombo.setCurrentIndex(self._comboIndex)
        self.projFillCombo.blockSignals(False)

    def _updateFillInfo(self) -> None:
        """Update the prefill label, the path box and the extra options."""
        text = ""
        label = self.tr("预填小说")
        showPath = False
        if self._fillMode == self.FILL_BLANK:
            text = self.tr("空白小说（不用模板）")
        elif self._fillMode == self.FILL_SAMPLE:
            text = self.tr("示例小说")
        elif self._fillMode == self.FILL_COPY:
            showPath = True
            label = self.tr("模板")
            if self._copyPath is None:
                text = self.tr("还没选模板，选一个模板文件夹")
            elif self._copyIsTemplate:
                folder = self._copyPath.parent
                text = self.tr("模板：{0}").format(folder.name or str(folder))
            else:
                text = self.tr("复制自：{0}").format(str(self._copyPath))
        else:  # pragma: no cover
            pass

        self.projFillLabel.setText(label)
        self.projFill.setText(text)
        self.projFill.setToolTip(text)
        self.projFill.setCursorPosition(0)
        self.projFill.setVisible(showPath)
        self.extraWidget.setVisible(self._fillMode == self.FILL_BLANK)
