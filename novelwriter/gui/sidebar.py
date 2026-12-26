"""
novelWriter - GUI Main Window Side Bar
======================================

This file is a part of novelWriter.

Copyright (C) 2022 Veronica Berglyd Olsen and novelWriter contributors.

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

from PyQt6.QtCore import QEvent, QPoint, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QApplication, QMenu, QVBoxLayout, QWidget

from novelwriter import CONFIG, SHARED
from novelwriter.common import qtWeakLambda
from novelwriter.constants import nwLabels, trConst
from novelwriter.enum import nwTheme, nwView
from novelwriter.extensions.eventfilters import StatusTipFilter
from novelwriter.extensions.modified import NFlatIconButton

if TYPE_CHECKING:
    from novelwriter.guimain import GuiMain

logger = logging.getLogger(__name__)


class GuiSideBar(QWidget):
    """GUI: Main Window SideBar."""

    requestViewChange = pyqtSignal(nwView, bool)

    def __init__(self, mainGui: GuiMain) -> None:
        super().__init__(parent=mainGui)

        logger.debug("Create: GuiSideBar")

        self.mainGui = mainGui

        iSz = SHARED.theme.sidebarIconSize

        self.setContentsMargins(0, 0, 0, 0)
        self.installEventFilter(StatusTipFilter(self.mainGui))

        # Buttons
        self.tbProject = NFlatIconButton(self, iSz, "sb_project:sidebar", 0.25)
        self.tbProject.setToolTip(self.tr("Project Tree View"), "Ctrl+T")
        self.tbProject.clicked.connect(qtWeakLambda(self._emitViewChange, nwView.PROJECT))

        self.tbNovel = NFlatIconButton(self, iSz, "sb_novel:sidebar", 0.25)
        self.tbNovel.setToolTip(self.tr("Novel Tree View"), "Ctrl+T")
        self.tbNovel.clicked.connect(qtWeakLambda(self._emitViewChange, nwView.NOVEL))

        self.tbSearch = NFlatIconButton(self, iSz, "sb_search:sidebar", 0.25)
        self.tbSearch.setToolTip(self.tr("Project Search"), "Ctrl+Shift+F")
        self.tbSearch.clicked.connect(qtWeakLambda(self._emitViewChange, nwView.SEARCH))

        self.tbStory = NFlatIconButton(self, iSz, "sb_story:sidebar", 0.25)
        self.tbStory.setToolTip(self.tr("Story View"), "Ctrl+Shift+T")
        self.tbStory.clicked.connect(qtWeakLambda(self._emitViewChange, nwView.STORY))

        self.tbTheme = NFlatIconButton(self, iSz, "", 0.25)
        self.tbTheme.setToolTip(self.tr("Switch Colour Theme"))
        self.tbTheme.clicked.connect(self._cycleColorTheme)

        # Custom: the same two light/dark theme lists on right-click.
        # A menu is not attached with setMenu() so the single-click
        # light/dark toggle and Shift+click system theme stay intact.
        self.mTheme = QMenu(self.tbTheme)
        menuLight = self.mTheme.addMenu(self.tr("浅色主题"))
        menuDark = self.mTheme.addMenu(self.tr("深色主题"))
        for action in self.mainGui.mainMenu.mLightThemes.actions():
            menuLight.addAction(action)
        for action in self.mainGui.mainMenu.mDarkThemes.actions():
            menuDark.addAction(action)
        self.tbTheme.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tbTheme.customContextMenuRequested.connect(self._showThemeMenu)

        self.tbStats = NFlatIconButton(self, iSz, "sb_stats:sidebar", 0.25)
        self.tbStats.setToolTip(self.tr("Writing Statistics"), "F6")
        self.tbStats.clicked.connect(self.mainGui.showWritingStatsDialog)

        self.tbBuild = NFlatIconButton(self, iSz, "sb_build:sidebar", 0.25)
        self.tbBuild.setToolTip(self.tr("Manuscript Build"), "F5")
        self.tbBuild.clicked.connect(self.mainGui.showBuildManuscriptDialog)

        # Settings Menu
        self.tbSettings = NFlatIconButton(self, iSz, "settings:sidebar", 0.25)
        self.tbSettings.setToolTip(self.tr("Settings"))

        self.mSettings = _PopRightMenu(self.tbSettings)
        self.mSettings.addAction(self.mainGui.mainMenu.aProjectSettings)
        self.mSettings.addSeparator()
        self.mSettings.addAction(self.mainGui.mainMenu.aPreferences)

        self.tbSettings.setMenu(self.mSettings)

        # Assemble
        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.tbProject)
        self.outerBox.addWidget(self.tbNovel)
        self.outerBox.addWidget(self.tbSearch)
        self.outerBox.addWidget(self.tbStory)
        self.outerBox.addWidget(self.tbBuild)
        self.outerBox.addStretch(1)
        self.outerBox.addWidget(self.tbStats)
        self.outerBox.addWidget(self.tbTheme)
        self.outerBox.addWidget(self.tbSettings)
        self.outerBox.setContentsMargins(0, 0, 0, 0)
        self.outerBox.setSpacing(6)

        self.setLayout(self.outerBox)
        self.updateTheme(init=True)

        logger.debug("Ready: GuiSideBar")

    def updateTheme(self, *, init: bool = False) -> None:
        """Initialise GUI elements that depend on specific settings."""
        logger.debug("Theme Update: GuiSideBar")

        if not init:
            self.tbProject.refreshTheme()
            self.tbNovel.refreshTheme()
            self.tbSearch.refreshTheme()
            self.tbStory.refreshTheme()
            self.tbBuild.refreshTheme()
            self.tbStats.refreshTheme()
            self.tbTheme.refreshTheme()
            self.tbSettings.refreshTheme()

        self._setThemeModeIcon()

    ##
    #  Private Slots
    ##

    @pyqtSlot()
    def _cycleColorTheme(self) -> None:
        """Toggle light/dark in a single click.

        The stock implementation cycles AUTO -> LIGHT -> DARK -> AUTO, so on a
        light desktop the first click (AUTO -> LIGHT) has no visible effect.
        Shift+click restores the System Theme (AUTO) mode.
        """
        if QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier:
            CONFIG.themeMode = nwTheme.AUTO
        else:
            CONFIG.themeMode = (
                nwTheme.LIGHT if SHARED.theme.isDarkTheme else nwTheme.DARK
            )
        self.mainGui.checkThemeUpdate()
        self._setThemeModeIcon()

    @pyqtSlot(nwView)
    def _emitViewChange(self, view: nwView) -> None:
        """Forward a view change request."""
        self.requestViewChange.emit(view, True)

    @pyqtSlot(QPoint)
    def _showThemeMenu(self, pos: QPoint) -> None:
        """Custom: show the explicit light/dark theme choices."""
        self.mTheme.exec(self.tbTheme.mapToGlobal(pos))

    ##
    #  Internal Functions
    ##

    def refreshThemeMode(self) -> None:
        """Custom: refresh the theme button after an external mode change."""
        self._setThemeModeIcon()

    def _setThemeModeIcon(self) -> None:
        """Set the theme button icon."""
        self.tbTheme.setThemeIcon(nwLabels.THEME_MODE_ICON[CONFIG.themeMode])
        self.tbTheme.setToolTip(
            f"{trConst(nwLabels.THEME_MODE_LABEL[CONFIG.themeMode])}"
            "　|　单击切换明暗，Shift+单击恢复系统主题，右键可选浅色／深色主题"
        )


class _PopRightMenu(QMenu):
    def event(self, event: QEvent) -> bool:
        """Overload the show event and move the menu popup location."""
        if event.type() == QEvent.Type.Show and isinstance(parent := self.parent(), QWidget):
            xPos = -self.width() if parent.isRightToLeft() else parent.width()
            offset = QPoint(xPos, parent.height() - self.height())
            self.move(parent.mapToGlobal(offset))
        return super().event(event)
