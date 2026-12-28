"""
novelWriter - GUI Document Viewer Panel
=======================================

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

from enum import Enum
from typing import TYPE_CHECKING, ClassVar

from PyQt6.QtCore import QModelIndex, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QMenu,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from novelwriter import CONFIG, SHARED
from novelwriter.common import checkInt, qtAddAction, uiIsChinese
from novelwriter.constants import nwKeyWords, nwLabels, nwLists, nwStyles, trConst
from novelwriter.enum import nwChange, nwDocMode, nwItemClass
from novelwriter.extensions.modified import NFlatIconButton
from novelwriter.extensions.tabwidget import NTabWidget
from novelwriter.types import QtDecorationRole, QtDisplayRole, QtHeaderFixed, QtHeaderToContents, QtUserRole

if TYPE_CHECKING:
    from novelwriter.core.indexdata import IndexHeading, IndexNode

logger = logging.getLogger(__name__)


class GuiDocViewerPanel(QWidget):
    """GUI: Document Viewer Panel.

    The panel of project meta data below the viewer.
    """

    openDocumentRequest = pyqtSignal(str, Enum, str, bool)
    loadDocumentTagRequest = pyqtSignal(str, Enum)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        logger.debug("Create: GuiDocViewerPanel")

        self._lastHandle = None

        iSz = SHARED.theme.baseIconSize

        self.tabBackRefs = _ViewPanelBackRefs(self)

        self.optsMenu = QMenu(self)

        self.aInactive = qtAddAction(self.optsMenu, self.tr("Hide Inactive Tags"))
        self.aInactive.setCheckable(True)
        self.aInactive.toggled.connect(self._toggleHideInactive)

        self.optsButton = NFlatIconButton(self, iSz, "more_vertical:default")
        self.optsButton.setToolTip(self.tr("Options"))
        self.optsButton.setMenu(self.optsMenu)
        self.optsButton.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        self.mainTabs = NTabWidget(self)
        self.mainTabs.addTab(self.tabBackRefs, self.tr("References"))
        self.mainTabs.setCornerWidget(self.optsButton, Qt.Corner.TopLeftCorner)

        self.kwTabs: dict[str, _ViewPanelKeyWords] = {}
        self.idTabs: dict[str, int] = {}
        for itemClass in nwLists.USER_CLASSES:
            cTab = _ViewPanelKeyWords(self, itemClass)
            tabId = self.mainTabs.addTab(cTab, trConst(nwLabels.CLASS_NAME[itemClass]))
            self.kwTabs[itemClass.name] = cTab
            self.idTabs[itemClass.name] = tabId

        # Assemble
        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.mainTabs)
        self.outerBox.setContentsMargins(0, 0, 0, 0)

        self.setLayout(self.outerBox)
        self.updateTheme(init=True)

        logger.debug("Ready: GuiDocViewerPanel")

    ##
    #  Methods
    ##

    def updateTheme(self, *, init: bool = False) -> None:
        """Update theme elements."""
        logger.debug("Theme Update: GuiDocViewerPanel")

        self.mainTabs.refreshTheme()
        if not init:
            self.optsButton.refreshTheme()
            self.tabBackRefs.updateTheme()
            self.tabBackRefs.refreshContent(self._lastHandle)
            for tab in self.kwTabs.values():
                tab.updateTheme()
            self._loadAllTags()

    def openProjectTasks(self) -> None:
        """Run open project tasks."""
        colWidths = SHARED.project.options.getDict("GuiDocViewerPanel", "colWidths", {})
        hideInactive = SHARED.project.options.getBool("GuiDocViewerPanel", "hideInactive", False)
        self.aInactive.setChecked(hideInactive)
        if isinstance(colWidths, dict):
            for key, value in colWidths.items():
                if key in self.kwTabs and isinstance(value, list):
                    self.kwTabs[key].setColumnWidths(value)

    def closeProjectTasks(self) -> None:
        """Run close project tasks."""
        logger.debug("Saving State: GuiDocViewerPanel")
        colWidths = {k: t.getColumnWidths() for k, t in self.kwTabs.items()}
        hideInactive = self.aInactive.isChecked()
        SHARED.project.options.setValue("GuiDocViewerPanel", "colWidths", colWidths)
        SHARED.project.options.setValue("GuiDocViewerPanel", "hideInactive", hideInactive)

    ##
    #  Public Slots
    ##

    @pyqtSlot()
    def indexWasCleared(self) -> None:
        """Handle event when the index has been cleared of content."""
        self.tabBackRefs.clearContent()
        for cTab in self.kwTabs.values():
            cTab.clearContent()

    @pyqtSlot()
    def indexHasAppeared(self) -> None:
        """Handle event when the index has appeared."""
        self._loadAllTags()
        self._updateTabVisibility()
        self.updateHandle(self._lastHandle)

    @pyqtSlot(str, Enum)
    def onProjectItemChanged(self, tHandle: str, change: nwChange) -> None:
        """Update meta data for project item."""
        self.tabBackRefs.refreshDocument(tHandle)
        activeOnly = self.aInactive.isChecked()
        for key in SHARED.project.index.getDocumentTags(tHandle):
            name, tClass, iItem, hItem = SHARED.project.index.getSingleTag(key)
            if tClass in self.kwTabs and iItem and hItem:
                if not activeOnly or (iItem and iItem.item.isActive):
                    self.kwTabs[tClass].addUpdateEntry(key, name, iItem, hItem)
                else:
                    self.kwTabs[tClass].removeEntry(key)
        self._refreshUseCounts()
        self._updateTabVisibility()

    @pyqtSlot(str)
    def updateHandle(self, tHandle: str | None) -> None:
        """Update the document handle."""
        self._lastHandle = tHandle
        self.tabBackRefs.refreshContent(tHandle or None)

    @pyqtSlot(list, list)
    def updateChangedTags(self, updated: list[str], deleted: list[str]) -> None:
        """Forward tags changes to the lists."""
        for key in updated:
            name, tClass, iItem, hItem = SHARED.project.index.getSingleTag(key)
            if tClass in self.kwTabs and iItem and hItem:
                self.kwTabs[tClass].addUpdateEntry(key, name, iItem, hItem)
        for key in deleted:
            for cTab in self.kwTabs.values():
                if cTab.removeEntry(key):
                    break
            else:
                logger.warning("Could not remove tag '%s' from view panel", key)
        self._refreshUseCounts()
        self._updateTabVisibility()

    @pyqtSlot(list)
    def updateChangedRefs(self, updated: list[str]) -> None:
        """Refresh back references when a tracked handle has changed."""
        if self._lastHandle in updated:
            self.tabBackRefs.refreshContent(self._lastHandle)
        self._refreshUseCounts()

    @pyqtSlot(str)
    def updateStatusLabels(self, kind: str) -> None:
        """Update the importance labels."""
        if kind == "i":
            self._loadAllTags()

    ##
    #  Private Slots
    ##

    @pyqtSlot(bool)
    def _toggleHideInactive(self, state: bool) -> None:
        """Process toggling of active/inactive visibility."""
        logger.debug("Setting inactive items to %s", "hidden" if state else "visible")
        for cTab in self.kwTabs.values():
            cTab.clearContent()
        self._loadAllTags()
        self._updateTabVisibility()

    ##
    #  Internal Functions
    ##

    def _updateTabVisibility(self) -> None:
        """Hide class tabs with no content."""
        for tClass, cTab in self.kwTabs.items():
            self.mainTabs.setTabVisible(self.idTabs[tClass], cTab.countEntries() > 0)

    def _loadAllTags(self) -> None:
        """Load all tags into the tabs."""
        data = SHARED.project.index.getTagsData(activeOnly=self.aInactive.isChecked())
        for key, name, tClass, iItem, hItem in data:
            if tClass in self.kwTabs and iItem and hItem:
                self.kwTabs[tClass].addUpdateEntry(key, name, iItem, hItem)
        self._refreshUseCounts()

    def _refreshUseCounts(self) -> None:
        """Update the tag use counts in the tabs."""
        counts = SHARED.project.index.getTagUseCounts()
        for cTab in self.kwTabs.values():
            cTab.setUseCounts(counts)


class _ViewPanelBackRefs(QTreeWidget):
    C_DATA = 0
    C_DOC = 0
    C_EDIT = 1
    C_VIEW = 2
    C_TITLE = 3
    C_MODE = 4

    D_HANDLE = QtUserRole

    # 引用键 → 这一章里的关系，按此顺序拼进「出现方式」列。
    # 卡只有一种（人物卡），出场 / 视角 / 焦点 / 提及是它在这一章被引用的方式。
    # 每项是（引用键, 中文, 英文）：列里按界面语言取词，0.3.1-04。
    REF_MODES: ClassVar[list[tuple[str, str, str]]] = [
        (nwKeyWords.CHAR_KEY, "出场", "Attends"),
        (nwKeyWords.POV_KEY, "视角", "POV"),
        (nwKeyWords.FOCUS_KEY, "焦点", "Focus"),
        (nwKeyWords.MENTION_KEY, "提及", "Mentioned"),
    ]

    def __init__(self, parent: GuiDocViewerPanel) -> None:
        super().__init__(parent=parent)

        self._parent = parent
        self._treeMap: dict[str, QTreeWidgetItem] = {}

        iPx = SHARED.theme.baseIconHeight
        iSz = SHARED.theme.baseIconSize

        # Custom: the first column aggregates 「卷 › 章」 paths (see the
        # path[:2] join further down), not document names, so the header must
        # not reuse tr("Document") — that would also rename every legitimate
        # "document" elsewhere (outline, project tree tooltips). Pick the word
        # by interface language instead. The mode column used to be hardcoded
        # Chinese, so it gets the same treatment to keep English UI clean.
        isZh = uiIsChinese()
        sSection = "章节" if isZh else "Section"
        sMode = "出现方式" if isZh else "Appearance"

        self.setHeaderLabels([
            sSection,
            "",
            "",
            self.tr("First Heading"),
            sMode,
        ])
        self.setIndentation(0)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setIconSize(iSz)
        self.setFrameStyle(QFrame.Shape.NoFrame)

        # Set Header Sizes
        if header := self.header():  # pragma: no branch
            header.setStretchLastSection(True)
            header.setMinimumSectionSize(iPx + 6)  # See Issue #1627
            header.setSectionResizeMode(self.C_DOC, QtHeaderToContents)
            header.setSectionResizeMode(self.C_EDIT, QtHeaderFixed)
            header.setSectionResizeMode(self.C_VIEW, QtHeaderFixed)
            header.setSectionResizeMode(self.C_TITLE, QtHeaderToContents)
            header.setSectionResizeMode(self.C_MODE, QtHeaderToContents)
            header.resizeSection(self.C_EDIT, iPx + 6)
            header.resizeSection(self.C_VIEW, iPx + 6)
            header.setSectionsMovable(False)

        # Cache Icons Locally
        self._editIcon = SHARED.theme.getIcon("edit:change")
        self._viewIcon = SHARED.theme.getIcon("view:action")

        # Signals
        self.clicked.connect(self._treeItemClicked)
        self.doubleClicked.connect(self._treeItemDoubleClicked)

    def updateTheme(self) -> None:
        """Update theme elements."""
        logger.debug("Theme Update: _ViewPanelBackRefs")

        self._editIcon = SHARED.theme.getIcon("edit:change")
        self._viewIcon = SHARED.theme.getIcon("view:action")
        for i in range(self.topLevelItemCount()):
            if item := self.topLevelItem(i):  # pragma: no branch
                item.setIcon(self.C_EDIT, self._editIcon)
                item.setIcon(self.C_VIEW, self._viewIcon)

    def clearContent(self) -> None:
        """Clear the widget."""
        self.clear()
        self._treeMap = {}

    def refreshContent(self, dHandle: str | None) -> None:
        """Update the content."""
        self.clearContent()
        if not dHandle:
            return

        index = SHARED.project.index
        tTags = index.getDocumentTags(dHandle)
        if not tTags:
            logger.debug("BackRefs: card '%s' has no tags", dHandle)
            return

        tSet = {t.lower() for t in tTags}

        # 卡本身只有一种（人物卡）。这一章以什么方式引用它，就记什么：
        # 在场 / 视角 / 焦点 / 提及。同一章可同时命中多个，全部保留。
        # 索引里 references 的结构是 {标签: {引用键, ...}}。
        hits: dict[str, list] = {}
        for aHandle, sTitle, hItem in index.iterAllHeaders():
            if aHandle == dHandle:
                continue
            rKeys: set[str] = set()
            for rTag, rModes in hItem.references.items():
                if rTag in tSet:
                    rKeys.update(rModes)
            modes = {kKey for kKey, _, _ in self.REF_MODES if kKey in rKeys}
            if not modes:
                continue
            if aHandle in hits:
                hits[aHandle][2].update(modes)
            else:
                hits[aHandle] = ["" if sTitle == "T0000" else sTitle, hItem, modes]

        logger.debug("BackRefs: card '%s' tags=%s hits=%d", dHandle, tTags, len(hits))
        if not hits:
            return

        tree = SHARED.project.tree
        order = {h: i for i, h in enumerate(tree.allDocs())}

        # 按文档聚合：一行一个引用它的文档。顺序按项目树 allDocs() 的位置，
        # 不按索引遍历顺序。
        # itemPath 是从本节点往上走的（不含自己），所以 reversed 之后
        # path[:2] 取到的是「项目根 › 卷」，只用来拼第一列的卷路径。
        # 分组键必须用文档本身：早前用 path[:2] 的 handle 当键，同一卷下
        # 所有章算成一组，只留下 pos 最小的那条（第 1 章），0.3.1-05。
        groups: dict[tuple[str, ...], list] = {}
        for tHandle, (sTitle, hItem, modes) in hits.items():
            path = list(reversed(tree.itemPath(tHandle, withName=True)))
            shown = path[:2]
            key = (tHandle,)
            tLabel = " › ".join(name for _, name in shown) or tHandle
            pos = order.get(tHandle, 10**6)
            if key not in groups:
                groups[key] = [pos, tHandle, sTitle, hItem, tLabel, set(modes)]
            else:
                cGroup = groups[key]
                cGroup[5].update(modes)
                if pos < cGroup[0]:
                    cGroup[0], cGroup[1], cGroup[2], cGroup[3] = pos, tHandle, sTitle, hItem

        isZh = uiIsChinese()
        sep = "、" if isZh else ", "
        for _, tHandle, sTitle, hItem, tLabel, modes in sorted(groups.values(), key=lambda g: g[0]):
            mText = sep.join(
                (sZh if isZh else sEn) for kKey, sZh, sEn in self.REF_MODES if kKey in modes
            )
            self._setTreeItemValues(tHandle, sTitle, hItem, tLabel, mText)

    def refreshDocument(self, tHandle: str) -> None:
        """Refresh document meta data."""
        if iItem := SHARED.project.index.getItemData(tHandle):
            for sTitle, hItem in iItem.items():
                if f"{tHandle}:{sTitle}" in self._treeMap:
                    self._setTreeItemValues(tHandle, sTitle, hItem, onlyUpdate=True)

    ##
    #  Private Slots
    ##

    @pyqtSlot("QModelIndex")
    def _treeItemClicked(self, index: QModelIndex) -> None:
        """Emit document open signal on user click."""
        tHandle = index.siblingAtColumn(self.C_DATA).data(self.D_HANDLE)
        if index.column() == self.C_EDIT:
            self._parent.openDocumentRequest.emit(tHandle, nwDocMode.EDIT, "", True)
        elif index.column() == self.C_VIEW:
            self._parent.openDocumentRequest.emit(tHandle, nwDocMode.VIEW, "", True)

    @pyqtSlot("QModelIndex")
    def _treeItemDoubleClicked(self, index: QModelIndex) -> None:
        """Emit follow tag signal on user double click."""
        tHandle = index.siblingAtColumn(self.C_DATA).data(self.D_HANDLE)
        if index.column() not in (self.C_EDIT, self.C_VIEW):
            self._parent.openDocumentRequest.emit(tHandle, nwDocMode.VIEW, "", True)

    ##
    #  Internal Functions
    ##

    def _setTreeItemValues(
        self,
        tHandle: str,
        sTitle: str,
        hItem: IndexHeading,
        label: str = "",
        mode: str | None = None,
        onlyUpdate: bool = False,
    ) -> None:
        """Add or update a tree item."""
        tKey = f"{tHandle}:{sTitle}"
        if onlyUpdate and tKey not in self._treeMap:
            return

        if nwItem := SHARED.project.tree[tHandle]:
            iLevel = nwStyles.H_LEVEL.get(hItem.level, 0) if nwItem.isDocumentLayout() else 5
            hDec = SHARED.theme.getHeaderDecorationNarrow(iLevel)

            trItem = self._treeMap[tKey] if tKey in self._treeMap else QTreeWidgetItem()

            sLabel = label or nwItem.itemName
            trItem.setIcon(self.C_DOC, nwItem.getMainIcon())
            trItem.setText(self.C_DOC, sLabel)
            trItem.setToolTip(self.C_DOC, sLabel)
            trItem.setIcon(self.C_EDIT, self._editIcon)
            trItem.setIcon(self.C_VIEW, self._viewIcon)
            trItem.setData(self.C_TITLE, QtDecorationRole, hDec)
            trItem.setText(self.C_TITLE, hItem.title)
            trItem.setToolTip(self.C_TITLE, hItem.title)
            if mode is not None:
                trItem.setText(self.C_MODE, mode)
                trItem.setToolTip(self.C_MODE, mode)
            trItem.setData(self.C_DATA, self.D_HANDLE, tHandle)

            if tKey not in self._treeMap:
                self.addTopLevelItem(trItem)
                self._treeMap[tKey] = trItem


class _ViewPanelKeyWords(QTreeWidget):
    C_DATA = 0
    C_NAME = 0
    C_EDIT = 1
    C_VIEW = 2
    C_IMPORT = 3
    C_DOC = 4
    C_TITLE = 5
    C_USES = 6
    C_SHORT = 7

    D_TAG = QtUserRole

    def __init__(self, parent: GuiDocViewerPanel, itemClass: nwItemClass) -> None:
        super().__init__(parent=parent)

        self._parent = parent
        self._class = itemClass
        self._treeMap: dict[str, QTreeWidgetItem] = {}

        iPx = SHARED.theme.baseIconHeight
        iSz = SHARED.theme.baseIconSize

        self.setHeaderLabels([
            self.tr("Tag"),
            "",
            "",
            self.tr("Importance"),
            self.tr("Document"),
            self.tr("Heading"),
            self.tr("Uses"),
            self.tr("Short Description"),
        ])
        self.setIndentation(0)
        self.setIconSize(iSz)
        self.setFrameStyle(QFrame.Shape.NoFrame)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setExpandsOnDoubleClick(False)
        self.setDragEnabled(False)
        self.setSortingEnabled(True)
        self.sortByColumn(self.C_NAME, Qt.SortOrder.AscendingOrder)

        # Set Header Sizes
        if header := self.header():  # pragma: no branch
            header.setStretchLastSection(True)
            header.setMinimumSectionSize(iPx + 6)  # See Issue #1627
            header.setSectionResizeMode(self.C_EDIT, QtHeaderFixed)
            header.setSectionResizeMode(self.C_VIEW, QtHeaderFixed)
            header.resizeSection(self.C_EDIT, iPx + 6)
            header.resizeSection(self.C_VIEW, iPx + 6)
            header.setSectionsMovable(False)

        # Cache Icons Locally
        self.updateTheme()

        # Signals
        self.clicked.connect(self._treeItemClicked)
        self.doubleClicked.connect(self._treeItemDoubleClicked)

    def updateTheme(self) -> None:
        """Update theme elements."""
        logger.debug("Theme Update: _ViewPanelKeyWords")

        self._classIcon = SHARED.theme.getIcon(nwLabels.CLASS_ICON[self._class])
        self._editIcon = SHARED.theme.getIcon("edit:change")
        self._viewIcon = SHARED.theme.getIcon("view:action")

    def countEntries(self) -> int:
        """Return the number of items in the list."""
        return self.topLevelItemCount()

    def clearContent(self) -> None:
        """Clear the list."""
        self._treeMap = {}
        self.clear()

    def addUpdateEntry(self, tag: str, name: str, iItem: IndexNode, hItem: IndexHeading) -> None:
        """Add a new entry, or update an existing one."""
        nwItem = iItem.item
        impLabel, impIcon = nwItem.getImportStatus()
        iLevel = nwStyles.H_LEVEL.get(hItem.level, 0) if nwItem.isDocumentLayout() else 5
        hDec = SHARED.theme.getHeaderDecorationNarrow(iLevel)

        # This can not use a get call to the dictionary as that would create an
        # instance of the QTreeWidgetItem, which has some weird side effects
        trItem = self._treeMap[tag] if tag in self._treeMap else QTreeWidgetItem()

        trItem.setIcon(self.C_NAME, self._classIcon)
        trItem.setText(self.C_NAME, name)
        trItem.setToolTip(self.C_NAME, name)
        trItem.setIcon(self.C_EDIT, self._editIcon)
        trItem.setIcon(self.C_VIEW, self._viewIcon)
        trItem.setIcon(self.C_IMPORT, impIcon)
        trItem.setText(self.C_IMPORT, impLabel)
        trItem.setToolTip(self.C_IMPORT, impLabel)
        trItem.setIcon(self.C_DOC, nwItem.getMainIcon())
        trItem.setText(self.C_DOC, nwItem.itemName)
        trItem.setToolTip(self.C_DOC, nwItem.itemName)
        trItem.setData(self.C_TITLE, QtDecorationRole, hDec)
        trItem.setText(self.C_TITLE, hItem.title)
        trItem.setToolTip(self.C_TITLE, hItem.title)
        trItem.setText(self.C_SHORT, hItem.synopsis)
        trItem.setToolTip(self.C_SHORT, hItem.synopsis)
        trItem.setData(self.C_DATA, self.D_TAG, tag)

        if tag not in self._treeMap:
            self.addTopLevelItem(trItem)
            self._treeMap[tag] = trItem

    def removeEntry(self, tag: str) -> bool:
        """Remove a tag from the list."""
        if tag in self._treeMap:
            self.takeTopLevelItem(self.indexOfTopLevelItem(self._treeMap[tag]))
            self._treeMap.pop(tag, None)
            return True
        return False

    def setUseCounts(self, counts: dict[str, int]) -> None:
        """Set the number of headings referencing each tag."""
        for tag, trItem in self._treeMap.items():
            trItem.setData(self.C_USES, QtDisplayRole, counts.get(tag, 0))

    def setColumnWidths(self, widths: list[int]) -> None:
        """Set the column widths."""
        if isinstance(widths, list) and len(widths) >= 5:
            self.setColumnWidth(self.C_NAME, checkInt(widths[0], 100))
            self.setColumnWidth(self.C_IMPORT, checkInt(widths[1], 100))
            self.setColumnWidth(self.C_DOC, checkInt(widths[2], 100))
            self.setColumnWidth(self.C_TITLE, checkInt(widths[3], 100))
            self.setColumnWidth(self.C_USES, checkInt(widths[4], 50))

    def getColumnWidths(self) -> list[int]:
        """Get the widths of the user-adjustable columns."""
        return [
            self.columnWidth(self.C_NAME),
            self.columnWidth(self.C_IMPORT),
            self.columnWidth(self.C_DOC),
            self.columnWidth(self.C_TITLE),
            self.columnWidth(self.C_USES),
        ]

    ##
    #  Private Slots
    ##

    @pyqtSlot("QModelIndex")
    def _treeItemClicked(self, index: QModelIndex) -> None:
        """Emit follow tag signal on user click."""
        tag = index.siblingAtColumn(self.C_DATA).data(self.D_TAG)
        if index.column() == self.C_EDIT:
            self._parent.loadDocumentTagRequest.emit(tag, nwDocMode.EDIT)
        elif index.column() == self.C_VIEW:
            self._parent.loadDocumentTagRequest.emit(tag, nwDocMode.VIEW)

    @pyqtSlot("QModelIndex")
    def _treeItemDoubleClicked(self, index: QModelIndex) -> None:
        """Emit follow tag signal on user double click."""
        tag = index.siblingAtColumn(self.C_DATA).data(self.D_TAG)
        if index.column() not in (self.C_EDIT, self.C_VIEW):
            self._parent.loadDocumentTagRequest.emit(tag, nwDocMode.VIEW)
