"""
novelWriter - GUI Document Panes
================================

This file is a part of novelWriter.

Copyright (C) 2026 Veronica Berglyd Olsen and novelWriter contributors.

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

from typing import TYPE_CHECKING, Any

from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QResizeEvent
from PyQt6.QtWidgets import QFileDialog, QSplitter, QVBoxLayout, QWidget

from novelwriter import CONFIG, SHARED
from novelwriter.common import formatFileFilter
from novelwriter.config import VIEW_PANE_RATIOS
from novelwriter.editor.editor import GuiDocEditor
from novelwriter.editor.viewer import GuiDocViewer
from novelwriter.editor.viewerpanel import GuiDocViewerPanel
from novelwriter.enum import nwDocAction, nwDocInsert, nwDocMode, nwView

if TYPE_CHECKING:
    from novelwriter.dialogs.preferences import GuiNeedsUpdate
    from novelwriter.guimain import GuiMain

logger = logging.getLogger(__name__)


class GuiDocPanes(QWidget):
    """Gui Widget: Document Panes."""

    def __init__(self, mainGui: GuiMain) -> None:
        super().__init__(mainGui)

        self.mainGui = mainGui

        # Internal State
        self._switchingDocument = False
        # Custom: set when the user drags the handle, so that a later window
        # resize does not snap the manual split back to the saved ratio.
        self._paneRatioManual = False

        # Components
        self.docEditor = GuiDocEditor(self)
        self.docViewer = GuiDocViewer(self)
        self.docViewerPanel = GuiDocViewerPanel(self)

        # Viewer Splitter
        self.splitView = QSplitter(Qt.Orientation.Vertical, self)
        self.splitView.addWidget(self.docViewer)
        self.splitView.addWidget(self.docViewerPanel)
        self.splitView.setHandleWidth(4)
        self.splitView.setOpaqueResize(False)
        self.splitView.setSizes(CONFIG.viewPanePos)
        self.splitView.setCollapsible(0, False)
        self.splitView.setCollapsible(1, False)

        # Main Splitter
        self.splitMain = QSplitter(Qt.Orientation.Horizontal, self)
        # Custom: the viewer and its panel sit on the side picked in
        # Preferences > Advanced. Nothing else depends on the order of
        # these two widgets.
        if CONFIG.viewPaneSide == "right":
            self.splitMain.addWidget(self.docEditor)
            self.splitMain.addWidget(self.splitView)
        else:
            self.splitMain.addWidget(self.splitView)
            self.splitMain.addWidget(self.docEditor)
        self.splitMain.setOpaqueResize(False)
        self.splitMain.setHandleWidth(4)
        self.splitMain.setCollapsible(0, False)
        self.splitMain.setCollapsible(1, False)
        self.splitMain.splitterMoved.connect(self._onSplitterMoved)
        # Custom: honour the editor:viewer ratio from the start
        self.splitMain.setSizes(self._splitSizes())

        # Editor / Viewer Default State
        self.splitView.setVisible(False)
        self.docEditor.closeSearch()

        # Assemble
        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.splitMain)
        self.outerBox.setContentsMargins(0, 0, 0, 0)

        self.setLayout(self.outerBox)

        # Connect Signals
        SHARED.indexAvailable.connect(self.docEditor.indexHasAppeared)
        SHARED.indexAvailable.connect(self.docViewer.indexHasAppeared)
        SHARED.indexAvailable.connect(self.docViewerPanel.indexHasAppeared)
        SHARED.indexChangedRefs.connect(self.docViewerPanel.updateChangedRefs)
        SHARED.indexChangedTags.connect(self.docEditor.updateChangedTags)
        SHARED.indexChangedTags.connect(self.docViewer.updateChangedTags)
        SHARED.indexChangedTags.connect(self.docViewerPanel.updateChangedTags)
        SHARED.indexCleared.connect(self.docViewerPanel.indexWasCleared)
        SHARED.projectItemChanged.connect(self.docEditor.onProjectItemChanged)
        SHARED.projectItemChanged.connect(self.docViewer.onProjectItemChanged)
        SHARED.projectItemChanged.connect(self.docViewerPanel.onProjectItemChanged)
        SHARED.spellLanguageChanged.connect(self.docEditor.processSpellCheckChange)
        SHARED.statusLabelsChanged.connect(self.docViewerPanel.updateStatusLabels)

        self.docEditor.closeEditorRequest.connect(self.closeDocEditor)
        self.docEditor.loadDocumentTagRequest.connect(self._followTag)
        self.docEditor.openDocumentRequest.connect(self.openDocumentInMode)
        self.docEditor.requestNextDocument.connect(self.openNextDocument)

        self.docViewer.closeDocumentRequest.connect(self.closeDocViewer)
        self.docViewer.documentLoaded.connect(self._cardLoaded)
        self.docViewer.loadDocumentTagRequest.connect(self._followTag)
        self.docViewer.openDocumentRequest.connect(self.openDocumentInMode)
        self.docViewer.reloadDocumentRequest.connect(self._reloadViewer)
        self.docViewer.togglePanelVisibility.connect(self._toggleViewerPanelVisibility)

        self.docViewerPanel.loadDocumentTagRequest.connect(self._followTag)
        self.docViewerPanel.openDocumentRequest.connect(self.openDocumentInMode)

    ##
    #  Class Methods
    ##

    def initPanes(self) -> None:
        """Initialise the editor and viewer."""
        self.docEditor.initEditor()
        self.docViewer.initViewer()

    def updateTheme(self, syntax: bool = False) -> None:
        """Update theme elements."""
        self.docEditor.updateTheme()
        self.docViewer.updateTheme()
        self.docViewerPanel.updateTheme()
        if syntax:
            self.docEditor.updateSyntaxColors()

    def applySettings(self, update: GuiNeedsUpdate) -> None:
        """Apply changed preferences to the editor and viewer."""
        if update.editor or update.syntax or update.theme:
            self.docEditor.initEditor()
        if update.viewer or update.syntax or update.theme:
            self.docViewer.initViewer()
        if update.viewport:
            if not update.editor:
                self.docEditor.initViewport()
            if not update.viewer:
                self.docViewer.initViewport()
        if not update.editor:
            self.docEditor.initSettings(updateVimMode=update.vim)
        if not update.viewer:
            self.docViewer.initSettings()
        self._applyPaneSide()

    def _splitRatio(self) -> tuple[int, int]:
        """Custom: the editor:viewer ratio set in the preferences."""
        ratio = CONFIG.viewPaneRatio if CONFIG.viewPaneRatio in VIEW_PANE_RATIOS else "1:1"
        try:
            editorPart, viewerPart = (int(x) for x in ratio.split(":"))
        except (AttributeError, ValueError):
            editorPart, viewerPart = 1, 1
        return editorPart, viewerPart

    def _splitSizes(self) -> list[int]:
        """Custom: splitter sizes for the editor/viewer columns.

        The ratio in the Preferences is always editor:viewer, so it has to be
        flipped when the viewer sits on the left. 1:1 (the stock value) keeps
        the two columns equally wide.

        QSplitter reads the list as pixel sizes, so the ratio is converted to
        pixels for the current width. Bare weights like [1, 4] are clamped to
        the minimum widths of both panes and come out as a 50/50 split.
        """
        editorPart, viewerPart = self._splitRatio()
        total = self.splitMain.width() - self.splitMain.handleWidth()
        if total < 400:  # no geometry yet
            total = 1200
        editorPx = max(1, round(total * editorPart / (editorPart + viewerPart)))
        viewerPx = max(1, total - editorPx)
        if self.splitMain.widget(0) is self.splitView:
            return [viewerPx, editorPx]
        return [editorPx, viewerPx]

    def _onSplitterMoved(self, *args: Any) -> None:
        """Custom: the user resized the split by hand, leave it alone."""
        self._paneRatioManual = True

    def _applyPaneSide(self) -> None:
        """Custom: move the viewer to the side chosen in the preferences.
        The two widgets are only re-ordered, so the splitter keeps working.
        """
        leftSide = CONFIG.viewPaneSide != "right"
        viewerIsFirst = self.splitMain.widget(0) is self.splitView
        if leftSide != viewerIsFirst:
            self.splitMain.insertWidget(0, self.splitView if leftSide else self.docEditor)
        self._paneRatioManual = False
        self.splitMain.setSizes(self._splitSizes())

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Custom: keep the editor:viewer ratio when the panes get resized."""
        super().resizeEvent(event)
        if not self._paneRatioManual and self.splitView.isVisible():
            self.splitMain.setSizes(self._splitSizes())

    def _dumpCursorState(self) -> None:
        """排查光标形状用：写一份当前光标来源。"""
        try:
            import os
            import tempfile

            from PyQt6.QtWidgets import QApplication

            cur = QApplication.overrideCursor()
            out = [f"override={None if cur is None else cur.shape().name}"]
            for w in QApplication.topLevelWidgets():
                try:
                    out.append(
                        f"  {type(w).__name__} cursor={w.cursor().shape().name} "
                        f"visible={w.isVisible()}"
                    )
                except Exception:
                    continue
            for name in ("docEditor", "docViewer", "projView", "mainMenu", "mainStatus"):
                w = getattr(self.mainGui, name, None) if hasattr(self, "mainGui") else None
                if w is not None:
                    out.append(f"  {name} cursor={w.cursor().shape().name}")
            with open(
                os.path.join(tempfile.gettempdir(), "nw-cursor.log"),
                "a",
                encoding="utf-8",
            ) as fh:
                fh.write("\n".join(out) + "\n---\n")
        except Exception:
            pass

    def saveLayout(self) -> None:
        """Save the layout state to config."""
        if not SHARED.focusMode and self.docViewerPanel.isVisible():
            CONFIG.viewPanePos = self.splitView.sizes()
        CONFIG.showViewerPanel = self.docViewerPanel.isVisible()

    def setFocusMode(self, focusMode: bool) -> None:
        """Show or hide pane elements for focus mode."""
        # Custom: restore the stock footer visibility so the dark footer
        # (with the per-document counter) fills the bottom of the editor again,
        # instead of leaving a grey strip below the document body.
        self.docEditor.docFooter.setVisible(not (focusMode and CONFIG.hideFocusFooter))
        self.docEditor.docHeader.setFocusMode(focusMode)
        # Custom: 格式条常显在标题条下方，聚焦模式下才收起；退出后按
        # showEditToolBar 恢复。
        self.docEditor.docToolBar.setVisible(True)
        self.docEditor.fmtBar.setVisible(not focusMode and self.docEditor.fmtBarOn)
        # Custom: 聚焦模式切换后重算边距并整窗重绘，避免底部留空条、顶部留残影。
        self.docEditor.updateDocMargins()
        self.docEditor.update()
        # Custom: keep the footer's left side clean in all modes.
        footer = self.docEditor.docFooter
        footer.optsButton.setVisible(False)
        footer.statusIcon.setVisible(False)
        footer.statusText.setVisible(False)
        # Custom: 聚焦模式不再动查看器。普通模式里开着就继续开着，关着就继续
        # 关着，进出聚焦都不改变它的显隐和宽度（原版会在这里把查看器整列藏掉，
        # 于是进聚焦就看不见预览、退出也未必回来）。

    def cycleFocus(self) -> None:
        """Move focus to the viewer if the editor has it, otherwise to the editor."""
        if self.splitView.isVisible() and self.docEditor.anyFocus():
            self.docViewer.setFocus()
        else:
            self.docEditor.setFocus()

    def openProjectTasks(self) -> None:
        """Run open project tasks, and restore the last open documents."""
        self.docEditor.toggleSpellCheck(SHARED.project.data.spellCheck)
        self.docViewerPanel.openProjectTasks()

        # If no document was recorded, open the first one found
        lastEdited = SHARED.project.data.getLastHandle("editor")
        if lastEdited is None:
            for nwItem in SHARED.project.tree:
                if nwItem and nwItem.isFileType():
                    lastEdited = nwItem.itemHandle
                    break

        if lastEdited is not None:
            self.openDocument(lastEdited, doScroll=True)

        if lastViewed := SHARED.project.data.getLastHandle("viewer"):
            self.viewDocument(lastViewed)

    def closeProjectTasks(self) -> None:
        """Run close project tasks. The document is saved by the caller."""
        if SHARED.focusMode:
            SHARED.setFocusMode(False)
        self.docEditor.clearEditor()
        self.docViewer.clearNavHistory()
        self.closeViewerPanel(byUser=False)
        self.docViewerPanel.closeProjectTasks()

    ##
    #  Document Methods
    ##

    def closeDocument(self) -> None:
        """Close the document and clear the editor and title field."""
        if SHARED.hasProject:
            # Disable focus mode if it is active
            if SHARED.focusMode:
                SHARED.setFocusMode(False)
            self.saveDocument()
            self.docEditor.clearEditor()
            # Custom: 状态栏那行「已打开的文档: ×××」跟着文档一起收，不然空位子
            # 上还挂着上一份文档的名字（锚 147 第四节）。打开文档那条消息也走
            # 同一个 SHARED.newStatusMessage，这里按同样方式覆盖掉。
            SHARED.newStatusMessage(self.tr("Closed Document"))

    def openDocument(
        self,
        tHandle: str | None,
        tLine: int | None = None,
        sTitle: str | None = None,
        changeFocus: bool = True,
        doScroll: bool = False,
    ) -> bool:
        """Open a specific document, optionally at a given line."""
        if not (SHARED.hasProject and tHandle):
            logger.error("Nothing to open")
            return False

        if self._switchingDocument:
            logger.debug("Ignoring re-entrant request to open '%s'", tHandle)
            return False

        if sTitle and tLine is None and (hItem := SHARED.project.index.getItemHeading(tHandle, sTitle)):
            tLine = hItem.line

        self.mainGui.changeView(nwView.EDITOR)
        if tHandle == self.docEditor.docHandle:
            self.docEditor.setCursorLine(tLine)
        else:
            self._switchingDocument = True
            try:
                self.closeDocument()
                if self.docEditor.loadText(tHandle, tLine):
                    self.mainGui.projView.setSelectedHandle(tHandle, doScroll=doScroll)
                else:
                    return False
            finally:
                self._switchingDocument = False

        if changeFocus:
            self.docEditor.setFocus()

        return True

    def saveDocument(self, force: bool = False) -> None:
        """Save the current documents."""
        if SHARED.hasProject:
            self.docEditor.saveCursorPosition()
            if force or self.docEditor.docChanged:
                self.docEditor.saveText()

    def importDocument(self) -> None:
        """Import the text contained in an out-of-project text file, and
        insert the text into the currently open document.
        """
        if not SHARED.hasProject:
            logger.error("No project open")
            return

        if self.docEditor.docHandle is None:
            SHARED.error(self.tr("Please open a document to import the text file into."))
            return

        lastPath = CONFIG.lastPath("import")
        ffilter = formatFileFilter(["*.txt", "*.md", "*"])
        loadFile, _ = QFileDialog.getOpenFileName(self, self.tr("Import File"), str(lastPath), filter=ffilter)
        if not loadFile.strip():
            return

        try:
            with open(loadFile, mode="rt", encoding="utf-8") as inFile:
                text = inFile.read()
            CONFIG.setLastPath("import", loadFile)
        except Exception as exc:
            SHARED.error(self.tr("Could not read file. The file must be an existing text file."), exc=exc)
            return

        if not self.docEditor.isEmpty:
            msgYes = SHARED.question(
                self.tr(
                    "Importing the file will overwrite the current content of the document. Do you want to proceed?"
                )
            )
            if not msgYes:
                return

        self.docEditor.replaceText(text)

    def viewDocument(self, tHandle: str | None = None, sTitle: str | None = None, changeFocus: bool = False) -> None:
        """Load a document for viewing in the view panel."""
        if not SHARED.hasProject:
            logger.error("No project open")
            return

        if tHandle is None:
            logger.debug("Viewing document, but no handle provided")

            if self.docEditor.hasFocus():
                tHandle = self.docEditor.docHandle

            if tHandle is not None:
                self.saveDocument()
            else:
                tHandle = self.mainGui.projView.getSelectedHandle()

            if tHandle is None:
                tHandle = SHARED.project.data.getLastHandle("viewer")

            if tHandle is None:
                logger.debug("No document to view, giving up")
                return

        # Make sure main tab is in Editor view
        self.mainGui.changeView(nwView.EDITOR)

        # If we're loading the document in the editor, it may need to be saved
        if tHandle == self.docEditor.docHandle and self.docEditor.docChanged:
            self.saveDocument()

        logger.debug("Viewing document with handle '%s'", tHandle)
        updateHistory = tHandle != self.docViewer.docHandle
        if self.docViewer.loadText(tHandle, updateHistory=updateHistory):
            if not self.splitView.isVisible():
                cursorVisible = self.docEditor.cursorIsVisible()
                self.splitView.setVisible(True)
                self._paneRatioManual = False
                self.splitMain.setSizes(self._splitSizes())
                self.docViewerPanel.setVisible(CONFIG.showViewerPanel)

                # Since editor width changes, we need to make sure we
                # restore cursor visibility in the editor. See #1302
                if cursorVisible:
                    self.docEditor.ensureCursorVisible(centre=False)

            if sTitle:
                self.docViewer.navigateTo(f"#{tHandle}:{sTitle}")
            if changeFocus:
                self.docViewer.setFocus()

    def closeViewerPanel(self, byUser: bool = True) -> None:
        """Close the document view panel."""
        self.docViewer.clearViewer()
        if byUser:
            # Only reset the last handle if the user called this
            SHARED.project.data.setLastHandle(None, "viewer")

        cursorVisible = self.docEditor.cursorIsVisible()

        self.splitView.setVisible(False)
        self.splitMain.refresh()  # Resize now, not on the next layout pass

        # Since editor width changes, we need to make sure we restore
        # cursor visibility in the editor. See #1302
        if cursorVisible:
            self.docEditor.ensureCursorVisible(centre=False)

    ##
    #  Public Slots
    ##

    @pyqtSlot()
    def closeDocEditor(self) -> None:
        """Close the document editor. This does not hide the editor."""
        self.closeDocument()
        SHARED.project.data.setLastHandle(None, "editor")

    @pyqtSlot()
    def closeDocViewer(self) -> None:
        """Close the document viewer."""
        self.closeViewerPanel()

    @pyqtSlot(nwDocAction)
    def passDocumentAction(self, action: nwDocAction) -> None:
        """Pass on a document action to the editor or viewer based on
        which one has focus, or if neither has focus, ignore it.
        """
        if self.docEditor.hasFocus():
            self.docEditor.docAction(action)
        elif self.docViewer.hasFocus():
            self.docViewer.docAction(action)

    @pyqtSlot(str)
    @pyqtSlot(nwDocInsert)
    def passDocumentInsert(self, content: str | nwDocInsert) -> None:
        """Pass on a document insert action to the document editor if it
        has focus. If not, ignore it.
        """
        if self.docEditor.hasFocus():
            self.docEditor.insertText(content)

    @pyqtSlot()
    def forceSaveDocument(self) -> None:
        """Save document even of it has not changed."""
        self.saveDocument(force=True)

    @pyqtSlot(str, nwDocMode, str, bool)
    def openDocumentInMode(self, tHandle: str, mode: nwDocMode, sTitle: str, setFocus: bool) -> None:
        """Handle an open document request."""
        if mode == nwDocMode.EDIT:
            self.openDocument(tHandle, sTitle=sTitle, changeFocus=setFocus)
        elif mode == nwDocMode.VIEW:
            self.viewDocument(tHandle=tHandle, sTitle=sTitle, changeFocus=setFocus)
        else:  # pragma: no cover
            pass

    @pyqtSlot(str, int, int, bool)
    def openDocumentSelection(self, tHandle: str, selStart: int, selLength: int, changeFocus: bool) -> None:
        """Open a document and select a section of the text."""
        if self.openDocument(tHandle, changeFocus=changeFocus):
            self.docEditor.setCursorSelection(selStart, selLength)

    @pyqtSlot(str, bool, bool)
    def openNextDocument(self, tHandle: str, wrapAround: bool, goBack: bool) -> None:
        """Open the next (or previous) document in the project tree,
        next to the document with the given handle. Stop when reaching
        the edge unless the wrapAround flag is set.
        """
        if not SHARED.hasProject:
            return

        allDocs = SHARED.project.tree.allDocs()
        if tHandle not in allDocs:
            logger.error("Could not find next document for '%s'", tHandle)
            return

        idx = allDocs.index(tHandle) + (-1 if goBack else 1)
        if wrapAround:
            idx %= len(allDocs)
        if 0 <= idx < len(allDocs):
            self.openDocument(allDocs[idx], tLine=(-1 if goBack else 1), doScroll=True)

    @pyqtSlot("QWidget*", "QWidget*")
    def onFocusChanged(self, old: QWidget, new: QWidget) -> None:
        """Update the focus state of the editor and viewer."""
        if isinstance(new, QWidget):
            docEditor = self.docEditor.isAncestorOf(new)
            docViewer = not docEditor and self.docViewer.isAncestorOf(new)
            self.docEditor.changeFocusState(docEditor)
            self.docViewer.changeFocusState(docViewer)

    ##
    #  Private Slots
    ##

    @pyqtSlot(str, nwDocMode)
    def _followTag(self, tag: str, mode: nwDocMode) -> None:
        """Follow a tag after user interaction with a link."""
        tHandle, sTitle = SHARED.project.index.getTagSource(tag)
        if tHandle is None:
            SHARED.error(
                self.tr(
                    "Could not find the reference for tag '{0}'. It either doesn't "
                    "exist, or the index is out of date. The index can be updated "
                    "from the Tools menu, or by pressing {1}."
                ).format(tag, "F9")
            )
        else:
            self.openDocumentInMode(tHandle, mode, sTitle, True)

    @pyqtSlot(str)
    def _cardLoaded(self, tHandle: str) -> None:
        """Update the viewer panel after a card is loaded.

        Unsaved editor text is scanned into the index first, so the
        reference list does not depend on the document having been
        saved. The text is only scanned, not written to disk.
        """
        if (eHandle := self.docEditor.docHandle) and self.docEditor.docChanged:
            SHARED.project.index.scanText(eHandle, self.docEditor.getText())
        self.docViewerPanel.updateHandle(tHandle)

    @pyqtSlot()
    def _reloadViewer(self) -> None:
        """Reload the document in the viewer."""
        if self.docEditor.docHandle == self.docViewer.docHandle:
            # If the two panels have the same document, save any changes in the editor
            self.saveDocument()
        self.docViewer.reloadText()

    @pyqtSlot()
    def _toggleViewerPanelVisibility(self) -> None:
        """Toggle the visibility of the document viewer panel."""
        CONFIG.showViewerPanel = not CONFIG.showViewerPanel
        self.docViewerPanel.setVisible(CONFIG.showViewerPanel)
