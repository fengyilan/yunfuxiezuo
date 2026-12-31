"""
novelWriter - GUI About Dialog
==============================

This file is a part of novelWriter.

Copyright (C) 2020 Veronica Berglyd Olsen and novelWriter contributors.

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
import re

from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QIcon, QPalette, QTextBlockFormat, QTextCursor
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from novelwriter import CONFIG, SHARED, __version__
from novelwriter.common import formatLink
from novelwriter.dialogs.welcome import GuiWelcome
from novelwriter.enum import nwStandardButton
from novelwriter.extensions.modified import NDialog
from novelwriter.formats.changelog import LogEntry, entryFor, readChangelog
from novelwriter.types import QtAlignCenter

if TYPE_CHECKING:
    from PyQt6.QtGui import QCloseEvent

logger = logging.getLogger(__name__)

# Custom: 摘要最多列三条。窗口高 680，再加条目就得滚动，摘要也就没用了。写全的
# 在「历次更新」里。
SUMMARY_ITEM_MAX = 1
SUMMARY_GROUP_MAX = 2
SUMMARY_HEIGHT = 218
LOG_LINE_HEIGHT = 150  # percent


class GuiAbout(NDialog):
    """GUI: About 云桴写作 Dialog.

    Custom: 参照 Effie 的关于窗口改的垂直居中版式 —— 大图标、产品名、版本号，
    版本号下面列出这一版改了什么，底部版权与许可一行，不再展示上游的赞助名单
    与贡献者清单。

    本版摘要读的是随包的 `assets/text/changelog_zh.md`，与「历次更新」窗口同一
    份文件。记录只写一次，两处显示同源，不会再出现「说明落后于版本」。
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        logger.debug("Create: GuiAbout")
        self.setObjectName("GuiAbout")

        self.setWindowTitle("版本说明")

        # Custom: 小屏兜底。1366×768 开到 125% 缩放只有 614 逻辑像素高，按固定
        # 700 摆会沉到屏幕外。除摘要以外的部分实测约占 441 像素，剩下的高度都给
        # 摘要；摘要压到 140 以下就不让了，宁可让它出滚动条。
        availHeight = (
            self.screen().availableGeometry().height() if self.screen() else 900
        )
        logHeight = max(140, min(SUMMARY_HEIGHT, availHeight - 475))

        # 图标
        self.nwLogo = QLabel(self)
        self.nwLogo.setPixmap(SHARED.theme.getPixmap("novelwriter", 128, 128))
        self.nwLogo.setAlignment(QtAlignCenter)

        # 产品名（转曲文字 logo，不依赖本机字体）
        self.nwName = QLabel(self)
        self.nwName.setPixmap(SHARED.theme.getDecoration("nw-text", h=46))
        self.nwName.setAlignment(QtAlignCenter)

        # 版本号
        self.nwVersion = QLabel(f"版本 {__version__}", self)
        self.nwVersion.setAlignment(QtAlignCenter)
        verFont = self.nwVersion.font()
        verFont.setPointSizeF(verFont.pointSizeF() * 1.15)
        self.nwVersion.setFont(verFont)

        # 本版变化
        self.nwLogTitle = QLabel("这一版改了什么", self)
        self.nwLogTitle.setAlignment(QtAlignCenter)

        self.nwLog = QTextBrowser(self)
        self.nwLog.setFrameShape(QFrame.Shape.NoFrame)
        self.nwLog.setOpenExternalLinks(False)
        # 高度含文档边距上下各 18，这样正文可视高度仍是 logHeight - 24
        self.nwLog.setFixedHeight(logHeight + 12)
        self.nwLog.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.nwLog.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # Custom: 底色不跟着 QTextBrowser 的 Base 走。Base 在浅色主题里是纯白，
        # 会在米白窗口中间贴一块白板；透明之后显示的是窗口底。滚动条换成细的：
        # 版本记录长短不一，有的版摘要正好压线出条，系统那条 14 像素带箭头的
        # 竖条会把一块留白切成两半。
        self.nwLog.setStyleSheet(
            "background: transparent;"
            "QScrollBar:vertical { width: 6px; margin: 0; background: transparent; }"
            "QScrollBar::handle:vertical {"
            " background: rgba(128, 128, 128, 90); border-radius: 3px; min-height: 24px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {"
            " background: transparent; }"
        )
        logDoc = self.nwLog.document()
        # Custom: 文字与卡片内壁的距离由文档边距给，而不是靠布局外边距。
        # 布局边距作用在 QTextBrowser 外面，量出来左右并不相等（左侧 13、
        # 右侧 40 多），看着像文字没落在框里（2026-12-29 船长指出「文字距离
        # 内部那个框，四处留边」）。文档边距是四边等距的，改这里才对。
        logDoc.setDocumentMargin(18)

        # 摘要装进一张淡底卡片：窗口其余部分都是大留白，一段裸文字压在中间会
        # 像是没排过版。淡灰半透明，深浅两套主题底下都只是一层浅浅的差。
        self.logCard = QFrame(self)
        self.logCard.setObjectName("nwLogCard")
        self.logCard.setStyleSheet(
            "QFrame#nwLogCard {"
            " background-color: rgba(128, 128, 128, 26);"
            " border-radius: 8px;"
            "}"
        )
        cardBox = QVBoxLayout(self.logCard)
        # 留白全部交给文档边距（见上），布局这一层收到 0，避免两层叠加后
        # 左右和上下各算一套、宽度也对不齐。
        cardBox.setContentsMargins(0, 0, 0, 0)
        cardBox.addWidget(self.nwLog)

        # 分隔线：摘要与版权之间，细到只起到一条界线的作用
        self.nwRule = QWidget(self)
        self.nwRule.setFixedHeight(1)
        self.nwRule.setStyleSheet("background-color: rgba(128, 128, 128, 60);")

        # 版权
        self.nwCopyright = QLabel("版权所有 © 2026 冯逸岚", self)
        self.nwCopyright.setAlignment(QtAlignCenter)

        self.nwRights = QLabel("保留所有权利", self)
        self.nwRights.setAlignment(QtAlignCenter)

        # 许可声明（GPL v3 合规要求，保留）
        self.nwLicence = QLabel(
            "本软件基于 novelWriter，遵循 "
            + formatLink("https://www.gnu.org/licenses/gpl-3.0.html", "GPL v3.0"),
            self,
        )
        self.nwLicence.setOpenExternalLinks(True)
        self.nwLicence.setAlignment(QtAlignCenter)

        # 按钮：左看记录，右关闭。QDialogButtonBox 在 Windows 上按平台惯例排，
        # 排不出这个顺序，所以自己摆两端的行。
        self.btnLog = QPushButton("历次更新", self)
        self.btnLog.clicked.connect(self._showChangelog)

        self.btnClose = SHARED.theme.getStandardButton(nwStandardButton.CLOSE, self)
        self.btnClose.clicked.connect(self.closeDialog)

        self.btnRow = QHBoxLayout()
        self.btnRow.addStretch(1)
        self.btnRow.addWidget(self.btnLog)
        self.btnRow.addSpacing(10)
        self.btnRow.addWidget(self.btnClose)
        self.btnRow.addStretch(1)

        # Custom: 原来「历次更新」是裸 QPushButton（系统灰白），「关闭」是带
        # 图标的系统键，两个摆一起不像一家的。统一成左描边、右实心。
        ink = self.palette().color(QPalette.ColorRole.WindowText)
        paper = self.palette().color(QPalette.ColorRole.Base)
        r, g, b = ink.red(), ink.green(), ink.blue()
        self.btnClose.setIcon(QIcon())
        self.btnLog.setStyleSheet(
            "QPushButton { background: transparent; color: rgba(%d,%d,%d,0.80);"
            " border: 1px solid rgba(%d,%d,%d,0.26); border-radius: 6px;"
            " padding: 0 18px; min-height: 32px; font-size: 13px; }"
            "QPushButton:hover { background: rgba(%d,%d,%d,0.07); }"
            % (r, g, b, r, g, b, r, g, b)
        )
        self.btnClose.setStyleSheet(
            "QPushButton { background: %s; color: %s; border: none;"
            " border-radius: 6px; padding: 0 22px; min-height: 32px;"
            " font-size: 13px; font-weight: 600; }"
            "QPushButton:hover { background: rgba(%d,%d,%d,0.86); }"
            % (ink.name(), paper.name(), r, g, b)
        )

        # 组装：上下各一段伸张，把图标组压在中间偏上，版权与许可沉到底部
        self.outerBox = QVBoxLayout()
        self.outerBox.setContentsMargins(44, 14, 44, 12)
        self.outerBox.addStretch(1)
        self.outerBox.addWidget(self.nwLogo, 0, QtAlignCenter)
        self.outerBox.addSpacing(10)
        self.outerBox.addWidget(self.nwName, 0, QtAlignCenter)
        self.outerBox.addSpacing(8)
        self.outerBox.addWidget(self.nwVersion, 0, QtAlignCenter)
        self.outerBox.addSpacing(14)
        self.outerBox.addWidget(self.nwLogTitle, 0, QtAlignCenter)
        self.outerBox.addSpacing(4)
        self.outerBox.addWidget(self.logCard)
        self.outerBox.addStretch(1)
        self.outerBox.addWidget(self.nwRule)
        self.outerBox.addSpacing(8)
        self.outerBox.addWidget(self.nwCopyright, 0, QtAlignCenter)
        self.outerBox.addWidget(self.nwRights, 0, QtAlignCenter)
        self.outerBox.addSpacing(8)
        self.outerBox.addWidget(self.nwLicence, 0, QtAlignCenter)
        self.outerBox.addSpacing(10)
        self.outerBox.addLayout(self.btnRow)
        self.outerBox.addSpacing(4)

        self.setLayout(self.outerBox)
        self.setSizeGripEnabled(False)
        # Custom: 卡片四边各 18（原来上下 12），多出来的 12 补在窗口高度里，
        # 否则正文可视高度被吃掉一截，摘要无缘无故出滚动条。
        self.resize(600, 415 + logHeight + 52)

        self._populateSummary()

        logger.debug("Ready: GuiAbout")

    def __del__(self) -> None:  # pragma: no cover
        """Class destructor."""
        logger.debug("Delete: GuiAbout")

    ##
    #  Internal Functions
    ##

    def _populateSummary(self) -> None:
        """Fill the summary area with the current version's changes."""
        entries = readChangelog(CONFIG.assetPath("text/changelog_zh.md"))
        entry = entryFor(entries, __version__)
        if entry is None:
            self.nwLog.setHtml("<p style='margin:0;'>没有找到随包的版本记录。</p>")
            self.btnLog.setEnabled(False)
            return
        self.nwLog.setHtml(self._summaryHtml(entry))
        self._applyLogStyle()

    def _summaryHtml(self, entry: LogEntry) -> str:
        """Build the summary markup: intro, then the first few items."""
        parts: list[str] = []

        if entry.intro:
            parts.append(
                "<p style='margin:0 0 10px 0;'>{0}</p>".format(_inlineText(entry.intro))
            )

        shown = 0
        for name, items in entry.groups:
            if shown >= SUMMARY_ITEM_MAX:
                break
            parts.append(
                "<p style='margin:10px 0 3px 0;'><b>{0}</b></p>".format(name)
            )
            for item in items[:SUMMARY_GROUP_MAX]:
                if shown >= SUMMARY_ITEM_MAX:
                    break
                parts.append(
                    "<p style='margin:0 0 3px 0;'>· {0}</p>".format(_inlineText(item))
                )
                shown += 1

        rest = entry.count - shown
        if rest > 0:
            parts.append(
                "<p style='margin:8px 0 0 0;'>还有 {0} 条，点「历次更新」看全部。</p>".format(rest)
            )

        return "".join(parts)

    def _applyLogStyle(self) -> None:
        """Loosen the leading of the summary; CSS line-height is not honoured."""
        doc = self.nwLog.document()
        block = doc.begin()
        while block.isValid():
            bfmt = block.blockFormat()
            bfmt.setLineHeight(
                LOG_LINE_HEIGHT,
                int(QTextBlockFormat.LineHeightTypes.ProportionalHeight.value),
            )
            cursor = QTextCursor(block)
            cursor.mergeBlockFormat(bfmt)
            block = block.next()

    ##
    #  Slots
    ##

    @pyqtSlot()
    def _showChangelog(self) -> None:
        """Open the full changelog in the standard reading window."""
        dialog = GuiWelcome(
            self,
            title="历次更新",
            assetName="text/changelog_zh.md",
            readOnly=True,
            dropSections=("未发布",),
            anchor=__version__,
        )
        dialog.exec()

    ##
    #  Events
    ##

    def closeEvent(self, event: QCloseEvent) -> None:
        """Capture the close event and perform cleanup."""
        event.accept()
        self.softDelete()


def _inlineText(text: str) -> str:
    """Escape the text and keep the two inline marks the changelog uses."""
    out = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`(.+?)`", r"<code>\1</code>", out)
    return out
