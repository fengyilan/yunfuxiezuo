# NovelWriter
"""Custom: one place that decides how a tree row is painted.

Two states, and both take their colour from the current theme, so a green theme
gives a green band and a blue theme a blue one:

* the document open in the editor       -> the theme accent (``Highlight``)
* a row that is only selected (a click) -> the theme's faint band (``AlternateBase``,
  or one built from the panel when the theme's own faint is invisible)

This is the other way round compared with stock novelWriter, which put the faint
band on the open document and let Qt paint the accent on whatever was clicked
last.

Qt paints a selection itself, with a wash that differs between focused and
unfocused windows and between themes, and it would cover the bands drawn by the
view. Its selection brush is therefore made transparent for these two trees and
every row colour comes from here.
"""

from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import QModelIndex, QRect, Qt
from PyQt6.QtGui import QColor, QPainter, QPalette
from PyQt6.QtWidgets import (
    QApplication,
    QProxyStyle,
    QStyle,
    QStyleFactory,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeView,
)


class NoFocusRectStyle(QProxyStyle):
    """Custom: drop Qt's focus rectangle around the current row.

    The row colour is what marks the row, so the extra outline only adds noise.
    Keyboard navigation still works, it just no longer draws a box.
    """

    def drawPrimitive(  # noqa: N802
        self,
        element: QStyle.PrimitiveElement,
        option: QStyleOptionViewItem,
        painter: QPainter,
        widget=None,
    ) -> None:
        if element == QStyle.PrimitiveElement.PE_FrameFocusRect:
            return
        super().drawPrimitive(element, option, painter, widget)


def accentColour() -> QColor:
    """Custom: band colour of the open document, from the theme.

    The active group is asked for on purpose: once the render pane takes the
    focus, Qt treats the window as inactive and the current group turns into
    the faded one, which made the open document look just as pale as a clicked
    row. The open document must stay the darker of the two regardless.
    """
    return QApplication.palette().color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.Highlight
    )


# Custom: the distance from the panel, in brightness, that still reads as a
# band without competing with the open document; and the distance below which a
# theme's own faint colour is, for practical purposes, the panel itself.
_MIN_BAND_STEP = 12
_MIN_READABLE_STEP = 10


def _channelSpread(color: QColor, other: QColor) -> int:
    """Custom: the largest difference between two colours, channel by channel."""
    return max(
        abs(color.red() - other.red()),
        abs(color.green() - other.green()),
        abs(color.blue() - other.blue()),
    )


def faintColour() -> QColor:
    """Custom: band colour of a selected but not opened row, from the theme.

    ``AlternateBase`` is the theme's own faint band, but some themes set it to
    the page colour (the light default is pure white on a near-white panel), so
    a clicked row looked unpainted. When the theme's faint colour is that close
    to the panel, the band is built from the panel instead: one step darker on
    a light theme, one step lighter on a dark one, so it stays on the same side
    as the accent and still tells "just clicked" from "open here".
    """
    palette = QApplication.palette()
    faint = palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.AlternateBase)
    panel = palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.Window)
    if _channelSpread(faint, panel) >= _MIN_READABLE_STEP:
        return faint

    step = -_MIN_BAND_STEP if panel.lightness() > 127 else _MIN_BAND_STEP
    return QColor(
        min(255, max(0, panel.red() + step)),
        min(255, max(0, panel.green() + step)),
        min(255, max(0, panel.blue() + step)),
    )


class RowBandMixin:
    """Custom: the two row states, shared by both trees.

    The document currently open in the editor gets the theme accent colour,
    and a row that is merely selected (a single click, which does not open
    anything) only gets the neutral faint band. This used to be the other way
    round, which made the loud blue block sit on a document the editor was not
    showing.

    The band is painted over the whole row here, the cell text is left to
    RowColourDelegate.

    A tree that uses this mixin derives from a tree view and supplies
    ``_rowHandle`` and ``_actHandle``. The handle test keeps the ``is not None``
    guard on purpose: both values start out as ``None``, so a row without a
    handle must not be mistaken for the open document.
    """

    _actHandle: str | None

    # Custom: a tree whose own delegate paints the active row (the project tree
    # fills a faint band plus a 2px stem) sets this to False, otherwise the
    # accent blue below shows through the band and the row turns bright blue.
    accentFill: bool = True

    def _rowHandle(self, index: QModelIndex) -> str | None:
        """The handle behind a row, supplied by the tree."""
        raise NotImplementedError

    def drawRow(  # noqa: N802
        self, painter: QPainter, opt: QStyleOptionViewItem, index: QModelIndex
    ) -> None:
        """Custom: draw the two row states."""
        handle = self._rowHandle(index)
        active = handle is not None and handle == self._actHandle
        selected = bool(opt.state & QStyle.StateFlag.State_Selected)

        if active:
            if self.accentFill:
                painter.fillRect(opt.rect, accentColour())
        elif selected:
            painter.fillRect(opt.rect, faintColour())

        super().drawRow(painter, opt, index)

    def drawBranches(  # noqa: N802
        self, painter: QPainter, rect: QRect, index: QModelIndex
    ) -> None:
        """Custom: give the indent area of a row the same band as its body."""
        handle = self._rowHandle(index)
        active = handle is not None and handle == self._actHandle
        selected = bool(
            (selection := self.selectionModel()) and selection.isSelected(index)
        )
        if active:
            if self.accentFill:
                painter.fillRect(rect, accentColour())
        elif selected:
            painter.fillRect(rect, faintColour())
        super().drawBranches(painter, rect, index)


class RowColourDelegate(QStyledItemDelegate):
    """Paint the faint state for a selected but not opened row."""

    def __init__(
        self,
        tree: QTreeView,
        handleOf: Callable[[QModelIndex], str | None],
        activeHandleOf: Callable[[], str | None],
    ) -> None:
        super().__init__(tree)
        self._tree = tree
        self._handleOf = handleOf
        self._activeHandleOf = activeHandleOf
        tree.setItemDelegate(self)
        # Custom: the row colour marks the current row, no focus box on top.
        # The base style is a fresh instance of the application style, because
        # QProxyStyle takes ownership of it, and handing it the style Qt itself
        # owns crashed the process while shutting down.
        self._style = NoFocusRectStyle()
        baseStyle = QStyleFactory.create(QApplication.style().objectName())
        if baseStyle is not None:
            self._style.setBaseStyle(baseStyle)
        self._style.setParent(tree)
        tree.setStyle(self._style)
        self.refreshPalette()

    def refreshPalette(self) -> None:
        """Custom: rebuild the tree palette from the current theme.

        The whole palette is copied so the text colours follow a theme switch
        too, and the panel behind the rows takes the theme window colour, which
        is one step below the page colour, so a row colour that is close to the
        page still reads as a card on a sidebar.

        The selection brush is deliberately left as the theme defines it: Qt adds
        a faint wash of the highlight colour over a focused row and forces an
        alpha on it, so a transparent highlight used to turn the faint band into
        a muddy grey. With the theme highlight in place, that wash lands in the
        same family as the band and the row stays clean.
        """
        base = QApplication.palette()
        palette = QPalette(base)
        palette.setColor(QPalette.ColorRole.Base, base.color(QPalette.ColorRole.Window))
        self._tree.setPalette(palette)
        self._tree.viewport().setPalette(palette)

    def paint(
        self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex
    ) -> None:
        """Paint one cell."""
        opt = QStyleOptionViewItem(option)
        handle = self._handleOf(index)
        if handle is not None and handle == self._activeHandleOf():
            # Already filled with the accent colour by the view, so Qt only has
            # to pick the matching text colour for this row.
            opt.state |= QStyle.StateFlag.State_Selected
        elif opt.state & QStyle.StateFlag.State_Selected:
            # The faint band has to be painted here: the model supplies a
            # background brush that Qt fills over anything drawn below it.
            painter.fillRect(opt.rect, faintColour())
            opt.state &= ~QStyle.StateFlag.State_Selected
        # Custom: no focus outline around a row either, the band is the marker.
        opt.state &= ~QStyle.StateFlag.State_HasFocus
        # Custom: no hover wash. Once the pointer moves onto the render pane the
        # tree never receives a leave event, so a hovered row kept its tint and
        # looked like it was still selected. Only two states are drawn here.
        opt.state &= ~QStyle.StateFlag.State_MouseOver
        super().paint(painter, opt, index)
