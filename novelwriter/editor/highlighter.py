"""
novelWriter - GUI Syntax Highlighter
====================================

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
import os
import re

from time import time
from typing import TYPE_CHECKING, cast

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor, QSyntaxHighlighter, QTextCharFormat, QTextDocument

from novelwriter import CONFIG, SHARED
from novelwriter.common import checkInt, utf16CharMap
from novelwriter.constants import nwUnicode
from novelwriter.editor.textblock import T_TextMetaList, TextBlockData
from novelwriter.enum import nwComment
from novelwriter.text.formats import processComment
from novelwriter.text.patterns import REGEX_PATTERNS, DialogParser
from novelwriter.types import QtFontBold, QtTextUserProperty

if TYPE_CHECKING:
    from novelwriter.editor.editordocument import GuiTextDocument

logger = logging.getLogger(__name__)


BLOCK_NONE = 0
BLOCK_TEXT = 1
BLOCK_META = 2
BLOCK_TITLE = 4

MAX_BLOCK_LENGTH = 20000

# Custom: paired shortcodes and the content format each one wraps around the
# text between its tags. novelWriter already renders these in the document
# viewer and in export through the tokenizer, so the same eight pairs are
# mirrored here with a single non-greedy inner group. Unclosed tags simply
# do not match, and stay as dimmed markers.
_SC_PAIRS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)(\[b\])(.+?)(\[/b\])"), "bold"),
    (re.compile(r"(?i)(\[i\])(.+?)(\[/i\])"), "italic"),
    (re.compile(r"(?i)(\[s\])(.+?)(\[/s\])"), "strike"),
    (re.compile(r"(?i)(\[u\])(.+?)(\[/u\])"), "scUline"),
    (re.compile(r"(?i)(\[m\])(.+?)(\[/m\])"), "mark"),
    (re.compile(r"(?i)(\[sup\])(.+?)(\[/sup\])"), "scSup"),
    (re.compile(r"(?i)(\[sub\])(.+?)(\[/sub\])"), "scSub"),
]


class GuiDocHighlighter(QSyntaxHighlighter):
    """GUI: Editor Syntax Highlighter."""

    __slots__ = (
        "_cmnRules",
        "_dialogParser",
        "_hideCmnRules",
        "_hideMinRules",
        "_hideStyles",
        "_hideTxtRules",
        "_hStyles",
        "_isInactive",
        "_isNovel",
        "_markupHiding",
        "_minRules",
        "_replaceKeys",
        "_replaceNoCase",
        "_revealBlocks",
        "_tHandle",
        "_txtRules",
    )

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)

        logger.debug("Create: GuiDocHighlighter")

        self._tHandle = None
        self._isNovel = False
        self._isInactive = False
        self._replaceKeys: frozenset[str] = frozenset()
        self._replaceNoCase = False

        self._hStyles: dict[str, QTextCharFormat] = {}
        self._hideStyles: dict[str, QTextCharFormat] = {}
        self._hideMinRules: list[tuple[re.Pattern, dict[int, QTextCharFormat]]] = []
        self._hideTxtRules: list[tuple[re.Pattern, dict[int, QTextCharFormat]]] = []
        self._hideCmnRules: list[tuple[re.Pattern, dict[int, QTextCharFormat]]] = []
        self._markupHiding = False
        self._revealBlocks: frozenset[int] = frozenset()
        self._minRules: list[tuple[re.Pattern, dict[int, QTextCharFormat]]] = []
        self._txtRules: list[tuple[re.Pattern, dict[int, QTextCharFormat]]] = []
        self._cmnRules: list[tuple[re.Pattern, dict[int, QTextCharFormat]]] = []

        self._dialogParser = DialogParser()

        self.initHighlighter()

        logger.debug("Ready: GuiDocHighlighter")

    def initHighlighter(self) -> None:
        """Initialise the syntax highlighter, setting all the colour
        rules and building the RegExes.
        """
        logger.debug("Setting up highlighting rules")
        syntax = SHARED.theme.syntaxTheme

        colEmph = syntax.emph if CONFIG.highlightEmph else None
        fmtCodes = "dot" if CONFIG.dottedModCodes else ""

        # Map to Qt's fixed relative font sizes for heading
        h1Size = 4 if CONFIG.scaleHeadings else None
        h2Size = 3 if CONFIG.scaleHeadings else None
        h3Size = 2 if CONFIG.scaleHeadings else None
        h4Size = 1 if CONFIG.scaleHeadings else None

        # Create Character Formats
        self._addCharFormat("text", syntax.text)
        self._addCharFormat("header1", syntax.head, "b", h1Size)
        self._addCharFormat("header2", syntax.head, "b", h2Size)
        self._addCharFormat("header3", syntax.head, "b", h3Size)
        self._addCharFormat("header4", syntax.head, "b", h4Size)
        self._addCharFormat("head1h", syntax.headH, "b", h1Size)
        self._addCharFormat("head2h", syntax.headH, "b", h2Size)
        self._addCharFormat("head3h", syntax.headH, "b", h3Size)
        self._addCharFormat("head4h", syntax.headH, "b", h4Size)
        self._addCharFormat("bold", colEmph, "b")
        self._addCharFormat("italic", colEmph, "i")
        self._addCharFormat("strike", syntax.hidden, "s")
        self._addCharFormat("mark", syntax.mark, "bg")
        self._addCharFormat("nobreak", syntax.space, "bg")
        self._addCharFormat("altdialog", syntax.dialA)
        self._addCharFormat("dialog", syntax.dialN)
        self._addCharFormat("replace", syntax.repTag, fmtCodes)
        self._addCharFormat("hidden", syntax.hidden)
        self._addCharFormat("markup", syntax.hidden)
        # Line-start list markers get their own format so they can be
        # shrunk away while the editor draws the bullet or the number in
        # the margin instead
        self._addCharFormat("listmark", syntax.code, fmtCodes)
        # Line-start markers: hidden by losing colour only, so the text
        # keeps its position instead of sliding sideways
        self._addCharFormat("markupKeep", syntax.hidden)
        self._addCharFormat("link", syntax.link, "u")
        self._addCharFormat("note", syntax.note)
        self._addCharFormat("code", syntax.code, fmtCodes)
        self._addCharFormat("keyword", syntax.key)
        self._addCharFormat("tag", syntax.tag, "u")
        self._addCharFormat("modifier", syntax.mod, fmtCodes)
        self._addCharFormat("value", syntax.val, fmtCodes)
        self._addCharFormat("optional", syntax.opt)
        self._addCharFormat("invalid", None, "err")
        # Custom: the text wrapped in a paired shortcode must carry the real
        # formatting, not just lose its tags. [b]/[i]/[s]/[m] reuse the
        # markdown content formats so both syntaxes look identical; [u],
        # [sup] and [sub] have no markdown counterpart and need their own.
        self._addCharFormat("scSup", None, "sup")
        self._addCharFormat("scSub", None, "sub")
        self._addCharFormat("scUline", None, "u")

        # Custom: _minRules must be cleared alongside the other two. The
        # minimal rule list was the only one appended to without being
        # reset, so every re-init (theme switch, settings apply) stacked a
        # second copy on top of the first. The old copies still point at
        # the character formats of the previous pass, and _buildHideTables
        # recognises marker formats by object identity, so the duplicated
        # rules kept rendering the visible marker colour and the hiding
        # never took effect on documents using the minimal ruleset. Neither
        # the plain colouring nor the duplicate scan noticed, since both
        # copies paint the same colour.
        self._minRules.clear()
        self._txtRules.clear()
        self._cmnRules.clear()

        self._dialogParser.initParser()

        # Non-Breaking Spaces
        rxRule = re.compile(f"[{nwUnicode.U_NBSP}{nwUnicode.U_THNBSP}]+")
        hlRule = {
            0: self._hStyles["nobreak"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Alt Dialogue
        if rxRule := REGEX_PATTERNS.altDialogStyle:
            hlRule = {
                0: self._hStyles["altdialog"],
            }
            self._txtRules.append((rxRule, hlRule))

        # Markdown Italic
        rxRule = REGEX_PATTERNS.markdownItalic
        hlRule = {
            1: self._hStyles["markup"],
            2: self._hStyles["italic"],
            3: self._hStyles["markup"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Markdown Bold
        rxRule = REGEX_PATTERNS.markdownBold
        hlRule = {
            1: self._hStyles["markup"],
            2: self._hStyles["bold"],
            3: self._hStyles["markup"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Markdown Strikethrough
        rxRule = REGEX_PATTERNS.markdownStrike
        hlRule = {
            1: self._hStyles["markup"],
            2: self._hStyles["strike"],
            3: self._hStyles["markup"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Markdown Highlight
        rxRule = REGEX_PATTERNS.markdownMark
        hlRule = {
            1: self._hStyles["markup"],
            2: self._hStyles["mark"],
            3: self._hStyles["markup"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Markdown Link
        rxRule = REGEX_PATTERNS.markdownLink
        hlRule = {
            1: self._hStyles["markup"],
            2: self._hStyles["value"],
            3: self._hStyles["markup"],
            4: self._hStyles["markup"],
            5: self._hStyles["markup"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Shortcodes
        rxRule = REGEX_PATTERNS.shortcodePlain
        hlRule = {
            1: self._hStyles["markup"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Shortcodes w/Value
        rxRule = REGEX_PATTERNS.shortcodeValue
        hlRule = {
            1: self._hStyles["markup"],
            2: self._hStyles["value"],
            3: self._hStyles["markup"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Custom: paired shortcodes. The rule tables only knew the tags as
        # standalone tokens, so hiding markup made [sup]/[/sup] invisible and
        # left the text between them as plain characters: the same line read
        # "人物核心2" in the editor and "人物核心²" in the document viewer,
        # which is the mismatch that made the four shortcodes look broken.
        # Wrapping formats around the inner group closes that gap.
        for rxRule, fmtName in _SC_PAIRS:
            hlRule = {
                1: self._hStyles["markup"],
                2: self._hStyles[fmtName],
                3: self._hStyles["markup"],
            }
            self._minRules.append((rxRule, hlRule))
            self._txtRules.append((rxRule, hlRule))
            self._cmnRules.append((rxRule, hlRule))

        # URLs
        rxRule = REGEX_PATTERNS.url
        hlRule = {
            0: self._hStyles["link"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # Alignment Tags
        rxRule = re.compile(r"(^>{1,2}|<{1,2}$)")
        hlRule = {
            1: self._hStyles["markupKeep"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))

        # 五级及以上标题：这套方言只有 h1~h4，##### 不是真标题，但一串
        # 井号露在正文里比什么都显眼，按行首标记透明处理（保宽不横移）
        rxRule = re.compile(r"(^#{5,})")
        hlRule = {
            1: self._hStyles["markupKeep"],
        }
        self._minRules.append((rxRule, hlRule))
        self._txtRules.append((rxRule, hlRule))
        self._cmnRules.append((rxRule, hlRule))

        # The alternative tables used to hide markup markers
        self._buildHideTables()

    ##
    #  Setters
    ##

    def setHandle(self, tHandle: str) -> None:
        """Set the handle of the currently highlighted document."""
        self._tHandle = tHandle
        self._isNovel = False
        self._isInactive = False
        if item := SHARED.project.tree[tHandle]:
            self._isNovel = item.isDocumentLayout()
            self._isInactive = item.isInactiveClass()
        self.updateReplaceKeys()
        logger.debug("Syntax highlighter enabled for item '%s'", tHandle)

    def updateReplaceKeys(self) -> bool:
        """Update the auto-replace keys, and return True if changed."""
        noCase = SHARED.project.data.autoReplaceIgnoreCase
        if noCase:
            keys = frozenset(k.lower() for k in SHARED.project.data.autoReplace)
        else:
            keys = frozenset(SHARED.project.data.autoReplace)
        if keys != self._replaceKeys or noCase != self._replaceNoCase:
            self._replaceKeys = keys
            self._replaceNoCase = noCase
            return True
        return False

    def setMarkupHiding(self, state: bool) -> None:
        """Enable or disable hiding of markup markers. When disabled,
        the highlighter behaves exactly as it always has.
        """
        self._markupHiding = state

    @property
    def revealBlocks(self) -> frozenset[int]:
        """The block numbers whose markup markers are kept visible."""
        return self._revealBlocks

    def setRevealBlocks(self, blocks: frozenset[int]) -> None:
        """Set the blocks whose markup markers must stay visible. Only
        the blocks that changed are re-highlighted, so moving the cursor
        costs two block repaints, not a document reflow.
        """
        if blocks == self._revealBlocks:
            return
        previous = self._revealBlocks
        self._revealBlocks = blocks
        if (document := self.document()) is not None:  # pragma: no branch
            for number in previous.symmetric_difference(blocks):
                if (block := document.findBlockByNumber(number)).isValid():
                    self.rehighlightBlock(block)

    ##
    #  Methods
    ##

    def rehighlight(self) -> None:
        """Mark the document layout busy before a full rehighlight."""
        doc = cast("GuiTextDocument", self.document())
        if hasattr(doc, "markLayoutBusy"):
            doc.markLayoutBusy()
        super().rehighlight()

    def rehighlightByType(self, cType: int) -> None:
        """Loop through all blocks and re-highlight those of a given
        content type.
        """
        if document := self.document():  # pragma: no branch
            tStart = time()
            block = document.begin()
            while block.isValid():
                if block.userState() & cType > 0:
                    self.rehighlightBlock(block)
                block = block.next()
            logger.debug("Document highlighted in %.3f ms", (1000 * (time() - tStart)))

    ##
    #  Highlight Block
    ##

    def highlightBlock(self, text: str) -> None:
        """Highlight a block. Markup markers are swapped for an
        invisible format on every block that doesn't hold the cursor or
        the selection, so that only the block being edited shows its
        source. The text itself is never touched, only its formatting.
        """
        # Custom: 隐藏链路诊断，设 NW_HL_DIAG=1 才启用（2026-12-24）
        if os.environ.get("NW_HL_DIAG") == "1":
            try:
                _b = self.currentBlock().blockNumber()
                with open(os.path.join(os.environ.get("TEMP", "."), "nw_hl_probe.log"), "a", encoding="utf-8") as _fh:
                    _fh.write("ENTRY b=%d hide=%s inReveal=%s hideStyles=%d txt=%r\n" % (
                        _b, self._markupHiding, _b in self._revealBlocks, len(self._hideStyles), text[:30]))
            except Exception:
                pass
        styles = self._hStyles
        minRules = self._minRules
        txtRules = self._txtRules
        cmnRules = self._cmnRules
        try:
            if self._markupHiding and self.currentBlock().blockNumber() not in self._revealBlocks:
                self._hStyles = self._hideStyles
                self._minRules = self._hideMinRules
                self._txtRules = self._hideTxtRules
                self._cmnRules = self._hideCmnRules
            self._highlightBlock(text)
        finally:
            self._hStyles = styles
            self._minRules = minRules
            self._txtRules = txtRules
            self._cmnRules = cmnRules

        # Custom: 隐藏链路诊断（同上）
        if os.environ.get("NW_HL_DIAG") == "1" and any(
            t in text for t in ("**", "==", "~~", "[u]", "[sup]", "[sub]", "[m]", "[b]", "[i]", "[s]")
        ):
            try:
                _b2 = self.currentBlock().blockNumber()
                _i = -1
                for _t in ("**", "==", "~~", "[u]", "[sup]", "[sub]", "[m]", "[b]", "[i]", "[s]"):
                    _i = text.find(_t)
                    if _i >= 0:
                        break
                _mi = max(0, len(text) - 1)
                with open(os.path.join(os.environ.get("TEMP", "."), "nw_hl_probe.log"), "a", encoding="utf-8") as _fh2:
                    for _o in (0, 1, 2):
                        _cf = self.format(min(_i + _o, _mi))
                        _c = _cf.foreground().color()
                        _fh2.write("  AFTER b=%d pos=%d pt=%.2f alpha=%d hide=%s inReveal=%s t=%r\n" % (
                            _b2, _i + _o, _cf.fontPointSize(), _c.alpha(), self._markupHiding,
                            _b2 in self._revealBlocks, text[max(0, _i):_i + 6]))
            except Exception:
                pass

    def _highlightBlock(self, text: str) -> None:
        """Highlight a single block. Prefer to check first character for
        all formats that are defined by their initial characters. This
        is significantly faster than running the regex checks used for
        text paragraphs.
        """
        self.setCurrentBlockState(BLOCK_NONE)
        if self._tHandle is None or not text:
            self._clearBlockData()
            return

        origLen = len(text)
        blockLen = self.currentBlock().length()
        if origLen > MAX_BLOCK_LENGTH:
            text = text[:MAX_BLOCK_LENGTH]

        utf16Map = None
        if blockLen > origLen + 1:
            # If the lengths are different, the line contains 4 byte
            # Unicode characters, and we must use a map between Python
            # string indices and the UTF-16 indices used by Qt, where a
            # 4 byte character occupies two slots. See #2449.
            utf16Map = utf16CharMap(text)

        offset = 0
        rules = None
        if text.startswith("@"):  # Keywords and commands
            self.setCurrentBlockState(BLOCK_META)
            index = SHARED.project.index
            isValid, bits, loc = index.scanThis(text)
            isGood = index.checkThese(bits, self._tHandle)
            meta: T_TextMetaList = []
            if isValid:
                for n, bit in enumerate(bits):
                    pos = utf16Map[loc[n]] if utf16Map else loc[n]
                    length = utf16Map[loc[n] + len(bit)] - pos if utf16Map else len(bit)
                    if n == 0 and isGood[n]:
                        self.setFormat(pos, length, self._hStyles["keyword"])
                    elif isGood[n] and not self._isInactive:
                        a, b = index.parseValue(bit)
                        aLen = utf16Map[loc[n] + len(a)] - pos if utf16Map else len(a)
                        self.setFormat(pos, aLen, self._hStyles["tag"])
                        meta.append((pos, pos + aLen, a, "tag"))
                        if b:
                            bLen = utf16Map[loc[n] + len(b)] - pos if utf16Map else len(b)
                            self.setFormat(pos + length - bLen, bLen, self._hStyles["optional"])
                    elif not self._isInactive:
                        self.setFormat(pos, length, self._hStyles["invalid"])

            # We never want to run the spell checker on keyword/values,
            # so we clear the cached check text and force a return here,
            # but the tag positions are kept for the hover card
            data = self.currentBlockUserData()
            if not isinstance(data, TextBlockData):
                data = TextBlockData()
                self.setCurrentBlockUserData(data)
            data.clear()
            data.setMetaData(meta)
            return

        elif text.startswith(("# ", "#! ", "## ", "##! ", "### ", "###! ", "#### ")):
            self.setCurrentBlockState(BLOCK_TITLE)

            # The space that separates the hashes from the heading text
            # belongs to the marker. While it was formatted as heading
            # text, hiding the markers still left a heading-sized space
            # in front of the text, which reads as the heading being
            # indented one character against the paragraphs below it.
            for prefix, mark, head in (
                ("# ", "head1h", "header1"),
                ("#! ", "head1h", "header1"),
                ("## ", "head2h", "header2"),
                ("##! ", "head2h", "header2"),
                ("### ", "head3h", "header3"),
                ("###! ", "head3h", "header3"),
                ("#### ", "head4h", "header4"),
            ):
                if text.startswith(prefix):
                    nMark = len(prefix)
                    self.setFormat(0, nMark, self._hStyles[mark])
                    self.setFormat(nMark, blockLen, self._hStyles[head])
                    break

        elif text.startswith("%"):  # Comments
            self.setCurrentBlockState(BLOCK_TEXT)
            rules = self._cmnRules

            style, mod, _, dot, pos = processComment(text)
            offset = pos
            if utf16Map:
                dot = utf16Map[dot]
                pos = utf16Map[pos]
            length = blockLen - pos
            if style == nwComment.PLAIN:
                self.setFormat(0, length, self._hStyles["hidden"])
            elif style == nwComment.IGNORE:
                self.setFormat(0, length, self._hStyles["strike"])
                self._clearBlockData()
                return  # No more processing for these
            elif mod:
                self.setFormat(0, dot, self._hStyles["modifier"])
                self.setFormat(dot, pos - dot, self._hStyles["value"])
                self.setFormat(pos, length, self._hStyles["note"])
            else:
                self.setFormat(0, pos, self._hStyles["modifier"])
                self.setFormat(pos, length, self._hStyles["note"])

        elif text.startswith("* ") and text[2:].strip("* "):  # Unordered Lists
            self.setCurrentBlockState(BLOCK_TEXT)
            rules = self._cmnRules

            self.setFormat(0, 2, self._hStyles["listmark"])
            offset = 2

        elif text.startswith("#. ") and text[3:].strip():  # Ordered Lists
            self.setCurrentBlockState(BLOCK_TEXT)
            rules = self._cmnRules

            self.setFormat(0, 3, self._hStyles["listmark"])
            offset = 3

        elif text.startswith("["):  # Special Command
            self.setCurrentBlockState(BLOCK_TEXT)
            rules = self._txtRules if self._isNovel else self._minRules

            check = text.rstrip().lower()
            if check in ("[newpage]", "[new page]", "[vspace]"):
                self.setFormat(0, blockLen, self._hStyles["code"])
                self._clearBlockData()
                return
            elif check.startswith("[vspace:") and check.endswith("]"):
                value = checkInt(check[8:-1], 0)
                style = "value" if value > 0 else "invalid"
                self.setFormat(0, 8, self._hStyles["code"])
                self.setFormat(8, blockLen - 10, self._hStyles[style])
                self.setFormat(blockLen - 2, blockLen, self._hStyles["code"])
                self._clearBlockData()
                return

        else:  # Text Paragraph
            self.setCurrentBlockState(BLOCK_TEXT)
            rules = self._txtRules if self._isNovel else self._minRules
            if self._isNovel and self._dialogParser.enabled:
                if utf16Map:
                    for pos, end in self._dialogParser(text):
                        pos = utf16Map[pos]
                        end = utf16Map[end]
                        self.setFormat(pos, end - pos, self._hStyles["dialog"])
                else:
                    for pos, end in self._dialogParser(text):
                        self.setFormat(pos, end - pos, self._hStyles["dialog"])

        if rules:
            if utf16Map:
                for rX, hRule in rules:
                    for res in re.finditer(rX, text[offset:]):
                        for x, hFmt in hRule.items():
                            pos = res.start(x) + offset
                            end = res.end(x) + offset
                            for x in range(pos, end):
                                m = utf16Map[x]
                                cFmt = self.format(m)
                                if not cFmt.property(QtTextUserProperty):
                                    cFmt.merge(hFmt)
                                    self.setFormat(m, utf16Map[x + 1] - m, cFmt)
            else:
                for rX, hRule in rules:
                    for res in re.finditer(rX, text[offset:]):
                        for x, hFmt in hRule.items():
                            pos = res.start(x) + offset
                            end = res.end(x) + offset
                            for x in range(pos, end):
                                cFmt = self.format(x)
                                if not cFmt.property(QtTextUserProperty):
                                    cFmt.merge(hFmt)
                                    self.setFormat(x, 1, cFmt)

            if self._replaceKeys and "<" in text:
                hFmt = self._hStyles["replace"]
                keys = self._replaceKeys
                rxFind = REGEX_PATTERNS.autoReplace.finditer(text, offset)
                if self._replaceNoCase:
                    matches = [r for r in rxFind if r.group(1).lower() in keys]
                else:
                    matches = [r for r in rxFind if r.group(1) in keys]

                if utf16Map:
                    for res in matches:
                        for x in range(res.start(0), res.end(0)):
                            m = utf16Map[x]
                            cFmt = self.format(m)
                            cFmt.merge(hFmt)
                            self.setFormat(m, utf16Map[x + 1] - m, cFmt)
                else:
                    for res in matches:
                        for x in range(res.start(0), res.end(0)):
                            cFmt = self.format(x)
                            cFmt.merge(hFmt)
                            self.setFormat(x, 1, cFmt)

        data = self.currentBlockUserData()
        if not isinstance(data, TextBlockData):
            data = TextBlockData()
            self.setCurrentBlockUserData(data)

        data.processText(text, offset, utf16Map)

        return

    ##
    #  Internal Functions
    ##

    def _buildHideTables(self) -> None:
        """Build the alternative format and rule tables used when markup
        markers are hidden.

        Every hidden marker shrinks to a hair, including the ones at the
        start of a heading. The hashes used to keep their advance width so
        that toggling the hiding setting wouldn't pull the heading text
        sideways, but that made a hidden heading start further right than
        the paragraphs under it, which is precisely the misalignment the
        hiding was supposed to hide. Shrinking them puts the heading text
        on the same left edge as body text, which is how the markers look
        in a word processor. The block holding the cursor keeps its markup
        revealed, so the characters are never shrunk where they can be
        clicked into.
        The colour rules captured the marker format by reference when
        they were built, so the rule lists must be remapped too, not
        just the format dictionary.
        """
        clear = QColor(0, 0, 0, 0)
        styles = dict(self._hStyles)

        for name in ("head1h", "head2h", "head3h", "head4h"):
            if (source := self._hStyles.get(name)) is not None:
                hidden = QTextCharFormat(source)
                hidden.setForeground(clear)
                # The heading format carries a relative size adjustment,
                # and it wins over any absolute point size: leaving it in
                # place with a value of zero still renders the marker at
                # the base size. It has to be removed, not zeroed, before
                # the marker can shrink to a hair.
                hidden.clearProperty(QTextCharFormat.Property.FontSizeAdjustment)
                hidden.setFontPointSize(0.5)
                styles[name] = hidden

        inline = self._hStyles.get("markup")
        mapping: dict[int, QTextCharFormat] = {}
        if inline is not None:
            hiddenInline = QTextCharFormat(inline)
            hiddenInline.setForeground(clear)
            hiddenInline.setFontPointSize(0.5)
            styles["markup"] = hiddenInline
            mapping[id(inline)] = hiddenInline

        lineStart = self._hStyles.get("markupKeep")
        if lineStart is not None:
            hiddenLine = QTextCharFormat(lineStart)
            hiddenLine.setForeground(clear)
            styles["markupKeep"] = hiddenLine
            mapping[id(lineStart)] = hiddenLine

        listMark = self._hStyles.get("listmark")
        if listMark is not None:
            # The bullet or number is drawn in the margin by the editor,
            # so the characters themselves go away completely
            hiddenList = QTextCharFormat(listMark)
            hiddenList.setForeground(clear)
            hiddenList.clearProperty(QTextCharFormat.Property.FontSizeAdjustment)
            hiddenList.setFontPointSize(0.5)
            styles["listmark"] = hiddenList
            mapping[id(listMark)] = hiddenList

        def remap(
            rules: list[tuple[re.Pattern, dict[int, QTextCharFormat]]],
        ) -> list[tuple[re.Pattern, dict[int, QTextCharFormat]]]:
            return [
                (rX, {k: mapping.get(id(v), v) for k, v in hRule.items()})
                for rX, hRule in rules
            ]

        self._hideStyles = styles
        self._hideMinRules = remap(self._minRules)
        self._hideTxtRules = remap(self._txtRules)
        self._hideCmnRules = remap(self._cmnRules)

    def _clearBlockData(self) -> None:
        """Clear the cached user data of the current block."""
        if isinstance(data := self.currentBlockUserData(), TextBlockData):
            data.clear()

    def _addCharFormat(
        self,
        name: str,
        color: QColor | None = None,
        style: str | None = None,
        size: int | None = None,
    ) -> None:
        """Generate a highlighter character format."""
        charFormat = QTextCharFormat()
        blockMerge = name == "markup"
        charFormat.setProperty(QtTextUserProperty, blockMerge)

        if style:
            styles = style.split(",")
            if "b" in styles:
                charFormat.setFontWeight(QtFontBold)
            if "i" in styles:
                charFormat.setFontItalic(True)
            if "u" in styles:
                charFormat.setFontUnderline(True)
            if "s" in styles:
                charFormat.setFontStrikeOut(True)
            if "dot" in styles:
                charFormat.setUnderlineStyle(QTextCharFormat.UnderlineStyle.DotLine)
            if "err" in styles:
                charFormat.setUnderlineColor(SHARED.theme.syntaxTheme.error)
                charFormat.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SpellCheckUnderline)
            if "bg" in styles and color is not None:
                charFormat.setBackground(QBrush(color, Qt.BrushStyle.SolidPattern))
                color = None
            # Custom: real superscript/subscript, matching the tokenizer's
            # QtVAlignSuper/QtVAlignSub in the document viewer
            if "sup" in styles:
                charFormat.setVerticalAlignment(
                    QTextCharFormat.VerticalAlignment.AlignSuperScript
                )
            if "sub" in styles:
                charFormat.setVerticalAlignment(
                    QTextCharFormat.VerticalAlignment.AlignSubScript
                )

        if color:
            charFormat.setForeground(color)

        if size is not None:
            charFormat.setProperty(QTextCharFormat.Property.FontSizeAdjustment, size)

        self._hStyles[name] = charFormat
