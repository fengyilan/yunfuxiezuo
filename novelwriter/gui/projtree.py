"""
novelWriter - GUI Project Tree
==============================

This file is a part of novelWriter.

Copyright (C) 2018 Veronica Berglyd Olsen and novelWriter contributors.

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

from contextlib import suppress
from enum import Enum

from PyQt6.QtCore import QModelIndex, QPoint, QSize, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QMouseEvent, QPalette, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QStackedWidget,
    QStyle,
    QTreeView,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from novelwriter import CONFIG, SHARED
from novelwriter.common import elide, qtAddAction, qtAddMenu, qtLambda, qtWeakLambda
from novelwriter.constants import nwLabels, nwStyles, nwUnicode, trConst
from novelwriter.core.coretools import DocDuplicator, DocMerger, DocSplitter
from novelwriter.core.item import ProjectItem
from novelwriter.dialogs.docmerge import GuiDocMerge
from novelwriter.dialogs.docsplit import GuiDocSplit
from novelwriter.dialogs.editlabel import GuiEditLabel
from novelwriter.dialogs.projectsettings import GuiProjectSettings
from novelwriter.enum import (
    nwChange,
    nwDocMode,
    nwItemClass,
    nwItemLayout,
    nwItemType,
    nwStandardButton,
)
from novelwriter.extensions.modified import NDialog, NFlatIconButton
from novelwriter.gui.projrow import L_GROUP, ProjectRowDelegate
from novelwriter.gui.rowdelegate import RowBandMixin, RowColourDelegate
from novelwriter.models.itemmodel import ProjectModel, ProjectNode
from novelwriter.types import (
    QtHeaderFixed,
    QtHeaderStretch,
    QtHeaderToContents,
    QtModShift,
    QtMouseLeft,
    QtRoleAccept,
    QtRoleReject,
    QtMouseMiddle,
    QtScrollAlwaysOff,
    QtScrollAsNeeded,
    QtSizeExpanding,
    QtSizeMinimum,
    QtWidgetShortcut,
)

logger = logging.getLogger(__name__)


class GuiProjectView(QWidget):
    """GUI: Project View.

    This is a wrapper class holding all the elements of the project
    tree. The core object is the project tree itself. Most methods
    available are mapped through to the project tree class.
    """

    openDocumentRequest = pyqtSignal(str, Enum, str, bool)
    projectSettingsRequest = pyqtSignal(int)
    selectedItemChanged = pyqtSignal(str)
    exportDocumentsRequest = pyqtSignal(list)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        # Build GUI
        self.projTree = GuiProjectTree(self)
        self.projBar = GuiProjectToolBar(self)
        self.projBar.setEnabled(False)

        # Assemble
        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.projBar, 0)
        self.outerBox.addWidget(self.projTree, 1)
        self.outerBox.setContentsMargins(0, 0, 0, 0)
        self.outerBox.setSpacing(0)

        self.setLayout(self.outerBox)

        # Keyboard Shortcuts
        self.keyMoveUp = QShortcut(self.projTree)
        self.keyMoveUp.setKey("Ctrl+Up")
        self.keyMoveUp.setContext(QtWidgetShortcut)
        self.keyMoveUp.activated.connect(self.projTree.moveItemUp)

        self.keyMoveDn = QShortcut(self.projTree)
        self.keyMoveDn.setKey("Ctrl+Down")
        self.keyMoveDn.setContext(QtWidgetShortcut)
        self.keyMoveDn.activated.connect(self.projTree.moveItemDown)

        # Custom: expand all, collapse all and the quick link popup. These
        # work anywhere in the window, and the menu shows no key text.
        self.keyExpand = QShortcut(self.projTree)
        self.keyExpand.setKey("Ctrl+Shift+E")
        self.keyExpand.setContext(Qt.ShortcutContext.WindowShortcut)
        self.keyExpand.activated.connect(self.projTree.expandAll)

        self.keyCollapse = QShortcut(self.projTree)
        self.keyCollapse.setKey("Ctrl+Shift+C")
        self.keyCollapse.setContext(Qt.ShortcutContext.WindowShortcut)
        self.keyCollapse.activated.connect(self.projTree.collapseAll)

        self.keyQuick = QShortcut(self.projTree)
        self.keyQuick.setKey("Ctrl+L")
        self.keyQuick.setContext(Qt.ShortcutContext.WindowShortcut)
        self.keyQuick.activated.connect(self.projBar.openQuickLinks)

        self.keyGoPrev = QShortcut(self.projTree)
        self.keyGoPrev.setKey("Alt+Up")
        self.keyGoPrev.setContext(QtWidgetShortcut)
        self.keyGoPrev.activated.connect(self.projTree.goToSiblingUp)

        self.keyGoNext = QShortcut(self.projTree)
        self.keyGoNext.setKey("Alt+Down")
        self.keyGoNext.setContext(QtWidgetShortcut)
        self.keyGoNext.activated.connect(self.projTree.goToSiblingDown)

        self.keyGoUp = QShortcut(self.projTree)
        self.keyGoUp.setKey("Alt+Left")
        self.keyGoUp.setContext(QtWidgetShortcut)
        self.keyGoUp.activated.connect(self.projTree.goToParent)

        self.keyGoDown = QShortcut(self.projTree)
        self.keyGoDown.setKey("Alt+Right")
        self.keyGoDown.setContext(QtWidgetShortcut)
        self.keyGoDown.activated.connect(self.projTree.goToFirstChild)

        self.keyContext = QShortcut(self.projTree)
        self.keyContext.setKey("Ctrl+.")
        self.keyContext.setContext(QtWidgetShortcut)
        self.keyContext.activated.connect(self.projTree.openContextMenu)

        self.keyOpenItem = QShortcut(self.projTree)
        self.keyOpenItem.setKeys(["Return", "Enter", "Shift+Return", "Shift+Enter"])
        self.keyOpenItem.setContext(QtWidgetShortcut)
        self.keyOpenItem.activated.connect(self.projTree.openSelectedItem)

        # Signals
        self.selectedItemChanged.connect(self.projBar.treeSelectionChanged)
        self.projBar.newDocumentFromTemplate.connect(self.createFileFromTemplate)

        # Function Mappings
        self.getSelectedHandle = self.projTree.getSelectedHandle

    ##
    #  Methods
    ##

    def updateTheme(self) -> None:
        """Update theme elements."""
        logger.debug("Theme Update: GuiProjectView")
        self.projBar.updateTheme()
        # Custom: the tree paints its own row bands, so it needs a fresh copy
        # of the theme palette every time the theme changes.
        self.projTree._rowDelegate.refreshPalette()
        self.projTree.viewport().update()

    def initViewport(self) -> None:
        """Initialise viewport settings."""
        self.projTree.initViewport()

    def closeProjectTasks(self) -> None:
        """Clear project-related GUI content."""
        self.projBar.clearContent()
        self.projBar.setEnabled(False)
        self.projTree.clearTree()

    def openProjectTasks(self) -> None:
        """Run open project tasks."""
        self.projTree.loadModel()
        self.projBar.buildTemplatesMenu()
        self.projBar.buildQuickLinksMenu()
        self.projBar.refreshTitle()
        self.projBar.rowStack.setCurrentWidget(self.projBar.normalRow)
        self.projBar.setEnabled(True)

    def setTreeFocus(self) -> None:
        """Forward the set focus call to the tree widget."""
        self.projTree.setFocus()

    def treeHasFocus(self) -> bool:
        """Check if the project tree has focus."""
        return self.projTree.hasFocus()

    def connectMenuActions(self, rename: QAction, delete: QAction, trash: QAction) -> None:
        """Connect main menu actions passed to the project tree."""
        self.projTree.addAction(rename)
        self.projTree.addAction(delete)
        self.projTree.addAction(trash)
        rename.triggered.connect(self.renameTreeItem)
        delete.triggered.connect(self.projTree.processDeleteRequest)
        trash.triggered.connect(self.projTree.emptyTrash)

    ##
    #  Public Slots
    ##

    @pyqtSlot()
    @pyqtSlot(str, str)
    def renameTreeItem(self, tHandle: str | None = None, name: str = "") -> None:
        """External request to rename an item or the currently selected
        item. This is triggered by the global menu or keyboard shortcut.
        """
        if tHandle is None:
            tHandle = self.projTree.getSelectedHandle()
        if nwItem := SHARED.project.tree[tHandle]:
            newLabel, dlgOk = GuiEditLabel.getLabel(self, text=name or nwItem.itemName)
            if dlgOk:
                nwItem.setName(newLabel)
                nwItem.notifyToRefresh()

    @pyqtSlot(str, bool)
    def setSelectedHandle(self, tHandle: str, doScroll: bool = False) -> None:
        """Select an item and optionally scroll it into view."""
        self.projTree.setSelectedHandle(tHandle, doScroll=doScroll)

    @pyqtSlot(str)
    def setActiveHandle(self, tHandle: str | None) -> None:
        """Highlight the active handle."""
        self.projTree.setActiveHandle(tHandle)

    @pyqtSlot(str, Enum)
    def onProjectItemChanged(self, tHandle: str, change: nwChange) -> None:
        """Refresh other content when project item changed."""
        self.projBar.processTemplateDocuments(tHandle)

    @pyqtSlot(str)
    def createFileFromTemplate(self, tHandle: str) -> None:
        """Create a new document from a template."""
        logger.debug("Template selected: '%s'", tHandle)
        self.projTree.newTreeItem(nwItemType.FILE, copyDoc=tHandle)

    @pyqtSlot(str, Enum)
    def updateRootItem(self, tHandle: str, change: nwChange) -> None:
        """Process root item changes."""
        self.projBar.buildQuickLinksMenu()


class GuiProjectToolBar(QWidget):
    """GUI> Project View ToolBar."""

    newDocumentFromTemplate = pyqtSignal(str)

    def __init__(self, projView: GuiProjectView) -> None:
        super().__init__(parent=projView)

        logger.debug("Create: GuiProjectToolBar")

        self.projView = projView
        self.projTree = projView.projTree

        iSz = SHARED.theme.baseIconSize

        self.setContentsMargins(0, 0, 0, 0)
        self.setBackgroundRole(QPalette.ColorRole.Window)
        self.setAutoFillBackground(True)

        # Widget Label
        # Custom: 0.4 左栏不再有「小说工程」这条栏标题（锚 116 §1），换成书名行：
        # 书名 + 字数 + ⌕ / + / ⋮ 三颗常驻小钮，整行 36 高。
        self.titleLabel = QLabel(self)
        self.titleLabel.setContentsMargins(0, 0, 0, 0)
        self.titleLabel.setSizePolicy(QtSizeExpanding, QtSizeMinimum)

        self.titleCount = QLabel(self)
        self.titleCount.setContentsMargins(0, 0, 0, 0)

        self.tbFind = NFlatIconButton(self, QSize(12, 12), "search:action", 0.25)
        self.tbFind.setToolTip(self.tr("在这本小说里找"))
        self.tbFind.clicked.connect(self.openSearch)

        self.tbAdd = NFlatIconButton(self, QSize(12, 12), "add:add", 0.25)
        self.tbAdd.setToolTip(self.tr("Add Item"), "Ctrl+N")
        self.tbAdd.setShortcut("Ctrl+N")

        self.tbMore = NFlatIconButton(self, QSize(12, 12), "more_vertical:default", 0.25)
        self.tbMore.setToolTip(self.tr("More Options"))

        self.normalRow = QWidget(self)
        self.normalBox = QHBoxLayout()
        self.normalBox.addWidget(self.titleLabel, 1)
        self.normalBox.addSpacing(10)
        self.normalBox.addWidget(self.titleCount, 0)
        self.normalBox.addSpacing(10)
        self.normalBox.addWidget(self.tbFind, 0)
        self.normalBox.addWidget(self.tbAdd, 0)
        self.normalBox.addWidget(self.tbMore, 0)
        self.normalBox.setContentsMargins(12, 0, 13, 0)
        self.normalBox.setSpacing(6)
        self.normalRow.setLayout(self.normalBox)

        # 搜索展开态：整行变输入框，左端放大镜，右侧「N 处」，最右 ×
        self.searchIcon = QLabel(self)
        self.searchIcon.setPixmap(SHARED.theme.getIcon("search:action").pixmap(13, 13))
        self.searchIcon.setContentsMargins(0, 0, 0, 0)

        self.searchEdit = QLineEdit(self)
        self.searchEdit.setPlaceholderText(self.tr("在这本小说里找"))
        self.searchEdit.setClearButtonEnabled(False)
        self.searchEdit.textChanged.connect(self._searchChanged)

        self.searchCount = QLabel(self)
        self.searchCount.setContentsMargins(0, 0, 0, 0)

        self.searchClear = NFlatIconButton(self, QSize(12, 12), "close:action", 0.25)
        self.searchClear.setToolTip(self.tr("收起搜索"))
        self.searchClear.clicked.connect(self.closeSearch)

        self.searchRow = QWidget(self)
        self.searchBox = QHBoxLayout()
        self.searchBox.addWidget(self.searchIcon, 0)
        self.searchBox.addSpacing(6)
        self.searchBox.addWidget(self.searchEdit, 1)
        self.searchBox.addSpacing(8)
        self.searchBox.addWidget(self.searchCount, 0)
        self.searchBox.addSpacing(8)
        self.searchBox.addWidget(self.searchClear, 0)
        self.searchBox.setContentsMargins(12, 0, 13, 0)
        self.searchBox.setSpacing(0)
        self.searchRow.setLayout(self.searchBox)

        self.rowStack = QStackedWidget(self)
        self.rowStack.addWidget(self.normalRow)
        self.rowStack.addWidget(self.searchRow)
        self.rowStack.setFixedHeight(30)
        self.rowStack.setContentsMargins(0, 0, 0, 0)

        # Quick Links
        self.mQuick = QMenu(self)
        self.mQuick.triggered.connect(self._onQuickLinkSelected)

        # Add Item Menu
        self.mAdd = QMenu(self)

        self.aAddScene = qtAddAction(self.mAdd, trConst(nwLabels.ITEM_DESCRIPTION["doc_h3"]))
        self.aAddScene.triggered.connect(qtLambda(self.projTree.newTreeItem, nwItemType.FILE, hLevel=3, isNote=False))

        self.aAddChap = qtAddAction(self.mAdd, trConst(nwLabels.ITEM_DESCRIPTION["doc_h2"]))
        self.aAddChap.triggered.connect(qtLambda(self.projTree.newTreeItem, nwItemType.FILE, hLevel=2, isNote=False))

        self.aAddPart = qtAddAction(self.mAdd, trConst(nwLabels.ITEM_DESCRIPTION["doc_h1"]))
        self.aAddPart.triggered.connect(qtLambda(self.projTree.newTreeItem, nwItemType.FILE, hLevel=1, isNote=False))

        self.aAddEmpty = qtAddAction(self.mAdd, trConst(nwLabels.ITEM_DESCRIPTION["document"]))
        self.aAddEmpty.triggered.connect(qtLambda(self.projTree.newTreeItem, nwItemType.FILE, hLevel=0, isNote=False))

        self.aAddNote = qtAddAction(self.mAdd, trConst(nwLabels.ITEM_DESCRIPTION["note"]))
        self.aAddNote.triggered.connect(qtLambda(self.projTree.newTreeItem, nwItemType.FILE, hLevel=1, isNote=True))

        self.aAddFolder = qtAddAction(self.mAdd, trConst(nwLabels.ITEM_DESCRIPTION["folder"]))
        self.aAddFolder.triggered.connect(qtLambda(self.projTree.newTreeItem, nwItemType.FOLDER))

        self.mTemplates = _UpdatableMenu(self.mAdd)
        self.mTemplates.setActionsVisible(False)
        self.mTemplates.menuItemTriggered.connect(self._forwardTemplateTriggered)
        self.mAdd.addMenu(self.mTemplates)

        self.mAddRoot = qtAddMenu(self.mAdd, trConst(nwLabels.ITEM_DESCRIPTION["root"]))
        self.mAddRoot.triggered.connect(self._onAddRootSelected)
        self._buildRootMenu()

        # More Options Menu
        self.mMore = QMenu(self)

        # Custom: quick links, moved here from the tool bar
        self.mQuick.setTitle(self.tr("定位到"))
        self.aQuick = self.mMore.addMenu(self.mQuick)

        self.aMoveUp = qtAddAction(self.mMore, self.tr("向上移动"))
        self.aMoveUp.triggered.connect(self.projTree.moveItemUp)

        self.aMoveDn = qtAddAction(self.mMore, self.tr("向下移动"))
        self.aMoveDn.triggered.connect(self.projTree.moveItemDown)

        self.mMore.addSeparator()

        self.aExpand = qtAddAction(self.mMore, self.tr("Expand All"))
        self.aExpand.triggered.connect(self.projTree.expandAll)

        self.aCollapse = qtAddAction(self.mMore, self.tr("Collapse All"))
        self.aCollapse.triggered.connect(self.projTree.collapseAll)

        self.mMore.addSeparator()

        self.aEmptyTrash = qtAddAction(self.mMore, self.tr("Empty Trash"))
        self.aEmptyTrash.triggered.connect(self.projTree.emptyTrash)

        # Custom: 展开、折叠、定位到这三组快捷键在 GuiProjectView 里注册
        # Assemble
        self.tbAdd.setMenu(self.mAdd)
        self.tbMore.setMenu(self.mMore)
        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.rowStack)
        self.outerBox.setContentsMargins(0, 0, 0, 0)
        self.outerBox.setSpacing(0)

        self.setLayout(self.outerBox)
        self._applyRowFonts()
        self.updateTheme(init=True)

        logger.debug("Ready: GuiProjectToolBar")

    ##
    #  Methods
    ##

    def updateTheme(self, *, init: bool = False) -> None:
        """Update theme elements."""
        logger.debug("Theme Update: GuiProjectToolBar")

        if not init:
            self.tbAdd.refreshTheme()
            self.tbMore.refreshTheme()
            self.tbFind.refreshTheme()
            self.searchClear.refreshTheme()

        self._applyRowFonts()
        self.searchIcon.setPixmap(SHARED.theme.getIcon("search:action").pixmap(13, 13))

        self.aAddScene.setIcon(SHARED.theme.getIcon("prj_scene:scene"))
        self.aAddChap.setIcon(SHARED.theme.getIcon("prj_chapter:chapter"))
        self.aAddPart.setIcon(SHARED.theme.getIcon("prj_title:title"))
        self.aAddEmpty.setIcon(SHARED.theme.getIcon("prj_document:file"))
        self.aAddNote.setIcon(SHARED.theme.getIcon("prj_note:note"))
        self.aAddFolder.setIcon(SHARED.theme.getIcon("prj_folder:folder"))

        self.buildTemplatesMenu()
        self.buildQuickLinksMenu()
        self._buildRootMenu()

    def clearContent(self) -> None:
        """Clear dynamic content on the tool bar."""
        self.mQuick.clear()
        self.mTemplates.clearMenu()
        self.titleLabel.setText("")
        self.titleCount.setText("")

    ##
    #  Title Row (0.4)
    ##

    def _applyRowFonts(self) -> None:
        """书名行与搜索行的字号、颜色，跟着主题走。"""
        base = self.palette().color(QPalette.ColorRole.WindowText)

        fontTitle = QFont(QApplication.font())
        fontTitle.setPixelSize(14)
        fontTitle.setWeight(QFont.Weight.DemiBold)
        self.titleLabel.setFont(fontTitle)

        fontCount = QFont(QApplication.font())
        fontCount.setPixelSize(10)
        self.titleCount.setFont(fontCount)

        faded = QColor(base)
        faded.setAlphaF(0.40)
        self.titleCount.setStyleSheet(f"color: rgba({faded.red()},{faded.green()},{faded.blue()},{faded.alphaF():.3f});")

        fontSearch = QFont(QApplication.font())
        fontSearch.setPixelSize(12)
        self.searchEdit.setFont(fontSearch)

        fontSearchCount = QFont(QApplication.font())
        fontSearchCount.setPixelSize(10)
        self.searchCount.setFont(fontSearchCount)
        self.searchCount.setStyleSheet(self.titleCount.styleSheet())

        soft = QColor(base)
        soft.setAlphaF(0.18)
        self.searchEdit.setStyleSheet(
            "QLineEdit {"
            f" border: 1px solid rgba({soft.red()},{soft.green()},{soft.blue()},{soft.alphaF():.3f});"
            " border-radius: 4px; background: transparent; padding: 0 8px; margin-left: 10px;"
            "}"
        )
        self.searchEdit.setFixedHeight(24)

        # 书名行与搜索行的底色跟左栏一致
        for widget in (self, self.normalRow, self.searchRow):
            widget.setAutoFillBackground(False)

    def refreshTitle(self) -> None:
        """书名行：项目名 + 总字数。"""
        if not SHARED.hasProject:
            self.clearContent()
            return
        name = SHARED.project.data.name or self.tr("未命名")
        self.titleLabel.setText(name)
        self.titleLabel.setToolTip(name)
        self.titleCount.setText(self._projectWords())
        self.searchEdit.setPlaceholderText(self.tr("在这本小说里找"))

    def _projectWords(self) -> str:
        """全书字数，按「万」给一位小数。

        Custom: 中文口径下累加字符数（charCount），不是上游的词数，否则整本
        五万多字的小说只会显示一千多。
        """
        words = 0
        try:
            for node in SHARED.project.tree.nodes.values():
                item = node.item
                words += (item.charCount or 0) if CONFIG.useCharCount else (item.wordCount or 0)
        except Exception:  # 工程还没装好时，书名行不该因此崩掉
            words = 0
        if words >= 10000:
            return f"{words / 10000:.1f} 万字"
        return f"{words} 字"

    @pyqtSlot()
    def openSearch(self) -> None:
        """整行变成搜索输入框。"""
        self.rowStack.setCurrentWidget(self.searchRow)
        self.searchEdit.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.searchEdit.selectAll()

    @pyqtSlot()
    def closeSearch(self) -> None:
        """收起搜索：清空条件、退回书名行。"""
        self.searchEdit.blockSignals(True)
        self.searchEdit.clear()
        self.searchEdit.blockSignals(False)
        self.projTree.setSearchText("")
        self.rowStack.setCurrentWidget(self.normalRow)
        self.searchCount.setText("")

    @pyqtSlot(str)
    def _searchChanged(self, text: str) -> None:
        """边打边筛，右侧给命中数。"""
        self.projTree.setSearchText(text)
        hits = self.projTree.searchHitCount
        self.searchCount.setText(f"{hits} 处" if text.strip() else "")

    @pyqtSlot()
    def openQuickLinks(self) -> None:
        """Open the quick links menu below the tool bar.

        Custom: the persistent mQuick menu is reused here. Creating a new
        QMenu on every call left one orphaned menu behind per opening.
        """
        self._fillQuickMenu(self.mQuick)
        self.mQuick.exec(self.tbMore.mapToGlobal(QPoint(0, self.tbMore.height())))

    def _fillQuickMenu(self, menu: QMenu) -> None:
        """Fill a menu with one entry per project root."""
        menu.clear()
        for tHandle, nwItem in SHARED.project.tree.iterRoots(None):
            qtAddAction(
                menu,
                elide(nwItem.itemName, 50),
                icon=SHARED.theme.getIcon(nwLabels.CLASS_ICON[nwItem.itemClass]),
                data=tHandle,
            )

    def buildQuickLinksMenu(self) -> None:
        """Build the quick link menu."""
        logger.debug("Rebuilding quick links menu")
        self._fillQuickMenu(self.mQuick)

    def buildTemplatesMenu(self) -> None:
        """Build the templates menu."""
        for tHandle, _ in SHARED.project.tree.iterRoots(nwItemClass.TEMPLATE):
            for dHandle in SHARED.project.tree.subTree(tHandle):
                self.processTemplateDocuments(dHandle)

    def processTemplateDocuments(self, tHandle: str) -> None:
        """Process change in tree items to update menu content."""
        if item := SHARED.project.tree[tHandle]:
            if item.isTemplateFile() and item.isActive:
                self.mTemplates.addUpdate(tHandle, item.itemName, item.getMainIcon())
            elif tHandle in self.mTemplates:
                self.mTemplates.remove(tHandle)

    ##
    #  Public Slots
    ##

    @pyqtSlot(str)
    def treeSelectionChanged(self, tHandle: str) -> None:
        """Toggle the visibility of the new item entries for novel
        documents. They should only be visible if novel documents can
        actually be added.
        """
        nwItem = SHARED.project.tree[tHandle]
        allowDoc = isinstance(nwItem, ProjectItem) and nwItem.documentAllowed()
        self.aAddScene.setVisible(allowDoc)
        self.aAddChap.setVisible(allowDoc)
        self.aAddPart.setVisible(allowDoc)
        self.aAddEmpty.setVisible(allowDoc)

    ##
    #  Private Slots
    ##

    @pyqtSlot(QAction)
    def _onQuickLinkSelected(self, action: QAction) -> None:
        """Select a quick link item."""
        if isinstance(tHandle := action.data(), str):  # pragma: no branch
            self.projView.setSelectedHandle(tHandle, doScroll=True)

    @pyqtSlot(QAction)
    def _onAddRootSelected(self, action: QAction) -> None:
        """Add a new root item."""
        if isinstance(itemClass := action.data(), nwItemClass):  # pragma: no branch
            self.projTree.newTreeItem(nwItemType.ROOT, itemClass=itemClass)

    @pyqtSlot(str)
    def _forwardTemplateTriggered(self, tHandle: str) -> None:
        """Forward the template menu's selected item handle."""
        self.newDocumentFromTemplate.emit(tHandle)

    ##
    #  Internal Functions
    ##

    def _buildRootMenu(self) -> None:
        """Build the rood folder menu."""

        def addClass(itemClass: nwItemClass) -> None:
            qtAddAction(
                self.mAddRoot,
                trConst(nwLabels.CLASS_NAME[itemClass]),
                icon=SHARED.theme.getIcon(nwLabels.CLASS_ICON[itemClass]),
                data=itemClass,
            )

        self.mAddRoot.clear()
        addClass(nwItemClass.NOVEL)
        self.mAddRoot.addSeparator()
        addClass(nwItemClass.PLOT)
        addClass(nwItemClass.CHARACTER)
        addClass(nwItemClass.WORLD)
        addClass(nwItemClass.TIMELINE)
        addClass(nwItemClass.OBJECT)
        addClass(nwItemClass.ENTITY)
        addClass(nwItemClass.CUSTOM)
        self.mAddRoot.addSeparator()
        addClass(nwItemClass.ARCHIVE)
        addClass(nwItemClass.TEMPLATE)


class GuiProjectTree(RowBandMixin, QTreeView):
    """GUI: Project View Tree."""

    # Custom: 活动行的底与竖条由 ProjectRowDelegate 自己画，这里不再铺主题强调色
    accentFill = False

    def __init__(self, projView: GuiProjectView) -> None:
        super().__init__(parent=projView)

        logger.debug("Create: GuiProjectTree")

        self.projView = projView

        # Internal Variables
        self._actHandle = None

        # Cached Translations
        self.trActive = trConst(nwLabels.ACTIVE_NAME[True])
        self.trInactive = trConst(nwLabels.ACTIVE_NAME[False])

        # Tree Settings
        # Custom: 0.4 的树是纯文字 + 自己算的缩进，没有图标、没有展开箭头，
        # 行高还按类型不同（分组 26、其余 29），所以这几项都得关掉。
        self.setIconSize(SHARED.theme.baseIconSize)
        self.setFrameStyle(QFrame.Shape.NoFrame)
        self.setUniformRowHeights(False)
        self.setAllColumnsShowFocus(True)
        # Custom: 分组行的开合统一由 _onDoubleClick 处理（见下）。这里必须关掉
        # Qt 内建的双击展开，否则一次双击被 toggle 两次，根目录看着像没反应。
        self.setExpandsOnDoubleClick(False)
        self.setAutoExpandDelay(1000)
        self.setHeaderHidden(True)
        self.setIndentation(0)
        self.setRootIsDecorated(False)
        self.setTreePosition(-1)
        self._searchText = ""
        self._searchHits = 0

        # Allow Move by Drag & Drop
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)

        # Set selection options
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        # Context Menu
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.openContextMenu)

        # Connect signals
        self.doubleClicked.connect(self._onDoubleClick)
        self.collapsed.connect(self._onNodeCollapsed)
        self.expanded.connect(self._onNodeExpanded)
        # Custom: 分组行的开合回到源程序的样子——双击展开／收起。
        # 单击只负责选中，避免点一下就误开一层。

        # Set custom settings
        self.initViewport()
        # Custom: 0.4 的行画法（分组 / 章 / 场景 / 卡片），口径见锚 116 与稿八
        self._rowDelegate = ProjectRowDelegate(self, self._rowHandle, lambda: self._actHandle)

        logger.debug("Ready: GuiProjectTree")

    def initViewport(self) -> None:
        """Initialise viewport settings."""
        if CONFIG.hideVScroll:
            self.setVerticalScrollBarPolicy(QtScrollAlwaysOff)
        else:
            self.setVerticalScrollBarPolicy(QtScrollAsNeeded)
        if CONFIG.hideHScroll:
            self.setHorizontalScrollBarPolicy(QtScrollAlwaysOff)
        else:
            self.setHorizontalScrollBarPolicy(QtScrollAsNeeded)

    ##
    #  External Methods
    ##

    def setActiveHandle(self, tHandle: str | None) -> None:
        """Set the handle to be highlighted."""
        self._actHandle = tHandle
        # Custom: 打开另一篇时，旧行的深色带要靠重绘才会消失。少了这一步，
        # 之前打开过的那一行会一直留着深色，看着像"深色没跟当前文档走"。
        if viewport := self.viewport():  # pragma: no branch
            viewport.repaint()

    def getSelectedHandle(self) -> str | None:
        """Get the currently selected handle."""
        if (indexes := self.selectedIndexes()) and (node := self._getNode(indexes[0])):
            return node.item.itemHandle
        return None

    ##
    #  Search (0.4)
    ##

    @property
    def searchText(self) -> str:
        """The current in-tree search text."""
        return self._searchText

    @property
    def searchHitCount(self) -> int:
        """How many rows the current search matched."""
        return self._searchHits

    def setSearchText(self, text: str) -> None:
        """Filter the tree in place; an empty string restores every row."""
        value = (text or "").strip()
        if value == self._searchText:
            return
        self._searchText = value
        self._searchHits = 0
        self._applySearchFilter()
        if viewport := self.viewport():  # pragma: no branch
            viewport.repaint()

    def _applySearchFilter(self) -> None:
        """Hide rows that miss, keep the groups that lead to a hit."""
        model = self._getModel()
        if model is None:
            return
        needle = self._searchText.lower()
        self.blockSignals(True)
        self._filterRows(model, self.rootIndex(), needle)
        self.blockSignals(False)

    def _filterRows(self, model, parent: QModelIndex, needle: str) -> bool:  # noqa: ANN001
        """Return True when this subtree keeps at least one visible row."""
        keeps = False
        for row in range(model.rowCount(parent)):
            index = model.index(row, 0, parent)
            node = self._getNode(index)
            if node is None:
                continue
            name = (node.item.itemName or "").lower()
            hit = bool(needle) and needle in name
            childKeeps = self._filterRows(model, index, needle)

            if not needle:
                visible = True
            elif node.item.isRootType():
                # 书稿根不参与筛选：卷/章还得有落点
                visible = True
            else:
                visible = hit or childKeeps

            self.setRowHidden(row, parent, not visible)
            if needle and childKeeps and not self.isExpanded(index):
                self.setExpanded(index, True)
            if hit and needle and not node.item.isRootType():
                self._searchHits += 1
            keeps = keeps or visible
        return keeps

    ##
    #  Module Internal Methods
    ##

    def clearTree(self) -> None:
        """Clear the tree view."""
        self.setModel(None)

    def loadModel(self) -> None:
        """Load and prepare a new project model."""
        if selectModelOld := self.selectionModel():
            with suppress(TypeError):
                selectModelOld.currentChanged.disconnect(self._onSelectionChange)
            selectModelOld.setParent(None)

        self.setModel(SHARED.project.tree.model)

        # Lock the column sizes
        iPx = SHARED.theme.baseIconHeight

        if header := self.header():  # pragma: no branch
            header.setStretchLastSection(False)
            header.setMinimumSectionSize(iPx + 6)
            header.setSectionResizeMode(ProjectNode.C_NAME, QtHeaderStretch)
            header.setSectionResizeMode(ProjectNode.C_COUNT, QtHeaderToContents)
            header.setSectionResizeMode(ProjectNode.C_ACTIVE, QtHeaderFixed)
            header.setSectionResizeMode(ProjectNode.C_STATUS, QtHeaderFixed)
            header.resizeSection(ProjectNode.C_ACTIVE, iPx + 6)
            header.resizeSection(ProjectNode.C_STATUS, iPx + 6)

        if selectModelNew := self.selectionModel():  # pragma: no branch
            selectModelNew.currentChanged.connect(self._onSelectionChange)

        self.applyColumnVisibility()
        self.restoreExpandedState()
        self._expandNovelRoots()

    def _expandNovelRoots(self) -> None:
        """Custom: 书稿根保持展开，卷/章一进来就能看到；它本身仍占一行，
        因为新建卷、拖章进卷都要有落点。
        """
        model = self._getModel()
        if model is None:
            return
        root = self.rootIndex()
        for row in range(model.rowCount(root)):
            index = model.index(row, 0, root)
            node = self._getNode(index)
            if node is not None and node.item.isRootType() and node.item.itemClass.name == "NOVEL":
                self.setExpanded(index, True)

    def applyColumnVisibility(self) -> None:
        """Custom: 0.4 只留第 0 列。数量、勾选态、状态都由行自己画在第 0 列里，
        其余三列只当数据源，不占宽度。
        """
        self.setColumnHidden(ProjectNode.C_COUNT, True)
        self.setColumnHidden(ProjectNode.C_ACTIVE, True)
        self.setColumnHidden(ProjectNode.C_STATUS, True)

    def restoreExpandedState(self) -> None:
        """Expand all nodes that were previously expanded."""
        if model := self._getModel():
            self.blockSignals(True)
            for index in model.allExpanded():
                self.setExpanded(index, True)
            self.blockSignals(False)

    def setSelectedHandle(self, tHandle: str | None, doScroll: bool = False) -> None:
        """Set a specific handle as the selected item."""
        if (model := self._getModel()) and (index := model.indexFromHandle(tHandle)).isValid():
            self.setCurrentIndex(index)
            if doScroll:
                self.scrollTo(index, QAbstractItemView.ScrollHint.PositionAtCenter)
            self.projView.selectedItemChanged.emit(tHandle)

    def newTreeItem(
        self,
        itemType: nwItemType,
        itemClass: nwItemClass | None = None,
        hLevel: int = 1,
        isNote: bool = False,
        copyDoc: str | None = None,
    ) -> None:
        """Add new item to the tree, with a given itemType (and
        itemClass if Root), and attach it to the selected handle. Also
        make sure the item is added in a place it can be added, and that
        other meta data is set correctly to ensure a valid project tree.
        """
        if not SHARED.hasProject:
            logger.error("No project open")
            return

        tHandle = None
        bOpenCard = False
        if itemType == nwItemType.ROOT and isinstance(itemClass, nwItemClass):
            sPos = -1
            if (
                (node := self._getNode(self.currentIndex()))
                and (itemRoot := node.item.itemRoot)
                and (root := SHARED.project.tree.nodes.get(itemRoot))
            ):
                sPos = root.row() + 1

            tHandle = SHARED.project.newRoot(itemClass, sPos)
            self.restoreExpandedState()

        elif itemType in (nwItemType.FILE, nwItemType.FOLDER):
            if not ((model := self._getModel()) and (node := model.node(self.currentIndex()))):
                SHARED.error(self.tr("Did not find anywhere to add the file or folder!"))
                return

            if node.item.itemClass == nwItemClass.TRASH:
                SHARED.error(self.tr("Cannot add new files or folders to the Trash folder."))
                return

            # Set default label and determine where to put the new item
            nNote = isNote
            nLevel = hLevel
            if itemType == nwItemType.FILE:
                if copyDoc and (cItem := SHARED.project.tree[copyDoc]):
                    nNote = cItem.isNoteLayout()
                    nLevel = nwStyles.H_LEVEL.get(cItem.mainHeading, 0)
                    newLabel = cItem.itemName
                elif isNote:
                    newLabel = self.tr("New Note")
                elif hLevel == 1:
                    newLabel = self.tr("New Part")
                elif hLevel == 2:
                    newLabel = self.tr("New Chapter")
                elif hLevel == 3:
                    newLabel = self.tr("New Scene")
                else:
                    newLabel = self.tr("New Document")
            else:
                newLabel = self.tr("New Folder")
                nLevel = 0

            sHandle, sPos = SHARED.project.tree.pickParent(node, nLevel, nNote)
            if sHandle:
                newLabel, dlgOk = GuiEditLabel.getLabel(self, text=newLabel)
                if dlgOk:
                    # Add the file or folder
                    if itemType == nwItemType.FILE:
                        if tHandle := SHARED.project.newFile(newLabel, sHandle, sPos):
                            if copyDoc:
                                SHARED.project.copyFileContent(tHandle, copyDoc, newLabel)
                            elif self._isCardRoot(sHandle):
                                # Custom: a document created straight under a
                                # card root is the card itself, whichever
                                # entry of the menu was used. 「新建笔记」comes
                                # with hLevel=1, so it must be checked before
                                # the heading branch, or the card is written
                                # as a plain note without the @tag line
                                # (028 §2, reported on a new character card).
                                # The label is copied as the author typed it:
                                # the machine cannot tell which part of
                                # "李四的书" is the name, and cutting it wrong
                                # is worse than not cutting it. Level two with
                                # a blank line before the tag, same shape as
                                # createNewNote writes.
                                SHARED.project.writeNewFile(
                                    tHandle,
                                    2,
                                    False,
                                    f"## {newLabel}\n\n@tag: {newLabel}\n\n",
                                    addHeading=False,
                                )
                                # Custom: 0.3.1-01。船长要「建完跳到那张新卡」，
                                # 好在上面接着填 @char / %Short；原先只把节点选中，
                                # 人还得再点一次。只有落到卡片根下这条路径跳，
                                # 章节/正文新建不跳（船长 2026-12-28 定）。
                                bOpenCard = True
                            elif hLevel > 0:
                                SHARED.project.writeNewFile(tHandle, hLevel, not nNote)
                            SHARED.project.index.reIndexHandle(tHandle)
                            SHARED.project.tree.refreshItems([tHandle])
                    else:
                        tHandle = SHARED.project.newFolder(newLabel, sHandle, sPos)

        # Select the new item automatically
        if tHandle:
            self.setSelectedHandle(tHandle)
            if bOpenCard:
                # Custom: 0.3.1-01，卡片根下新建的卡建完直接打开，
                # 光标就在卡正文里，接着填 @char / %Short。
                self.projView.openDocumentRequest.emit(tHandle, nwDocMode.EDIT, "", True)

        return

    @staticmethod
    def _isCardRoot(sHandle: str) -> bool:
        """Custom: check whether a handle sits under a card root.

        The handle can be the root itself or any folder below it, so the
        parent chain is walked up until an item with no parent is found.
        Novel, template and trash roots are never cards, and neither is
        anything outside a known card class.
        """
        from novelwriter.editor.cardinsert import CARD_ROOTS

        item = SHARED.project.tree[sHandle]
        while item is not None and not item.isRootType():
            # Fix: 2026-12-27 ProjectItem 上取父节点是 itemParent，不是 parent。
            # 写成 item.parent 时，凡在卡片根下新建文档就抛
            # AttributeError: 'ProjectItem' object has no attribute 'parent'，
            # 建章节直接弹错误框（船长实机撞到）。
            pHandle = item.itemParent
            item = SHARED.project.tree[pHandle] if pHandle else None
        if item is None:
            return False
        return item.itemClass in CARD_ROOTS

    def mergeDocuments(self, tHandle: str, newFile: bool) -> bool:
        """Merge an item's child documents into a single document."""
        logger.info("Request to merge items under handle '%s'", tHandle)

        if not (tItem := SHARED.project.tree[tHandle]):
            return False

        if tItem.isRootType():
            logger.error("Cannot merge root item")
            return False

        itemList = SHARED.project.tree.subTree(tHandle)
        if newFile:
            itemList.insert(0, tHandle)

        data, status = GuiDocMerge.getData(SHARED.mainGui, tHandle, itemList)
        if not status:
            logger.info("Action cancelled by user")
            return False
        if not (items := data.get("finalItems", [])):
            SHARED.info(self.tr("No documents selected for merging."))
            return False

        # Save the open document first, in case it's part of merge
        SHARED.saveEditorChanges()

        # Create merge object, and append docs
        docMerger = DocMerger(SHARED.project)
        mLabel = self.tr("Merged")

        if newFile:
            docMerger.newTargetDoc(tHandle, f"[{mLabel}] {tItem.itemName}")
        elif tItem.isFileType():
            docMerger.setTargetDoc(tHandle)
        else:
            return False

        SHARED.initMainProgress(len(items))
        self.setEnabled(False)
        for sHandle in items:
            SHARED.incMainProgress()
            docMerger.appendText(sHandle, True, mLabel)

        self.setEnabled(True)
        SHARED.clearMainProgress()

        if not docMerger.writeTargetDoc():
            SHARED.error(self.tr("Could not write document content."), info=docMerger.getError())
            return False

        if data.get("moveToTrash", False):
            self.processDeleteRequest(data.get("finalItems", []), False)

        if mHandle := docMerger.targetHandle:
            self.projView.openDocumentRequest.emit(mHandle, nwDocMode.EDIT, "", False)
            self.projView.setSelectedHandle(mHandle, doScroll=True)

        return True

    def splitDocument(self, tHandle: str) -> bool:
        """Split a document into multiple documents."""
        logger.info("Request to split items with handle '%s'", tHandle)

        if not (tItem := SHARED.project.tree[tHandle]):
            return False

        if not tItem.isFileType() or tItem.itemParent is None:
            logger.error("Only valid document items can be split")
            return False

        data, text, status = GuiDocSplit.getData(SHARED.mainGui, tHandle)
        if not status:
            logger.info("Action cancelled by user")
            return False

        headerList = data.get("headerList", [])
        intoFolder = data.get("intoFolder", False)
        docHierarchy = data.get("docHierarchy", False)

        docSplit = DocSplitter(SHARED.project, tHandle)
        if intoFolder:
            docSplit.newParentFolder(tItem.itemParent, tItem.itemName)
        else:
            docSplit.setParentItem(tItem.itemParent)

        docSplit.splitDocument(headerList, text)
        SHARED.initMainProgress(len(docSplit))
        self.setEnabled(False)
        for writeOk in docSplit.writeDocuments(docHierarchy):
            SHARED.incMainProgress()
            if not writeOk:
                SHARED.error(self.tr("Could not write document content."), info=docSplit.getError())

        if data.get("moveToTrash", False):
            self.processDeleteRequest([tHandle], False)

        self.setEnabled(True)
        SHARED.clearMainProgress()

        return True

    def duplicateFromHandle(self, tHandle: str) -> None:
        """Duplicate the item hierarchy from a given item."""
        itemTree = [tHandle]
        itemTree.extend(SHARED.project.tree.subTree(tHandle))
        if itemTree:  # pragma: no branch
            if len(itemTree) == 1:
                question = self.tr("Do you want to duplicate this document?")
            else:
                question = self.tr("Do you want to duplicate this item and all child items?")
            if SHARED.question(question):
                self.setEnabled(False)
                docDup = DocDuplicator(SHARED.project)
                dHandles = docDup.duplicate(itemTree)
                if len(dHandles) != len(itemTree):
                    SHARED.warn(self.tr("Could not duplicate all items."))
                self.setEnabled(True)
        self.restoreExpandedState()

    ##
    #  Events and Overloads
    ##

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Overload mousePressEvent to clear selection if clicking the
        mouse in a blank area of the tree view, and to load a document
        for viewing if the user middle-clicked.

        Custom: 分组行的折叠三角是真控件的一部分（0.3.1 点一下就开合），
        这里按下时就判命中，命中就直接开合、不再走选中。
        """
        if event.button() == QtMouseLeft and self._onArrowHit(event.pos()):
            return
        super().mousePressEvent(event)
        if event.button() == QtMouseLeft:
            if not self.indexAt(event.pos()).isValid():
                self._clearSelection()
        elif (
            event.button() == QtMouseMiddle
            and (node := self._getNode(self.indexAt(event.pos())))
            and node.item.isFileType()
        ):
            self.projView.openDocumentRequest.emit(node.item.itemHandle, nwDocMode.VIEW, "", False)

    def _onArrowHit(self, pos) -> bool:  # noqa: ANN001
        """Custom: 点是不是落在分组行的折叠三角上；命中就开合."""
        index = self.indexAt(pos)
        if not index.isValid():
            return False
        node = self._getNode(index)
        if node is None or not node.children:
            return False
        if self._rowDelegate.kindOf(index) != "group":
            return False
        rect = self.visualRect(index)
        x0 = rect.left() + L_GROUP - 3
        x1 = rect.left() + L_GROUP + 9 + 5
        if not (x0 <= pos.x() <= x1):
            return False
        self.setExpanded(index, not self.isExpanded(index))
        return True

    def _rowHandle(self, index: QModelIndex) -> str | None:
        """Custom: the document handle behind a tree row."""
        node = self._getNode(index)
        return node.item.itemHandle if node is not None else None

    ##
    #  Public Slots
    ##

    @pyqtSlot()
    def openSelectedItem(self) -> None:
        """Open the currently selected file, or view it if Shift is held."""
        if (node := self._getNode(self.currentIndex())) and node.item.isFileType():
            mode = nwDocMode.VIEW if QApplication.keyboardModifiers() == QtModShift else nwDocMode.EDIT
            self.projView.openDocumentRequest.emit(node.item.itemHandle, mode, "", False)

    @pyqtSlot()
    def moveItemUp(self) -> None:
        """Move an item up in the tree."""
        if model := self._getModel():
            model.internalMove(self.currentIndex(), -1)

    @pyqtSlot()
    def moveItemDown(self) -> None:
        """Move an item down in the tree."""
        if model := self._getModel():
            model.internalMove(self.currentIndex(), 1)

    @pyqtSlot()
    def goToSiblingUp(self) -> None:
        """Skip to the previous sibling."""
        if (
            (node := self._getNode(self.currentIndex()))
            and (parent := node.parent())
            and (move := parent.child(node.row() - 1))
            and (model := self._getModel())
        ):
            self.setCurrentIndex(model.indexFromNode(move))

    @pyqtSlot()
    def goToSiblingDown(self) -> None:
        """Skip to the next sibling."""
        if (
            (node := self._getNode(self.currentIndex()))
            and (parent := node.parent())
            and (move := parent.child(node.row() + 1))
            and (model := self._getModel())
        ):
            self.setCurrentIndex(model.indexFromNode(move))

    @pyqtSlot()
    def goToParent(self) -> None:
        """Move to parent item."""
        if (
            (model := self._getModel())
            and (node := model.node(self.currentIndex()))
            and (parent := node.parent())
            and parent is not model.root
        ):
            self.setCurrentIndex(model.indexFromNode(parent))

    @pyqtSlot()
    def goToFirstChild(self) -> None:
        """Move to first child item."""
        if (model := self._getModel()) and (node := model.node(self.currentIndex())) and (child := node.child(0)):
            self.setCurrentIndex(model.indexFromNode(child))

    @pyqtSlot(QModelIndex)
    def expandFromIndex(self, index: QModelIndex) -> None:
        """Expand all nodes from index."""
        self.expandRecursively(index)

    def expandRecursively(self, index: QModelIndex) -> None:
        """Custom: 展开 index 及其全部子孙。

        0.4 换成模型/视图之后这个方法漏了定义，右键「展开全部」与双击开合
        都会 AttributeError，这里补上。
        """
        self.setExpanded(index, True)
        if (model := self._getModel()) and (node := model.node(index)):
            for child in node.allChildren():
                self.setExpanded(model.indexFromNode(child), True)

    @pyqtSlot(QModelIndex)
    def collapseFromIndex(self, index: QModelIndex) -> None:
        """Collapse all nodes from index."""
        if (model := self._getModel()) and (node := model.node(index)):
            for child in node.allChildren():
                self.setExpanded(model.indexFromNode(child), False)
        # Custom: 连自己这一层也收起来。只收子孙的话，右键「全部折叠」看着
        # 跟没反应一样——列表还铺在那儿（船长 12-29 亲自点的就是这个）。
        if index.isValid():
            self.setExpanded(index, False)

    @pyqtSlot()
    def processDeleteRequest(self, handles: list[str] | None = None, askFirst: bool = True) -> None:
        """Move selected items to Trash."""
        if handles and (model := self._getModel()):
            indices = [model.indexFromHandle(handle) for handle in handles]
        else:
            indices = self._selectedRows()

        if indices and (model := self._getModel()):
            if len(indices) == 1 and (node := model.node(indices[0])) and node.item.isRootType():
                if node.childCount() == 0:
                    SHARED.project.removeItem(node.item.itemHandle)
                else:
                    SHARED.error(self.tr("Root folders can only be deleted when they are empty."))
                return

            if model.trashSelection(indices):
                if not SHARED.question(self.tr("Permanently delete selected item(s)?")):
                    logger.info("Action cancelled by user")
                    return

                self.setEnabled(False)
                for index in indices:
                    if node := model.node(index):
                        self._deleteSubTree(node)
                self.setEnabled(True)

            elif trashNode := SHARED.project.tree.trash:
                if askFirst and not SHARED.question(self.tr("Move selected item(s) to Trash?")):
                    logger.info("Action cancelled by user")
                    return

                self.setEnabled(False)
                model.multiMove(indices, model.indexFromNode(trashNode))
                self.setEnabled(True)

        return

    @pyqtSlot()
    def emptyTrash(self) -> None:
        """Permanently delete all documents in the Trash folder. This
        function only asks for confirmation once, and calls the regular
        deleteItem function for each document in the Trash folder.
        """
        if trash := SHARED.project.tree.trash:
            if not (nodes := trash.allChildren()):
                SHARED.info(self.tr("The Trash folder is already empty."))
                return
            if not SHARED.question(self.tr("Permanently delete {0} file(s) from Trash?").format(len(nodes))):
                logger.info("Action cancelled by user")
                return
            for node in list(trash.children):
                self._deleteSubTree(node)
        return

    @pyqtSlot()
    @pyqtSlot("QPoint")
    def openContextMenu(self, point: QPoint | None = None) -> None:
        """Open a context menu in-place where the user clicked."""
        if model := self._getModel():
            if point is None:
                point = self.visualRect(self.currentIndex()).center()
            if point is not None:  # pragma: no branch
                index = self.indexAt(point)
                if (node := self._getNode(index)) and (indices := self._selectedRows()):
                    ctxMenu = _TreeContextMenu(self, model, node, indices)
                    if node is SHARED.project.tree.trash:
                        ctxMenu.buildTrashMenu()
                    elif len(indices) > 1:
                        ctxMenu.buildMultiSelectMenu()
                    else:
                        ctxMenu.buildSingleSelectMenu()
                    if viewport := self.viewport():  # pragma: no branch
                        ctxMenu.exec(viewport.mapToGlobal(point))
                    ctxMenu.setParent(None)

    ##
    #  Private Slots
    ##

    @pyqtSlot(QModelIndex, QModelIndex)
    def _onSelectionChange(self, current: QModelIndex, previous: QModelIndex) -> None:
        """Process user changing which item is selected."""
        if node := self._getNode(current):
            self.projView.selectedItemChanged.emit(node.item.itemHandle)

    @pyqtSlot(QModelIndex)
    def _onDoubleClick(self, index: QModelIndex) -> None:
        """Capture a double-click event and either request the document
        for editing if it is a file, or expand/close the node if not.

        Custom: 分组行双击整枝开合（船长 12-29：「根目录双击都是展开的，
        再次双击合并」）。展开要连子孙一起铺开，折叠要连子孙的展开态一起
        复位，否则收起来再开还是散的。
        """
        if node := self._getNode(index):
            if node.item.isFileType():
                self.projView.openDocumentRequest.emit(node.item.itemHandle, nwDocMode.EDIT, "", True)
            elif self.isExpanded(index):
                self.collapseFromIndex(index)
                self.setExpanded(index, False)
            elif (model := self._getModel()) and model.rowCount(index) > 0:
                self.expandRecursively(index)
                self.setExpanded(index, True)

    @pyqtSlot(QModelIndex)
    def _onNodeCollapsed(self, index: QModelIndex) -> None:
        """Capture a node collapse, and pass it to the model."""
        if node := self._getNode(index):
            node.setExpanded(False)

    @pyqtSlot(QModelIndex)
    def _onNodeExpanded(self, index: QModelIndex) -> None:
        """Capture a node expand, and pass it to the model."""
        if node := self._getNode(index):
            node.setExpanded(True)

    ##
    #  Internal Functions
    ##

    def _clearSelection(self) -> None:
        """Clear the currently selected items."""
        self.clearSelection()
        if model := self.selectionModel():
            # Selection model can be None (#2173)
            model.clearCurrentIndex()

    def _deleteSubTree(self, node: ProjectNode) -> None:
        """Permanently delete a node and its descendants."""
        for child in reversed(node.allChildren()):
            SHARED.project.removeItem(child.item.itemHandle)
        SHARED.project.removeItem(node.item.itemHandle)

    def _selectedRows(self) -> list[QModelIndex]:
        """Return all column 0 indexes."""
        return [i for i in self.selectedIndexes() if i.column() == 0]

    def _getModel(self) -> ProjectModel | None:
        """Return the model, if it exists."""
        if isinstance(model := self.model(), ProjectModel):
            return model
        return None

    def _getNode(self, index: QModelIndex) -> ProjectNode | None:
        """Return a project node corresponding to a model index."""
        if isinstance(model := self.model(), ProjectModel) and (node := model.node(index)):
            return node
        return None


class _UpdatableMenu(QMenu):
    menuItemTriggered = pyqtSignal(str)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)
        self._map: dict[str, QAction] = {}
        self.setTitle(self.tr("From Template"))
        self.triggered.connect(self._actionTriggered)

    def __contains__(self, tHandle: str) -> bool:
        """Look up a handle in the menu."""
        return tHandle in self._map

    ##
    #  Methods
    ##

    def addUpdate(self, tHandle: str, name: str, icon: QIcon) -> None:
        """Add or update a template item."""
        if tHandle in self._map:
            action = self._map[tHandle]
            action.setText(name)
            action.setIcon(icon)
        else:
            action = QAction(icon, name, self)
            action.setData(tHandle)
            self.addAction(action)
            self._map[tHandle] = action
        self.setActionsVisible(True)

    def remove(self, tHandle: str) -> None:
        """Remove a template item."""
        if action := self._map.pop(tHandle, None):
            self.removeAction(action)
            action.setParent(None)
        if not self._map:
            self.setActionsVisible(False)

    def clearMenu(self) -> None:
        """Clear all menu content."""
        self._map.clear()
        self.clear()

    def setActionsVisible(self, value: bool) -> None:
        """Set the visibility of root action."""
        if action := self.menuAction():  # pragma: no branch
            action.setVisible(value)

    ##
    #  Private Slots
    ##

    @pyqtSlot(QAction)
    def _actionTriggered(self, action: QAction) -> None:
        """Translate the menu trigger into an item trigger."""
        self.menuItemTriggered.emit(str(action.data()))


class _TreeContextMenu(QMenu):
    __slots__ = ("_children", "_handle", "_indices", "_item", "_model", "_node", "_tree", "_view")

    def __init__(
        self,
        projTree: GuiProjectTree,
        model: ProjectModel,
        node: ProjectNode,
        indices: list[QModelIndex],
    ) -> None:
        super().__init__(parent=projTree)
        self._tree = projTree
        self._view = projTree.projView
        self._node = node
        self._item = node.item
        self._model = model
        self._handle = node.item.itemHandle
        self._indices = indices
        self._children = node.childCount() > 0
        logger.debug("Ready: _TreeContextMenu")

    def __del__(self) -> None:  # pragma: no cover
        logger.debug("Delete: _TreeContextMenu")

    ##
    #  Methods
    ##

    def buildTrashMenu(self) -> None:
        """Build the special menu for the Trash folder."""
        action = qtAddAction(self, self.tr("Empty Trash"))
        action.triggered.connect(self._tree.emptyTrash)
        if self._children:
            self._expandCollapse()

    def buildSingleSelectMenu(self) -> None:
        """Build the single-select menu."""
        isFile = self._item.isFileType()
        isFolder = self._item.isFolderType()

        # Custom: Create New and Rename are the first two entries
        self._itemCreation()

        action = qtAddAction(self, self.tr("Rename"))
        action.triggered.connect(qtLambda(self._view.renameTreeItem, self._handle))
        self.addSeparator()

        # Document Actions
        if isFile:
            self._docActions()
            self._itemHeader()
        self.addSeparator()

        # Export Selection (Custom)
        if self._exportSelection():
            self.addSeparator()

        # Move Item
        self._moveActions()
        self.addSeparator()

        # Edit Item Settings
        if isFile:
            self._itemActive()
        if not self._item.hasNoStatus():
            self._itemStatusImport(False)

        # Transform Item
        if isFile or isFolder:
            self._itemTransform(isFile, isFolder)
        self.addSeparator()

        # Process Item
        if self._children:
            self._expandCollapse()
        # Custom: 语言包把 Duplicate 翻成「重复」，这里直接写「复制」
        action = qtAddAction(self, "复制")
        action.triggered.connect(qtLambda(self._tree.duplicateFromHandle, self._handle))
        self._deleteOrTrash()

    def buildMultiSelectMenu(self) -> None:
        """Build the multi-select menu."""
        if self._exportSelection():
            self.addSeparator()
        hasItemActions = False
        if CONFIG.showActiveColumn:
            self._itemActive()
            hasItemActions = True
        if CONFIG.showStatusColumn or CONFIG.showImportanceColumn:
            self._itemStatusImport(True)
            hasItemActions = True
        if hasItemActions:
            self.addSeparator()
        # Custom: move several items at once
        self._moveActions(multi=True)
        self.addSeparator()
        self._deleteOrTrash()

    ##
    #  Menu Builders
    ##

    def _exportSelection(self) -> bool:
        """Add an export action for the selected chapters. Returns True if
        the action was added. Custom: added for chapter export.
        """
        docHandles: list[str] = []
        for index in self._indices:
            if node := self._model.node(index):
                for child in [node, *node.allChildren()]:
                    item = child.item
                    if item.isInactiveClass():
                        continue
                    if item.isFileType() and item.isDocumentLayout():
                        if (tHandle := item.itemHandle) and tHandle not in docHandles:
                            docHandles.append(tHandle)

        if not docHandles:
            return False

        text = self.tr("Export Selected ...") if len(self._indices) > 1 else self.tr("Export ...")
        action = qtAddAction(self, text)
        action.triggered.connect(qtLambda(self._view.exportDocumentsRequest.emit, docHandles))
        return True

    def _docActions(self) -> None:
        """Add document actions."""
        action = qtAddAction(self, self.tr("Open Document"))
        action.triggered.connect(qtLambda(self._view.openDocumentRequest.emit, self._handle, nwDocMode.EDIT, "", True))
        action = qtAddAction(self, self.tr("View Document"))
        action.triggered.connect(qtLambda(self._view.openDocumentRequest.emit, self._handle, nwDocMode.VIEW, "", False))

    def _moveActions(self, multi: bool = False) -> None:
        """Add move actions. Custom: 右键菜单里的上移 / 下移 / 移动到…。

        Up and down only reorder siblings under the same parent, which
        just changes the order number; no document is rewritten. The last
        item moves an item to another root or folder, which drag and drop
        does but the context menu did not offer.
        """
        if not multi:
            action = qtAddAction(self, self.tr("向上移动"))
            action.triggered.connect(self._tree.moveItemUp)
            action = qtAddAction(self, self.tr("向下移动"))
            action.triggered.connect(self._tree.moveItemDown)
        # Custom: move to another root, folder or document
        action = qtAddAction(self, self.tr("移动到…"))
        action.triggered.connect(self._moveToOther)

    def _moveToOther(self) -> None:
        """Custom: move one or more items to another root, folder or document.

        The destination list is built by GuiMoveItem. Picking a root makes
        the items first level children of that root, picking a folder or a
        document puts them under it. The move itself goes through the same
        model method the drag and drop handler uses, so ordering numbers
        and the project tree stay consistent.
        """
        model = self._tree.model()
        if model is None:
            return

        indices = [i for i in self._indices if i.isValid() and i.column() == 0]
        if not indices:
            index = self._tree.currentIndex()
            indices = [index] if index.isValid() else []

        keep: list[QModelIndex] = []
        for index in indices:
            node = model.node(index)
            if node is None or node.item is None or node.item.isRootType():
                continue
            keep.append(index)
        if not keep:
            return

        dlg = GuiMoveItem(self._view, model, keep)
        if dlg.exec() and (tHandle := dlg.targetHandle()):
            tIndex = model.indexFromHandle(tHandle)
            if tIndex.isValid():
                model.multiMove(keep, tIndex)
                first = model.node(keep[0])
                if first is not None and first.item is not None:
                    self._tree.setSelectedHandle(first.item.itemHandle, doScroll=True)

    def _itemCreation(self) -> None:
        """Add create item actions."""
        menu = qtAddMenu(self, self.tr("Create New ..."))
        menu.addAction(self._view.projBar.aAddScene)
        menu.addAction(self._view.projBar.aAddChap)
        menu.addAction(self._view.projBar.aAddPart)
        menu.addAction(self._view.projBar.aAddEmpty)
        menu.addAction(self._view.projBar.aAddNote)
        menu.addAction(self._view.projBar.aAddFolder)

    def _itemHeader(self) -> None:
        """Check if there is a header that can be used for rename."""
        SHARED.saveEditorChanges()
        if hItem := SHARED.project.index.getItemHeading(self._handle, "T0001"):
            action = qtAddAction(self, self.tr("Rename to Heading"))
            action.triggered.connect(qtLambda(self._view.renameTreeItem, self._handle, hItem.title))

    def _itemActive(self) -> None:
        """Add Active/Inactive actions."""
        if not CONFIG.showActiveColumn:
            # Custom: the column is hidden, so the menu entries go with it
            return
        if len(self._indices) > 1:
            mSub = qtAddMenu(self, self.tr("Set Active to ..."))
            aOne = qtAddAction(mSub, self._tree.trActive, icon=SHARED.theme.getIcon("checked:active"))
            aOne.triggered.connect(qtWeakLambda(self._iterItemActive, True))
            aTwo = qtAddAction(mSub, self._tree.trInactive, icon=SHARED.theme.getIcon("unchecked:inactive"))
            aTwo.triggered.connect(qtWeakLambda(self._iterItemActive, False))
        else:
            action = qtAddAction(self, self.tr("Toggle Active"))
            action.triggered.connect(self._toggleItemActive)
            if self._children > 0:
                mSub = qtAddMenu(self, self.tr("Set Children to ..."))
                aOne = qtAddAction(mSub, self._tree.trActive, icon=SHARED.theme.getIcon("checked:active"))
                aOne.triggered.connect(qtWeakLambda(self._recurseItemActive, True))
                aTwo = qtAddAction(mSub, self._tree.trInactive, icon=SHARED.theme.getIcon("unchecked:inactive"))
                aTwo.triggered.connect(qtWeakLambda(self._recurseItemActive, False))

    def _itemStatusImport(self, multi: bool) -> None:
        """Add actions for changing status or importance."""
        # Custom: 状态与重要性现在各有一个开关（130）。原来这里只看状态列，
        # 关掉状态列会把重要性一起锁掉，等于关一个开关坏另一个功能；
        # 两份菜单各按自己的开关走，两边都关才整体不出。
        showStatus = bool(CONFIG.showStatusColumn)
        showImport = bool(CONFIG.showImportanceColumn)
        if not (showStatus or showImport):
            return
        if self._item.isNovelLike():
            if not showStatus:
                return
            menu = qtAddMenu(self, self.tr("Set Status to ..."))
            current = self._item.itemStatus
            for key, entry in SHARED.project.data.itemStatus.iterItems():
                name = entry.name
                if not multi and current == key:
                    name += f" ({nwUnicode.U_CHECK})"
                action = qtAddAction(menu, name, icon=entry.icon)
                if multi:
                    action.triggered.connect(qtWeakLambda(self._iterSetItemStatus, key))
                else:
                    action.triggered.connect(qtWeakLambda(self._changeItemStatus, key))
            menu.addSeparator()
            action = qtAddAction(menu, self.tr("Manage Labels ..."))
            action.triggered.connect(qtLambda(self._view.projectSettingsRequest.emit, GuiProjectSettings.PAGE_STATUS))
        else:
            if not showImport:
                return
            menu = qtAddMenu(self, self.tr("Set Importance to ..."))
            current = self._item.itemImport
            for key, entry in SHARED.project.data.itemImport.iterItems():
                name = entry.name
                if not multi and current == key:
                    name += f" ({nwUnicode.U_CHECK})"
                action = qtAddAction(menu, name, icon=entry.icon)
                if multi:
                    action.triggered.connect(qtWeakLambda(self._iterSetItemImport, key))
                else:
                    action.triggered.connect(qtWeakLambda(self._changeItemImport, key))
            menu.addSeparator()
            action = qtAddAction(menu, self.tr("Manage Labels ..."))
            action.triggered.connect(qtLambda(self._view.projectSettingsRequest.emit, GuiProjectSettings.PAGE_IMPORT))

    def _itemTransform(self, isFile: bool, isFolder: bool) -> None:
        """Add actions for the Transform menu."""
        menu = qtAddMenu(self, self.tr("Transform ..."))

        trDoc = trConst(nwLabels.LAYOUT_NAME[nwItemLayout.DOCUMENT])
        trNote = trConst(nwLabels.LAYOUT_NAME[nwItemLayout.NOTE])
        loDoc = nwItemLayout.DOCUMENT
        loNote = nwItemLayout.NOTE
        isDocFile = isFile and self._item.isDocumentLayout()
        isNoteFile = isFile and self._item.isNoteLayout()

        if isNoteFile and self._item.documentAllowed():
            action = qtAddAction(menu, self.tr("Convert to {0}").format(trDoc))
            action.triggered.connect(qtWeakLambda(self._changeItemLayout, loDoc))

        if isDocFile:
            action = qtAddAction(menu, self.tr("Convert to {0}").format(trNote))
            action.triggered.connect(qtWeakLambda(self._changeItemLayout, loNote))

        if isFolder and self._item.documentAllowed():
            action = qtAddAction(menu, self.tr("Convert to {0}").format(trDoc))
            action.triggered.connect(qtWeakLambda(self._convertFolderToFile, loDoc))

        if isFolder:
            action = qtAddAction(menu, self.tr("Convert to {0}").format(trNote))
            action.triggered.connect(qtWeakLambda(self._convertFolderToFile, loNote))

        if self._children and isFile:
            action = qtAddAction(menu, self.tr("Merge Child Items into Self"))
            action.triggered.connect(qtLambda(self._tree.mergeDocuments, self._handle, False))
            action = qtAddAction(menu, self.tr("Merge Child Items into New"))
            action.triggered.connect(qtLambda(self._tree.mergeDocuments, self._handle, True))

        if self._children and isFolder:
            action = qtAddAction(menu, self.tr("Merge Documents in Folder"))
            action.triggered.connect(qtLambda(self._tree.mergeDocuments, self._handle, True))

        if isFile:
            action = qtAddAction(menu, self.tr("Split Document by Headings"))
            action.triggered.connect(qtLambda(self._tree.splitDocument, self._handle))

    def _expandCollapse(self) -> None:
        """Add actions for expand and collapse."""
        action = qtAddAction(self, self.tr("Expand All"))
        action.triggered.connect(qtLambda(self._tree.expandFromIndex, self._indices[0]))
        action = qtAddAction(self, self.tr("Collapse All"))
        action.triggered.connect(qtLambda(self._tree.collapseFromIndex, self._indices[0]))

    def _deleteOrTrash(self) -> None:
        """Add move to Trash action."""
        if self._model.trashSelection(self._indices) or (len(self._indices) == 1 and self._item.isRootType()):
            text = self.tr("Delete Permanently")
        else:
            text = self.tr("Move to Trash")
        action = qtAddAction(self, text)
        action.triggered.connect(self._tree.processDeleteRequest)

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _toggleItemActive(self) -> None:
        """Toggle the active status of an item."""
        if self._item.isFileType():
            self._item.setActive(not self._item.isActive)
            self._item.notifyToRefresh()

    ##
    #  Internal Functions
    ##

    def _iterItemActive(self, state: bool) -> None:
        """Set the active status of multiple items."""
        refresh = []
        for node in self._model.nodes(self._indices):
            if node.item.isFileType():
                node.item.setActive(state)
                refresh.append(node.item.itemHandle)
        SHARED.project.tree.refreshItems(refresh)

    def _recurseItemActive(self, state: bool) -> None:
        """Set the active status of an item and all its children."""
        refresh = []
        if self._item.isFileType():
            self._item.setActive(state)
            refresh.append(self._item.itemHandle)
        for child in self._node.allChildren():
            if child.item.isFileType():
                child.item.setActive(state)
                refresh.append(child.item.itemHandle)
        SHARED.project.tree.refreshItems(refresh)

    def _changeItemStatus(self, key: str) -> None:
        """Set a new status value of an item."""
        self._item.setStatus(key)
        self._item.notifyToRefresh()

    def _iterSetItemStatus(self, key: str) -> None:
        """Change the status value for multiple items."""
        refresh = []
        for node in self._model.nodes(self._indices):
            if node.item.isNovelLike():
                node.item.setStatus(key)
                refresh.append(node.item.itemHandle)
        SHARED.project.tree.refreshItems(refresh)

    def _changeItemImport(self, key: str) -> None:
        """Set a new importance value of an item."""
        self._item.setImport(key)
        self._item.notifyToRefresh()

    def _iterSetItemImport(self, key: str) -> None:
        """Change the status value for multiple items."""
        refresh = []
        for node in self._model.nodes(self._indices):
            if not node.item.isNovelLike():
                node.item.setImport(key)
                refresh.append(node.item.itemHandle)
        SHARED.project.tree.refreshItems(refresh)

    def _changeItemLayout(self, itemLayout: nwItemLayout) -> None:
        """Set a new item layout value of an item."""
        if itemLayout == nwItemLayout.DOCUMENT and self._item.documentAllowed():
            self._item.setLayout(nwItemLayout.DOCUMENT)
            self._item.notifyToRefresh()
            self._item.notifyNovelStructureChange()
        elif itemLayout == nwItemLayout.NOTE:
            self._item.setLayout(nwItemLayout.NOTE)
            self._item.notifyToRefresh()

    def _convertFolderToFile(self, itemLayout: nwItemLayout) -> None:
        """Convert a folder to a note or document."""
        if self._item.isFolderType():
            msgYes = SHARED.question(
                self.tr("Do you want to convert the folder to a {0}? This action cannot be reversed.").format(
                    trConst(nwLabels.LAYOUT_NAME[itemLayout])
                )
            )
            if msgYes and itemLayout == nwItemLayout.DOCUMENT and self._item.documentAllowed():
                self._item.setType(nwItemType.FILE)
                self._item.setLayout(nwItemLayout.DOCUMENT)
                self._item.notifyToRefresh()
                self._item.notifyNovelStructureChange()
            elif msgYes and itemLayout == nwItemLayout.NOTE:
                self._item.setType(nwItemType.FILE)
                self._item.setLayout(nwItemLayout.NOTE)
                self._item.notifyToRefresh()
            else:
                logger.info("Folder conversion cancelled")

class GuiMoveItem(NDialog):
    """Custom: pick the destination for 移动到…"""

    def __init__(self, parent: QWidget, model: ProjectModel, srcIndices: list[QModelIndex]) -> None:
        super().__init__(parent=parent)
        self.setObjectName("GuiMoveItem")
        self.setWindowTitle(self.tr("移动到"))

        self._model = model
        self._srcIndices = srcIndices
        self._srcHandles: set[str] = set()
        self._srcItem: ProjectItem | None = None
        for index in srcIndices:
            node = model.node(index)
            if node is not None and node.item is not None:
                self._srcHandles.add(node.item.itemHandle)
                if self._srcItem is None:
                    self._srcItem = node.item

        self.tree = QTreeWidget(self)
        self.tree.setObjectName("MoveItemTree")
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(16)
        self.tree.setMinimumSize(300, 380)
        self.tree.itemDoubleClicked.connect(lambda *_: self.accept())
        self._populate()

        self.btnOk = SHARED.theme.getStandardButton(nwStandardButton.OK, self)
        self.btnOk.setText(self.tr("移动到这里"))
        self.btnOk.clicked.connect(self.accept)
        self.btnCancel = SHARED.theme.getStandardButton(nwStandardButton.CANCEL, self)
        self.btnCancel.clicked.connect(self.reject)

        self.btnBox = QDialogButtonBox(self)
        self.btnBox.addButton(self.btnOk, QtRoleAccept)
        self.btnBox.addButton(self.btnCancel, QtRoleReject)

        self.lblInfo = QLabel(
            self.tr("选根目录 = 变成第一级（不作任何附属）；选文件夹、或选一篇文档（比如卷标题页），就是放到它下面。"),
            self,
        )
        self.lblInfo.setWordWrap(True)

        self.outerBox = QVBoxLayout()
        self.outerBox.setSpacing(10)
        self.outerBox.addWidget(self.lblInfo, 0)
        self.outerBox.addWidget(self.tree, 1)
        self.outerBox.addWidget(self.btnBox, 0)
        self.setLayout(self.outerBox)

        logger.debug("Ready: GuiMoveItem")

    def targetHandle(self) -> str | None:
        """Return the handle of the chosen destination."""
        item = self.tree.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def _populate(self) -> None:
        """List every root, folder and document that can receive the item."""
        if self._srcItem is None:
            return
        isDoc = any(
            (node := self._model.node(index)) is not None
            and node.item is not None
            and node.item.itemLayout == nwItemLayout.DOCUMENT
            for index in self._srcIndices
        )
        docClasses = (nwItemClass.NOVEL, nwItemClass.ARCHIVE, nwItemClass.TEMPLATE)

        for row in range(self._model.rowCount(QModelIndex())):
            rIdx = self._model.index(row, 0, QModelIndex())
            rNode = self._model.node(rIdx)
            if rNode is None or rNode.item is None:
                continue
            rItem = rNode.item
            if rItem.itemClass == nwItemClass.TRASH:
                continue
            if isDoc and rItem.itemClass not in docClasses:
                continue
            wItem = QTreeWidgetItem(self.tree, [rItem.itemName])
            wItem.setData(0, Qt.ItemDataRole.UserRole, rItem.itemHandle)
            self._addChildren(wItem, rIdx)

        self.tree.expandAll()

    def _addChildren(self, wItem: QTreeWidgetItem, pIdx: QModelIndex) -> None:
        """Recursively add the destinations below a root or folder.

        Custom: documents can receive items too, the same way drag and
        drop allows it, so a novel title page can hold a whole volume.
        """
        for row in range(self._model.rowCount(pIdx)):
            idx = self._model.index(row, 0, pIdx)
            cNode = self._model.node(idx)
            if cNode is None or cNode.item is None:
                continue
            cItem = cNode.item
            if cItem.itemHandle in self._srcHandles:
                continue  # never offer one of the moved items
            if self._isBelow(cNode):
                continue  # never offer a child of a moved item
            label = cItem.itemName
            if cItem.itemType != nwItemType.FOLDER:
                label = f"{label}（文档）"
            cWItem = QTreeWidgetItem(wItem, [label])
            cWItem.setData(0, Qt.ItemDataRole.UserRole, cItem.itemHandle)
            self._addChildren(cWItem, idx)

    def _isBelow(self, node: ProjectNode) -> bool:
        """Custom: return True if node sits below one of the moved items."""
        parent = node.parent()
        while parent is not None:
            if parent.item is not None and parent.item.itemHandle in self._srcHandles:
                return True
            parent = parent.parent()
        return False




