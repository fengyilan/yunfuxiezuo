"""
novelWriter - GUI Main Menu
===========================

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

from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QColor, QKeySequence, QPalette
from PyQt6.QtWidgets import QMenu, QMenuBar

from novelwriter import CONFIG, SHARED
from novelwriter.common import openExternalPath, qtAddAction, qtAddMenu, qtLambda, qtWeakLambda
from novelwriter.constants import (
    nwConst,
    nwKeyWords,
    nwLabels,
    nwShortcode,
    nwStats,
    nwStyles,
    nwUnicode,
    trConst,
    trStats,
)
from novelwriter.enum import nwDocAction, nwDocInsert, nwFocus, nwTheme, nwView
from novelwriter.extensions.eventfilters import StatusTipFilter
from novelwriter.gui.cardmenu import CardMenu
from novelwriter.types import QtWidgetShortcut

if TYPE_CHECKING:
    from novelwriter.guimain import GuiMain

logger = logging.getLogger(__name__)

# Custom: horizontal padding on both sides of a menu title. The hover block
# is the item box, so an equal value left and right makes the highlight look
# symmetric around the text. 0.4 稿八 的项间距是 26，左右各 10（右侧再减 1
# 抵掉收尾括号的右边距），实测相邻两项墨迹间距正好 26 px。
PAD_H = 10


class GuiMainMenu(QMenuBar):
    """The GUI main menu. All menu actions are defined here with the
    main menu as the owner. Each widget that need them elsewhere need to
    add them from this class.
    """

    requestDocAction = pyqtSignal(nwDocAction)
    requestDocInsert = pyqtSignal(nwDocInsert)
    requestDocInsertText = pyqtSignal(str)
    requestDocKeyWordInsert = pyqtSignal(str)
    requestFocusChange = pyqtSignal(nwFocus)
    requestViewChange = pyqtSignal(nwView)
    requestFontSize = pyqtSignal(int)  # Custom: Format > 字号

    def __init__(self, mainGui: GuiMain) -> None:
        super().__init__(parent=mainGui)

        logger.debug("Create: GuiMainMenu")

        self.mainGui = mainGui

        # Build Menu
        self._buildDocumentMenu()
        self._buildEditMenu()
        self._buildViewMenu()
        self._buildFormatMenu()
        self._buildInsertMenu()
        self._buildCardMenu()
        self._buildSearchMenu()
        self._buildToolsMenu()
        self._buildHelpMenu()

        self.updateVimModeKeys()
        self.installEventFilter(StatusTipFilter(mainGui))

        # Custom: 悬停/按下走主题灰白一档（见 refreshTheme），不再让菜单标题
        # 划过时变成系统高亮蓝。
        self.refreshTheme()

        logger.debug("Ready: GuiMainMenu")

    ##
    #  Methods
    ##

    def refreshTheme(self) -> None:
        """Custom: 顶条标题的悬停/按下底色，按当前主题的正文色加透明度现算。
        Local style sheet scoped to this QMenuBar only, so it does not leak
        into the editor, scroll bars, or other widgets.
        """
        fm = self.fontMetrics()
        textH = fm.height()
        # Custom: the row is sized from the font metrics instead of a fixed
        # number of pixels, so the bar, the hover block and the caption
        # buttons all keep the same compact proportion if the font changes.
        # 1.4x the text box is the ratio measured on the reference menu bar.
        itemH = round(textH * 1.4)
        # Custom: whatever the text leaves over has to be an even number of
        # pixels. With an odd leftover the title can sit only one pixel off
        # centre, because the ink moves in whole pixels only. Bumping the row
        # by that single pixel lets the padding split evenly.
        if (itemH - textH) % 2:
            itemH += 1
        # Custom: the glyphs of the UI font sit slightly low inside their own
        # text box (4 px of air above the ink, 2 px below for this font), so
        # the top padding gets one pixel less than the bottom one and the ink
        # ends up dead centre in the block.
        padV = max(1, (itemH - textH) // 2 - 1)
        padVBot = max(1, itemH - textH - padV)
        # Custom: the first title starts on the left edge of the sidebar icon
        # column, so the menu lines up under the icons of the view bar and the
        # project tree. Measured on a live 2x window: the native Windows menu
        # bar already keeps a 7 px margin on its own, the item padding adds 6,
        # and the icons start at 8, so the bar has to give 5 px back from its
        # own left padding.
        padLeft = -5
        padL = PAD_H
        # Custom: one pixel less on the right. Every title ends in a closing
        # bracket, which carries a wider right side bearing than the leading
        # CJK glyph does, so the same padding value would look 1 px heavy on
        # the right. Matching the ink gaps instead of the box makes the block
        # look centred.
        padR = PAD_H - 1
        # Custom: 悬停与按下一律走主题灰白一档，不再用 palette(highlight)。
        # 128：顶条上不许出现系统高亮蓝——划过、按下、菜单展开都一样，只差
        # 墨色透明度（0.08 划过 / 0.10 展开 / 0.14 按下），字色始终是正文色。
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        ic = ink.name(QColor.NameFormat.HexRgb)
        isR, isG, isB = ink.red(), ink.green(), ink.blue()
        self.setStyleSheet(
            # Custom: once ::item is styled at all, QStyleSheetStyle draws a
            # short border line under every title, so drop the border. That
            # also drops the native padding and would shrink the entry box,
            # so the padding is restated here. The horizontal padding is kept
            # small so the gap between titles matches the reference app, and
            # the vertical padding is derived from the font metrics above so
            # the text stays centred on the row.
            "QMenuBar {"
            " border: none;"
            f" padding-left: {padLeft}px;"
            "}"
            "QMenuBar::item {"
            " border: none;"
            f" padding: {padV}px {padR}px {padVBot}px {padL}px;"
            "}"
            "QMenuBar::item:hover {"
            f" background: rgba({isR},{isG},{isB},0.08);"
            f" color: {ic};"
            "}"
            "QMenuBar::item:selected {"
            f" background: rgba({isR},{isG},{isB},0.10);"
            f" color: {ic};"
            "}"
            "QMenuBar::item:pressed {"
            f" background: rgba({isR},{isG},{isB},0.14);"
            f" color: {ic};"
            "}"
        )

    def updateVimModeKeys(self) -> None:
        """Update shortcuts that depend on vim mode state."""
        if CONFIG.vimMode:
            self.aViewDoc.setShortcuts([])
            self.aCloseView.setShortcuts([])
        else:
            self.aViewDoc.setShortcut("Ctrl+R")
            self.aCloseView.setShortcut("Ctrl+Shift+R")

    def updateViewShortcuts(self) -> None:
        """Custom: apply the user-defined focus/full screen shortcuts."""
        self.aFocusMode.setShortcut(QKeySequence(CONFIG.focusShortcut))
        self.aFullScreen.setShortcut(QKeySequence(CONFIG.fullScreenShortcut))

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _openUserManualFile(self) -> None:
        """Open the documentation in PDF format."""
        if isinstance(CONFIG.pdfDocs, Path):
            openExternalPath(CONFIG.pdfDocs)

    @pyqtSlot(nwDocAction)
    def _emitDocAction(self, action: nwDocAction) -> None:
        """Forward a document action request."""
        self.requestDocAction.emit(action)

    @pyqtSlot(bool)
    def _selectFontSize(self, _: bool = False) -> None:
        """Custom: forward the fixed font size chosen in Format > 字号."""
        action = self.sender()
        if isinstance(action, QAction) and isinstance(size := action.data(), int):
            self.setFontSizeChecked(size)
            self.requestFontSize.emit(size)

    def setFontSizeChecked(self, size: float) -> None:
        """Custom: mark the matching fixed font size in the menu."""
        target = int(round(size))
        for value, action in self._fontSizeActions.items():
            action.setChecked(value == target)

    @pyqtSlot()
    def _refreshFontSize(self) -> None:
        """Custom: sync the checked size with the live editor font."""
        editor = getattr(self.mainGui, "docEditor", None)
        if editor is not None:
            self.setFontSizeChecked(editor.font().pointSizeF())

    @pyqtSlot()
    def _refreshHideMarkups(self) -> None:
        """Custom: sync the check state with the live setting."""
        self.aHideMarkups.setChecked(CONFIG.hideMarkups)

    @pyqtSlot(nwDocInsert)
    def _emitDocInsert(self, insert: nwDocInsert) -> None:
        """Forward a document insert request."""
        self.requestDocInsert.emit(insert)

    @pyqtSlot(str)
    def _emitDocInsertText(self, text: str) -> None:
        """Forward a document text insert request."""
        self.requestDocInsertText.emit(text)

    @pyqtSlot(str)
    def _emitDocKeyWordInsert(self, key: str) -> None:
        """Forward a document keyword insert request."""
        self.requestDocKeyWordInsert.emit(key)

    @pyqtSlot(nwFocus)
    def _emitFocusChange(self, focus: nwFocus) -> None:
        """Forward a focus change request."""
        self.requestFocusChange.emit(focus)

    @pyqtSlot(nwView)
    def _emitViewChange(self, view: nwView) -> None:
        """Forward a view change request."""
        self.requestViewChange.emit(view)

    def _selectColourTheme(self, key: str, dark: bool) -> None:
        """Custom: pick a specific light or dark colour theme."""
        if dark:
            CONFIG.darkTheme = key
            CONFIG.themeMode = nwTheme.DARK
        else:
            CONFIG.lightTheme = key
            CONFIG.themeMode = nwTheme.LIGHT
        CONFIG.saveConfig()
        self.mainGui.checkThemeUpdate()

    def updateThemeActions(self) -> None:
        """Custom: sync the check marks with the selected themes."""
        if hasattr(self, "_themeActions"):
            for key, action in self._themeActions[False].items():
                action.setChecked(key == CONFIG.lightTheme)
            for key, action in self._themeActions[True].items():
                action.setChecked(key == CONFIG.darkTheme)

    ##
    #  Internal Functions
    ##

    def _buildDocumentMenu(self) -> None:
        """Assemble the Document menu, the only menu that opens and saves."""
        # Custom: 第一栏只有「文档」，没有「文件」——敲键盘写小说的人心里没有
        # 文件这个概念，稿子就是文档。原先的「项目」和「文档」并成一栏：项目
        # 动作在上、文档动作在下，全部铺在一级，不再折成子菜单。QAction 变量
        # 名与快捷键一律不动，只改归属和文案。标签中文写死：走 tr 的话原文一
        # 改就匹配不上 .qm，界面会掉回英文。
        self.docuMenu = qtAddMenu(self, self.tr("文档(&D)"))

        # 文档 > 新建 / 打开项目
        self.aOpenProject = qtAddAction(self.docuMenu, self.tr("新建 / 打开小说"))
        self.aOpenProject.setShortcut("Ctrl+Shift+O")
        self.aOpenProject.triggered.connect(self.mainGui.showWelcomeDialog)

        # 文档 > 保存项目
        self.aSaveProject = qtAddAction(self.docuMenu, self.tr("保存小说"))
        self.aSaveProject.setShortcut("Ctrl+Shift+S")
        self.aSaveProject.triggered.connect(qtWeakLambda(self.mainGui.saveProject))
        self.mainGui.addAction(self.aSaveProject)

        # 文档 > 关闭项目
        self.aCloseProject = qtAddAction(self.docuMenu, self.tr("关闭小说"))
        self.aCloseProject.setShortcut("Ctrl+Shift+W")
        self.aCloseProject.triggered.connect(qtWeakLambda(self.mainGui.closeProject, False))

        # 文档 > 项目设置
        self.aProjectSettings = qtAddAction(self.docuMenu, self.tr("小说设置"))
        self.aProjectSettings.setShortcut("Ctrl+Shift+,")
        self.aProjectSettings.triggered.connect(self.mainGui.showProjectSettingsDialog)

        self.docuMenu.addSeparator()

        # 文档 > 打开
        self.aOpenDoc = qtAddAction(self.docuMenu, self.tr("打开文档"))
        self.aOpenDoc.setShortcut("Ctrl+O")
        self.aOpenDoc.triggered.connect(self.mainGui.openSelectedItem)

        # 文档 > 保存
        self.aSaveDoc = qtAddAction(self.docuMenu, self.tr("保存文档"))
        self.aSaveDoc.setShortcut("Ctrl+S")
        self.aSaveDoc.triggered.connect(self.mainGui.docPanes.forceSaveDocument)
        self.mainGui.addAction(self.aSaveDoc)

        # 文档 > 关闭
        self.aCloseDoc = qtAddAction(self.docuMenu, self.tr("关闭文档"))
        self.aCloseDoc.setShortcut("Ctrl+W")
        self.aCloseDoc.triggered.connect(self.mainGui.docPanes.closeDocEditor)
        self.mainGui.addAction(self.aCloseDoc)

        # 文档 > 预览（只读视图）
        self.aViewDoc = qtAddAction(self.docuMenu, self.tr("预览文档"))
        self.aViewDoc.triggered.connect(qtWeakLambda(self.mainGui.docPanes.viewDocument, None))

        # 文档 > 关闭预览
        self.aCloseView = qtAddAction(self.docuMenu, self.tr("关闭预览"))
        self.aCloseView.triggered.connect(self.mainGui.docPanes.closeDocViewer)

        self.docuMenu.addSeparator()

        # 文档 > 显示所在位置
        self.aFileDetails = qtAddAction(self.docuMenu, self.tr("显示所在位置"))
        self.aFileDetails.triggered.connect(qtWeakLambda(self.mainGui.docEditor.revealLocation))

        # 文档 > 从文件导入文本
        self.aImportFile = qtAddAction(self.docuMenu, self.tr("从文件导入文本"))
        self.aImportFile.triggered.connect(qtWeakLambda(self.mainGui.docPanes.importDocument))

        # 文档 > 选中内容独立成篇
        self.aMoveText = qtAddAction(self.docuMenu, self.tr("选中内容独立成篇"))
        self.aMoveText.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MOVE_TEXT))

        self.docuMenu.addSeparator()

        # 文档 > 重命名
        self.aRenameItem = qtAddAction(self.docuMenu, self.tr("重命名"))
        self.aRenameItem.setShortcut("F2")

        # 文档 > 删除
        self.aDeleteItem = qtAddAction(self.docuMenu, self.tr("删除"))
        self.aDeleteItem.setShortcut("Del")
        self.aDeleteItem.setShortcutContext(QtWidgetShortcut)

        # 文档 > 清空回收站
        self.aEmptyTrash = qtAddAction(self.docuMenu, self.tr("清空回收站"))

        self.mainGui.projView.connectMenuActions(self.aRenameItem, self.aDeleteItem, self.aEmptyTrash)

        self.docuMenu.addSeparator()

        # 文档 > 退出
        self.aExitNW = qtAddAction(self.docuMenu, self.tr("退出"))
        self.aExitNW.setShortcut("Ctrl+Q")
        self.aExitNW.setMenuRole(QAction.MenuRole.QuitRole)
        self.aExitNW.triggered.connect(qtWeakLambda(self.mainGui.closeMain))
        self.mainGui.addAction(self.aExitNW)

    def _buildEditMenu(self) -> None:
        """Assemble the Edit menu."""
        # Edit
        self.editMenu = qtAddMenu(self, self.tr("编辑(&E)"))

        # 编辑 > 撤销
        self.aEditUndo = qtAddAction(self.editMenu, self.tr("撤销"))
        self.aEditUndo.setShortcut("Ctrl+Z")
        self.aEditUndo.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.UNDO))
        self.mainGui.addAction(self.aEditUndo)

        # 编辑 > 重做
        self.aEditRedo = qtAddAction(self.editMenu, self.tr("重做"))
        self.aEditRedo.setShortcut("Ctrl+Y")
        self.aEditRedo.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.REDO))
        self.mainGui.addAction(self.aEditRedo)

        # 编辑 > Separator
        self.editMenu.addSeparator()

        # 编辑 > 剪切
        self.aEditCut = qtAddAction(self.editMenu, self.tr("剪切"))
        self.aEditCut.setShortcut("Ctrl+X")
        self.aEditCut.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.CUT))
        self.mainGui.addAction(self.aEditCut)

        # 编辑 > 复制
        self.aEditCopy = qtAddAction(self.editMenu, self.tr("复制"))
        self.aEditCopy.setShortcut("Ctrl+C")
        self.aEditCopy.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.COPY))
        self.mainGui.addAction(self.aEditCopy)

        # 编辑 > 粘贴
        self.aEditPaste = qtAddAction(self.editMenu, self.tr("粘贴"))
        self.aEditPaste.setShortcut("Ctrl+V")
        self.aEditPaste.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.PASTE))
        self.mainGui.addAction(self.aEditPaste)

        # 编辑 > Separator
        self.editMenu.addSeparator()

        # 编辑 > 全选
        self.aSelectAll = qtAddAction(self.editMenu, self.tr("全选"))
        self.aSelectAll.setShortcut("Ctrl+A")
        self.aSelectAll.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SEL_ALL))
        self.mainGui.addAction(self.aSelectAll)

        # 编辑 > 选中整段
        self.aSelectPar = qtAddAction(self.editMenu, self.tr("选中整段"))
        self.aSelectPar.setShortcut("Ctrl+Shift+A")
        self.aSelectPar.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SEL_PARA))
        self.mainGui.addAction(self.aSelectPar)

    def _buildViewMenu(self) -> None:
        """Assemble the View menu."""
        # View
        self.viewMenu = qtAddMenu(self, self.tr("外观(&A)"))

        # 外观 > 转到项目树
        self.aFocusTree = qtAddAction(self.viewMenu, self.tr("转到项目树"))
        self.aFocusTree.setShortcut("Ctrl+T")
        self.aFocusTree.triggered.connect(qtWeakLambda(self._emitFocusChange, nwFocus.TREE))
        self.mainGui.addAction(self.aFocusTree)

        # 外观 > 转到正文
        self.aFocusDocument = qtAddAction(self.viewMenu, self.tr("转到正文"))
        self.aFocusDocument.setShortcut("Ctrl+E")
        self.aFocusDocument.triggered.connect(qtWeakLambda(self._emitFocusChange, nwFocus.DOCUMENT))

        # 外观 > 转到故事树
        self.aFocusStory = qtAddAction(self.viewMenu, self.tr("转到故事树"))
        self.aFocusStory.setShortcut("Ctrl+Shift+T")
        self.aFocusStory.triggered.connect(qtWeakLambda(self._emitFocusChange, nwFocus.STORY))
        self.mainGui.addAction(self.aFocusStory)

        # 外观 > 显示 / 隐藏项目树
        self.aHideTreePane = qtAddAction(self.viewMenu, self.tr("显示 / 隐藏项目树"))
        self.aHideTreePane.setShortcut("Shift+F8")
        self.aHideTreePane.triggered.connect(self.mainGui.toggleTreePane)

        # 外观 > Separator
        self.viewMenu.addSeparator()

        # 外观 > 后退（只在预览窗口里生效）
        self.aViewPrev = qtAddAction(self.viewMenu, self.tr("后退"))
        self.aViewPrev.setShortcut("Alt+Left")
        self.aViewPrev.setShortcutContext(QtWidgetShortcut)
        self.aViewPrev.triggered.connect(self.mainGui.docViewer.navBackward)
        self.mainGui.docViewer.addAction(self.aViewPrev)

        # 外观 > 前进
        self.aViewNext = qtAddAction(self.viewMenu, self.tr("前进"))
        self.aViewNext.setShortcut("Alt+Right")
        self.aViewNext.setShortcutContext(QtWidgetShortcut)
        self.aViewNext.triggered.connect(self.mainGui.docViewer.navForward)
        self.mainGui.docViewer.addAction(self.aViewNext)

        # 外观 > Separator
        self.viewMenu.addSeparator()

        # 外观 > 专注模式
        self.aFocusMode = qtAddAction(self.viewMenu, self.tr("专注模式"))
        self.aFocusMode.triggered.connect(self.mainGui.toggleFocusMode)
        self.mainGui.addAction(self.aFocusMode)

        # 外观 > 全屏
        self.aFullScreen = qtAddAction(self.viewMenu, self.tr("全屏"))
        self.aFullScreen.triggered.connect(self.mainGui.toggleFullScreenMode)
        self.mainGui.addAction(self.aFullScreen)

        # Custom: shortcuts come from Preferences > Advanced
        self.updateViewShortcuts()

        # 外观 > Separator
        self.viewMenu.addSeparator()

        # 外观 > 缩小
        self.aZoomOut = qtAddAction(self.viewMenu, self.tr("缩小"))
        self.aZoomOut.setShortcuts(["Ctrl+-", "Ctrl+_"])
        self.aZoomOut.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ZOOM_OUT))
        self.mainGui.addAction(self.aZoomOut)

        # 外观 > 放大
        self.aZoomIn = qtAddAction(self.viewMenu, self.tr("放大"))
        self.aZoomIn.setShortcuts(["Ctrl++", "Ctrl+="])
        self.aZoomIn.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ZOOM_IN))
        self.mainGui.addAction(self.aZoomIn)

        # 外观 > 重置（恢复 100%）
        self.aZoomReset = qtAddAction(self.viewMenu, self.tr("重置缩放"))
        self.aZoomReset.setShortcut("Ctrl+0")
        self.aZoomReset.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ZOOM_RESET))
        self.mainGui.addAction(self.aZoomReset)

        # Custom: 外观 > 隐藏标记符号
        # 原生编辑器里的 P0「藏标记」：光标不在的行只留文字，标记透明掉。
        # 等价于配置项 hideMarkups，这里给一个能随时开关的入口，
        # 关掉之后观感与改动前完全一致。
        self.aHideMarkups = qtAddAction(self.viewMenu, self.tr("隐藏标记符号"))
        self.aHideMarkups.setCheckable(True)
        self.aHideMarkups.setChecked(CONFIG.hideMarkups)
        self.aHideMarkups.triggered.connect(self.mainGui.toggleMarkupHiding)
        self.viewMenu.aboutToShow.connect(self._refreshHideMarkups)

        # Custom: 外观 > 浅色主题 / 深色主题
        # Two separate sub-menus, each listing every available theme of
        # that kind, so a specific theme can be picked directly. The
        # entries mirror the two drop-downs in Preferences.
        self.viewMenu.addSeparator()
        self.mLightThemes = qtAddMenu(self.viewMenu, self.tr("浅色主题"))
        self.mDarkThemes = qtAddMenu(self.viewMenu, self.tr("深色主题"))
        self._themeActions: dict[bool, dict[str, QAction]] = {False: {}, True: {}}
        for key, theme in SHARED.theme.colourThemes.items():
            menu = self.mDarkThemes if theme.dark else self.mLightThemes
            action = qtAddAction(menu, theme.name, data=key)
            action.setCheckable(True)
            action.triggered.connect(qtLambda(self._selectColourTheme, key, theme.dark))
            self._themeActions[theme.dark][key] = action
        self.updateThemeActions()

    def _buildInsertMenu(self) -> None:
        """Assemble the Special Characters submenu under the Writing menu."""
        # Custom: 「插入」这个名字对外行太抽象，改成「特殊字符」——作者一看
        # 就知道这里放的是破折号、省略号、引号这类打不出来的符号。
        # 位置不变，仍挂在「写作」菜单最下面。
        self.insMenu = qtAddMenu(self.fmtMenu, self.tr("特殊字符"))

        # 特殊字符 > 破折号
        self.mInsDashes = qtAddMenu(self.insMenu, self.tr("破折号"))

        # 短破折号 –
        self.aInsENDash = qtAddAction(self.mInsDashes, self.tr("短破折号"))
        self.aInsENDash.setShortcut("Ctrl+K, -")
        self.aInsENDash.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_ENDASH))
        self.mainGui.addAction(self.aInsENDash)

        # 长破折号 —
        self.aInsEMDash = qtAddAction(self.mInsDashes, self.tr("长破折号"))
        self.aInsEMDash.setShortcut("Ctrl+K, _")
        self.aInsEMDash.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_EMDASH))
        self.mainGui.addAction(self.aInsEMDash)

        # 横线 ―
        self.aInsHorBar = qtAddAction(self.mInsDashes, self.tr("横线"))
        self.aInsHorBar.setShortcut("Ctrl+K, Ctrl+_")
        self.aInsHorBar.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_HBAR))
        self.mainGui.addAction(self.aInsHorBar)

        # 数字连接号 ‒
        self.aInsFigDash = qtAddAction(self.mInsDashes, self.tr("数字连接号"))
        self.aInsFigDash.setShortcut("Ctrl+K, ~")
        self.aInsFigDash.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_FGDASH))
        self.mainGui.addAction(self.aInsFigDash)

        # 特殊字符 > 引号
        self.mInsQuotes = qtAddMenu(self.insMenu, self.tr("引号"))

        # 左单引号 ‘
        self.aInsQuoteLS = qtAddAction(self.mInsQuotes, self.tr("左单引号"))
        self.aInsQuoteLS.setShortcut("Ctrl+K, 1")
        self.aInsQuoteLS.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.QUOTE_LS))
        self.mainGui.addAction(self.aInsQuoteLS)

        # 右单引号 ’
        self.aInsQuoteRS = qtAddAction(self.mInsQuotes, self.tr("右单引号"))
        self.aInsQuoteRS.setShortcut("Ctrl+K, 2")
        self.aInsQuoteRS.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.QUOTE_RS))
        self.mainGui.addAction(self.aInsQuoteRS)

        # 左双引号 “
        self.aInsQuoteLD = qtAddAction(self.mInsQuotes, self.tr("左双引号"))
        self.aInsQuoteLD.setShortcut("Ctrl+K, 3")
        self.aInsQuoteLD.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.QUOTE_LD))
        self.mainGui.addAction(self.aInsQuoteLD)

        # 右双引号 ”
        self.aInsQuoteRD = qtAddAction(self.mInsQuotes, self.tr("右双引号"))
        self.aInsQuoteRD.setShortcut("Ctrl+K, 4")
        self.aInsQuoteRD.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.QUOTE_RD))
        self.mainGui.addAction(self.aInsQuoteRD)

        # 间隔撇号 ʼ
        self.aInsMSApos = qtAddAction(self.mInsQuotes, self.tr("间隔撇号"))
        self.aInsMSApos.setShortcut("Ctrl+K, '")
        self.aInsMSApos.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_MAPOS))
        self.mainGui.addAction(self.aInsMSApos)

        # 特殊字符 > 标点
        self.mInsPunct = qtAddMenu(self.insMenu, self.tr("标点"))

        # 省略号 …
        self.aInsEllipsis = qtAddAction(self.mInsPunct, self.tr("省略号"))
        self.aInsEllipsis.setShortcut("Ctrl+K, .")
        self.aInsEllipsis.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_HELLIP))
        self.mainGui.addAction(self.aInsEllipsis)

        # 分符号 ′
        self.aInsPrime = qtAddAction(self.mInsPunct, self.tr("分符号（′）"))
        self.aInsPrime.setShortcut("Ctrl+K, Ctrl+'")
        self.aInsPrime.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_PRIME))
        self.mainGui.addAction(self.aInsPrime)

        # 秒符号 ″
        self.aInsDPrime = qtAddAction(self.mInsPunct, self.tr("秒符号（″）"))
        self.aInsDPrime.setShortcut('Ctrl+K, Ctrl+"')
        self.aInsDPrime.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_DPRIME))
        self.mainGui.addAction(self.aInsDPrime)

        # 特殊字符 > 空格
        self.mInsSpace = qtAddMenu(self.insMenu, self.tr("空格"))

        # 不换行空格
        self.aInsNBSpace = qtAddAction(self.mInsSpace, self.tr("不换行空格"))
        self.aInsNBSpace.setShortcut("Ctrl+K, Space")
        self.aInsNBSpace.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_NBSP))
        self.mainGui.addAction(self.aInsNBSpace)

        # 细空格
        self.aInsThinSpace = qtAddAction(self.mInsSpace, self.tr("细空格"))
        self.aInsThinSpace.setShortcut("Ctrl+K, Shift+Space")
        self.aInsThinSpace.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_THSP))
        self.mainGui.addAction(self.aInsThinSpace)

        # 细不换行空格
        self.aInsThinNBSpace = qtAddAction(self.mInsSpace, self.tr("细不换行空格"))
        self.aInsThinNBSpace.setShortcut("Ctrl+K, Ctrl+Space")
        self.aInsThinNBSpace.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_THNBSP))
        self.mainGui.addAction(self.aInsThinNBSpace)

        # 半角空格
        self.aInsEnSpace = qtAddAction(self.mInsSpace, self.tr("半角空格"))
        self.aInsEnSpace.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_ENSP))

        # 全角空格
        self.aInsEmSpace = qtAddAction(self.mInsSpace, self.tr("全角空格"))
        self.aInsEmSpace.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_EMSP))

        # 特殊字符 > 其他符号
        self.mInsSymbol = qtAddMenu(self.insMenu, self.tr("其他符号"))

        # 圆点 •
        self.aInsBullet = qtAddAction(self.mInsSymbol, self.tr("圆点"))
        self.aInsBullet.setShortcut("Ctrl+K, *")
        self.aInsBullet.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_BULL))
        self.mainGui.addAction(self.aInsBullet)

        # 连字符点 ⁃
        self.aInsHyBull = qtAddAction(self.mInsSymbol, self.tr("连字符点"))
        self.aInsHyBull.setShortcut("Ctrl+K, Ctrl+-")
        self.aInsHyBull.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_HYBULL))
        self.mainGui.addAction(self.aInsHyBull)

        # 花饰 ❧
        self.aInsFlower = qtAddAction(self.mInsSymbol, self.tr("花饰"))
        self.aInsFlower.setShortcut("Ctrl+K, Ctrl+*")
        self.aInsFlower.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_FLOWER))
        self.mainGui.addAction(self.aInsFlower)

        # 千分号 ‰
        self.aInsPerMille = qtAddAction(self.mInsSymbol, self.tr("千分号"))
        self.aInsPerMille.setShortcut("Ctrl+K, %")
        self.aInsPerMille.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_PERMIL))
        self.mainGui.addAction(self.aInsPerMille)

        # 度数 °
        self.aInsDegree = qtAddAction(self.mInsSymbol, self.tr("度数符号"))
        self.aInsDegree.setShortcut("Ctrl+K, Ctrl+O")
        self.aInsDegree.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_DEGREE))
        self.mainGui.addAction(self.aInsDegree)

        # 减号 −
        self.aInsMinus = qtAddAction(self.mInsSymbol, self.tr("减号"))
        self.aInsMinus.setShortcut("Ctrl+K, Ctrl+M")
        self.aInsMinus.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_MINUS))
        self.mainGui.addAction(self.aInsMinus)

        # 乘号 ×
        self.aInsTimes = qtAddAction(self.mInsSymbol, self.tr("乘号"))
        self.aInsTimes.setShortcut("Ctrl+K, Ctrl+X")
        self.aInsTimes.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_TIMES))
        self.mainGui.addAction(self.aInsTimes)

        # 除号 ÷
        self.aInsDivide = qtAddAction(self.mInsSymbol, self.tr("除号"))
        self.aInsDivide.setShortcut("Ctrl+K, Ctrl+D")
        self.aInsDivide.triggered.connect(qtWeakLambda(self._emitDocInsertText, nwUnicode.U_DIVIDE))
        self.mainGui.addAction(self.aInsDivide)

        # 特殊字符 > 标签引用（走 constants，跟随界面语言）
        self.mInsKeywords = qtAddMenu(self.insMenu, self.tr("标签引用"))
        for key in nwKeyWords.ALL_KEYS:
            action = qtAddAction(self.mInsKeywords, trConst(nwLabels.KEY_NAME[key]))
            action.setShortcut(nwLabels.KEY_SHORTCUT[key])
            action.triggered.connect(qtWeakLambda(self._emitDocKeyWordInsert, key))
            self.mainGui.addAction(action)

        # 特殊字符 > 特殊注释
        self.mInsComments = qtAddMenu(self.insMenu, self.tr("特殊注释"))

        # 大纲注释
        self.aInsSynopsis = qtAddAction(self.mInsComments, self.tr("大纲注释"))
        self.aInsSynopsis.setShortcut("Ctrl+K, S")
        self.aInsSynopsis.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.SYNOPSIS))
        self.mainGui.addAction(self.aInsSynopsis)

        # 简介注释
        self.aInsShort = qtAddAction(self.mInsComments, self.tr("简介注释"))
        self.aInsShort.setShortcut("Ctrl+K, H")
        self.aInsShort.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.SHORT))
        self.mainGui.addAction(self.aInsShort)

        # 特殊字符 > 字数统计
        self.mInsField = qtAddMenu(self.insMenu, self.tr("字数统计"))
        for field in nwStats.ALL_FIELDS:
            value = nwShortcode.FIELD_VALUE.format(field)
            action = qtAddAction(self.mInsField, trStats(nwLabels.STATS_NAME[field]))
            action.triggered.connect(qtWeakLambda(self._emitDocInsertText, value))

        # 特殊字符 > 换行与空行
        self.mInsBreaks = qtAddMenu(self.insMenu, self.tr("换行与空行"))

        # 分页
        self.aInsNewPage = qtAddAction(self.mInsBreaks, self.tr("分页"))
        self.aInsNewPage.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.NEW_PAGE))

        # 强制换行
        self.aInsLineBreak = qtAddAction(self.mInsBreaks, self.tr("强制换行"))
        self.aInsLineBreak.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.LINE_BRK))

        # 单倍空行
        self.aInsVSpaceS = qtAddAction(self.mInsBreaks, self.tr("单倍空行"))
        self.aInsVSpaceS.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.VSPACE_S))

        # 多倍空行
        self.aInsVSpaceM = qtAddAction(self.mInsBreaks, self.tr("多倍空行"))
        self.aInsVSpaceM.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.VSPACE_M))

        # 占位文本
        self.aLipsumText = qtAddAction(self.insMenu, self.tr("占位文本"))
        self.aLipsumText.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.LIPSUM))

        # 脚注
        self.aFootnote = qtAddAction(self.insMenu, self.tr("脚注"))
        self.aFootnote.triggered.connect(qtWeakLambda(self._emitDocInsert, nwDocInsert.FOOTNOTE))

    def _buildFormatMenu(self) -> None:
        """Assemble the Style menu."""
        # Custom: 「格式」改叫「样式」。这是把选中的字变成什么样的一组动作，
        # 「格式」像排版软件，「写作」又太宽。文案一律硬编码中文，避免 tr
        # 改原文后匹配不上 .qm 而掉回英文——之前界面上的英文残留就是这么来的。
        # 特殊字符挂在最下面，用分隔线隔开：插省略号不算改样式，但普通作者
        # 用得少，先不单独占顶层。
        self.fmtMenu = qtAddMenu(self, self.tr("样式(&S)"))

        # 样式 > 字号 (fixed editor font sizes)
        self.mFontSize = qtAddMenu(self.fmtMenu, self.tr("字号"))
        self._fontSizeActions: dict[int, QAction] = {}
        for size in (12, 13, 14, 15, 16, 17, 18, 19, 20,
                     21, 22, 23, 24, 25, 26, 27, 28, 29, 30):
            action = qtAddAction(self.mFontSize, str(size), data=size)
            action.setCheckable(True)
            action.triggered.connect(self._selectFontSize)
            self._fontSizeActions[size] = action
        self.mFontSize.aboutToShow.connect(self._refreshFontSize)
        self.setFontSizeChecked(CONFIG.textFont.pointSizeF())
        self.fmtMenu.addSeparator()

        # 样式 > 粗体
        self.aFmtBold = qtAddAction(self.fmtMenu, self.tr("粗体"))
        self.aFmtBold.setShortcut("Ctrl+B")
        self.aFmtBold.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_BOLD))
        self.mainGui.addAction(self.aFmtBold)

        # 样式 > 斜体
        self.aFmtItalic = qtAddAction(self.fmtMenu, self.tr("斜体"))
        self.aFmtItalic.setShortcut("Ctrl+I")
        self.aFmtItalic.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_ITALIC))
        self.mainGui.addAction(self.aFmtItalic)

        # 样式 > 删除线
        self.aFmtStrike = qtAddAction(self.fmtMenu, self.tr("删除线"))
        self.aFmtStrike.setShortcut("Ctrl+D")
        self.aFmtStrike.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_STRIKE))
        self.mainGui.addAction(self.aFmtStrike)

        # 样式 > 高亮
        self.aFmtMark = qtAddAction(self.fmtMenu, self.tr("高亮"))
        self.aFmtMark.setShortcut("Ctrl+M")
        self.aFmtMark.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_MARK))
        self.mainGui.addAction(self.aFmtMark)

        # 样式 > 网页链接
        self.aFmtLink = qtAddAction(self.fmtMenu, self.tr("网页链接"))
        self.aFmtLink.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.MD_LINK))
        self.mainGui.addAction(self.aFmtLink)

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 样式 > 双引号包裹
        self.aFmtDQuote = qtAddAction(self.fmtMenu, self.tr("双引号包裹"))
        self.aFmtDQuote.setShortcut('Ctrl+"')
        self.aFmtDQuote.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.D_QUOTE))
        self.mainGui.addAction(self.aFmtDQuote)

        # 样式 > 单引号包裹
        self.aFmtSQuote = qtAddAction(self.fmtMenu, self.tr("单引号包裹"))
        self.aFmtSQuote.setShortcut("Ctrl+'")
        self.aFmtSQuote.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.S_QUOTE))
        self.mainGui.addAction(self.aFmtSQuote)

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 短代码子菜单
        self.mShortcodes = qtAddMenu(self.fmtMenu, self.tr("短代码格式"))

        # 短代码 > 粗体
        self.aScBold = qtAddAction(self.mShortcodes, self.tr("粗体"))
        self.aScBold.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_BOLD))

        # 短代码 > 斜体
        self.aScItalic = qtAddAction(self.mShortcodes, self.tr("斜体"))
        self.aScItalic.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_ITALIC))

        # 短代码 > 删除线
        self.aScStrike = qtAddAction(self.mShortcodes, self.tr("删除线"))
        self.aScStrike.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_STRIKE))

        # 短代码 > 下划线
        self.aScULine = qtAddAction(self.mShortcodes, self.tr("下划线"))
        self.aScULine.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_ULINE))

        # 短代码 > 高亮
        self.aScMark = qtAddAction(self.mShortcodes, self.tr("高亮"))
        self.aScMark.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_MARK))

        # 短代码 > 上标
        self.aScSuper = qtAddAction(self.mShortcodes, self.tr("上标"))
        self.aScSuper.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_SUP))

        # 短代码 > 下标
        self.aScSub = qtAddAction(self.mShortcodes, self.tr("下标"))
        self.aScSub.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.SC_SUB))

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 样式 > 标题级别（走 constants，跟随界面语言）
        self.aFmtHead1 = qtAddAction(self.fmtMenu, trConst(nwStyles.T_LABEL["H1"]))
        self.aFmtHead1.setShortcut("Ctrl+1")
        self.aFmtHead1.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_H1))
        self.mainGui.addAction(self.aFmtHead1)

        self.aFmtHead2 = qtAddAction(self.fmtMenu, trConst(nwStyles.T_LABEL["H2"]))
        self.aFmtHead2.setShortcut("Ctrl+2")
        self.aFmtHead2.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_H2))
        self.mainGui.addAction(self.aFmtHead2)

        self.aFmtHead3 = qtAddAction(self.fmtMenu, trConst(nwStyles.T_LABEL["H3"]))
        self.aFmtHead3.setShortcut("Ctrl+3")
        self.aFmtHead3.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_H3))
        self.mainGui.addAction(self.aFmtHead3)

        self.aFmtHead4 = qtAddAction(self.fmtMenu, trConst(nwStyles.T_LABEL["H4"]))
        self.aFmtHead4.setShortcut("Ctrl+4")
        self.aFmtHead4.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_H4))
        self.mainGui.addAction(self.aFmtHead4)

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 样式 > 书名
        self.aFmtTitle = qtAddAction(self.fmtMenu, self.tr("书名"))
        self.aFmtTitle.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_TTL))

        # 样式 > 无编号章节
        self.aFmtUnNum = qtAddAction(self.fmtMenu, self.tr("无编号章节"))
        self.aFmtUnNum.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_UNN))

        # 样式 > 替代场景（场景分隔符）
        self.aFmtHardSc = qtAddAction(self.fmtMenu, self.tr("场景分隔"))
        self.aFmtHardSc.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_HSC))

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 样式 > 左对齐
        self.aFmtAlignLeft = qtAddAction(self.fmtMenu, self.tr("左对齐"))
        self.aFmtAlignLeft.setShortcut("Ctrl+5")
        self.aFmtAlignLeft.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ALIGN_L))
        self.mainGui.addAction(self.aFmtAlignLeft)

        # 样式 > 居中
        self.aFmtAlignCentre = qtAddAction(self.fmtMenu, self.tr("居中"))
        self.aFmtAlignCentre.setShortcut("Ctrl+6")
        self.aFmtAlignCentre.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ALIGN_C))
        self.mainGui.addAction(self.aFmtAlignCentre)

        # 样式 > 右对齐
        self.aFmtAlignRight = qtAddAction(self.fmtMenu, self.tr("右对齐"))
        self.aFmtAlignRight.setShortcut("Ctrl+7")
        self.aFmtAlignRight.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.ALIGN_R))
        self.mainGui.addAction(self.aFmtAlignRight)

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 样式 > 左缩进
        self.aFmtIndentLeft = qtAddAction(self.fmtMenu, self.tr("左缩进"))
        self.aFmtIndentLeft.setShortcut("Ctrl+8")
        self.aFmtIndentLeft.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.INDENT_L))
        self.mainGui.addAction(self.aFmtIndentLeft)

        # 样式 > 右缩进
        self.aFmtIndentRight = qtAddAction(self.fmtMenu, self.tr("右缩进"))
        self.aFmtIndentRight.setShortcut("Ctrl+9")
        self.aFmtIndentRight.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.INDENT_R))
        self.mainGui.addAction(self.aFmtIndentRight)

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 样式 > 无序列表
        self.aFmtListU = qtAddAction(self.fmtMenu, self.tr("无序列表"))
        self.aFmtListU.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_LST_U))

        # 样式 > 有序列表
        self.aFmtListO = qtAddAction(self.fmtMenu, self.tr("有序列表"))
        self.aFmtListO.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_LST_O))

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 样式 > 切换注释
        self.aFmtComment = qtAddAction(self.fmtMenu, self.tr("切换注释"))
        self.aFmtComment.setShortcut("Ctrl+/")
        self.aFmtComment.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_COM))
        self.mainGui.addAction(self.aFmtComment)

        # 样式 > 切换忽略文本
        self.aFmtIgnore = qtAddAction(self.fmtMenu, self.tr("切换忽略文本"))
        self.aFmtIgnore.setShortcut("Ctrl+Shift+D")
        self.aFmtIgnore.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_IGN))

        # 样式 > 清除块格式
        self.aFmtNoFormat = qtAddAction(self.fmtMenu, self.tr("清除块格式"))
        self.aFmtNoFormat.setShortcut("Ctrl+Shift+/")
        self.aFmtNoFormat.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.BLOCK_TXT))
        self.mainGui.addAction(self.aFmtNoFormat)

        # 样式 > Separator
        self.fmtMenu.addSeparator()

        # 样式 > 直单引号转弯引号
        self.aFmtReplSng = qtAddAction(self.fmtMenu, self.tr("直单引号转弯引号"))
        self.aFmtReplSng.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.REPL_SNG))

        # 样式 > 直双引号转弯引号
        self.aFmtReplDbl = qtAddAction(self.fmtMenu, self.tr("直双引号转弯引号"))
        self.aFmtReplDbl.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.REPL_DBL))

        # 样式 > 去掉段内换行
        self.aFmtRmBreaks = qtAddAction(self.fmtMenu, self.tr("去掉段内换行"))
        self.aFmtRmBreaks.triggered.connect(qtWeakLambda(self._emitDocAction, nwDocAction.RM_BREAKS))

        # Custom: fold the flat list into submenus before the menu is shown
        self._regroupFormatMenu()

    def _regroupFormatMenu(self) -> None:
        """Custom: fold the flat Format list into short submenus.

        Format used to be one list of 39 rows, which already reached the
        bottom edge of the screen at 200% scaling and left no room for
        anything else. Each group below stays far inside one screenful, and
        the Insert menu hangs at the end as its own submenu.
        """
        groups: list[tuple[str, list[QAction]]] = [
            (
                "文字样式",
                [
                    self.aFmtBold, self.aFmtItalic, self.aFmtStrike, self.aFmtMark,
                    self.aFmtLink, self.aFmtDQuote, self.aFmtSQuote,
                ],
            ),
            (
                "段落与列表",
                [
                    self.aFmtAlignLeft, self.aFmtAlignCentre, self.aFmtAlignRight,
                    self.aFmtIndentLeft, self.aFmtIndentRight,
                    self.aFmtListU, self.aFmtListO,
                ],
            ),
            (
                "标题级别",
                [
                    self.aFmtHead1, self.aFmtHead2, self.aFmtHead3, self.aFmtHead4,
                    self.aFmtTitle, self.aFmtUnNum, self.aFmtHardSc,
                ],
            ),
            (
                "其他",
                [
                    self.aFmtComment, self.aFmtIgnore, self.aFmtNoFormat,
                    self.aFmtReplSng, self.aFmtReplDbl, self.aFmtRmBreaks,
                ],
            ),
        ]

        # 清空扁平列表，重建为 字号 / 文字样式 / 段落与列表 / 标题级别 / 其他
        # 组名直接写中文：走 tr 的话 .qm 里没有这些 key，界面会掉回英文。
        keep = self.mFontSize.menuAction()
        for act in list(self.fmtMenu.actions()):
            self.fmtMenu.removeAction(act)
        self.fmtMenu.addAction(keep)

        for title, actions in groups:
            sub = qtAddMenu(self.fmtMenu, self.tr(title))
            for act in actions:
                sub.addAction(act)
            if title == "文字样式":
                sub.addSeparator()
                sub.addMenu(self.mShortcodes)
        # Custom: 插入符号并进「样式 > 特殊字符」，见 _buildInsertMenu 开头的重新挂载
        self.fmtMenu.addSeparator()

    def _buildCardMenu(self) -> None:
        """Mount the Card menu in the menu bar.

        Custom: the card entries live in their own module (``gui/cardmenu.py``,
        written on the other machine), so the main menu only mounts them here.
        Build order decides the position in the bar: called after the insert
        menu and before the tools menu, so 卡片(K) lands between 样式 and 工具.
        """
        self.cardMenu = CardMenu(self.mainGui)
        self.addMenu(self.cardMenu)

    def _buildSearchMenu(self) -> None:
        """Assemble the search entries at the bottom of the Edit menu."""
        # Custom: the Search menu is gone; its entries now sit at the end of
        # the Edit menu underneath a separator line. Build order guarantees
        # the Edit menu already exists here.
        self.editMenu.addSeparator()
        self.srcMenu = self.editMenu

        # 编辑 > 查找
        self.aFind = qtAddAction(self.srcMenu, self.tr("查找"))
        self.aFind.setShortcut("Ctrl+F")
        self.aFind.triggered.connect(qtWeakLambda(self.mainGui.docEditor.beginSearch))
        self.mainGui.addAction(self.aFind)

        # 编辑 > 替换
        self.aReplace = qtAddAction(self.srcMenu, self.tr("替换"))
        self.aReplace.setShortcut("Ctrl+=" if CONFIG.osDarwin else "Ctrl+H")
        self.aReplace.triggered.connect(qtWeakLambda(self.mainGui.docEditor.beginReplace))
        self.mainGui.addAction(self.aReplace)

        # 编辑 > 查找下一个
        self.aFindNext = qtAddAction(self.srcMenu, self.tr("查找下一个"))
        self.aFindNext.setShortcuts(["Ctrl+G", "F3"] if CONFIG.osDarwin else ["F3", "Ctrl+G"])
        self.aFindNext.triggered.connect(qtWeakLambda(self.mainGui.docEditor.findNext))
        self.mainGui.addAction(self.aFindNext)

        # 编辑 > 查找上一个
        self.aFindPrev = qtAddAction(self.srcMenu, self.tr("查找上一个"))
        self.aFindPrev.setShortcuts(["Ctrl+Shift+G", "Shift+F3"] if CONFIG.osDarwin else ["Shift+F3", "Ctrl+Shift+G"])
        self.aFindPrev.triggered.connect(qtWeakLambda(self.mainGui.docEditor.findNext, goBack=True))
        self.mainGui.addAction(self.aFindPrev)

        # 编辑 > 替换下一个
        self.aReplaceNext = qtAddAction(self.srcMenu, self.tr("替换下一个"))
        self.aReplaceNext.setShortcut("Ctrl+Shift+1")
        self.aReplaceNext.triggered.connect(qtWeakLambda(self.mainGui.docEditor.replaceNext))
        self.mainGui.addAction(self.aReplaceNext)

        # Separator
        self.srcMenu.addSeparator()

        # 编辑 > 全文查找
        self.aFindProj = qtAddAction(self.srcMenu, self.tr("全文查找"))
        self.aFindProj.setShortcut("Ctrl+Shift+F")
        self.aFindProj.triggered.connect(qtWeakLambda(self._emitViewChange, nwView.SEARCH))

    def _buildToolsMenu(self) -> None:
        """Assemble the Tools menu."""
        # Tools
        self.toolsMenu = qtAddMenu(self, self.tr("工具(&T)"))

        # Custom: 拼写检查相关入口（拼写检查 / 拼写检查语言 / 重新检查拼写 /
        # 自定义词表 / 添加拼写词典）已整体撤除。中文没有词间空格，hunspell
        # 按词查，中文稿放出来只会整段红线、点了没用。底层 core/spellcheck.py
        # 与编辑器取词逻辑保留，将来接上模型校核时再挂回。

        # 工具 > 重建项目索引
        self.aRebuildIndex = qtAddAction(self.toolsMenu, self.tr("重建项目索引"))
        self.aRebuildIndex.setShortcut("F9")
        self.aRebuildIndex.triggered.connect(qtWeakLambda(self.mainGui.rebuildIndex))

        # 工具 > Separator
        self.toolsMenu.addSeparator()

        # 工具 > 备份项目
        self.aBackupProject = qtAddAction(self.toolsMenu, self.tr("备份小说"))
        self.aBackupProject.triggered.connect(qtLambda(SHARED.project.backupProject, True))

        # 工具 > 导出成稿
        self.aBuildManuscript = qtAddAction(self.toolsMenu, self.tr("导出成稿"))
        self.aBuildManuscript.setShortcut("F5")
        self.aBuildManuscript.triggered.connect(self.mainGui.showBuildManuscriptDialog)

        # 工具 > 写作统计
        self.aWritingStats = qtAddAction(self.toolsMenu, self.tr("写作统计"))
        self.aWritingStats.setShortcut("F6")
        self.aWritingStats.triggered.connect(self.mainGui.showWritingStatsDialog)

        # 工具 > 设置
        self.aPreferences = qtAddAction(self.toolsMenu, self.tr("设置"))
        self.aPreferences.setShortcut("Ctrl+,")
        self.aPreferences.setMenuRole(QAction.MenuRole.PreferencesRole)
        self.aPreferences.triggered.connect(self.mainGui.showPreferencesDialog)
        self.mainGui.addAction(self.aPreferences)

        # Custom: 入口始终显示，它只负责切换，不随设置隐藏

    def _buildHelpMenu(self) -> None:
        """Assemble the Help menu."""
        # Help
        self.helpMenu = qtAddMenu(self, self.tr("帮助(&H)"))

        # Custom: 介绍类文档集中在 docs/云桴写作介绍 ，菜单按同一顺序排：
        # 云桴写作介绍 → 快速上手 → 使用说明 → 隐私与保护，之后一条分隔线，
        # 再是版本说明与关于 Qt。
        # 前三项里两个是随包 md（assets/text/*.md）+ 内置窗口，不调外部程序；
        # 使用说明走随包 PDF（assets/manual.pdf），F1 打开。
        # config.pdfDocs 会优先找 manual_<BCP47>.pdf，例如中文放 manual_zh-CN.pdf
        # 就自动生效，找不到才回落到英文 manual.pdf。
        # 报告问题、提问、官网均已移除，它们全部指向上游的 novelwriter.io。

        # Help > 云桴写作介绍（作者序言，排第一）
        self.aWelcomeDoc = qtAddAction(self.helpMenu, self.tr("云桴写作介绍"))
        self.aWelcomeDoc.triggered.connect(self.mainGui.showWelcomeLetterDialog)

        # Help > 快速上手（给第一次打开的人）
        self.aQuickStart = qtAddAction(self.helpMenu, self.tr("快速上手"))
        self.aQuickStart.triggered.connect(self.mainGui.showQuickStartDialog)

        # Help > 使用说明（随包 PDF，F1）
        self.aHelpDocs = qtAddAction(self.helpMenu, self.tr("使用说明"))
        self.aHelpDocs.setShortcut("F1")
        self.aHelpDocs.triggered.connect(self._openUserManualFile)
        self.mainGui.addAction(self.aHelpDocs)

        # Help > 隐私与保护（含反馈和支持，与序言同一个窗口）
        self.aPrivacyDoc = qtAddAction(self.helpMenu, self.tr("隐私与保护"))
        self.aPrivacyDoc.triggered.connect(self.mainGui.showPrivacyLetterDialog)

        # Help > 分隔线：上面是介绍类文档，下面是程序自身信息
        self.helpMenu.addSeparator()

        # Help > 版本说明（关于对话框：版本号、版权、Qt 信息）
        self.aAboutNW = qtAddAction(self.helpMenu, self.tr("版本说明"))
        self.aAboutNW.setMenuRole(QAction.MenuRole.AboutRole)
        self.aAboutNW.triggered.connect(self.mainGui.showAboutNWDialog)

        # Help > 关于 Qt
        self.aAboutQt = qtAddAction(self.helpMenu, self.tr("关于 Qt"))
        self.aAboutQt.setMenuRole(QAction.MenuRole.AboutQtRole)
        self.aAboutQt.triggered.connect(self.mainGui.showAboutQtDialog)
