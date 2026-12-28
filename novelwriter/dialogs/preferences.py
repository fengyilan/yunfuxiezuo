"""
novelWriter - GUI Preferences
=============================

This file is a part of novelWriter.

Copyright (C) 2019 Veronica Berglyd Olsen and novelWriter contributors.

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

from typing import NamedTuple

from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QCloseEvent, QColor, QKeyEvent, QKeySequence
from PyQt6.QtWidgets import (
    QCompleter,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from novelwriter import CONFIG, SHARED
from novelwriter.common import compact, describeFont, processDialogSymbols, qtAddAction, uniqueCompact
from novelwriter.config import DEF_GUI_DARK, DEF_GUI_LIGHT, DEF_ICONS, DEF_TREECOL
from novelwriter.constants import nwLabels, nwQuotes, nwUnicode, trConst, trUnit
from novelwriter.dialogs.quotes import GuiQuoteSelect
from novelwriter.enum import nwStandardButton, nwStdUnit, nwTheme, nwToolButton
from novelwriter.extensions.configlayout import NColorLabel, NScrollableForm
from novelwriter.extensions.modified import NComboBox, NDialog, NDoubleSpinBox, NIconButton, NSpinBox
from novelwriter.extensions.pagedsidebar import NPagedSideBar
from novelwriter.extensions.switch import NSwitch
from novelwriter.types import QtAlignCenter, QtRoleAccept, QtRoleReject

logger = logging.getLogger(__name__)

class GuiNeedsUpdate(NamedTuple):
    """The update flags after settings have been processed."""

    restart: bool
    tree: bool
    theme: bool
    syntax: bool
    spelling: bool
    vim: bool
    editor: bool
    viewer: bool
    viewport: bool


class GuiPreferences(NDialog):
    """GUI: Preferences Dialog."""

    newPreferencesReady = pyqtSignal(GuiNeedsUpdate)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)
        logger.debug("Create: GuiPreferences")
        self.setObjectName("GuiPreferences")
        self.setWindowTitle(self.tr("Preferences"))
        # Custom: 最小尺寸按实测定。宽度 700 够（侧栏 170 + 表单 500，无横向
        # 滚动条）；620 是「四组十二行在侧栏里不溢出」的下限——实测 620 时
        # 栏高 536、十二行用掉 534。
        # Custom: 但小屏加高缩放装不下 620（150% 下 1366×768 的逻辑尺寸是
        # 911×512，可用高 480 上下），硬顶会把窗口整条顶出屏幕，「保存／
        # 取消」点不到。所以下限按当前屏幕可用高度夹一次，屏幕装不下时以
        # 屏幕为准——侧栏外裹了滚动区，矮下去也能滚到「高级」。
        minW, minH = 700, 620
        # Custom: 配置里存的是上次的窗口尺寸，可能是大屏上拖出来的。换到
        # 小屏后原尺寸会把窗口撑得比屏幕还大，所以按当前屏幕可用区夹一次。
        winW, winH = CONFIG.prefsWinSize
        if (qScreen := self.screen()) is not None:  # pragma: no branch
            avail = qScreen.availableGeometry()
            # 留出标题栏与任务栏余量，按可用区的 92% 取上限
            maxW = int(avail.width() * 0.92)
            maxH = int(avail.height() * 0.92)
            minW = min(minW, maxW)
            minH = min(minH, maxH)
            winW = min(winW, maxW)
            winH = min(winH, maxH)
        self.setMinimumSize(minW, minH)
        self.resize(max(winW, minW), max(winH, minH))

        # Title
        self.titleLabel = NColorLabel(
            self.tr("Preferences"),
            self,
            color=SHARED.theme.helpText,
            scale=NColorLabel.HEADER_SCALE,
            indent=4,
        )

        # Search Box
        self.searchAction = QAction(SHARED.theme.getIcon("search:apply"), "")
        self.searchAction.triggered.connect(self._gotoSearch)

        self.searchText = QLineEdit(self)
        self.searchText.setPlaceholderText(self.tr("Search"))
        self.searchText.setAccessibleName(self.searchText.placeholderText())
        self.searchText.setMinimumWidth(200)
        self.searchText.addAction(self.searchAction, QLineEdit.ActionPosition.TrailingPosition)

        # SideBar
        # Custom: 行高放大、换扁平样式，侧栏铺一层淡底与正文分开。
        # 分组标题行高单独压低，否则四组标题加八个按钮排不进窗口。
        self.sidebar = NPagedSideBar(self, rowScale=2.6, flat=True, labelScale=1.5)
        self.sidebar.setLabelColor(SHARED.theme.helpText)
        self.sidebar.setAccessibleName(self.titleLabel.text())
        self.sidebar.buttonClicked.connect(self._sidebarClicked)
        self.sidebar.setMinimumWidth(170)
        self.sidebar.setAutoFillBackground(True)
        self.sidebar.setStyleSheet(
            "QToolBar { background-color: palette(alternate-base); border: none; }"
        )

        # Custom: 矮窗口（小屏加高缩放）时十二行排不满，QToolBar 会把多出来
        # 的项收进底部扩展箭头，点不到。外裹一层滚动区：栏本身保持内容高度，
        # 窗口不够高就出竖向滚动条，滚轮或拖条都能到「高级」。
        self.sidebarScroll = QScrollArea(self)
        self.sidebarScroll.setWidget(self.sidebar)
        self.sidebarScroll.setWidgetResizable(True)
        self.sidebarScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.sidebarScroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.sidebarScroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.sidebarScroll.setMinimumWidth(170)
        self.sidebarScroll.viewport().setAutoFillBackground(False)
        self.sidebarScroll.setStyleSheet(
            "QScrollArea { background-color: palette(alternate-base); border: none;"
            " border-right: 1px solid palette(mid); }"
        )

        # Form
        self.mainForm = NScrollableForm(self)
        self.mainForm.setHelpTextStyle(SHARED.theme.helpText)
        # Custom: 每页顶上一个主标题，行距拉开，标签靠右贴控件
        self.mainForm.setRowSpacing(16)
        self.mainForm.setLargeHeadings(True)
        self.mainForm.setLabelAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

        # Buttons
        self.btnSave = SHARED.theme.getStandardButton(nwStandardButton.SAVE, self)
        self.btnSave.clicked.connect(self._doSave)

        self.btnCancel = SHARED.theme.getStandardButton(nwStandardButton.CANCEL, self)
        self.btnCancel.clicked.connect(self.closeDialog)

        self.btnBox = QDialogButtonBox(self)
        self.btnBox.addButton(self.btnSave, QtRoleAccept)
        self.btnBox.addButton(self.btnCancel, QtRoleReject)

        # Assemble
        self.searchBox = QHBoxLayout()
        self.searchBox.addWidget(self.titleLabel)
        self.searchBox.addStretch(1)
        self.searchBox.addWidget(self.searchText, 1)

        self.mainBox = QHBoxLayout()
        self.mainBox.addWidget(self.sidebarScroll)
        self.mainBox.addWidget(self.mainForm)
        self.mainBox.setContentsMargins(0, 0, 0, 0)

        self.outerBox = QVBoxLayout()
        self.outerBox.addLayout(self.searchBox)
        self.outerBox.addLayout(self.mainBox)
        self.outerBox.addWidget(self.btnBox)
        self.outerBox.setSpacing(8)

        self.setLayout(self.outerBox)
        self.setSizeGripEnabled(True)

        # Build Form
        self.buildForm()

        # Custom: 按使用频率重排侧栏为四组
        self._rebuildSidebar()
        self._fitSidebarHeight()

        # Populate Search
        self.searchCompleter = QCompleter(self.mainForm.labels, self)
        self.searchCompleter.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.searchCompleter.setFilterMode(Qt.MatchFlag.MatchContains)
        self.searchCompleter.activated.connect(self._gotoSearch)

        self.searchText.setCompleter(self.searchCompleter)

        logger.debug("Ready: GuiPreferences")

    def __del__(self) -> None:  # pragma: no cover
        """Class destructor."""
        logger.debug("Delete: GuiPreferences")

    def _fitSidebarHeight(self) -> None:
        """Custom: 把侧栏锁在内容的自然高度与宽度上。

        侧栏是 QToolBar，放进滚动区后如果允许被压，它会把放不下的项收进
        底部扩展箭头；锁住最小高度，压不下时由滚动区出滚动条，四组十二项
        始终点得到。宽度方向则相反：QScrollArea 的水平 sizePolicy 是
        Expanding，会跟表单平分窗口宽度（0.3.0 首包侧栏一度占到 44%），
        所以锁在栏的自然宽度上，与改前一致。
        """
        self.sidebar.setMinimumHeight(self.sidebar.sizeHint().height())
        self.sidebarScroll.setFixedWidth(max(170, self.sidebar.sizeHint().width()))

    def _rebuildSidebar(self) -> None:
        """Custom: 按使用频率重排侧栏为四组。

        每个小节在表单里是独立一页，切换时只显示当前页，所以侧栏顺序
        与表单内部顺序互不影响，重排侧栏不会改变任何设置项的归属。
        原则是一项不删：novelWriter 本身就是小说工具，没有「作者用不到」
        的项，只有用得勤不勤的区别。

        做法是把构建阶段生成的侧栏项整批摘掉，再按新顺序用原按钮 id
        重建。不搬动已有控件，因为 QToolBar.insertWidget 对栏内已有的
        控件是再插一份，不是移动。
        """
        sidebar = self.sidebar
        idOfButton: dict[str, int] = {}
        for buttonId, button in sidebar._buttons.items():
            idOfButton[button.text()] = buttonId

        oldWidgets: list[QWidget] = []
        for action in list(sidebar.actions()):
            if action is sidebar._stretchAction:
                continue
            if (widget := action.defaultWidget()) is not None:
                oldWidgets.append(widget)
            sidebar.removeAction(action)

        for widget in oldWidgets:
            if widget in sidebar._buttons.values():
                sidebar._group.removeButton(widget)  # type: ignore[arg-type]
            widget.setParent(None)
            widget.deleteLater()

        sidebar._buttons.clear()

        groups: list[tuple[str, list[str]]] = [
            # Custom: 「外观与字数」提到第一组第一项。它是打开设置后最常改的
            # 一项（字体、字号、主题），也是侧栏默认高亮的那一项——原来它
            # 排在第二组，默认高亮落在第二项上，看着像没选中任何一项。
            (self.tr("外观"), [
                self.tr("外观与字数"),
            ]),
            (self.tr("写作"), [
                self.tr("正文编辑"),
                self.tr("标记与高亮"),
                self.tr("替换与引述"),
                self.tr("保存与计时"),
            ]),
            (self.tr("数据与备份"), [
                self.tr("文档与项目"),
                self.tr("备份"),
            ]),
            (self.tr("高级"), [
                self.tr("高级"),
            ]),
        ]

        for groupName, groupButtons in groups:
            sidebar.addLabel(groupName)
            for btnName in groupButtons:
                if (buttonId := idOfButton.get(btnName)) is not None:
                    sidebar.addButton(btnName, buttonId)

        # 按钮是新建的，构建阶段设的选中态跟着旧按钮一起没了，这里补回来
        if sidebar._buttons:
            sidebar.setSelected(1)

    def buildForm(self) -> None:
        """Build the settings form."""
        section = 0
        iSz = SHARED.theme.baseIconSize
        boxFixed = 6 * SHARED.theme.textNWidth

        # Temporary Variables
        self._guiFont = CONFIG.guiFont
        self._textFont = CONFIG.textFont

        trPx = trUnit(nwStdUnit.PIXELS)
        trEm = trUnit(nwStdUnit.EM)
        trSec = trUnit(nwStdUnit.SECONDS)
        trMin = trUnit(nwStdUnit.MINUTES)

        # Appearance
        # ==========

        title = self.tr("外观与字数")
        section += 1
        self.sidebar.addButton(title, section)
        self.mainForm.addGroupLabel(title, section)

        # Display Language
        self.guiLocale = NComboBox(self)
        self.guiLocale.setMinimumWidth(200)
        for lang, name in CONFIG.listLanguages(CONFIG.LANG_NW):
            self.guiLocale.addItem(name, lang)
        self.guiLocale.setCurrentData(CONFIG.guiLocale, "en_GB")

        self.mainForm.addRow(
            self.tr("Display language"),
            self.guiLocale,
            self.tr("Requires restart to take effect."),
            stretch=(3, 2),
        )

        # Custom: theme mode (the same setting as the sidebar button)
        self.themeMode = NComboBox(self)
        self.themeMode.setMinimumWidth(200)
        self.themeMode.addItem(self.tr("跟随系统"), nwTheme.AUTO)
        self.themeMode.addItem(self.tr("浅色主题"), nwTheme.LIGHT)
        self.themeMode.addItem(self.tr("深色主题"), nwTheme.DARK)
        self.themeMode.setCurrentData(CONFIG.themeMode, nwTheme.AUTO)
        self.themeMode.currentIndexChanged.connect(self._updateThemeModeState)

        self.mainForm.addRow(
            self.tr("主题外观"),
            self.themeMode,
            self.tr("与侧边栏的切换按钮是同一项设置。"),
            stretch=(3, 2),
        )

        # Colour Theme
        self.lightTheme = NComboBox(self)
        self.lightTheme.setMinimumWidth(200)
        self.darkTheme = NComboBox(self)
        self.darkTheme.setMinimumWidth(200)
        for key, theme in SHARED.theme.colourThemes.items():
            if theme.dark:
                self.darkTheme.addItem(theme.name, key)
            else:
                self.lightTheme.addItem(theme.name, key)

        self.lightTheme.setCurrentData(CONFIG.lightTheme, DEF_GUI_LIGHT)
        self.darkTheme.setCurrentData(CONFIG.darkTheme, DEF_GUI_DARK)

        # Custom: picking the theme list that is currently not on screen also
        # switches the mode, same as picking it from the View > Theme menu.
        self.lightTheme.currentIndexChanged.connect(self._themeColourPicked)
        self.darkTheme.currentIndexChanged.connect(self._themeColourPicked)

        self._helpLightTheme = self.tr("浅色模式下使用，选择后会切到浅色主题。")
        self._helpDarkTheme = self.tr("深色模式下使用，选择后会切到深色主题。")

        self.mainForm.addRow(
            self.tr("浅色配色"),
            self.lightTheme,
            self._helpLightTheme,
            stretch=(3, 2),
        )
        self.mainForm.addRow(
            self.tr("深色配色"),
            self.darkTheme,
            self._helpDarkTheme,
            stretch=(3, 2),
        )

        # Custom: grey out the theme list that the current mode does not use
        self._updateThemeModeState()

        # Icon Theme
        self.iconTheme = NComboBox(self)
        self.iconTheme.setMinimumWidth(200)
        for key, theme in SHARED.theme.iconCache.iconThemes.items():
            self.iconTheme.addItem(theme.name, key)

        self.iconTheme.setCurrentData(CONFIG.iconTheme, DEF_ICONS)

        self.mainForm.addRow(
            self.tr("Icon theme"),
            self.iconTheme,
            self.tr("User interface icon theme."),
            stretch=(3, 2),
        )

        # Application Font Family
        self.guiFont = QLineEdit(self)
        self.guiFont.setReadOnly(True)
        self.guiFont.setMinimumWidth(162)
        self.guiFont.setText(describeFont(self._guiFont))
        self.guiFont.setCursorPosition(0)
        self.guiFontButton = SHARED.theme.getIconButton(nwToolButton.FONT, self)
        self.guiFontButton.clicked.connect(self._selectGuiFont)
        self.mainForm.addRow(
            self.tr("Application font"),
            self.guiFont,
            self.tr("Requires restart to take effect."),
            stretch=(3, 2),
            button=self.guiFontButton,
        )

        # Vertical Scrollbars
        self.hideVScroll = NSwitch(self)
        self.hideVScroll.setChecked(CONFIG.hideVScroll)
        self.mainForm.addRow(
            self.tr("Hide vertical scroll bars in main windows"),
            self.hideVScroll,
            self.tr("Scrolling available with mouse wheel and keys only."),
        )

        # Horizontal Scrollbars
        self.hideHScroll = NSwitch(self)
        self.hideHScroll.setChecked(CONFIG.hideHScroll)
        self.mainForm.addRow(
            self.tr("Hide horizontal scroll bars in main windows"),
            self.hideHScroll,
            self.tr("Scrolling available with mouse wheel and keys only."),
        )

        # Native Font Dialog
        self.nativeFont = NSwitch(self)
        self.nativeFont.setChecked(CONFIG.nativeFont)
        self.mainForm.addRow(
            self.tr("Use the system's font selection dialog"),
            self.nativeFont,
            self.tr("Turn off to use the Qt font dialog, which may have more options."),
        )

        # Word Count
        # ==========

        # Use Character Count
        self.useCharCount = NSwitch(self)
        self.useCharCount.setChecked(CONFIG.useCharCount)
        self.mainForm.addRow(
            self.tr("Prefer character count over word count"),
            self.useCharCount,
            self.tr("Display character count instead where available."),
        )

        # Include Notes in Word Count
        self.incNotesWCount = NSwitch(self)
        self.incNotesWCount.setChecked(CONFIG.incNotesWCount)
        self.mainForm.addRow(
            self.tr("Include project notes in status bar word count"),
            self.incNotesWCount,
            self.tr("If off, only shows novel word count."),
        )

        # Document Style
        # ==============

        title = self.tr("文档与项目")
        section += 1
        self.sidebar.addButton(title, section)
        self.mainForm.addGroupLabel(title, section)

        # Document Font Family
        self.textFont = QLineEdit(self)
        self.textFont.setReadOnly(True)
        self.textFont.setMinimumWidth(162)
        self.textFont.setText(describeFont(CONFIG.textFont))
        self.textFont.setCursorPosition(0)
        self.textFontButton = SHARED.theme.getIconButton(nwToolButton.FONT, self)
        self.textFontButton.clicked.connect(self._selectTextFont)
        self.mainForm.addRow(
            self.tr("Document font"),
            self.textFont,
            self.tr("Applies to both document editor and viewer."),
            stretch=(3, 2),
            button=self.textFontButton,
        )

        # Document Path
        self.showFullPath = NSwitch(self)
        self.showFullPath.setChecked(CONFIG.showFullPath)
        self.mainForm.addRow(
            self.tr("Show full path in document header"),
            self.showFullPath,
            self.tr("Add the parent folder names to the header."),
        )

        # Focus Mode Footer
        self.hideFocusFooter = NSwitch(self)
        self.hideFocusFooter.setChecked(CONFIG.hideFocusFooter)
        self.mainForm.addRow(
            self.tr('Hide document footer in "Focus Mode"'),
            self.hideFocusFooter,
            self.tr("Hides the entire document footer."),
        )

        # Focus Mode Header
        self.cleanFocusHeader = NSwitch(self)
        self.cleanFocusHeader.setChecked(CONFIG.cleanFocusHeader)
        self.mainForm.addRow(
            self.tr('Minimal document header in "Focus Mode"'),
            self.cleanFocusHeader,
            self.tr("Hides the title and most buttons."),
        )

        # Project Goal in Focus Mode
        self.goalInFocusMode = NSwitch(self)
        self.goalInFocusMode.setChecked(CONFIG.goalInFocusMode)
        self.mainForm.addRow(
            self.tr('Show writing goal in "Focus Mode"'),
            self.goalInFocusMode,
            self.tr("Keeps the goal progress in the status bar."),
        )

        # Project View
        # ============

        # Tree Icon Colours
        self.iconColTree = NComboBox(self)
        self.iconColTree.setMinimumWidth(200)
        self.iconColTree.addItem(self.tr("Theme Colours"), DEF_TREECOL)
        for key, label in nwLabels.THEME_COLORS.items():
            self.iconColTree.addItem(trConst(label), key)
        self.iconColTree.setCurrentData(CONFIG.iconColTree, DEF_TREECOL)

        self.mainForm.addRow(
            self.tr("Project tree icon colours"),
            self.iconColTree,
            self.tr("Override colours for project icons."),
            stretch=(3, 2),
        )

        # Keep Theme Colours on Documents
        self.iconColDocs = NSwitch(self)
        self.iconColDocs.setChecked(CONFIG.iconColDocs)
        self.mainForm.addRow(
            self.tr("Keep theme colours on documents"),
            self.iconColDocs,
            self.tr("Only override icon colours for folders."),
        )

        # Emphasise Labels
        self.emphLabels = NSwitch(self)
        self.emphLabels.setChecked(CONFIG.emphLabels)
        self.mainForm.addRow(
            self.tr("Emphasise partition and chapter labels"),
            self.emphLabels,
            self.tr("Makes them stand out in the project tree."),
        )

        # Behaviour
        # =========

        title = self.tr("保存与计时")
        section += 1
        self.sidebar.addButton(title, section)
        self.mainForm.addGroupLabel(title, section)

        # Document Save Timer
        self.autoSaveDoc = NSpinBox(self, minVal=5, maxVal=600)
        self.autoSaveDoc.setFixedNumbersWidth(3)
        self.autoSaveDoc.setValue(CONFIG.autoSaveDoc)
        self.mainForm.addRow(
            self.tr("Save document interval"),
            self.autoSaveDoc,
            self.tr("How often the document is automatically saved."),
            unit=trSec,
        )

        # Project Save Timer
        self.autoSaveProj = NSpinBox(self, minVal=5, maxVal=600)
        self.autoSaveProj.setFixedNumbersWidth(3)
        self.autoSaveProj.setValue(CONFIG.autoSaveProj)
        self.mainForm.addRow(
            self.tr("Save project interval"),
            self.autoSaveProj,
            self.tr("How often the project is automatically saved."),
            unit=trSec,
        )

        # Ask before exiting novelWriter
        self.askBeforeExit = NSwitch(self)
        self.askBeforeExit.setChecked(CONFIG.askBeforeExit)
        self.mainForm.addRow(
            self.tr("Ask before exiting NovelWrite"),
            self.askBeforeExit,
            self.tr("Only applies when a project is open."),
        )

        # Centre main window on startup
        self.moveMainWin = NSwitch(self)
        self.moveMainWin.setChecked(CONFIG.moveMainWin)
        self.mainForm.addRow(
            self.tr("Centre window on startup"),
            self.moveMainWin,
            self.tr("Applies to main window and welcome dialog."),
        )

        # Reopen last project on startup
        self.autoOpenLastProject = NSwitch(self)
        self.autoOpenLastProject.setChecked(CONFIG.autoOpenLastProject)
        self.mainForm.addRow(
            self.tr("启动时自动打开上次使用的项目"),
            self.autoOpenLastProject,
            self.tr("关闭后，启动时仍显示欢迎窗口让你选择或新建项目。"),
        )

        # Session Timer
        # =============

        # Pause When Idle
        self.stopWhenIdle = NSwitch(self)
        self.stopWhenIdle.setChecked(CONFIG.stopWhenIdle)
        self.mainForm.addRow(
            self.tr("Pause the session timer when not writing"),
            self.stopWhenIdle,
            self.tr("Also pauses when the application window does not have focus."),
        )

        # Inactive Time for Idle
        self.userIdleTime = NDoubleSpinBox(self, minVal=0.5, maxVal=600.0, step=0.5, prec=1)
        self.userIdleTime.setFixedNumbersWidth(5)
        self.userIdleTime.setValue(CONFIG.userIdleTime / 60.0)
        self.mainForm.addRow(
            self.tr("Editor inactive time before pausing timer"),
            self.userIdleTime,
            self.tr("User activity includes typing and changing the content."),
            unit=trMin,
        )

        # Project Backup
        # ==============

        title = self.tr("备份")
        section += 1
        self.sidebar.addButton(title, section)
        self.mainForm.addGroupLabel(title, section)

        # Backup Path
        self.backupPath = CONFIG.backupPath()
        self.backupGetPath = QPushButton(SHARED.theme.getIcon("browse:system"), self.tr("Browse"), self)
        self.backupGetPath.setIconSize(iSz)
        self.backupGetPath.clicked.connect(self._backupFolder)
        self.mainForm.addRow(
            self.tr("Backup storage location"),
            self.backupGetPath,
            self.tr("Path: {0}").format(self.backupPath),
            editable="backupPath",
        )

        # Backup Interval
        self.backupInterval = NComboBox(self)
        for key, label in nwLabels.BACKUP_INTERVAL.items():
            self.backupInterval.addItem(trConst(label), key)
        self.backupInterval.setCurrentData(CONFIG.backupInterval, "session")
        self.mainForm.addRow(
            self.tr("Backup frequency"),
            self.backupInterval,
            self.tr("Keeps one backup for each time period."),
        )

        # Run When Closing
        self.backupOnClose = NSwitch(self)
        self.backupOnClose.setChecked(CONFIG.backupOnClose)
        self.backupOnClose.toggled.connect(self._toggledBackupOnClose)
        self.mainForm.addRow(
            self.tr("Run backup when the project is closed"),
            self.backupOnClose,
            self.tr("Can be overridden for individual projects in Project Settings."),
        )

        # Ask Before Backup
        # Only enabled when "Run when closing" is checked
        self.askBeforeBackup = NSwitch(self)
        self.askBeforeBackup.setChecked(CONFIG.askBeforeBackup)
        self.askBeforeBackup.setEnabled(CONFIG.backupOnClose)
        self.mainForm.addRow(
            self.tr("Ask before running backup"),
            self.askBeforeBackup,
            self.tr("If off, backups will run in the background."),
        )

        # Text Flow
        # =========

        title = self.tr("正文编辑")
        section += 1
        self.sidebar.addButton(title, section)
        self.mainForm.addGroupLabel(title, section)

        # Max Text Width in Normal Mode
        self.textWidth = NSpinBox(self, minVal=0, maxVal=10000, step=10)
        self.textWidth.setFixedNumbersWidth(5)
        self.textWidth.setValue(CONFIG.textWidth)
        self.mainForm.addRow(
            self.tr('Maximum text width in "Normal Mode"'),
            self.textWidth,
            self.tr("Set to 0 to disable this feature."),
            unit=trPx,
        )

        # Max Text Width in Focus Mode
        self.focusWidth = NSpinBox(self, minVal=200, maxVal=10000, step=10)
        self.focusWidth.setFixedNumbersWidth(5)
        self.focusWidth.setValue(CONFIG.focusWidth)
        self.mainForm.addRow(
            self.tr('Maximum text width in "Focus Mode"'),
            self.focusWidth,
            self.tr("The maximum width cannot be disabled."),
            unit=trPx,
        )

        # Justify Text
        self.doJustify = NSwitch(self)
        self.doJustify.setChecked(CONFIG.doJustify)
        self.mainForm.addRow(
            self.tr("Justify the text margins"),
            self.doJustify,
            self.tr("Applies to both document editor and viewer."),
        )

        # Document Margins
        self.textMargin = NSpinBox(self, minVal=0, maxVal=900)
        self.textMargin.setFixedNumbersWidth(3)
        self.textMargin.setValue(CONFIG.textMargin)
        self.mainForm.addRow(
            self.tr("Minimum text margin"),
            self.textMargin,
            self.tr("Applies to both document editor and viewer."),
            unit=trPx,
        )

        # Tab Size
        self.tabSize = NDoubleSpinBox(self, minVal=0.0, maxVal=19.9, step=0.1, prec=2)
        self.tabSize.setFixedNumbersWidth(5)
        self.tabSize.setValue(CONFIG.tabSize)
        self.mainForm.addRow(
            self.tr("Tab size"),
            self.tabSize,
            self.tr("The width of a tab key press in the editor and viewer."),
            unit=trEm,
        )

        # Line Height
        self.lineHeight = NDoubleSpinBox(self, minVal=0.5, maxVal=3.0, step=0.05, prec=2)
        self.lineHeight.setValue(CONFIG.lineHeight)
        self.lineHeight.setFixedNumbersWidth(4)
        self.mainForm.addRow(
            self.tr("Line height"),
            self.lineHeight,
            self.tr("The relative line height in the editor and viewer."),
            unit=trEm,
        )

        # Text Editing
        # ============

        # Custom: 拼写检查语言一项已撤除，与工具菜单的拼写检查入口一起。
        # 中文没有词间空格，hunspell 按词查不动，放出来只会让用户点了发现
        # 中文不查。CONFIG.spellLanguage 键与底层实现保留，将来接模型校核时再挂回。

        # Auto-Select Word Under Cursor
        self.autoSelect = NSwitch(self)
        self.autoSelect.setChecked(CONFIG.autoSelect)
        self.mainForm.addRow(
            self.tr("Auto-select word under cursor"),
            self.autoSelect,
            self.tr("Apply formatting to word under cursor if no selection is made."),
        )

        # Cursor Width
        self.cursorWidth = NSpinBox(self, minVal=1, maxVal=20)
        self.cursorWidth.setFixedNumbersWidth(2)
        self.cursorWidth.setValue(CONFIG.cursorWidth)
        self.mainForm.addRow(
            self.tr("Cursor width"),
            self.cursorWidth,
            self.tr("The width of the text cursor of the editor."),
            unit=trPx,
        )

        # Scale Headings
        self.scaleHeadings = NSwitch(self)
        self.scaleHeadings.setChecked(CONFIG.scaleHeadings)
        self.mainForm.addRow(
            self.tr("Use a larger font size for headings"),
            self.scaleHeadings,
            self.tr("Turning this off only affects the editor."),
        )

        # Single Asterisk Bold
        self.singleStarBold = NSwitch(self)
        self.singleStarBold.setChecked(CONFIG.singleStarBold)
        self.mainForm.addRow(
            self.tr("Prefer single asterisk bold"),
            self.singleStarBold,
            self.tr("This does not turn off double asterisks for bold."),
        )

        # Highlight Current Line
        self.lineHighlight = NSwitch(self)
        self.lineHighlight.setChecked(CONFIG.lineHighlight)
        self.mainForm.addRow(
            self.tr("Highlight current line"),
            self.lineHighlight,
            self.tr("Shows the line of the cursor in a different background colour."),
        )

        # Editor Scrolling
        # ================

        # Scroll Past End
        self.scrollPastEnd = NSwitch(self)
        self.scrollPastEnd.setChecked(CONFIG.scrollPastEnd)
        self.mainForm.addRow(
            self.tr("Scroll past the end of the document"),
            self.scrollPastEnd,
            self.tr("Also centres the cursor when scrolling."),
        )

        # Typewriter Scrolling
        self.autoScroll = NSwitch(self)
        self.autoScroll.setChecked(CONFIG.autoScroll)
        self.mainForm.addRow(
            self.tr("Typewriter style scrolling when you type"),
            self.autoScroll,
            self.tr("Keeps the cursor at a fixed vertical position."),
        )

        # Typewriter Position
        self.autoScrollPos = NSpinBox(self, minVal=10, maxVal=90)
        self.autoScrollPos.setFixedNumbersWidth(2)
        self.autoScrollPos.setValue(int(CONFIG.autoScrollPos))
        self.mainForm.addRow(
            self.tr("Minimum position for Typewriter scrolling"),
            self.autoScrollPos,
            self.tr("Percentage of the editor height from the top."),
            unit="%",
        )

        # Text Highlighting
        # =================

        title = self.tr("标记与高亮")
        section += 1
        self.sidebar.addButton(title, section)
        self.mainForm.addGroupLabel(title, section)

        # Dialogue Quotes
        self.dialogStyle = NComboBox(self)
        self.dialogStyle.addItem(self.tr("None"), 0)
        self.dialogStyle.addItem(self.tr("Single Quotes"), 1)
        self.dialogStyle.addItem(self.tr("Double Quotes"), 2)
        self.dialogStyle.addItem(self.tr("Both"), 3)
        self.dialogStyle.setCurrentData(CONFIG.dialogStyle, 2)
        self.mainForm.addRow(
            self.tr("Highlight dialogue"),
            self.dialogStyle,
            self.tr("Applies to the selected quote styles."),
        )

        # Open-Ended Dialogue
        self.allowOpenDialog = NSwitch(self)
        self.allowOpenDialog.setChecked(CONFIG.allowOpenDialog)
        self.mainForm.addRow(
            self.tr("Allow open-ended dialogue"),
            self.allowOpenDialog,
            self.tr("Highlight dialogue line with no closing quote."),
        )

        # Alternative Dialogue
        self.altDialogOpen = QLineEdit(self)
        self.altDialogOpen.setMaxLength(4)
        self.altDialogOpen.setFixedWidth(boxFixed)
        self.altDialogOpen.setAlignment(QtAlignCenter)
        self.altDialogOpen.setText(CONFIG.altDialogOpen)

        self.altDialogClose = QLineEdit(self)
        self.altDialogClose.setMaxLength(4)
        self.altDialogClose.setFixedWidth(boxFixed)
        self.altDialogClose.setAlignment(QtAlignCenter)
        self.altDialogClose.setText(CONFIG.altDialogClose)

        self.mainForm.addRow(
            self.tr("Alternative dialogue symbols"),
            [self.altDialogOpen, self.altDialogClose],
            self.tr("Custom highlighting of dialogue text."),
        )

        # Dialogue Line
        self.mnLineSymbols = QMenu(self)
        for symbol in nwQuotes.ALLOWED:
            label = trConst(nwQuotes.SYMBOLS.get(symbol, nwQuotes.DASHES.get(symbol, "None")))
            qtAddAction(self.mnLineSymbols, f"[ {symbol} ] {label}", data=symbol)

        self.mnLineSymbols.triggered.connect(self._insertDialogLineSymbol)

        self.dialogLine = QLineEdit(self)
        self.dialogLine.setMinimumWidth(100)
        self.dialogLine.setAlignment(QtAlignCenter)
        self.dialogLine.setText(" ".join(CONFIG.dialogLine))

        self.dialogLineButton = NIconButton(self, iSz, "add:add")
        self.dialogLineButton.setToolTip(self.tr("Select Symbol"))
        self.dialogLineButton.setMenu(self.mnLineSymbols)

        self.mainForm.addRow(
            self.tr("Dialogue line symbols"),
            self.dialogLine,
            self.tr("Lines starting with any of these symbols are dialogue."),
            button=self.dialogLineButton,
        )

        # Narrator Break
        self.narratorBreak = NComboBox(self)
        self.narratorDialog = NComboBox(self)
        for key, value in nwQuotes.DASHES.items():
            label = trConst(value)
            self.narratorBreak.addItem(label, key)
            self.narratorDialog.addItem(label, key)

        self.narratorBreak.setCurrentData(CONFIG.narratorBreak, "")
        self.narratorDialog.setCurrentData(CONFIG.narratorDialog, "")

        self.mainForm.addRow(
            self.tr("Narrator break symbol"),
            self.narratorBreak,
            self.tr("Symbol to indicate a narrator break in dialogue."),
        )
        self.mainForm.addRow(
            self.tr("Alternating dialogue/narration symbol"),
            self.narratorDialog,
            self.tr("Alternates dialogue highlighting within any paragraph."),
        )

        # Emphasis
        self.highlightEmph = NSwitch(self)
        self.highlightEmph.setChecked(CONFIG.highlightEmph)
        self.mainForm.addRow(
            self.tr("Add highlight colour to emphasised text"),
            self.highlightEmph,
            self.tr("Applies to the document editor only."),
        )

        # Dotted Codes and Modifiers
        self.dottedModCodes = NSwitch(self)
        self.dottedModCodes.setChecked(CONFIG.dottedModCodes)
        self.mainForm.addRow(
            self.tr("Add dotted lines under codes and modifiers"),
            self.dottedModCodes,
            self.tr("Applies to the document editor only."),
        )

        # Additional Spaces
        self.showMultiSpaces = NSwitch(self)
        self.showMultiSpaces.setChecked(CONFIG.showMultiSpaces)
        self.mainForm.addRow(
            self.tr("Highlight multiple spaces between words"),
            self.showMultiSpaces,
            self.tr("Applies to the document editor only."),
        )

        # Text Automation
        # ===============

        title = self.tr("替换与引述")
        section += 1
        self.sidebar.addButton(title, section)
        self.mainForm.addGroupLabel(title, section)

        # Auto-Replace as You Type Main Switch
        self.doReplace = NSwitch(self)
        self.doReplace.setChecked(CONFIG.doReplace)
        self.doReplace.toggled.connect(self._toggleAutoReplaceMain)
        self.mainForm.addRow(
            self.tr("Auto-replace text as you type"),
            self.doReplace,
            self.tr("Allow the editor to replace symbols as you type."),
        )

        # Auto-Replace Single Quotes
        self.doReplaceSQuote = NSwitch(self)
        self.doReplaceSQuote.setChecked(CONFIG.doReplaceSQuote)
        self.doReplaceSQuote.setEnabled(CONFIG.doReplace)
        self.mainForm.addRow(
            self.tr("Auto-replace single quotes"),
            self.doReplaceSQuote,
            self.tr("Try to guess which is an opening or a closing quote."),
        )

        # Auto-Replace Double Quotes
        self.doReplaceDQuote = NSwitch(self)
        self.doReplaceDQuote.setChecked(CONFIG.doReplaceDQuote)
        self.doReplaceDQuote.setEnabled(CONFIG.doReplace)
        self.mainForm.addRow(
            self.tr("Auto-replace double quotes"),
            self.doReplaceDQuote,
            self.tr("Try to guess which is an opening or a closing quote."),
        )

        # Auto-Replace Hyphens
        self.doReplaceDash = NSwitch(self)
        self.doReplaceDash.setChecked(CONFIG.doReplaceDash)
        self.doReplaceDash.setEnabled(CONFIG.doReplace)
        self.mainForm.addRow(
            self.tr("Auto-replace dashes"),
            self.doReplaceDash,
            self.tr("Double and triple hyphens become short and long dashes."),
        )

        # Auto-Replace Dots
        self.doReplaceDots = NSwitch(self)
        self.doReplaceDots.setChecked(CONFIG.doReplaceDots)
        self.doReplaceDots.setEnabled(CONFIG.doReplace)
        self.mainForm.addRow(
            self.tr("Auto-replace dots"),
            self.doReplaceDots,
            self.tr("Three consecutive dots become ellipsis."),
        )

        # Pad Before
        self.fmtPadBefore = QLineEdit(self)
        self.fmtPadBefore.setMaxLength(32)
        self.fmtPadBefore.setMinimumWidth(150)
        self.fmtPadBefore.setText(CONFIG.fmtPadBefore)
        self.mainForm.addRow(
            self.tr("Insert non-breaking space before"),
            self.fmtPadBefore,
            self.tr("Automatically add space before any of these symbols."),
            stretch=(2, 1),
        )

        # Pad After
        self.fmtPadAfter = QLineEdit(self)
        self.fmtPadAfter.setMaxLength(32)
        self.fmtPadAfter.setMinimumWidth(150)
        self.fmtPadAfter.setText(CONFIG.fmtPadAfter)
        self.mainForm.addRow(
            self.tr("Insert non-breaking space after"),
            self.fmtPadAfter,
            self.tr("Automatically add space after any of these symbols."),
            stretch=(2, 1),
        )

        # Use Thin Space
        self.fmtPadThin = NSwitch(self)
        self.fmtPadThin.setChecked(CONFIG.fmtPadThin)
        self.fmtPadThin.setEnabled(CONFIG.doReplace)
        self.mainForm.addRow(
            self.tr("Use thin space instead"),
            self.fmtPadThin,
            self.tr("Inserts a thin space instead of a regular space."),
        )

        # Quotation Style
        # ===============

        # Single Quote Style
        self.fmtSQuoteOpen = QLineEdit(self)
        self.fmtSQuoteOpen.setMaxLength(1)
        self.fmtSQuoteOpen.setReadOnly(True)
        self.fmtSQuoteOpen.setFixedWidth(boxFixed)
        self.fmtSQuoteOpen.setAlignment(QtAlignCenter)
        self.fmtSQuoteOpen.setText(CONFIG.fmtSQuoteOpen)
        self.btnSQuoteOpen = NIconButton(self, iSz, "quote:tool")
        self.btnSQuoteOpen.setToolTip(self.tr("Select Symbol"))
        self.btnSQuoteOpen.clicked.connect(self._changeSingleQuoteOpen)
        self.mainForm.addRow(
            self.tr("Single quote open style"),
            self.fmtSQuoteOpen,
            self.tr("The symbol to use for a leading single quote."),
            button=self.btnSQuoteOpen,
        )

        self.fmtSQuoteClose = QLineEdit(self)
        self.fmtSQuoteClose.setMaxLength(1)
        self.fmtSQuoteClose.setReadOnly(True)
        self.fmtSQuoteClose.setFixedWidth(boxFixed)
        self.fmtSQuoteClose.setAlignment(QtAlignCenter)
        self.fmtSQuoteClose.setText(CONFIG.fmtSQuoteClose)
        self.btnSQuoteClose = NIconButton(self, iSz, "quote:tool")
        self.btnSQuoteClose.setToolTip(self.tr("Select Symbol"))
        self.btnSQuoteClose.clicked.connect(self._changeSingleQuoteClose)
        self.mainForm.addRow(
            self.tr("Single quote close style"),
            self.fmtSQuoteClose,
            self.tr("The symbol to use for a trailing single quote."),
            button=self.btnSQuoteClose,
        )

        # Double Quote Style
        self.fmtDQuoteOpen = QLineEdit(self)
        self.fmtDQuoteOpen.setMaxLength(1)
        self.fmtDQuoteOpen.setReadOnly(True)
        self.fmtDQuoteOpen.setFixedWidth(boxFixed)
        self.fmtDQuoteOpen.setAlignment(QtAlignCenter)
        self.fmtDQuoteOpen.setText(CONFIG.fmtDQuoteOpen)
        self.btnDQuoteOpen = NIconButton(self, iSz, "quote:tool")
        self.btnDQuoteOpen.setToolTip(self.tr("Select Symbol"))
        self.btnDQuoteOpen.clicked.connect(self._changeDoubleQuoteOpen)
        self.mainForm.addRow(
            self.tr("Double quote open style"),
            self.fmtDQuoteOpen,
            self.tr("The symbol to use for a leading double quote."),
            button=self.btnDQuoteOpen,
        )

        self.fmtDQuoteClose = QLineEdit(self)
        self.fmtDQuoteClose.setMaxLength(1)
        self.fmtDQuoteClose.setReadOnly(True)
        self.fmtDQuoteClose.setFixedWidth(boxFixed)
        self.fmtDQuoteClose.setAlignment(QtAlignCenter)
        self.fmtDQuoteClose.setText(CONFIG.fmtDQuoteClose)
        self.btnDQuoteClose = NIconButton(self, iSz, "quote:tool")
        self.btnDQuoteClose.setToolTip(self.tr("Select Symbol"))
        self.btnDQuoteClose.clicked.connect(self._changeDoubleQuoteClose)
        self.mainForm.addRow(
            self.tr("Double quote close style"),
            self.fmtDQuoteClose,
            self.tr("The symbol to use for a trailing double quote."),
            button=self.btnDQuoteClose,
        )

        # 高级（原「特性」并入这里，Vim 只是其中一项）
        # ===========================================

        title = self.tr("高级")
        section += 1
        self.sidebar.addButton(title, section)
        self.mainForm.addGroupLabel(title, section)

        # Enable Vim Mode
        self.vimMode = NSwitch(self)
        self.vimMode.setChecked(CONFIG.vimMode)
        self.mainForm.addRow(
            self.tr("Enable Vim mode"),
            self.vimMode,
            self.tr("Switch the editor to use Vim editor commands."),
        )

        # Force Unix Line Endings
        self.forceUnixLineEndings = NSwitch(self)
        self.forceUnixLineEndings.setChecked(CONFIG.forceUnixLineEndings)
        self.mainForm.addRow(
            self.tr("Use Unix line endings for all project files"),
            self.forceUnixLineEndings,
        )

        # Force RTL Layout
        self.guiForceRTL = NSwitch(self)
        self.guiForceRTL.setChecked(CONFIG.guiForceRTL)
        self.mainForm.addRow(
            self.tr("Force right-to-left layout"),
            self.guiForceRTL,
            self.tr("If off, layout direction is determined by the display language."),
        )

        # Custom: configurable shortcuts, after the last Advanced option.
        self.focusShortcut = QKeySequenceEdit(QKeySequence(CONFIG.focusShortcut), self)
        self.mainForm.addRow(
            self.tr("聚焦模式"),
            self.focusShortcut,
            self.tr("单击后按下想要的组合键即可设置；清空表示不设置快捷键。"),
        )
        self.fullScreenShortcut = QKeySequenceEdit(QKeySequence(CONFIG.fullScreenShortcut), self)
        self.mainForm.addRow(
            self.tr("全屏模式"),
            self.fullScreenShortcut,
        )

        # Custom: open documents at the top on double-click
        self.openDocAtTop = NSwitch(self)
        self.openDocAtTop.setChecked(CONFIG.openDocAtTop)
        self.mainForm.addRow(
            self.tr("打开文档时定位到开头"),
            self.openDocAtTop,
            self.tr("开启后，双击打开文档时光标跳到第一行；关闭则恢复到上次编辑位置。"),
        )

        # Custom: WYSIWYG editor window
        # 这里不放开关。渲染态和原生编辑器的切换只走「工具」菜单 / F3，
        # 状态记在配置里，下次打开沿用，不需要另设一个总开关。

        # Custom: project tree column switches
        self.showActiveColumn = NSwitch(self)
        self.showActiveColumn.setChecked(CONFIG.showActiveColumn)
        self.mainForm.addRow(
            self.tr("显示“活动”列"),
            self.showActiveColumn,
            self.tr("关掉后树里不显示这列，右键也不再出现活动相关项。"),
        )

        self.showStatusColumn = NSwitch(self)
        self.showStatusColumn.setChecked(CONFIG.showStatusColumn)
        self.mainForm.addRow(
            self.tr("显示“状态”列"),
            self.showStatusColumn,
            self.tr("关掉后树里不显示这列，右键也不再出现状态相关项。"),
        )

        # Custom: which side the document viewer (and its panel) sits on
        self.viewPaneSide = NComboBox(self)
        self.viewPaneSide.addItem("左边", "left")
        self.viewPaneSide.addItem("右边", "right")
        self.viewPaneSide.setCurrentData(CONFIG.viewPaneSide, "left")
        self.mainForm.addRow(
            self.tr("设置文档查看器位置"),
            self.viewPaneSide,
            self.tr("查看器放左边还是右边，保存后生效。"),
        )

        # Custom: editor:viewer width ratio
        self.viewPaneRatio = NComboBox(self)
        for item in ("1:1", "2:1", "5:3", "3:1", "4:1"):
            self.viewPaneRatio.addItem(item, item)
        self.viewPaneRatio.setCurrentData(CONFIG.viewPaneRatio, "1:1")
        self.mainForm.addRow(
            self.tr("编辑器与查看器宽度比"),
            self.viewPaneRatio,
            self.tr("冒号前是编辑器，冒号后是查看器；拖过分隔条后以手动为准。"),
        )

        self.mainForm.finalise()
        self.sidebar.setSelected(1)

    ##
    #  Events
    ##

    def closeEvent(self, event: QCloseEvent) -> None:
        """Capture the close event and perform cleanup."""
        logger.debug("Close: GuiPreferences")
        self._saveWindowSize()
        event.accept()
        self.softDelete()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Overload keyPressEvent and only accept escape. The main
        purpose here is to prevent Enter/Return from closing the dialog
        as it is used for the search box.
        """
        if event.matches(QKeySequence.StandardKey.Cancel):
            self.close()
        event.ignore()

    ##
    #  Private Slots
    ##

    @pyqtSlot(int)
    def _sidebarClicked(self, section: int) -> None:
        """Process a user request to switch page."""
        self.mainForm.scrollToSection(section)

    @pyqtSlot()
    def _gotoSearch(self) -> None:
        """Go to the setting indicated by the search text."""
        self.mainForm.scrollToLabel(self.searchText.text().strip())

    @pyqtSlot()
    def _selectGuiFont(self) -> None:
        """Open the QFontDialog and set a font for the font style."""
        font, status = SHARED.getFont(self._guiFont, self.nativeFont.isChecked())
        if status:
            self.guiFont.setText(describeFont(font))
            self.guiFont.setCursorPosition(0)
            self._guiFont = font

    @pyqtSlot()
    def _selectTextFont(self) -> None:
        """Open the QFontDialog and set a font for the font style."""
        font, status = SHARED.getFont(self._textFont, self.nativeFont.isChecked())
        if status:
            self.textFont.setText(describeFont(font))
            self.textFont.setCursorPosition(0)
            self._textFont = font

    @pyqtSlot()
    def _backupFolder(self) -> None:
        """Open a dialog to select the backup folder."""
        if path := QFileDialog.getExistingDirectory(
            self,
            self.tr("Backup Directory"),
            str(self.backupPath) or "",
            options=QFileDialog.Option.ShowDirsOnly,
        ):
            self.backupPath = path
            self.mainForm.setHelpText("backupPath", self.tr("Path: {0}").format(path))

    @pyqtSlot(bool)
    def _toggledBackupOnClose(self, state: bool) -> None:
        """Toggle switch that depends on the backup on close switch."""
        self.askBeforeBackup.setEnabled(state)

    @pyqtSlot(QAction)
    def _insertDialogLineSymbol(self, action: QAction) -> None:
        """Insert a symbol in the dialogue line box."""
        current = self.dialogLine.text()
        values = processDialogSymbols(f"{current} {action.data()}")
        self.dialogLine.setText(" ".join(values))

    @pyqtSlot(bool)
    def _toggleAutoReplaceMain(self, state: bool) -> None:
        """Toggle switches controlled by the auto replace switch."""
        self.doReplaceSQuote.setEnabled(state)
        self.doReplaceDQuote.setEnabled(state)
        self.doReplaceDash.setEnabled(state)
        self.doReplaceDots.setEnabled(state)
        self.fmtPadThin.setEnabled(state)

    @pyqtSlot()
    def _changeSingleQuoteOpen(self) -> None:
        """Change single quote open style."""
        quote, status = GuiQuoteSelect.getQuote(self, current=self.fmtSQuoteOpen.text())
        if status:
            self.fmtSQuoteOpen.setText(quote)

    @pyqtSlot()
    def _changeSingleQuoteClose(self) -> None:
        """Change single quote close style."""
        quote, status = GuiQuoteSelect.getQuote(self, current=self.fmtSQuoteClose.text())
        if status:
            self.fmtSQuoteClose.setText(quote)

    @pyqtSlot()
    def _changeDoubleQuoteOpen(self) -> None:
        """Change double quote open style."""
        quote, status = GuiQuoteSelect.getQuote(self, current=self.fmtDQuoteOpen.text())
        if status:
            self.fmtDQuoteOpen.setText(quote)

    @pyqtSlot()
    def _changeDoubleQuoteClose(self) -> None:
        """Change double quote close style."""
        quote, status = GuiQuoteSelect.getQuote(self, current=self.fmtDQuoteClose.text())
        if status:
            self.fmtDQuoteClose.setText(quote)

    ##
    #  Internal Functions
    ##

    def _saveWindowSize(self) -> None:
        """Save the dialog window size."""
        CONFIG.setPreferencesWinSize(self.geometry())

    @staticmethod
    def _shortcutText(edit: QKeySequenceEdit) -> str:
        """Return a single portable key sequence from the editor."""
        return edit.keySequence().toString().split(", ")[0]

    def _shortcutConflict(self, focus: str, full: str) -> str:
        """Return the first key that collides with another menu action."""
        menu = SHARED.mainGui.mainMenu
        existing = {
            action.shortcut().toString()
            for action in SHARED.mainGui.findChildren(QAction)
            if action not in (menu.aFocusMode, menu.aFullScreen)
            and action.shortcut().toString()
        }
        for key in (focus, full):
            if key and key in existing:
                return key
        return ""

    @pyqtSlot()
    def _themeColourPicked(self) -> None:
        """Custom: switch the mode when picking a colour theme that is not shown.

        When the mode is auto and the system is light, changing the dark colour
        theme would be saved without any visible effect, which looks like a
        broken setting. The View > Theme menu already switches the mode when a
        colour theme is picked, so both entries now behave the same way.
        """
        mode = self.themeMode.currentData()
        if mode == nwTheme.DARK:
            willShowDark = True
        elif mode == nwTheme.LIGHT:
            willShowDark = False
        else:
            willShowDark = SHARED.theme.isDesktopDarkMode()

        if self.sender() is self.darkTheme:
            if not willShowDark:
                self.themeMode.setCurrentData(nwTheme.DARK, nwTheme.DARK)
        elif willShowDark:
            self.themeMode.setCurrentData(nwTheme.LIGHT, nwTheme.LIGHT)

    @pyqtSlot()
    def _updateThemeModeState(self) -> None:
        """Custom: grey out the colour theme row the current mode ignores."""
        mode = self.themeMode.currentData()
        self._setThemeRowActive(
            self.lightTheme,
            self.tr("浅色配色"),
            self._helpLightTheme,
            mode != nwTheme.DARK,
        )
        self._setThemeRowActive(
            self.darkTheme,
            self.tr("深色配色"),
            self._helpDarkTheme,
            mode != nwTheme.LIGHT,
        )

    def _setThemeRowActive(self, widget: QWidget, title: str, helpText: str, active: bool) -> None:
        """Custom: enable or grey out one colour theme row."""
        widget.setEnabled(active)
        for label in self.mainForm.findChildren(QLabel):
            if label.text() == title:
                label.setEnabled(active)
        helpCol = QColor(SHARED.theme.helpText)
        if not active:
            helpCol = helpCol.lighter(170)
        for label in self.mainForm.findChildren(NColorLabel):
            if label.text() == helpText:
                label.setTextColors(color=helpCol)

    def _doSave(self) -> None:
        """Save the values set in the form."""
        # Custom: validate configurable shortcuts before touching CONFIG
        focus = self._shortcutText(self.focusShortcut)
        full = self._shortcutText(self.fullScreenShortcut)
        if focus and focus == full:
            SHARED.error(self.tr("聚焦模式与全屏模式不能使用相同的快捷键。"))
            return
        if conflict := self._shortcutConflict(focus, full):
            SHARED.error(self.tr("快捷键 {0} 已被其它功能占用，请换一个。").format(conflict))
            return

        updateTheme = False
        needsRestart = False
        updateSyntax = False
        updateSpelling = False
        updateVimMode = False
        refreshTree = False
        initEditor = False
        initViewer = False
        initViewport = False

        # Appearance
        guiLocale = self.guiLocale.currentData()
        themeMode = self.themeMode.currentData()
        lightTheme = self.lightTheme.currentData()
        darkTheme = self.darkTheme.currentData()
        iconTheme = self.iconTheme.currentData()
        guiForceRTL = self.guiForceRTL.isChecked()
        hideVScroll = self.hideVScroll.isChecked()
        hideHScroll = self.hideHScroll.isChecked()
        useCharCount = self.useCharCount.isChecked()

        updateTheme |= CONFIG.themeMode != themeMode
        updateTheme |= CONFIG.lightTheme != lightTheme
        updateTheme |= CONFIG.darkTheme != darkTheme
        updateTheme |= CONFIG.iconTheme != iconTheme
        needsRestart |= CONFIG.guiLocale != guiLocale
        needsRestart |= CONFIG.guiFont != self._guiFont
        needsRestart |= CONFIG.guiForceRTL != guiForceRTL
        refreshTree |= CONFIG.useCharCount != useCharCount
        updateSyntax |= CONFIG.lightTheme != lightTheme
        updateSyntax |= CONFIG.darkTheme != darkTheme
        # Custom: switching the mode also switches which of the two colour
        # themes is in use, so the editor's syntax colours must be rebuilt too.
        # Without this the GUI chrome follows the new mode while the document
        # area keeps the old background, ending up light around a dark page.
        updateSyntax |= CONFIG.themeMode != themeMode
        initViewport |= CONFIG.hideVScroll != hideVScroll
        initViewport |= CONFIG.hideHScroll != hideHScroll

        CONFIG.guiLocale = guiLocale
        CONFIG.guiForceRTL = guiForceRTL
        CONFIG.themeMode = themeMode
        CONFIG.lightTheme = lightTheme
        CONFIG.darkTheme = darkTheme
        CONFIG.iconTheme = iconTheme
        CONFIG.hideVScroll = hideVScroll
        CONFIG.hideHScroll = hideHScroll
        CONFIG.nativeFont = self.nativeFont.isChecked()
        CONFIG.incNotesWCount = self.incNotesWCount.isChecked()
        CONFIG.setGuiFont(self._guiFont)
        CONFIG.setPrimaryCount(useCharCount)

        # Document Style
        textFont = self._textFont

        initEditor |= CONFIG.textFont != textFont
        initViewer |= CONFIG.textFont != textFont

        CONFIG.showFullPath = self.showFullPath.isChecked()
        CONFIG.hideFocusFooter = self.hideFocusFooter.isChecked()
        CONFIG.cleanFocusHeader = self.cleanFocusHeader.isChecked()
        CONFIG.goalInFocusMode = self.goalInFocusMode.isChecked()
        CONFIG.setTextFont(textFont)

        # Project View
        iconColTree = self.iconColTree.currentData()
        iconColDocs = self.iconColDocs.isChecked()
        emphLabels = self.emphLabels.isChecked()

        updateTheme |= CONFIG.iconColTree != iconColTree
        updateTheme |= CONFIG.iconColDocs != iconColDocs
        refreshTree |= CONFIG.emphLabels != emphLabels

        CONFIG.iconColTree = iconColTree
        CONFIG.iconColDocs = iconColDocs
        CONFIG.emphLabels = emphLabels

        # Behaviour
        CONFIG.autoSaveDoc = self.autoSaveDoc.value()
        CONFIG.autoSaveProj = self.autoSaveProj.value()
        CONFIG.askBeforeExit = self.askBeforeExit.isChecked()
        CONFIG.moveMainWin = self.moveMainWin.isChecked()
        CONFIG.autoOpenLastProject = self.autoOpenLastProject.isChecked()

        # Project Backup
        CONFIG.setBackupPath(self.backupPath)
        CONFIG.backupInterval = self.backupInterval.currentData()
        CONFIG.backupOnClose = self.backupOnClose.isChecked()
        CONFIG.askBeforeBackup = self.askBeforeBackup.isChecked()

        # Session Timer
        CONFIG.stopWhenIdle = self.stopWhenIdle.isChecked()
        CONFIG.userIdleTime = round(self.userIdleTime.value() * 60)

        # Text Flow
        textWidth = self.textWidth.value()
        focusWidth = self.focusWidth.value()
        doJustify = self.doJustify.isChecked()
        textMargin = self.textMargin.value()
        tabSize = self.tabSize.value()
        lineHeight = self.lineHeight.value()

        initEditor |= CONFIG.doJustify != doJustify
        initEditor |= CONFIG.tabSize != tabSize
        initEditor |= CONFIG.lineHeight != lineHeight
        initViewer |= CONFIG.doJustify != doJustify
        initViewer |= CONFIG.tabSize != tabSize
        initViewer |= CONFIG.lineHeight != lineHeight
        initViewport |= CONFIG.textWidth != textWidth
        initViewport |= CONFIG.focusWidth != focusWidth
        initViewport |= CONFIG.textMargin != textMargin

        CONFIG.textWidth = textWidth
        CONFIG.focusWidth = focusWidth
        CONFIG.doJustify = doJustify
        CONFIG.textMargin = textMargin
        CONFIG.tabSize = tabSize
        CONFIG.lineHeight = lineHeight

        # Text Editing
        cursorWidth = self.cursorWidth.value()
        scaleHeadings = self.scaleHeadings.isChecked()
        singleStarBold = self.singleStarBold.isChecked()
        lineHighlight = self.lineHighlight.isChecked()

        updateSyntax |= CONFIG.scaleHeadings != scaleHeadings
        updateSyntax |= CONFIG.singleStarBold != singleStarBold
        updateSyntax |= CONFIG.lineHighlight != lineHighlight
        initEditor |= CONFIG.cursorWidth != cursorWidth

        CONFIG.autoSelect = self.autoSelect.isChecked()
        CONFIG.cursorWidth = cursorWidth
        CONFIG.scaleHeadings = scaleHeadings
        CONFIG.singleStarBold = singleStarBold
        CONFIG.lineHighlight = lineHighlight

        # Editor Scrolling
        scrollPastEnd = self.scrollPastEnd.isChecked()

        initViewport |= CONFIG.scrollPastEnd != scrollPastEnd

        CONFIG.autoScroll = self.autoScroll.isChecked()  # Read on every keyPressEvent
        CONFIG.autoScrollPos = self.autoScrollPos.value()  # Read on every keyPressEvent
        CONFIG.scrollPastEnd = scrollPastEnd

        # Text Highlighting
        dialogueStyle = self.dialogStyle.currentData()
        allowOpenDialog = self.allowOpenDialog.isChecked()
        dialogueLine = processDialogSymbols(self.dialogLine.text())
        narratorBreak = self.narratorBreak.currentData()
        narratorDialog = self.narratorDialog.currentData()
        altDialogOpen = compact(self.altDialogOpen.text())
        altDialogClose = compact(self.altDialogClose.text())
        highlightEmph = self.highlightEmph.isChecked()
        dottedModCodes = self.dottedModCodes.isChecked()
        showMultiSpaces = self.showMultiSpaces.isChecked()

        updateSyntax |= CONFIG.dialogStyle != dialogueStyle
        updateSyntax |= CONFIG.allowOpenDialog != allowOpenDialog
        updateSyntax |= CONFIG.dialogLine != dialogueLine
        updateSyntax |= CONFIG.narratorBreak != narratorBreak
        updateSyntax |= CONFIG.narratorDialog != narratorDialog
        updateSyntax |= CONFIG.altDialogOpen != altDialogOpen
        updateSyntax |= CONFIG.altDialogClose != altDialogClose
        updateSyntax |= CONFIG.highlightEmph != highlightEmph
        updateSyntax |= CONFIG.dottedModCodes != dottedModCodes
        initEditor |= CONFIG.showMultiSpaces != showMultiSpaces

        CONFIG.dialogStyle = dialogueStyle
        CONFIG.allowOpenDialog = allowOpenDialog
        CONFIG.dialogLine = dialogueLine
        CONFIG.narratorBreak = narratorBreak
        CONFIG.narratorDialog = narratorDialog
        CONFIG.altDialogOpen = altDialogOpen
        CONFIG.altDialogClose = altDialogClose
        CONFIG.highlightEmph = highlightEmph
        CONFIG.dottedModCodes = dottedModCodes
        CONFIG.showMultiSpaces = showMultiSpaces

        # Text Automation
        CONFIG.doReplace = self.doReplace.isChecked()
        CONFIG.doReplaceSQuote = self.doReplaceSQuote.isChecked()
        CONFIG.doReplaceDQuote = self.doReplaceDQuote.isChecked()
        CONFIG.doReplaceDash = self.doReplaceDash.isChecked()
        CONFIG.doReplaceDots = self.doReplaceDots.isChecked()
        CONFIG.fmtPadBefore = uniqueCompact(self.fmtPadBefore.text())
        CONFIG.fmtPadAfter = uniqueCompact(self.fmtPadAfter.text())
        CONFIG.fmtPadThin = self.fmtPadThin.isChecked()

        # Quotation Style
        CONFIG.fmtSQuoteOpen = self.fmtSQuoteOpen.text()
        CONFIG.fmtSQuoteClose = self.fmtSQuoteClose.text()
        CONFIG.fmtDQuoteOpen = self.fmtDQuoteOpen.text()
        CONFIG.fmtDQuoteClose = self.fmtDQuoteClose.text()

        # Features
        vimMode = self.vimMode.isChecked()
        if vimMode and not CONFIG.vimMode:
            vimMode = SHARED.question([
                self.tr("Are you sure you want to enable Vim mode?"),
                self.tr("This changes how the editor accepts input."),
            ])
        self.vimMode.setChecked(vimMode)

        updateVimMode |= CONFIG.vimMode != vimMode

        CONFIG.vimMode = vimMode

        # Advanced
        CONFIG.forceUnixLineEndings = self.forceUnixLineEndings.isChecked()
        CONFIG.focusShortcut = focus
        CONFIG.fullScreenShortcut = full
        CONFIG.openDocAtTop = self.openDocAtTop.isChecked()
        # 渲染态开关不在这里读写：它只由「工具」菜单 / F3 切换后记录
        CONFIG.viewPaneSide = self.viewPaneSide.currentData() or "left"
        CONFIG.viewPaneRatio = self.viewPaneRatio.currentData() or "1:1"

        # Custom: project tree columns
        showActiveCol = self.showActiveColumn.isChecked()
        showStatusCol = self.showStatusColumn.isChecked()
        refreshTree |= CONFIG.showActiveColumn != showActiveCol
        refreshTree |= CONFIG.showStatusColumn != showStatusCol
        CONFIG.showActiveColumn = showActiveCol
        CONFIG.showStatusColumn = showStatusCol

        # Finalise
        CONFIG.saveConfig()
        self.newPreferencesReady.emit(
            GuiNeedsUpdate(
                restart=needsRestart,
                tree=refreshTree,
                theme=updateTheme,
                syntax=updateSyntax,
                spelling=updateSpelling,
                vim=updateVimMode,
                editor=initEditor,
                viewer=initViewer,
                viewport=initViewport,
            )
        )

        self.close()
