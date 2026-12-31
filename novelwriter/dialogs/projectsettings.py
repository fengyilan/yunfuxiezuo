"""
novelWriter - GUI Project Settings
==================================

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

import csv
import logging

from datetime import date
from pathlib import Path

from PyQt6.QtCore import QCoreApplication, QPointF, QSize, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import (
    QAction,
    QCloseEvent,
    QColor,
    QIcon,
    QPainter,
    QPaintEvent,
    QPalette,
    QPen,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QColorDialog,
    QDateEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from novelwriter import CONFIG, SHARED
from novelwriter.common import formatFileFilter, qtAddAction, qtLambda, simplified
from novelwriter.constants import nwLabels, trConst, trUnit
from novelwriter.core.status import CUSTOM_COL, ItemStatus, StatusEntry
from novelwriter.enum import nwItemClass, nwStandardButton, nwStatusShape, nwStdUnit, nwToolButton
from novelwriter.extensions.configlayout import NColorLabel, NFixedPage, NScrollableForm
from novelwriter.extensions.modified import (
    NComboBox,
    NDialog,
    NFlatIconButton,
    NIconButton,
    NSpinBox,
)
from novelwriter.extensions.pagedsidebar import NPagedSideBar
from novelwriter.extensions.switch import NSwitch
from novelwriter.gui.theme import TOOL_BUTTONS
from novelwriter.types import QtSizeMinimum, QtSizeMinimumExpanding, QtUserRole

logger = logging.getLogger(__name__)


class _PanelButton(NFlatIconButton):
    """Custom: 列表旁边那排图标小键。

    NFlatIconButton 的 paintEvent 只画图标，QSS 的边框根本画不上去；这里在
    super() 之后补一圈 1px 发丝框（墨色 0.20、圆角 6），跟设置页其它小键
    一个口径。只在这一窗用，不动 app 级组件。
    """

    def paintEvent(self, event: QPaintEvent | None) -> None:
        super().paintEvent(event)
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        pen = QPen(QColor(ink.red(), ink.green(), ink.blue(), 51))
        pen.setWidth(1)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 6, 6)


def _flatButton(kind: nwToolButton, parent: QWidget) -> _PanelButton:
    """Custom: 跟 SHARED.theme.getFlatButton 同一套图标与提示，只是换成带框的。"""
    toolTip, icon = TOOL_BUTTONS.get(kind, ("", ""))
    button = _PanelButton(parent, SHARED.theme.baseIconSize, icon)
    button.setToolTip(QCoreApplication.translate("Button", toolTip))
    return button


class _SkinCombo(NComboBox):
    """Custom: 本窗的下拉框。

    QSS 里给 `QComboBox::drop-down` 定了宽度之后，系统自带的那个箭头就不再
    画了，深色下看着就是个输入框（131 §3-1）。这里只补一支主题色 chevron：
    墨色 0.62、两笔 1.4，落在 drop-down 那 22 宽的中间，不用系统像素图。
    """

    def paintEvent(self, event: QPaintEvent | None) -> None:
        super().paintEvent(event)
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        pen = QPen(QColor(ink.red(), ink.green(), ink.blue(), 158))
        pen.setWidthF(1.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        cx = self.width() - 11.0
        cy = self.height() / 2.0
        painter.drawPolyline(
            QPolygonF([
                QPointF(cx - 3.6, cy - 1.8),
                QPointF(cx, cy + 2.0),
                QPointF(cx + 3.6, cy - 1.8),
            ])
        )
        painter.end()


class GuiProjectSettings(NDialog):
    """GUI: Project Settings DIalog."""

    PAGE_SETTINGS = 0
    PAGE_GOALS = 1
    PAGE_STATUS = 2
    PAGE_IMPORT = 3
    PAGE_REPLACE = 4

    newProjectSettingsReady = pyqtSignal()

    def __init__(self, parent: QWidget, gotoPage: int = PAGE_SETTINGS) -> None:
        super().__init__(parent=parent)

        logger.debug("Create: GuiProjectSettings")
        self.setObjectName("GuiProjectSettings")
        self.setWindowTitle(self.tr("Project Settings"))

        options = SHARED.project.options
        # Custom: 最小宽度提到 700。标题撤掉后横向才显出来：侧栏 104 + 间隔 18 +
        # 版心 16 已占 138，650 只剩 512，比字段行的 560 窄，右列输入框会被切
        # 在窗口边上（老工程存着 650 的宽度，所以下限必须卡住，不能只改默认值）。
        self.setMinimumSize(700, 470)
        self.resize(
            options.getInt("GuiProjectSettings", "winWidth", 700),
            options.getInt("GuiProjectSettings", "winHeight", 500),
        )

        # Title
        # Custom: 标题只留窗口标题栏一处。内容区原来又顶一行大字「小说设置」，
        # 跟标题栏重复；这里保留对象只给无障碍名用，不再进布局、不再显示。
        self.titleLabel = NColorLabel(
            self.tr("Project Settings"),
            self,
            color=SHARED.theme.helpText,
            scale=NColorLabel.HEADER_SCALE,
            indent=4,
        )
        self.titleLabel.setVisible(False)

        # SideBar
        # Custom: 跟设置页同一套 —— 扁平样式、无箭头，行高与配色由 applySpecStyles
        # 按 115 号规格重设；栏自身透明，底色由外裹的 #ProjRail 统一刷。
        self.sidebar = NPagedSideBar(self, rowScale=2.6, flat=True, labelScale=1.5)
        self.sidebar.setLabelColor(SHARED.theme.helpText)
        self.sidebar.setAccessibleName(self.titleLabel.text())
        self.sidebar.addButton(self.tr("Settings"), self.PAGE_SETTINGS)
        self.sidebar.addButton(self.tr("Goals"), self.PAGE_GOALS)
        self.sidebar.addButton(self.tr("Status"), self.PAGE_STATUS)
        self.sidebar.addButton(self.tr("Importance"), self.PAGE_IMPORT)
        self.sidebar.addButton(self.tr("Auto-Replace"), self.PAGE_REPLACE)
        self.sidebar.buttonClicked.connect(self._sidebarClicked)
        self.sidebar.setAutoFillBackground(False)
        self.sidebar.setStyleSheet("QToolBar { background: transparent; border: none; }")

        # Custom: 侧栏底色比正文低一档（跟设置页 106 那个量一致），外裹一层容器
        # 把整列刷满，否则色块只在栏高范围内，下面露一条底色。
        self.railBox = QWidget(self)
        self.railBox.setObjectName("ProjRail")
        self.railBox.setFixedWidth(104)
        railLayout = QVBoxLayout(self.railBox)
        railLayout.setContentsMargins(0, 8, 0, 8)
        railLayout.setSpacing(0)
        railLayout.addWidget(self.sidebar)

        # Buttons
        self.btnSave = SHARED.theme.getStandardButton(nwStandardButton.SAVE, self)
        self.btnSave.setObjectName("ProjSave")
        self.btnSave.clicked.connect(self._doSave)

        self.btnCancel = SHARED.theme.getStandardButton(nwStandardButton.CANCEL, self)
        self.btnCancel.setObjectName("ProjCancel")
        self.btnCancel.clicked.connect(self.closeDialog)

        # Custom: 键序按规范固定「取消在左、主键在右」（NFontDialog 与关于框都这么排）。
        # 原来用 QDialogButtonBox，Windows 上会把 Accept 排到左边，顺序正好反了。
        self.btnRow = QHBoxLayout()
        self.btnRow.setContentsMargins(0, 0, 16, 14)
        self.btnRow.setSpacing(10)
        self.btnRow.addStretch(1)
        self.btnRow.addWidget(self.btnCancel)
        self.btnRow.addWidget(self.btnSave)

        # Content
        SHARED.project.countStatus()

        self.settingsPage = _SettingsPage(self)
        self.goalsPage = _GoalsPage(self)
        self.statusPage = _StatusPage(self, True)
        self.importPage = _StatusPage(self, False)
        self.replacePage = _ReplacePage(self)

        # Custom: 表单页跟设置页同一套 —— 卡片模式（组内一张无边框卡片）、
        # 不画外框，只留字段自己的发丝线；边距从版心算，不给页面再套一层框。
        for page in (self.settingsPage, self.goalsPage):
            page.setFrameShape(QFrame.Shape.NoFrame)
            page.setCardMode(True)
            page.setFormMargins(0, 0, 0, 0)
        self.settingsPage.setFormMargins(16, 18, 16, 12)
        self.goalsPage.setFormMargins(16, 18, 16, 12)

        # Custom: 固定页（状态/重要性/自动替换）原来各画一圈 StyledPanel 边框，
        # 跟设置页一张卡片的观感不是一家，一并去掉外框，只靠内边距分块。
        for page in (self.statusPage, self.importPage, self.replacePage):
            page.setFrameShape(QFrame.Shape.NoFrame)
            if page.layout() is not None:
                page.layout().setContentsMargins(16, 18, 8, 12)

        self.mainStack = QStackedWidget(self)
        self.mainStack.addWidget(self.settingsPage)
        self.mainStack.addWidget(self.goalsPage)
        self.mainStack.addWidget(self.statusPage)
        self.mainStack.addWidget(self.importPage)
        self.mainStack.addWidget(self.replacePage)

        # Assemble
        # Custom: 侧栏整列刷到底（跟设置页一样，底色一通到窗口下沿），所以把
        # 保存/取消那一排收进右侧内容区，而不是压在整个外框的最下面。
        self.rightBox = QVBoxLayout()
        self.rightBox.addWidget(self.mainStack, 1)
        self.rightBox.addLayout(self.btnRow)
        self.rightBox.setContentsMargins(0, 0, 0, 0)
        self.rightBox.setSpacing(6)

        self.mainBox = QHBoxLayout()
        self.mainBox.addWidget(self.railBox)
        self.mainBox.addLayout(self.rightBox, 1)
        self.mainBox.setContentsMargins(0, 0, 0, 0)
        self.mainBox.setSpacing(18)

        self.setLayout(self.mainBox)
        self.setSizeGripEnabled(True)

        # Jump to Specified Page
        self.sidebar.setSelected(gotoPage)
        self._sidebarClicked(gotoPage)

        self._applySkin()

        logger.debug("Ready: GuiProjectSettings")

    def __del__(self) -> None:  # pragma: no cover
        """Class destructor."""
        logger.debug("Delete: GuiProjectSettings")

    ##
    #  Internal
    ##

    def _applySkin(self) -> None:
        """Custom: 这一窗原来整页是系统原生样子（侧栏选中是系统高亮蓝、表头
        灰底格里线、控件无框、按钮方角）。改成跟设置页（preferences）同一套：
        颜色一律从主题 base/default 派生，前景只走墨色透明度梯子，一个十六进
        制色都不写死，换主题跟着走。
        """
        text = QColor(SHARED.theme.getBaseColor("default"))
        # Custom: 整窗一个底。这一窗是 NDialog，窗口底由它自己按主题窗口色刷，
        # QSS 盖不住；再让 stack 用编辑器底色刷就会在按钮行上沿露一道接缝。
        # 所以底板直接取当前 palette 的 Window，侧栏只在这块底上再压一档。
        base = self.palette().color(QPalette.ColorRole.Window)
        rail = QColor(base).darker(107)
        r, g, b = text.red(), text.green(), text.blue()
        bright = text.name(QColor.NameFormat.HexRgb)

        self.setStyleSheet(
            "QDialog#GuiProjectSettings { background: %(base)s; }\n"
            "QWidget#ProjRail { background: %(rail)s; }\n"
            "QStackedWidget { background: transparent; }\n"
            "QTreeWidget { background: %(base)s;"
            " border: 1px solid rgba(%(r)d,%(g)d,%(b)d,0.10);"
            " border-radius: 6px; outline: none; }\n"
            "QTreeWidget::item { min-height: 26px; padding-left: 6px; }\n"
            "QTreeWidget::item:hover { background: rgba(%(r)d,%(g)d,%(b)d,0.05); }\n"
            "QTreeWidget::item:selected { background: rgba(%(r)d,%(g)d,%(b)d,0.10);"
            " color: %(bright)s; }\n"
            "QHeaderView::section { background: transparent; border: none;"
            " border-bottom: 1px solid rgba(%(r)d,%(g)d,%(b)d,0.12);"
            " color: rgba(%(r)d,%(g)d,%(b)d,0.52); padding: 5px 6px; font-size: 12px; }\n"
            "QLineEdit, QComboBox, QDateEdit, QSpinBox, QAbstractSpinBox {"
            " background: rgba(%(r)d,%(g)d,%(b)d,0.02);"
            " border: 1px solid rgba(%(r)d,%(g)d,%(b)d,0.16); border-radius: 6px;"
            " padding: 0 8px; min-height: 28px; color: %(bright)s; }\n"
            "QLineEdit:hover, QComboBox:hover, QDateEdit:hover, QSpinBox:hover {"
            " border-color: rgba(%(r)d,%(g)d,%(b)d,0.24); }\n"
            "QLineEdit:focus, QComboBox:focus, QDateEdit:focus {"
            " border-color: rgba(%(r)d,%(g)d,%(b)d,0.36); }\n"
            "QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled,"
            " QSpinBox:disabled { color: rgba(%(r)d,%(g)d,%(b)d,0.40); }\n"
            "QComboBox::drop-down { border: none; width: 22px; }\n"
            "QComboBox QAbstractItemView { background: %(base)s;"
            " border: 1px solid rgba(%(r)d,%(g)d,%(b)d,0.16);"
            " selection-background-color: rgba(%(r)d,%(g)d,%(b)d,0.10);"
            " selection-color: %(bright)s; }\n"
            "QToolButton { border: 1px solid rgba(%(r)d,%(g)d,%(b)d,0.20);"
            " border-radius: 6px; background: transparent; padding: 0; }\n"
            "QToolButton:hover { background: rgba(%(r)d,%(g)d,%(b)d,0.07); }\n"
            "QToolButton:pressed { background: rgba(%(r)d,%(g)d,%(b)d,0.12); }\n"
            "QToolButton:disabled { border-color: rgba(%(r)d,%(g)d,%(b)d,0.10); }\n"
            "QToolButton::menu-indicator { image: none; width: 0; }\n"
            % {"base": base.name(), "rail": rail.name(), "bright": bright,
               "r": r, "g": g, "b": b}
        )

        # Custom: 侧栏选中改主题色块（暖灰 .10 + 亮字），不再走系统高亮蓝紫。
        self.sidebar.applySpecStyles(
            textCol=QColor(text.red(), text.green(), text.blue(), 140),
            hoverCol=QColor(text.red(), text.green(), text.blue(), 15),
            onCol=QColor(text.red(), text.green(), text.blue(), 26),
            textOnCol=QColor(text.red(), text.green(), text.blue(), 255),
            itemHeight=34,
            itemFontPx=13,
            groupCol=QColor(text.red(), text.green(), text.blue(), 82),
            groupHeight=34,
            groupFontPx=11,
        )

        # 保存/取消：一实心一描边，跟进场页那两个键同一套；不带标准图标
        self.btnSave.setIcon(QIcon())
        self.btnCancel.setIcon(QIcon())
        self.btnSave.setFixedHeight(34)
        self.btnCancel.setFixedHeight(34)
        self.btnSave.setMinimumWidth(96)
        self.btnCancel.setMinimumWidth(88)
        self.btnCancel.setStyleSheet(
            "QPushButton { background: transparent; color: rgba(%d,%d,%d,0.80);"
            " border: 1px solid rgba(%d,%d,%d,0.26); border-radius: 6px;"
            " padding: 0 20px; min-height: 34px; font-size: 13px; }"
            "QPushButton:hover { background: rgba(%d,%d,%d,0.07);"
            " border-color: rgba(%d,%d,%d,0.40); }"
            % (r, g, b, r, g, b, r, g, b, r, g, b)
        )
        self.btnSave.setStyleSheet(
            "QPushButton { background: %s; color: %s; border: none;"
            " border-radius: 6px; padding: 0 22px; min-height: 34px;"
            " font-size: 13px; font-weight: 600; }"
            "QPushButton:hover { background: rgba(%d,%d,%d,0.86); }"
            % (text.name(), base.name(), r, g, b)
        )

    ##
    #  Events
    ##

    def closeEvent(self, event: QCloseEvent) -> None:
        """Capture the user closing the window and save settings."""
        self._saveSettings()
        event.accept()
        self.softDelete()

    ##
    #  Private Slots
    ##

    @pyqtSlot(int)
    def _sidebarClicked(self, pageId: int) -> None:
        """Process a user request to switch page."""
        if pageId == self.PAGE_SETTINGS:
            self.mainStack.setCurrentWidget(self.settingsPage)
        elif pageId == self.PAGE_GOALS:
            self.mainStack.setCurrentWidget(self.goalsPage)
        elif pageId == self.PAGE_STATUS:
            self.mainStack.setCurrentWidget(self.statusPage)
        elif pageId == self.PAGE_IMPORT:
            self.mainStack.setCurrentWidget(self.importPage)
        elif pageId == self.PAGE_REPLACE:
            self.mainStack.setCurrentWidget(self.replacePage)
        else:  # pragma: no cover
            pass

    @pyqtSlot()
    def _doSave(self) -> None:
        """Save settings and close dialog."""
        project = SHARED.project

        projName = self.settingsPage.projName.text()
        projAuthor = self.settingsPage.projAuthor.text()
        projLang = self.settingsPage.projLang.currentData()
        isRTL = self.settingsPage.isRTL.isChecked()
        doBackup = not self.settingsPage.noBackup.isChecked()

        project.data.setName(projName)
        project.data.setAuthor(projAuthor)
        project.setProjectLang(projLang, isRTL)
        project.data.setDoBackup(doBackup)

        targetCount = self.goalsPage.targetCount.value()
        targetCountChars = self.goalsPage.countCharacters.isChecked()
        targetDeadline = self.goalsPage.targetDeadline.date().toPyDate()
        targetDeadline = targetDeadline if self.goalsPage.targetDeadlineEnabled.isChecked() else None
        dailyGoalAuto = self.goalsPage.dailyGoalAuto.isChecked()
        dailyGoal = self.goalsPage.dailyGoal.value()
        targetSkipRoots = [handle for handle, switch in self.goalsPage.skipRoots.items() if not switch.isChecked()]

        project.data.setProjectTarget(targetCount, targetDeadline, targetCountChars)
        project.data.setDailyTarget(dailyGoal, dailyGoalAuto)
        project.data.setTargetSkipRoots(targetSkipRoots)

        if self.statusPage.changed:
            logger.debug("Updating status labels")
            project.updateStatus("s", self.statusPage.getNewList())

        if self.importPage.changed:
            logger.debug("Updating importance labels")
            project.updateStatus("i", self.importPage.getNewList())

        autoReplaceIgnoreCase = self.replacePage.swtIgnoreCase.isChecked()

        if self.replacePage.changed:
            logger.debug("Updating auto-replace settings")
            project.data.setAutoReplace(self.replacePage.getNewList(), autoReplaceIgnoreCase)

        self.newProjectSettingsReady.emit()
        self.close()

    ##
    #  Internal Functions
    ##

    def _saveSettings(self) -> None:
        """Save GUI settings."""
        statusColW = self.statusPage.columnWidth()
        importColW = self.importPage.columnWidth()
        replaceColW = self.replacePage.columnWidth()

        logger.debug("Saving State: GuiProjectSettings")
        options = SHARED.project.options
        options.setValue("GuiProjectSettings", "winWidth", self.width())
        options.setValue("GuiProjectSettings", "winHeight", self.height())
        options.setValue("GuiProjectSettings", "statusColW", statusColW)
        options.setValue("GuiProjectSettings", "importColW", importColW)
        options.setValue("GuiProjectSettings", "replaceColW", replaceColW)


class _SettingsPage(NScrollableForm):
    """General Project Settings."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        data = SHARED.project.data
        self.setHelpTextStyle(SHARED.theme.helpText)
        self.setRowIndent(0)

        # Project Name
        self.projName = QLineEdit(self)
        self.projName.setMaxLength(200)
        self.projName.setMinimumWidth(200)
        self.projName.setText(data.name)
        self.addRow(
            self.tr("Project name"),
            self.projName,
            self.tr("Changing this will affect the backup path."),
            stretch=(3, 2),
        )

        # Project Author
        self.projAuthor = QLineEdit(self)
        self.projAuthor.setMaxLength(200)
        self.projAuthor.setMinimumWidth(200)
        self.projAuthor.setText(data.author)
        self.addRow(
            self.tr("Author"),
            self.projAuthor,
            self.tr("Only used when building the manuscript."),
            stretch=(3, 2),
        )

        # Project Language
        projLang = data.language or CONFIG.guiLocale
        self.projLang = _SkinCombo(self)
        self.projLang.setMinimumWidth(200)
        for tag, language in CONFIG.listLanguages(CONFIG.LANG_PROJ):
            self.projLang.addItem(language, tag)
        self.projLang.setCurrentData(projLang, projLang)
        self.addRow(
            self.tr("Project language"),
            self.projLang,
            self.tr("Only used when building the manuscript."),
            stretch=(3, 2),
        )

        # Custom: 拼写检查语言一项已撤除，与工具菜单的拼写检查入口一起。
        # 项目里已有的 spellLang 原值照旧读写，不在这里改。

        # Backup on Close
        self.noBackup = NSwitch(self)
        self.noBackup.setChecked(not data.doBackup)
        self.addRow(
            self.tr("Disable backup on close"),
            self.noBackup,
            self.tr("Overrides main preferences."),
        )

        # RTL Support
        self.isRTL = NSwitch(self)
        self.isRTL.setChecked(data.isRTL)
        self.addRow(
            self.tr("Enable right-to-left text support"),
            self.isRTL,
            self.tr("Improves RTL text handling in editor and manuscript."),
        )

        self.finalise()


class _GoalsPage(NScrollableForm):
    """Project Writing Goals."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        data = SHARED.project.data
        self.setHelpTextStyle(SHARED.theme.helpText)

        # Writing Goals
        self.addGroupLabel(self.tr("Writing Goals"))

        # Project Goals
        self.targetCount = NSpinBox(self, minVal=0, maxVal=9999999, step=1000)
        self.targetCount.setFixedNumbersWidth(7)
        self.targetCount.setValue(data.targetCount)
        self.addRow(
            self.tr("Project target"),
            self.targetCount,
            self.tr("Set to zero to disable."),
            unit="",
            editable="targetCount",
        )

        # Daily Goal
        self.dailyGoal = NSpinBox(self, minVal=0, maxVal=99999, step=100)
        self.dailyGoal.setFixedNumbersWidth(5)
        self.dailyGoal.setValue(data.dailyGoal)
        self.addRow(
            self.tr("Daily writing goal"),
            self.dailyGoal,
            self.tr("Set to zero to disable."),
            unit="",
            editable="dailyGoal",
        )

        # Count Mode
        self.countCharacters = NSwitch(self)
        self.countCharacters.setChecked(data.targetCountChars)
        self.countCharacters.toggled.connect(self._updateCountMode)
        self.addRow(
            self.tr("Count characters instead of words"),
            self.countCharacters,
        )
        self._updateCountMode(data.targetCountChars)

        # Project Deadline
        self.targetDeadlineEnabled = NSwitch(self)
        self.targetDeadlineEnabled.setChecked(data.targetDeadline is not None)

        self.targetDeadline = QDateEdit(self)
        self.targetDeadline.setDate(data.targetDeadline or date.today())
        self.targetDeadline.setCalendarPopup(True)
        self.targetDeadline.setEnabled(self.targetDeadlineEnabled.isChecked())

        self.addRow(
            self.tr("Planned completion date"),
            self.targetDeadline,
            button=self.targetDeadlineEnabled,
        )

        # Calculate Daily Goal Automatically
        self.dailyGoalAuto = NSwitch(self)
        self.dailyGoalAuto.setChecked(data.dailyGoalAuto)
        self.dailyGoalAuto.setEnabled(self.targetDeadlineEnabled.isChecked())
        self.addRow(
            self.tr("Calculate daily goal automatically"),
            self.dailyGoalAuto,
            self.tr("Calculates daily goal based on project target and date."),
        )

        # Connect Signals
        self.targetDeadlineEnabled.toggled.connect(self.targetDeadline.setEnabled)
        self.targetDeadlineEnabled.toggled.connect(self.dailyGoalAuto.setEnabled)

        # Skip Roots
        self.addGroupLabel(self.tr("Included Novel Root Folders"))

        self.skipRoots: dict[str, NSwitch] = {}
        for handle, item in SHARED.project.tree.iterRoots(nwItemClass.NOVEL):
            switch = NSwitch(self)
            switch.setChecked(handle not in data.targetSkipRoots)
            self.skipRoots[handle] = switch
            self.addRow(item.itemName, switch)

        self.finalise()

    ##
    #  Private Slots
    ##

    @pyqtSlot(bool)
    def _updateCountMode(self, checked: bool) -> None:
        """Update the unit label when the count mode is changed."""
        unit = trUnit(nwStdUnit.CHARS if checked else nwStdUnit.WORDS)
        self.setUnitText("targetCount", unit)
        self.setUnitText("dailyGoal", unit)


class _StatusPage(NFixedPage):
    """Project Status or Importance Settings."""

    C_DATA = 0
    C_LABEL = 0
    C_USAGE = 1

    D_KEY = QtUserRole
    D_ENTRY = QtUserRole + 1

    def __init__(self, parent: QWidget, isStatus: bool) -> None:
        super().__init__(parent=parent)

        if isStatus:
            self._kind = self.tr("Status")
            self._store = SHARED.project.data.itemStatus
            pageLabel = self.tr("Novel Document Status Levels")
            colSetting = "statusColW"
        else:
            self._kind = self.tr("Importance")
            self._store = SHARED.project.data.itemImport
            pageLabel = self.tr("Project Note Importance Levels")
            colSetting = "importColW"

        wCol0 = SHARED.project.options.getInt("GuiProjectSettings", colSetting, 130)

        self._changed = False
        self._color = QColor(100, 100, 100)
        self._shape = nwStatusShape.SQUARE
        self._theme = CUSTOM_COL
        self._icons = {}

        self._iPx = SHARED.theme.baseIconHeight
        iSz = SHARED.theme.baseIconSize

        iColor = self.palette().text().color()

        # Labels
        self.trCountNone = self.tr("Not in use")
        self.trCountOne = self.tr("Used once")
        self.trCountMore = self.tr("Used by {0} items")
        self.trSelColor = self.tr("Select Colour")

        # Title
        self.pageTitle = NColorLabel(pageLabel, self, color=SHARED.theme.helpText, scale=NColorLabel.HEADER_SCALE)

        # List Box
        self.listBox = QTreeWidget(self)
        self.listBox.setHeaderLabels([self.tr("Label"), self.tr("Usage")])
        self.listBox.setColumnWidth(self.C_LABEL, wCol0)
        self.listBox.setIndentation(0)
        self.listBox.setAccessibleName(pageLabel)
        self.listBox.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.listBox.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.listBox.itemSelectionChanged.connect(self._onSelectionChanged)

        for key, entry in self._store.iterItems():
            self._addItem(key, StatusEntry.duplicate(entry))

        # List Controls
        self.addButton = _flatButton(nwToolButton.ADD, self)
        self.addButton.clicked.connect(self._onItemCreate)

        self.delButton = _flatButton(nwToolButton.REMOVE, self)
        self.delButton.clicked.connect(self._onItemDelete)

        self.upButton = _flatButton(nwToolButton.MOVE_UP, self)
        self.upButton.clicked.connect(qtLambda(self._moveItem, -1))

        self.downButton = _flatButton(nwToolButton.MOVE_DOWN, self)
        self.downButton.clicked.connect(qtLambda(self._moveItem, 1))

        self.importButton = _flatButton(nwToolButton.IMPORT, self)
        self.importButton.clicked.connect(self._importLabels)

        self.exportButton = _flatButton(nwToolButton.EXPORT, self)
        self.exportButton.clicked.connect(self._exportLabels)

        # Custom: 列表右侧那排键原来紧贴列表与窗口右缘、大小各一。统一成 28 方块、
        # 图标 16、彼此留 6，右侧再留 8，跟设置页小键同一套边距与描边（见 _applySkin）。
        for _btn in (
            self.addButton, self.delButton, self.upButton,
            self.downButton, self.importButton, self.exportButton,
        ):
            _btn.setFixedSize(28, 28)
            _btn.setIconSize(QSize(16, 16))

        # Edit Form
        self.editName = QLineEdit(self)
        self.editName.setMaxLength(40)
        self.editName.setPlaceholderText(self.tr("Select item to edit"))
        self.editName.setEnabled(False)
        self.editName.textEdited.connect(self._onNameEdit)

        self.labelName = QLabel(self.tr("Label"), self)
        self.labelName.setBuddy(self.editName)

        # Icon Colours
        self.iconColor = _SkinCombo(self)
        self.iconColor.setMinimumWidth(200)
        self.iconColor.setEnabled(False)
        self.iconColor.addItem(self.tr("Custom"), CUSTOM_COL)
        for key, label in nwLabels.THEME_COLORS.items():
            self.iconColor.addItem(trConst(label), key)
        self.iconColor.currentIndexChanged.connect(self._onThemeSelect)

        self.labelColor = QLabel(self.tr("Colour"), self)
        self.labelColor.setBuddy(self.iconColor)

        self.colorButton = NIconButton(self, iSz)
        self.colorButton.setToolTip(self.tr("Colour"))
        self.colorButton.setSizePolicy(QtSizeMinimum, QtSizeMinimumExpanding)
        self.colorButton.setEnabled(False)
        self.colorButton.clicked.connect(self._onColorSelect)

        def buildMenu(menu: QMenu | None, items: dict[nwStatusShape, str]) -> None:
            if menu is not None:  # pragma: no branch
                for shape, label in items.items():
                    icon = ItemStatus.createIcon(self._iPx, iColor, shape)
                    qtAddAction(menu, trConst(label), icon=icon, data=shape)
                    self._icons[shape] = icon

        self.shapeMenu = QMenu(self)
        buildMenu(self.shapeMenu, nwLabels.SHAPES_PLAIN)
        buildMenu(self.shapeMenu.addMenu(self.tr("Circles ...")), nwLabels.SHAPES_CIRCLE)
        buildMenu(self.shapeMenu.addMenu(self.tr("Bars ...")), nwLabels.SHAPES_BARS)
        buildMenu(self.shapeMenu.addMenu(self.tr("Blocks ...")), nwLabels.SHAPES_BLOCKS)
        self.shapeMenu.triggered.connect(self._shapeSelected)

        self.shapeButton = NIconButton(self, iSz)
        self.shapeButton.setMenu(self.shapeMenu)
        self.shapeButton.setToolTip(self.tr("Shape"))
        self.shapeButton.setSizePolicy(QtSizeMinimum, QtSizeMinimumExpanding)
        self.shapeButton.setEnabled(False)

        self.labelShape = QLabel(self.tr("Shape"), self)
        self.labelShape.setBuddy(self.iconColor)

        # Custom: 颜色/形状两键并进 126 这批 —— 28 方块、图标 16，描边与悬停走
        # _applySkin 里那套 QToolButton。
        for _btn in (self.colorButton, self.shapeButton):
            _btn.setFixedSize(28, 28)
            _btn.setIconSize(QSize(16, 16))

        # Assemble
        self.listControls = QVBoxLayout()
        self.listControls.setContentsMargins(12, 0, 10, 0)
        self.listControls.setSpacing(6)
        self.listControls.addWidget(self.addButton)
        self.listControls.addWidget(self.delButton)
        self.listControls.addWidget(self.upButton)
        self.listControls.addWidget(self.downButton)
        self.listControls.addStretch(1)
        self.listControls.addWidget(self.importButton)
        self.listControls.addWidget(self.exportButton)

        self.editBox = QGridLayout()
        self.editBox.addWidget(self.labelName, 0, 0)
        self.editBox.addWidget(self.editName, 0, 1, 1, 5)
        self.editBox.addWidget(self.labelColor, 1, 0)
        self.editBox.addWidget(self.iconColor, 1, 1)
        self.editBox.addWidget(self.colorButton, 1, 2)
        self.editBox.addWidget(self.labelShape, 1, 3)
        self.editBox.addWidget(self.shapeButton, 1, 4)
        self.editBox.setColumnStretch(5, 1)

        self.innerBox = QGridLayout()
        self.innerBox.addWidget(self.listBox, 0, 0)
        self.innerBox.addLayout(self.listControls, 0, 1)
        self.innerBox.addLayout(self.editBox, 1, 0)
        self.innerBox.setRowStretch(0, 1)
        self.innerBox.setColumnStretch(0, 1)

        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.pageTitle, 0)
        self.outerBox.addLayout(self.innerBox, 1)

        self.setCentralLayout(self.outerBox)
        self._setButtonIcons()

    @property
    def changed(self) -> bool:
        """The user changed these settings."""
        return self._changed

    ##
    #  Methods
    ##

    def getNewList(self) -> list[tuple[str | None, StatusEntry]]:
        """Return list of entries."""
        if self._changed:
            update = []
            for n in range(self.listBox.topLevelItemCount()):
                if item := self.listBox.topLevelItem(n):  # pragma: no branch
                    key = item.data(self.C_DATA, self.D_KEY)
                    entry = item.data(self.C_DATA, self.D_ENTRY)
                    update.append((key, entry))
            return update
        return []

    def columnWidth(self) -> int:
        """Return the size of the header column."""
        return self.listBox.columnWidth(0)

    ##
    #  Private Slots
    ##

    @pyqtSlot(str)
    def _onNameEdit(self, text: str) -> None:
        """Update the status label text."""
        if item := self._getSelectedItem():
            name = simplified(text)
            entry: StatusEntry = item.data(self.C_DATA, self.D_ENTRY)
            entry.name = name
            item.setText(self.C_LABEL, name)
            self._changed = True

    @pyqtSlot(int)
    def _onThemeSelect(self, index: int) -> None:
        """Update the colour handling on theme selection change."""
        self._theme = str(self.iconColor.currentData())
        self._setButtonIcons()
        self._updateIcon()

    @pyqtSlot()
    def _onColorSelect(self) -> None:
        """Open a dialog to select the status icon colour."""
        if (color := QColorDialog.getColor(self._color, self, self.trSelColor)).isValid():
            self._color = color
            self._theme = CUSTOM_COL
            self._setButtonIcons()
            self._updateIcon()

    @pyqtSlot()
    def _onItemCreate(self) -> None:
        """Create a new status item."""
        color = QColor(100, 100, 100)
        shape = nwStatusShape.SQUARE
        icon = ItemStatus.createIcon(self._iPx, color, shape)
        theme = str(self.iconColor.currentData())
        self._addItem(None, StatusEntry(self.tr("New Item"), color, theme, shape, icon, 0))
        self._changed = True

    @pyqtSlot()
    def _onItemDelete(self) -> None:
        """Delete a status item."""
        if item := self._getSelectedItem():
            iRow = self.listBox.indexOfTopLevelItem(item)
            entry: StatusEntry = item.data(self.C_DATA, self.D_ENTRY)
            if entry.count > 0:
                SHARED.error(self.tr("Cannot delete a status item that is in use."))
            else:
                self.listBox.takeTopLevelItem(iRow)
                self._changed = True

    @pyqtSlot()
    def _onSelectionChanged(self) -> None:
        """Extract the info of a selected item and populate the settings
        boxes and button. If no item is selected, clear the form.
        """
        if item := self._getSelectedItem():
            entry: StatusEntry = item.data(self.C_DATA, self.D_ENTRY)
            self._color = entry.color
            self._shape = entry.shape
            self._theme = entry.theme
            self._setButtonIcons()

            self.editName.setText(entry.name)
            self.editName.selectAll()
            self.editName.setFocus()

            self.editName.setEnabled(True)
            self.iconColor.setEnabled(True)
            self.colorButton.setEnabled(True)
            self.shapeButton.setEnabled(True)
        else:
            self._color = QColor(100, 100, 100)
            self._shape = nwStatusShape.SQUARE
            self._theme = CUSTOM_COL
            self._setButtonIcons()
            self.editName.setText("")

            self.editName.setEnabled(False)
            self.iconColor.setEnabled(False)
            self.colorButton.setEnabled(False)
            self.shapeButton.setEnabled(False)

    @pyqtSlot()
    def _importLabels(self) -> None:
        """Import labels from file."""
        if path := QFileDialog.getOpenFileName(
            self,
            self.tr("Import File"),
            str(CONFIG.homePath()),
            filter=formatFileFilter(["*.csv", "*"]),
        )[0]:
            try:
                with open(path, mode="r", encoding="utf-8") as fo:
                    for row in csv.reader(fo):
                        if entry := self._store.fromRaw(row):
                            self._addItem(None, entry)
                            self._changed = True
            except Exception as exc:
                SHARED.error("Could not read file.", exc=exc)
                return
        return

    @pyqtSlot()
    def _exportLabels(self) -> None:
        """Export labels to file."""
        name = f"{SHARED.project.data.fileSafeName} - {self._kind}.csv"
        if path := QFileDialog.getSaveFileName(
            self,
            self.tr("Export File"),
            str(CONFIG.homePath() / name),
        )[0]:
            try:
                path = Path(path).with_suffix(".csv")
                with open(path, mode="w", encoding="utf-8") as fo:
                    writer = csv.writer(fo)
                    for n in range(self.listBox.topLevelItemCount()):
                        if item := self.listBox.topLevelItem(n):  # pragma: no branch
                            entry: StatusEntry = item.data(self.C_DATA, self.D_ENTRY)
                            writer.writerow([entry.shape.name, entry.color.name(), entry.name])
            except Exception as exc:
                SHARED.error("Could not write file.", exc=exc)

    @pyqtSlot(QAction)
    def _shapeSelected(self, action: QAction) -> None:
        """Update the status icon shape."""
        if isinstance(shape := action.data(), nwStatusShape):
            self._shape = shape
            self._setButtonIcons()
            self._updateIcon()

    ##
    #  Internal Functions
    ##

    def _updateIcon(self) -> None:
        """Apply changes made to a status icon."""
        if item := self._getSelectedItem():
            icon = ItemStatus.createIcon(self._iPx, self._pickColor(), self._shape)
            entry: StatusEntry = item.data(self.C_DATA, self.D_ENTRY)
            entry.color = self._color
            entry.shape = self._shape
            entry.theme = self._theme
            entry.icon = icon
            item.setIcon(self.C_LABEL, icon)
            self._changed = True

    def _addItem(self, key: str | None, entry: StatusEntry) -> None:
        """Add a status item to the list."""
        item = QTreeWidgetItem()
        item.setText(self.C_LABEL, entry.name)
        item.setIcon(self.C_LABEL, entry.icon)
        item.setText(self.C_USAGE, self._usageString(entry.count))
        item.setData(self.C_DATA, self.D_KEY, key)
        item.setData(self.C_DATA, self.D_ENTRY, entry)
        self.listBox.addTopLevelItem(item)

    def _moveItem(self, step: int) -> None:
        """Move and item up or down step."""
        if item := self._getSelectedItem():
            tIdx = self.listBox.indexOfTopLevelItem(item)
            nItm = self.listBox.topLevelItemCount()
            nIdx = tIdx + step
            if (0 <= nIdx < nItm) and (cItem := self.listBox.takeTopLevelItem(tIdx)):
                self.listBox.insertTopLevelItem(nIdx, cItem)
                self.listBox.clearSelection()
                cItem.setSelected(True)
                self._changed = True

    def _getSelectedItem(self) -> QTreeWidgetItem | None:
        """Get the currently selected item."""
        if items := self.listBox.selectedItems():
            return items[0]
        return None

    def _usageString(self, count: int) -> str:
        """Generate usage string."""
        if count == 0:
            return self.trCountNone
        elif count == 1:
            return self.trCountOne
        else:
            return self.trCountMore.format(count)

    def _setButtonIcons(self) -> None:
        """Set the colour of the colour button."""
        icon = ItemStatus.createIcon(self._iPx, self._pickColor(), nwStatusShape.SQUARE)
        self.iconColor.setCurrentData(self._theme, CUSTOM_COL)
        self.colorButton.setIcon(icon)
        self.shapeButton.setIcon(self._icons[self._shape])

    def _pickColor(self) -> QColor:
        """Get the correct colour value based on selections."""
        if self._theme == CUSTOM_COL:
            return self._color
        return SHARED.theme.getBaseColor(self._theme)


class _ReplacePage(NFixedPage):
    """Project Auto-Replace Settings."""

    C_KEY = 0
    C_REPL = 1

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        self._changed = False

        wCol0 = SHARED.project.options.getInt("GuiProjectSettings", "replaceColW", 130)
        iPx = SHARED.theme.baseIconHeight

        # Title
        self.pageTitle = NColorLabel(
            self.tr("Text Auto-Replace for Preview and Build"),
            self,
            color=SHARED.theme.helpText,
            scale=NColorLabel.HEADER_SCALE,
        )

        # List Box
        self.listBox = QTreeWidget(self)
        self.listBox.setHeaderLabels([self.tr("Keyword"), self.tr("Replace With")])
        self.listBox.setColumnWidth(self.C_KEY, wCol0)
        self.listBox.setIndentation(0)
        self.listBox.setAccessibleName(self.pageTitle.text())
        self.listBox.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.listBox.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.listBox.itemSelectionChanged.connect(self._onSelectionChanged)

        for aKey, aVal in SHARED.project.data.autoReplace.items():
            newItem = QTreeWidgetItem([f"<{aKey}>", aVal])
            self.listBox.addTopLevelItem(newItem)

        self.listBox.sortByColumn(self.C_KEY, Qt.SortOrder.AscendingOrder)
        self.listBox.setSortingEnabled(True)

        # List Controls
        self.addButton = _flatButton(nwToolButton.ADD, self)
        self.addButton.clicked.connect(self._onEntryCreated)

        self.delButton = _flatButton(nwToolButton.REMOVE, self)
        self.delButton.clicked.connect(self._onEntryDeleted)

        # Custom: 跟状态页那排键同一套 —— 28 方块、图标 16、彼此留 6、右侧留 8。
        for _btn in (self.addButton, self.delButton):
            _btn.setFixedSize(28, 28)
            _btn.setIconSize(QSize(16, 16))

        # Settings
        self.swtIgnoreCase = NSwitch(self, height=iPx)
        self.swtIgnoreCase.setChecked(SHARED.project.data.autoReplaceIgnoreCase)
        self.swtIgnoreCase.toggled.connect(self._onIgnoreCaseToggled)

        self.lblIgnoreCase = QLabel(self.tr("Ignore case for keywords"), self)
        self.lblIgnoreCase.setBuddy(self.swtIgnoreCase)

        # Edit Form
        self.editKey = QLineEdit(self)
        self.editKey.setPlaceholderText(self.tr("Select item to edit"))
        self.editKey.setEnabled(False)
        self.editKey.setMaxLength(40)
        self.editKey.textEdited.connect(self._onKeyEdit)

        self.editValue = QLineEdit(self)
        self.editValue.setEnabled(False)
        self.editValue.setMaxLength(250)
        self.editValue.textEdited.connect(self._onValueEdit)

        # Assemble
        self.listControls = QVBoxLayout()
        self.listControls.setContentsMargins(12, 0, 10, 0)
        self.listControls.setSpacing(6)
        self.listControls.addWidget(self.addButton)
        self.listControls.addWidget(self.delButton)
        self.listControls.addStretch(1)

        self.optsBox = QHBoxLayout()
        self.optsBox.addWidget(self.lblIgnoreCase)
        self.optsBox.addWidget(self.swtIgnoreCase)
        self.optsBox.setSpacing(12)
        self.optsBox.addStretch(1)

        self.editBox = QHBoxLayout()
        self.editBox.addWidget(self.editKey, 4)
        self.editBox.addWidget(self.editValue, 5)

        self.mainBox = QVBoxLayout()
        self.mainBox.addWidget(self.listBox, 1)
        self.mainBox.addLayout(self.editBox, 0)
        self.mainBox.addLayout(self.optsBox, 0)

        self.innerBox = QHBoxLayout()
        self.innerBox.addLayout(self.mainBox)
        self.innerBox.addLayout(self.listControls)

        self.outerBox = QVBoxLayout()
        self.outerBox.addWidget(self.pageTitle)
        self.outerBox.addLayout(self.innerBox)

        self.setCentralLayout(self.outerBox)

    @property
    def changed(self) -> bool:
        """The user changed these settings."""
        return self._changed

    ##
    #  Methods
    ##

    def getNewList(self) -> dict[str, str]:
        """Extract the list from the widget."""
        new = {}
        for n in range(self.listBox.topLevelItemCount()):
            if (item := self.listBox.topLevelItem(n)) and (key := self._stripKey(item.text(self.C_KEY))):
                new[key] = item.text(self.C_REPL)
        return new

    def columnWidth(self) -> int:
        """Return the size of the header column."""
        return self.listBox.columnWidth(0)

    ##
    #  Private Slots
    ##

    @pyqtSlot(str)
    def _onKeyEdit(self, text: str) -> None:
        """Update the key text."""
        if (item := self._getSelectedItem()) and (key := self._stripKey(text)):
            item.setText(self.C_KEY, f"<{key}>")
            self._changed = True

    @pyqtSlot(str)
    def _onValueEdit(self, text: str) -> None:
        """Update the value text."""
        if item := self._getSelectedItem():
            item.setText(self.C_REPL, text)
            self._changed = True

    @pyqtSlot(bool)
    def _onIgnoreCaseToggled(self, state: bool) -> None:
        """Mark the settings as changed."""
        self._changed = True

    @pyqtSlot()
    def _onSelectionChanged(self) -> None:
        """Extract the details from the selected item and populate the
        edit form.
        """
        if item := self._getSelectedItem():
            self.editKey.setText(self._stripKey(item.text(self.C_KEY)))
            self.editValue.setText(item.text(self.C_REPL))
            self.editKey.setEnabled(True)
            self.editValue.setEnabled(True)
            self.editKey.selectAll()
            self.editKey.setFocus()
        else:
            self.editKey.setText("")
            self.editValue.setText("")
            self.editKey.setEnabled(False)
            self.editValue.setEnabled(False)

    @pyqtSlot()
    def _onEntryCreated(self) -> None:
        """Add a new list entry."""
        key = f"<keyword{self.listBox.topLevelItemCount() + 1:d}>"
        self.listBox.addTopLevelItem(QTreeWidgetItem([key, ""]))

    @pyqtSlot()
    def _onEntryDeleted(self) -> None:
        """Delete the selected entry."""
        if item := self._getSelectedItem():
            self.listBox.takeTopLevelItem(self.listBox.indexOfTopLevelItem(item))
            self._changed = True

    ##
    #  Internal Functions
    ##

    def _getSelectedItem(self) -> QTreeWidgetItem | None:
        """Extract the currently selected item."""
        if items := self.listBox.selectedItems():
            return items[0]
        return None

    def _stripKey(self, key: str) -> str:
        """Clean up the replace key string."""
        return "".join(c for c in key if c.isalnum())
