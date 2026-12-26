"""
novelWriter - GUI Card Menu
===========================

This file is a part of novelWriter.

Copyright (C) 2026 Veronica Berglyd Olsen and novelWriter contributors

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <https://www.gnu.org/licenses/>.
"""  # noqa

from __future__ import annotations

import logging

from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLineEdit,
    QMenu,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from novelwriter import SHARED
from novelwriter.common import qtAddAction, qtLambda
from novelwriter.constants import nwKeyWords, nwLabels, trConst
from novelwriter.editor import cardinsert
from novelwriter.enum import nwDocMode, nwItemClass
from novelwriter.types import QtUserRole

if TYPE_CHECKING:
    from novelwriter.guimain import GuiMain

logger = logging.getLogger(__name__)


# Custom: the menu lists every card kind, in the three groups and the order
# that editor/cardinsert.py defines, so the menu bar, the Ctrl+K letters and
# the right-click menu all report the same ten cards. Keeping one table there
# means a new kind cannot appear in one entry point and go missing in another.
# The tags are the native keywords, so nothing new is written to the text: a
# card is the shortcut that writes a correct ``@char:`` line, not a syntax.
CARD_GROUPS = cardinsert.CARD_GROUPS

# Custom: the item class a card lives in -> the keyword that references it.
# Used by the pick-by-name dialog, which only knows the class of the card
# it lists, not the keyword the author wants to write.
CLASS_TAG: dict[nwItemClass, str] = {
    nwItemClass.CHARACTER: nwKeyWords.CHAR_KEY,
    nwItemClass.WORLD: nwKeyWords.WORLD_KEY,
    nwItemClass.OBJECT: nwKeyWords.OBJECT_KEY,
    nwItemClass.ENTITY: nwKeyWords.ENTITY_KEY,
    nwItemClass.PLOT: nwKeyWords.PLOT_KEY,
    nwItemClass.TIMELINE: nwKeyWords.TIME_KEY,
    nwItemClass.CUSTOM: nwKeyWords.CUSTOM_KEY,
}

# Custom: the order the classes are listed in the dialogs. Same order as
# the card menu: people, places and things, story.
CLASS_ORDER: tuple[nwItemClass, ...] = (
    nwItemClass.CHARACTER,
    nwItemClass.ENTITY,
    nwItemClass.WORLD,
    nwItemClass.OBJECT,
    nwItemClass.PLOT,
    nwItemClass.TIMELINE,
    nwItemClass.CUSTOM,
    nwItemClass.NOVEL,
)


def classLabel(className: str) -> str:
    """Return the translated name of a card class."""
    try:
        itemClass = nwItemClass[className]
    except KeyError:
        return className
    return trConst(nwLabels.CLASS_NAME[itemClass])


def _classRank(className: str) -> int:
    """Return the sort rank of a card class."""
    try:
        return CLASS_ORDER.index(nwItemClass[className])
    except (KeyError, ValueError):
        return len(CLASS_ORDER)


class CardMenu(QMenu):
    """Custom: the 卡片(K) menu in the menu bar.

    One click writes the tag prefix of that card kind and leaves the cursor
    behind the colon, so the completer offers every card of that kind and
    filters as the author types. The menu never lists the cards themselves:
    a project can hold hundreds of characters and thousands of objects, and
    a menu that size cannot be used. The two commands below the line that
    do need a list open a searchable dialog for the same reason.

    Mount it from ``gui/mainmenu.py``, between the insert and tools menus::

        self._buildCardMenu()

    ...
        def _buildCardMenu(self) -> None:
            self.cardMenu = CardMenu(self.mainGui)
            self.addMenu(self.cardMenu)

    """
    def __init__(self, mainGui: GuiMain) -> None:
        super().__init__(mainGui)

        self.mainGui = mainGui

        self.setTitle(self.tr("卡片(&K)"))

        self._buildMenu()

        self.aboutToShow.connect(self._updateEnabled)

    ##
    #  Internal Functions
    ##

    def _buildMenu(self) -> None:
        """Fill the menu with the card kinds and the two list commands."""
        self._kindActions = []
        for group in CARD_GROUPS:
            for kind in group:
                action = qtAddAction(self, self.tr(kind.label))
                if kind.note:
                    action.setStatusTip(
                        self.tr("{0}（写 {1}: 后从候选里选）").format(kind.note, kind.tag)
                    )
                action.triggered.connect(qtLambda(self._insertKind, kind.tag))
                self._kindActions.append(action)
            self.addSeparator()

        # Named 引用已有卡片 on purpose: this one writes a reference into the
        # body. 所有卡片 is the lookup side, which opens a card to be edited;
        # the two share one dialog but not one meaning, so they keep two names.
        self.aPickCard = qtAddAction(self, self.tr("引用已有卡片…"))
        self.aPickCard.triggered.connect(self._pickCard)

        # Named "所有卡片" on purpose: "管理卡片" is reserved for the card
        # configuration window that is still to come.
        self.aManageCards = qtAddAction(self, self.tr("所有卡片…"))
        self.aManageCards.triggered.connect(self._manageCards)

    def _updateEnabled(self) -> None:
        """Card entries need a project, and the kinds need a document."""
        hasProject = SHARED.hasProject
        editor = self.mainGui.docPanes.docEditor
        hasDoc = hasProject and editor.docHandle is not None
        for action in self._kindActions:
            action.setEnabled(hasDoc)
        self.aPickCard.setEnabled(hasDoc)
        self.aManageCards.setEnabled(hasProject)

    def _editor(self):
        """Return the editor the cards are written into."""
        return self.mainGui.docPanes.docEditor

    def _insertKind(self, tag: str) -> None:
        """Write a card tag of the given kind at the cursor."""
        if not SHARED.hasProject:
            return
        editor = self._editor()
        editor.setFocus()
        if not editor.insertCardTag(tag):
            SHARED.newStatusMessage(self.tr("请先打开一篇文档"))

    def _pickCard(self) -> None:
        """Insert a reference to a card that already exists."""
        if not SHARED.hasProject:
            return
        dialog = CardListDialog(self.mainGui, pick=True)
        if dialog.exec() and (chosen := dialog.chosen):
            tagKey, cardName = chosen
            editor = self._editor()
            editor.setFocus()
            editor.insertCardTag(tagKey, f" {cardName}")
        dialog.deleteLater()

    def _manageCards(self) -> None:
        """Look up a card and open the document it is defined in."""
        if not SHARED.hasProject:
            return
        dialog = CardListDialog(self.mainGui, pick=False)
        if dialog.exec() and dialog.jumpHandle:
            self.mainGui.docPanes.openDocumentInMode(
                dialog.jumpHandle, nwDocMode.EDIT, dialog.jumpTitle, True
            )
        dialog.deleteLater()


class CardListDialog(QDialog):
    """Custom: a searchable list of the cards in the project.

    Used twice: to pick a card by name and insert a reference to it, and to
    look one up and open the document it is defined in. Both need a search
    box rather than a submenu, for the same reason the menu has no lists.
    """

    def __init__(self, parent: QWidget, pick: bool) -> None:
        super().__init__(parent)

        self._pick = pick

        self.chosen: tuple[str, str] | None = None
        self.jumpHandle: str = ""
        self.jumpTitle: str = ""

        self.setWindowTitle(self.tr("插入卡片") if pick else self.tr("卡片"))
        self.setMinimumSize(560, 420)

        self.searchBox = QLineEdit(self)
        self.searchBox.setPlaceholderText(self.tr("搜索卡片名…"))
        self.searchBox.setClearButtonEnabled(True)
        self.searchBox.textChanged.connect(self._applyFilter)

        self.cardList = QTreeWidget(self)
        self.cardList.setHeaderLabels([
            self.tr("卡片"), self.tr("类型"), self.tr("引用")
        ])
        self.cardList.setRootIsDecorated(False)
        self.cardList.setUniformRowHeights(True)
        self.cardList.setAllColumnsShowFocus(True)
        self.cardList.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        header = self.cardList.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.cardList.itemActivated.connect(self._acceptItem)

        self.buttonBox = QDialogButtonBox(parent=self)
        if pick:
            self.buttonBox.setStandardButtons(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
            )
            self.aConfirm = self.buttonBox.button(QDialogButtonBox.StandardButton.Ok)
            self.aConfirm.setText(self.tr("插入"))
            self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).setText(self.tr("取消"))
        else:
            self.buttonBox.setStandardButtons(QDialogButtonBox.StandardButton.Close)
            self.buttonBox.button(QDialogButtonBox.StandardButton.Close).setText(self.tr("关闭"))
            self.aConfirm = self.buttonBox.addButton(
                self.tr("打开"), QDialogButtonBox.ButtonRole.AcceptRole
            )
        self.aConfirm.clicked.connect(self._confirm)
        self.buttonBox.rejected.connect(self.reject)

        self._layout = QVBoxLayout(self)
        self._layout.addWidget(self.searchBox)
        self._layout.addWidget(self.cardList, 1)
        self._layout.addWidget(self.buttonBox)

        self._loadCards()

        self.searchBox.setFocus()

    ##
    #  Internal Functions
    ##

    def _loadCards(self) -> None:
        """Read every card of the project from the index."""
        self.cardList.clear()
        if not SHARED.hasProject:
            return

        index = SHARED.project.index
        counts = index.getTagUseCounts()
        rows: list[tuple[int, str, str, str, str, int, str]] = []
        for tag, name, className, iItem, _hItem in index.getTagsData(activeOnly=True):
            tHandle = iItem.item.itemHandle if iItem is not None else ""
            rows.append((
                _classRank(className), (name or tag).lower(), tag, name or tag,
                className, counts.get(tag, 0), tHandle,
            ))

        rows.sort()
        for _rank, _sort, tag, name, className, count, tHandle in rows:
            item = QTreeWidgetItem([name, classLabel(className), str(count)])
            item.setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            item.setData(0, QtUserRole, (tag, name, className, tHandle))
            self.cardList.addTopLevelItem(item)

        if self.cardList.topLevelItemCount():
            self.cardList.setCurrentItem(self.cardList.topLevelItem(0))

        self._applyFilter(self.searchBox.text())

    def _applyFilter(self, text: str) -> None:
        """Hide the cards that do not match the search box."""
        query = text.strip().lower()
        visible = 0
        for row in range(self.cardList.topLevelItemCount()):
            item = self.cardList.topLevelItem(row)
            match = not query or query in item.text(0).lower() or query in item.text(1).lower()
            item.setHidden(not match)
            if match and visible == 0:
                self.cardList.setCurrentItem(item)
            visible += 1 if match else 0
        self.aConfirm.setEnabled(visible > 0)

    def _confirm(self) -> None:
        """Act on the current selection."""
        item = self.cardList.currentItem()
        if item is not None:
            self._acceptItem(item)

    def _acceptItem(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        """Take the activated card and close the dialog."""
        data = item.data(0, QtUserRole)
        if not isinstance(data, tuple):
            return
        tag, name, className, tHandle = data
        if self._pick:
            try:
                tagKey = CLASS_TAG.get(nwItemClass[className], "")
            except KeyError:
                tagKey = ""
            if not tagKey:
                SHARED.newStatusMessage(self.tr("这张卡没有可以引用的类型"))
                return
            self.chosen = (tagKey, name)
        else:
            self.jumpHandle = tHandle
            self.jumpTitle = name
        QDialog.accept(self)
