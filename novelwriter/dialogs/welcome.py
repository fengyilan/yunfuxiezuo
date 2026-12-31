"""
novelWriter - GUI Welcome Letter Dialog
=======================================

This file is a part of novelWriter.

Copyright (C) 2020 Veronica Berglyd Olsen and novelWriter contributors.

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
import sys

from typing import TYPE_CHECKING

from PyQt6.QtWidgets import (
    QDialogButtonBox,
    QFrame,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from novelwriter import CONFIG, SHARED
from novelwriter.enum import nwStandardButton
from novelwriter.extensions.modified import NDialog
from novelwriter.types import QtRoleAction, QtRoleDestruct

if TYPE_CHECKING:
    from PyQt6.QtGui import QCloseEvent, QShowEvent

from PyQt6.QtCore import Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPalette,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
)

logger = logging.getLogger(__name__)

# Reading layout for the letter: green title, large body text, loose leading.
# setMarkdown() does not honour a document stylesheet, so the numbers below are
# applied to the document directly.
TITLE_COLOR = "#1F6B33"
TITLE_COLOR_DARK = "#6FBF8B"  # 深色主题下 #1F6B33 压在墨蓝底上读不出来
TITLE_POINT_SIZE = 26.0
BODY_POINT_SIZE = 13.5
TITLE_LINE_HEIGHT = 130  # percent
BODY_LINE_HEIGHT = 200   # percent

# Custom: 版本记录这类页子比一封信长得多，二级标题是版本号、三级是「新增 / 变更 /
# 修复」，三级全按一级的字号排会糊成一片大字。按层级给字号，行高也收紧一档。
HEADING_POINT_SIZES = {1: TITLE_POINT_SIZE, 2: 15.5, 3: 12.5}
LOG_LINE_HEIGHT = 160    # percent
LOG_HEADING_GAP = 10     # 标题与下一段之间，像素
LOG_ITEM_GAP = 10        # 条目与条目之间，像素

# Custom: the letter sets its own font chain. Left to the system fallback, a
# plain 云 in the title is picked up by a Japanese face (Yu Gothic carries
# U+4E91) while the rest of the Chinese text falls back to 微软雅黑, so that one
# glyph comes out in a different shape and weight. Naming the Chinese face
# first pins every glyph of the letter to the same family.
LETTER_FONTS = ["Microsoft YaHei", "Segoe UI"]

# Custom: paragraph alignment markers. A line starting with >> is set flush
# right, ^^ centred. Kept as plain characters rather than HTML so the file
# stays readable and editable in 记事本.
ALIGN_MARKERS: tuple[tuple[str, Qt.AlignmentFlag], ...] = (
    (">>", Qt.AlignmentFlag.AlignRight),
    ("^^", Qt.AlignmentFlag.AlignHCenter),
)


class GuiWelcome(NDialog):
    """GUI: 云桴写作介绍 — the author's welcome letter.

    Custom: the letter can be edited in place. Whatever is saved goes to a
    file in the user's config folder; when that file exists it wins over the
    copy bundled with the app, so the text can be rewritten without anyone
    touching the code or rebuilding the package.

    The same window also shows the other stand-alone pages of text that live
    next to the letter (隐私与保护), so a new page is one markdown file plus
    one keyword argument, not another dialog.
    """

    LETTER_NAME = "欢迎信.md"
    ASSET_NAME = "text/welcome_zh.md"
    WINDOW_TITLE = "云桴写作介绍"

    def __init__(
        self,
        parent: QWidget,
        *,
        title: str = "",
        assetName: str = "",
        confName: str = "",
        readOnly: bool = False,
        dropSections: tuple[str, ...] = (),
        anchor: str = "",
    ) -> None:
        super().__init__(parent=parent)

        logger.debug("Create: GuiWelcome")

        # Custom: which page this instance shows. The defaults are the letter,
        # so every existing caller keeps working unchanged.
        self.letterTitle = title or self.WINDOW_TITLE
        self.letterAsset = assetName or self.ASSET_NAME
        self.letterConfName = confName or self.LETTER_NAME
        # Custom: 版本记录这类页子必须只显示随包那一份。配置目录里的同名副本
        # 会盖住它，用户误存一次旧记录，之后每次打开看到的都是旧的——主题文件
        # 就栽在这个覆盖顺序上，这里不再重演。
        self.letterReadOnly = readOnly
        # Custom: 二级标题里带这些字样的段落不出现在使用者面前。版本记录里有一
        # 段「未发布」，写给自己看，装到别人机器上就不该露出来。
        self.dropSections = dropSections
        # Custom: 打开时直接停在某个标题上。版本记录一页很长，使用者点进来要
        # 看的是手上这一版，不该让他自己往下翻。留空则照常停在页首。
        self.anchor = anchor
        self._anchored = False
        self._aligns: dict[str, Qt.AlignmentFlag] = {}
        self.setObjectName("GuiWelcome")

        self.setWindowTitle(self.letterTitle)
        self.resize(720, 780)

        # Reading View
        self.browser = QTextBrowser(self)
        self.browser.setOpenExternalLinks(True)
        self.browser.setFrameShape(QFrame.Shape.NoFrame)
        doc = self.browser.document()
        doc.setDocumentMargin(36)

        # Editing View
        self.editor = QPlainTextEdit(self)
        self.editor.setFrameShape(QFrame.Shape.NoFrame)
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        editFont = self.editor.font()
        editFont.setPointSizeF(editFont.pointSizeF() * 1.3)
        self.editor.setFont(editFont)

        self.stack = QStackedWidget(self)
        self.stack.addWidget(self.browser)
        self.stack.addWidget(self.editor)

        # Where the text comes from
        self.sourceLabel = QLabel(self)
        self.sourceLabel.setWordWrap(True)

        # Buttons
        # Custom: the letter is the author's own text, not the reader's. Only a
        # run from source (the author's dev copy) may rewrite it. A packaged
        # build shows the letter read-only: no 编辑 button, and no line pointing
        # at a file in the config folder.
        self.letterEditable = not getattr(sys, "frozen", False) and not self.letterReadOnly
        # Custom: the 编辑 button must not exist at all in a packaged build. A
        # child widget that is only kept out of the layout is still shown by
        # Qt, and it lands at the top-left of the page, over the text. Create
        # it only when the letter really is editable.
        self.btnEdit: QPushButton | None = None
        self.btnSave = QPushButton(self.tr("保存"), self)
        self.btnSave.clicked.connect(self._saveLetter)
        self.btnCancel = QPushButton(self.tr("取消"), self)
        self.btnCancel.clicked.connect(self._cancelEditing)
        self.btnClose = SHARED.theme.getStandardButton(nwStandardButton.CLOSE, self)
        self.btnClose.clicked.connect(self.closeDialog)

        self.btnBox = QDialogButtonBox(self)
        if self.letterEditable:
            self.btnEdit = QPushButton(self.tr("编辑"), self)
            self.btnEdit.clicked.connect(self._startEditing)
            self.btnBox.addButton(self.btnEdit, QtRoleAction)
        self.btnBox.addButton(self.btnSave, QtRoleAction)
        self.btnBox.addButton(self.btnCancel, QtRoleAction)
        self.btnBox.addButton(self.btnClose, QtRoleDestruct)

        self.outerBox = QVBoxLayout()
        self.outerBox.setContentsMargins(12, 12, 12, 12)
        self.outerBox.addWidget(self.stack)
        self.outerBox.addWidget(self.sourceLabel)
        self.outerBox.addWidget(self.btnBox)

        self.setLayout(self.outerBox)
        self.setSizeGripEnabled(False)

        self._loadLetter()
        self._setEditing(False)

        logger.debug("Ready: GuiWelcome")

    ##
    #  Internal Functions
    ##

    def _customPath(self):
        """Return where the editable copy of the letter lives."""
        return CONFIG.confPath(self.letterConfName)

    def _loadLetter(self) -> None:
        """Read the letter from the config folder, or fall back to the bundle."""
        custom = self._customPath()
        builtin = CONFIG.assetPath(self.letterAsset)
        if not self.letterReadOnly and custom.is_file():
            text = custom.read_text(encoding="utf-8")
            source = "正在显示你的自定义版本。文件：{0}".format(custom)
        elif builtin.is_file():
            text = builtin.read_text(encoding="utf-8")
            if self.letterEditable:
                source = "正在显示随包内置版本。点「编辑」改一份，会存到：{0}".format(custom)
            else:
                # Custom: a packaged build has no 编辑 button, so the line
                # must not point at a file or at a button that is not there.
                source = "正在显示随包内置版本。"
        else:
            text = "没有找到这份文字。"
            source = "内置版本缺失：{0}".format(builtin)

        # Custom: setMarkdown() cannot align a paragraph, so a line may start
        # with >> (right) or ^^ (centre). The markers are taken off before the
        # markdown is parsed and the alignment is applied per block afterwards.
        # The editor keeps the original text, so the markers stay visible and
        # editable there.
        text = self._dropSections(text)
        plain, self._aligns = self._splitAlignment(text)
        self.browser.setMarkdown(plain)
        self._applyLetterStyle()
        self.editor.setPlainText(text)
        if self.letterEditable:
            # Custom: the marker syntax is not discoverable from the page, so
            # the line that is already about editing also names it.
            source = source + "　行首加 >> 右对齐、^^ 居中。"
        self.sourceLabel.setText(source)
        self.sourceLabel.setVisible(self.letterEditable)

    def _dropSections(self, text: str) -> str:
        """Remove whole second-level sections whose heading carries a keyword."""
        if not self.dropSections:
            return text
        keep: list[str] = []
        skip = False
        for line in text.splitlines():
            if line.startswith("## "):
                skip = any(word in line for word in self.dropSections)
            if not skip:
                keep.append(line)
        return "\n".join(keep)

    def _splitAlignment(self, text: str) -> tuple[str, dict[str, Qt.AlignmentFlag]]:
        """Strip the paragraph alignment markers and map the text to a flag."""
        out: list[str] = []
        aligns: dict[str, Qt.AlignmentFlag] = {}
        for line in text.splitlines():
            body = line.lstrip()
            for marker, flag in ALIGN_MARKERS:
                if body.startswith(marker):
                    body = body[len(marker):].lstrip()
                    if body:
                        aligns[body] = flag
                    out.append(body)
                    break
            else:
                out.append(line)
        return "\n".join(out), aligns

    def _applyLetterStyle(self) -> None:
        """Lay the letter out like a book page.

        Green title, body text larger than the app default, and a loose
        leading, matching the reading look the author asked for. The formats
        are applied to whole blocks rather than to single fragments: a format
        set while the block is being walked makes the fragment iterator skip
        ahead, and the skipped run keeps its old look.
        """
        doc = self.browser.document()
        # Custom: 标题的绿在原主题里是定值，深色主题下几乎压在底色上看不出来。
        # 底色偏暗时换一支亮一点的绿，两套主题都读得清。
        base = self.palette().color(QPalette.ColorRole.Base)
        titleColour = TITLE_COLOR if base.lightness() > 128 else TITLE_COLOR_DARK
        bodyHeight = LOG_LINE_HEIGHT if self.letterReadOnly else BODY_LINE_HEIGHT
        bodyGap = LOG_ITEM_GAP if self.letterReadOnly else 16
        headingGap = LOG_HEADING_GAP if self.letterReadOnly else 24

        block = doc.begin()
        while block.isValid():
            bfmt = block.blockFormat()
            level = bfmt.headingLevel()
            isHeading = level > 0
            bfmt.setLineHeight(
                TITLE_LINE_HEIGHT if isHeading else bodyHeight,
                int(QTextBlockFormat.LineHeightTypes.ProportionalHeight.value),
            )
            bfmt.setTopMargin(18 if isHeading else 0)
            bfmt.setBottomMargin(headingGap if isHeading else bodyGap)

            flag = self._aligns.get(block.text().strip())
            if flag is not None:
                bfmt.setAlignment(flag)

            cursor = QTextCursor(block)
            cursor.mergeBlockFormat(bfmt)

            cfmt = QTextCharFormat()
            cfmt.setFontFamilies(LETTER_FONTS)
            if isHeading:
                # 三级是「新增 / 变更 / 修复」这类分类标签，绿色但压一档透明度，
                # 一行一处，扫读时能一眼分出分类，又不至于喧宾夺主。
                cfmt.setForeground(QBrush(QColor(titleColour)))
                cfmt.setFontWeight(
                    QFont.Weight.Bold if level <= 2 else QFont.Weight.DemiBold
                )
                cfmt.setFontPointSize(
                    HEADING_POINT_SIZES.get(level, TITLE_POINT_SIZE)
                )
            else:
                cfmt.setFontPointSize(BODY_POINT_SIZE)

            span = QTextCursor(block)
            span.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            span.movePosition(
                QTextCursor.MoveOperation.EndOfBlock,
                QTextCursor.MoveMode.KeepAnchor,
            )
            span.mergeCharFormat(cfmt)

            block = block.next()

    def _setEditing(self, state: bool) -> None:
        """Switch between reading and editing."""
        self.stack.setCurrentIndex(1 if state else 0)
        # Custom: a packaged build never creates the 编辑 button, so there is
        # nothing to show or hide here.
        if self.btnEdit is not None:
            self.btnEdit.setVisible(not state)
        self.btnClose.setVisible(not state)
        self.btnSave.setVisible(state)
        self.btnCancel.setVisible(state)
        if state:
            self.editor.setFocus()

    def _startEditing(self) -> None:
        self._setEditing(True)

    def _cancelEditing(self) -> None:
        self._loadLetter()
        self._setEditing(False)

    def _saveLetter(self) -> None:
        """Write the edited text to the config folder and reload it."""
        custom = self._customPath()
        try:
            custom.parent.mkdir(parents=True, exist_ok=True)
            # Custom: write CRLF. The file is meant to be opened and edited in
            # Windows 记事本, and a file saved with bare LF shows up as one long
            # line there. The editor gives LF, the newline argument converts.
            custom.write_text(
                self.editor.toPlainText(),
                encoding="utf-8",
                newline="\r\n",
            )
        except OSError:
            logger.error("Failed to write the welcome letter to '%s'", custom)
            self.sourceLabel.setText("保存失败，文件写不进去：{0}".format(custom))
            return
        self._loadLetter()
        self._setEditing(False)

    def showEvent(self, event: QShowEvent) -> None:
        """Custom: roll to the anchor block once the page is laid out.

        The scroll can only be computed after the document has a layout, which
        does not exist until the widget is shown. Doing it once is enough; a
        second show event would undo the reader's own scrolling.
        """
        super().showEvent(event)
        if self._anchored or not self.anchor:
            return
        self._anchored = True
        doc = self.browser.document()
        layout = doc.documentLayout()
        if layout is None:
            return
        block = doc.begin()
        while block.isValid():
            if self.anchor in block.text():
                self.browser.verticalScrollBar().setValue(
                    int(layout.blockBoundingRect(block).top())
                )
                return
            block = block.next()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Extend the close event."""
        logger.debug("Close: GuiWelcome")
        super().closeEvent(event)
