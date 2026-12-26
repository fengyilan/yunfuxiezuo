"""
novelWriter - QTextDocument to Text Converter
=============================================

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

from typing import TYPE_CHECKING

from PyQt6.QtGui import (
    QFont,
    QFontMetricsF,
    QTextCharFormat,
    QTextDocument,
    QTextListFormat,
    QTextTable,
    QTextTableCell,
)

from novelwriter import CONFIG
from novelwriter.constants import nwShortcode, nwUnicode
from novelwriter.types import (
    QtAlignAbsolute,
    QtAlignHCenter,
    QtAlignLeft,
    QtAlignRight,
    QtLayoutRTL,
    QtVAlignSub,
    QtVAlignSuper,
)

if TYPE_CHECKING:
    from PyQt6.QtGui import QTextBlock

logger = logging.getLogger(__name__)

SHORTCODES = {
    "bold": (nwShortcode.BOLD_O, nwShortcode.BOLD_C),
    "italic": (nwShortcode.ITALIC_O, nwShortcode.ITALIC_C),
    "strike": (nwShortcode.STRIKE_O, nwShortcode.STRIKE_C),
    "underline": (nwShortcode.ULINE_O, nwShortcode.ULINE_C),
    "sup": (nwShortcode.SUP_O, nwShortcode.SUP_C),
    "sub": (nwShortcode.SUB_O, nwShortcode.SUB_C),
}


# Nesting order for wrapping active formats, innermost first. Italic
# must be innermost of the three Markdown-eligible formats.
MARKDOWN_FMTS = ("underline", "sub", "sup", "italic", "strike", "bold")
MARKDOWN_TAGS = {
    "italic": "_",
    "strike": "~~",
}

UNORDERED_LISTS = (
    QTextListFormat.Style.ListDisc,
    QTextListFormat.Style.ListCircle,
    QTextListFormat.Style.ListSquare,
)


def _markdownTag(name: str) -> str:
    """Return the Markdown tag for a given format name."""
    if name == "bold":
        return "*" if CONFIG.singleStarBold else "**"
    return MARKDOWN_TAGS.get(name, "")


def _isWordChar(char: str) -> bool:
    """Check if a character counts as a word character."""
    return char.isalnum() or char == "_"


class FromQTextDocument:
    """Core: Convert a QTextDocument to novelWriter's Text Format."""

    __slots__ = ("_alignFont", "_document", "_preserveSoftBreak", "_result")

    def __init__(self, document: QTextDocument) -> None:

        # Internal Variables
        self._document = document
        self._result: list[str] = []

        # Settings
        self._preserveSoftBreak = True
        self._alignFont: QFont | None = None

    ##
    #  Setters
    ##

    def setPreserveSoftBreak(self, state: bool) -> None:
        """Set whether soft line breaks should be preserved as hard
        line breaks, or collapsed into a single space.
        """
        self._preserveSoftBreak = state

    def setAlignFont(self, font: QFont | None) -> None:
        """Custom: set the font used to work out the column widths of a
        text table. Without a font, columns are not padded.
        """
        self._alignFont = QFont(font) if font is not None else None

    ##
    #  Methods
    ##

    def convertText(self) -> str:
        """Convert the document one block at a time. Yields the number
        of blocks processed so far as a progress counter.
        """
        self._result = []
        rootFrame = self._document.rootFrame()
        hasTable = rootFrame is not None and any(
            isinstance(frame, QTextTable) for frame in rootFrame.childFrames()
        )
        if hasTable and rootFrame is not None:
            # Custom: walk the frame order instead of the block chain so that
            # a pasted table can be rebuilt as a pipe-delimited text table
            # instead of being flattened into loose paragraphs.
            frameIt = rootFrame.begin()
            while not frameIt.atEnd():
                if isinstance(table := frameIt.currentFrame(), QTextTable):
                    self._addTable(table)
                elif (block := frameIt.currentBlock()).isValid():
                    self._addBlock(block)
                frameIt += 1
        else:
            block = self._document.begin()
            while block.isValid():
                self._addBlock(block)
                block = block.next()

        return "\n".join(self._result)

    ##
    #  Internal Functions
    ##

    def _addBlock(self, block: QTextBlock) -> None:
        """Add a single text block to the result."""
        if (level := block.blockFormat().headingLevel()) > 0:
            self._addHeading(block, level)
        elif block.textList():
            self._addListItem(block)
        else:
            self._addParagraph(block)

    def _addTable(self, table: QTextTable) -> None:
        """Custom: add a table as a pipe-delimited text table. Only regular
        grids are supported; merged cells repeat the content of the cell
        they are merged with. Columns that are empty in every row are
        dropped, as those are usually layout artefacts of the source.
        """
        nRows = table.rows()
        nCols = table.columns()
        if nRows < 1 or nCols < 1:
            return

        # Collect the text of every cell
        rows: list[list[str]] = []
        for row in range(nRows):
            rows.append([self._cellText(table.cellAt(row, col)) for col in range(nCols)])

        # Drop columns that carry no text at all
        keep = [col for col in range(nCols) if any(row[col].strip() for row in rows)]
        if not keep:
            return
        rows = [[row[col] for col in keep] for row in rows]
        nCols = len(keep)

        # Pad the cells so that the columns line up in the editor font
        metrics = QFontMetricsF(self._alignFont) if self._alignFont is not None else None
        if metrics is not None:
            spaceWidth = metrics.horizontalAdvance(" ") or 1.0
            dashWidth = metrics.horizontalAdvance("-") or 1.0
            widths = [
                max(metrics.horizontalAdvance(row[col]) for row in rows) for col in range(nCols)
            ]
            padding: list[list[str]] = []
            for row in rows:
                cells = []
                for col, text in enumerate(row):
                    gap = widths[col] - metrics.horizontalAdvance(text)
                    cells.append(text + " " * max(0, round(gap / spaceWidth)))
                padding.append(cells)
            separators = ["-" * max(3, round(widths[col] / dashWidth)) for col in range(nCols)]
        else:
            padding = [list(row) for row in rows]
            separators = ["---"] * nCols

        for row, cells in enumerate(padding):
            self._result.append("| " + " | ".join(cells) + " |")
            if row == 0:
                self._result.append("| " + " | ".join(separators) + " |")

    def _cellText(self, cell: QTextTableCell) -> str:
        """Custom: collect the text of all blocks inside a table cell."""
        if not cell.isValid():
            return ""

        firstBlock = cell.firstCursorPosition().block()
        lastBlock = cell.lastCursorPosition().block()
        texts: list[str] = []
        block = firstBlock
        while block.isValid():
            # Alignment markers are skipped on purpose, they would corrupt
            # the columns of the text table.
            text = self._formatBlock(block).replace("\n", " ").strip()
            if text:
                texts.append(text)
            if block == lastBlock:
                break
            block = block.next()

        return " ".join(texts)

    def _addHeading(self, block: QTextBlock, level: int) -> None:
        """Add a heading block to the result."""
        text = self._resolveSoftBreaks(block.text())
        if level <= 4:
            self._result.append(f"{'#' * level} {text}")
        else:
            bold = "*" if CONFIG.singleStarBold else "**"
            self._result.append(f"{bold}{text}{bold}")
        self._result.append("")

    def _addParagraph(self, block: QTextBlock) -> None:
        """Add a regular text block to the result."""
        text = self._formatBlock(block)
        if text.strip():
            self._result.append(self._applyAlignment(block, text))
        self._result.append("")

    def _addListItem(self, block: QTextBlock) -> None:
        """Add a list item block to the result. Nested lists are
        flattened, and a list only ends when the list type changes.
        """
        marker = self._listMarker(block)
        text = self._formatBlock(block)
        if text.strip():
            self._result.append(f"{marker}{text.strip()}")
        if self._listMarker(block.next()) != marker:
            self._result.append("")

    def _listMarker(self, block: QTextBlock) -> str:
        """Return the list marker for a block, if it is a list item."""
        if block.isValid() and (qList := block.textList()):
            return "* " if qList.format().style() in UNORDERED_LISTS else "#. "
        return ""

    def _applyAlignment(self, block: QTextBlock, text: str) -> str:
        """Wrap aligned paragraphs in novelWriter's alignment markers.
        Alignment to the leading side of the text direction is the
        default and is left as-is.
        """
        align = block.blockFormat().alignment()
        if align & QtAlignHCenter:
            return f">> {text} <<"

        rtl = block.textDirection() == QtLayoutRTL
        if align & (QtAlignLeft if rtl and align & QtAlignAbsolute else QtAlignRight):
            return f"{text} <<" if rtl else f">> {text}"

        return text

    def _resolveSoftBreaks(self, text: str) -> str:
        """Convert soft line break characters to either a Markdown
        hard line break, or a single space.
        """
        if self._preserveSoftBreak:
            return text.replace(nwUnicode.U_LSEP, "\n")
        return text.replace(nwUnicode.U_LSEP, " ")

    def _formatBlock(self, block: QTextBlock) -> str:
        """Format the text of a block, applying inline formatting to
        each of its fragments. Adjacent Qt fragments that carry the
        same effective formatting are merged first, as Qt's HTML
        round trip can split a single formatted run into several
        fragments that differ only in formatting-irrelevant
        properties like anchors (see #2978).
        """
        blockText = block.text()
        merged: list[tuple[str, dict[str, bool]]] = []
        it = block.begin()
        while not it.atEnd():
            if (frag := it.fragment()).isValid():  # pragma: no branch
                text = frag.text()
                active = self._activeFormats(frag.charFormat())
                if merged and merged[-1][1] == active:
                    prevText, _ = merged[-1]
                    merged[-1] = (prevText + text, active)
                else:
                    merged.append((text, active))
            it += 1

        parts = []
        offset = 0
        for text, active in merged:
            parts.append(self._formatFragment(text, offset, blockText, active))
            offset += len(text)

        return self._resolveSoftBreaks("".join(parts))

    def _activeFormats(self, cFormat: QTextCharFormat) -> dict[str, bool]:
        """Extract the set of Markdown-relevant formats that are
        active for a given character format.
        """
        align = cFormat.verticalAlignment()
        return {
            "underline": cFormat.fontUnderline(),
            "sub": align == QtVAlignSub,
            "sup": align == QtVAlignSuper,
            "strike": cFormat.fontStrikeOut(),
            "italic": cFormat.fontItalic(),
            "bold": cFormat.fontWeight() >= QFont.Weight.Bold,
        }

    def _formatFragment(self, text: str, start: int, blockText: str, active: dict[str, bool]) -> str:
        """Wrap a single formatted text fragment in the appropriate
        Markdown syntax or novelWriter shortcode.
        """
        core = text.strip()
        if not core:
            return text

        lead = text[: len(text) - len(text.lstrip())]
        trail = text[len(lead) + len(core) :]

        coreStart = start + len(lead)
        coreEnd = coreStart + len(core)
        cleanEdges = (coreStart == 0 or not _isWordChar(blockText[coreStart - 1])) and (
            coreEnd >= len(blockText) or not _isWordChar(blockText[coreEnd])
        )

        for name in MARKDOWN_FMTS:
            if not active[name]:
                continue
            if name in ("bold", "italic", "strike") and cleanEdges:
                tag = _markdownTag(name)
                core = f"{tag}{core}{tag}"
            else:
                cOpen, cClose = SHORTCODES[name]
                core = f"{cOpen}{core}{cClose}"

        return f"{lead}{core}{trail}"
