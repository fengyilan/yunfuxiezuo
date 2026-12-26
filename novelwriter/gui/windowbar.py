"""
novelWriter - Custom Frameless Window Chrome
============================================

This file is a part of novelWriter.

Custom addition: after the native title bar is removed the window needs its
own minimise / maximise / close buttons plus the mouse handling that the
operating system used to provide. The three buttons are placed at the right
end of the menu bar row, so they are only present while that row is visible
(normal mode). Dragging is delegated to the window manager through
`startSystemMove()` and resizing through `startSystemResize()`, which keeps
the motion native instead of repainting the window from Python.
"""

from __future__ import annotations

import logging

from PyQt6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PyQt6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPalette, QPen
from PyQt6.QtWidgets import QAbstractButton, QHBoxLayout, QSizePolicy, QWidget

from novelwriter import SHARED

logger = logging.getLogger(__name__)

# Pixel geometry of the caption buttons, matching the native Windows look.
# The height is only the starting value: the group then follows the menu row,
# which is itself sized from the menu font.
_BTN_W = 44
_BTN_H = 20
_EDGE = 5
# A menu row is a few tens of pixels tall; anything larger means the bar has
# not been laid out yet (it briefly reports the whole window height).
_ROW_H_MAX = 96


class _CaptionButton(QAbstractButton):
    """One caption button drawn directly with QPainter.

    Using painted glyphs instead of theme icons keeps the buttons legible at
    this size and avoids depending on an icon set that has no window glyphs.
    """

    def __init__(self, parent: QWidget, kind: str) -> None:
        super().__init__(parent)
        self._kind = kind
        self.setFixedWidth(_BTN_W)
        self.setMinimumHeight(_BTN_H)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        # Custom: WA_Hover makes Qt deliver enter/leave hover events and
        # trigger a repaint. Without it paintEvent reads underMouse() but is
        # never invoked on pointer entry/exit, so the hover tint either never
        # appears or stays stuck after the pointer leaves.
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setToolTip(
            {"min": "最小化", "max": "最大化", "close": "关闭"}.get(kind, "")
        )

    def _colours(self) -> tuple[QColor, QColor]:
        """Return (foreground, hover background) for the current theme."""
        fg = self.palette().color(QPalette.ColorRole.WindowText)
        if SHARED.theme.isDarkTheme:
            bg = QColor(255, 255, 255, 30)
        else:
            bg = QColor(0, 0, 0, 22)
        return fg, bg

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the glyph and, on hover, the button background."""
        # Custom: all three buttons share one hover style. Close used to get a
        # red block of its own, which made the group look like two different
        # button families sitting next to each other.
        fg, hoverBg = self._colours()
        active = self.underMouse()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if active:
            painter.fillRect(self.rect(), hoverBg)

        pen = QPen(fg)
        pen.setWidthF(1.4)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)

        cx = self.width() / 2
        cy = self.height() / 2
        half = 5.0

        if self._kind == "min":
            painter.drawLine(
                QPoint(int(cx - half), int(cy)),
                QPoint(int(cx + half), int(cy)),
            )
        elif self._kind == "max":
            if self.window().isMaximized():
                # Restore glyph: two offset squares
                painter.drawRect(int(cx - half), int(cy - half + 1), 8, 8)
                painter.drawLine(
                    QPoint(int(cx - half + 3), int(cy - half - 1)),
                    QPoint(int(cx + half), int(cy - half - 1)),
                )
                painter.drawLine(
                    QPoint(int(cx + half), int(cy - half - 1)),
                    QPoint(int(cx + half), int(cy + half - 3)),
                )
            else:
                painter.drawRect(int(cx - half), int(cy - half), 10, 10)
        else:
            painter.drawLine(
                QPoint(int(cx - half), int(cy - half)),
                QPoint(int(cx + half), int(cy + half)),
            )
            painter.drawLine(
                QPoint(int(cx + half), int(cy - half)),
                QPoint(int(cx - half), int(cy + half)),
            )

        painter.end()


class GuiWindowButtons(QWidget):
    """The minimise / maximise / close group shown at the menu bar's right."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("GuiWindowButtons")

        self.btnMin = _CaptionButton(self, "min")
        self.btnMax = _CaptionButton(self, "max")
        self.btnClose = _CaptionButton(self, "close")

        self.btnMin.clicked.connect(self._onMinimise)
        self.btnMax.clicked.connect(self._onMaximise)
        self.btnClose.clicked.connect(self._onClose)

        box = QHBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.btnMin)
        box.addWidget(self.btnMax)
        box.addWidget(self.btnClose)

        self.setFixedHeight(_BTN_H)
        # Custom: QMenuBar places its corner widget at y=0 and hands it
        # exactly the height it asks for, so a fixed 24px group stood at the
        # top of the 32px menu row and the glyphs, together with the hover
        # tint, looked high. The group now follows the row height, which
        # centres both. The group is built with the window as parent and only
        # reparented by setCornerWidget, so the row is picked up on the
        # parent change instead of in __init__.
        self._row: QWidget | None = None

        logger.debug("Create: GuiWindowButtons")

    def event(self, event: QEvent) -> bool:
        """Attach to the menu row once setCornerWidget has reparented us."""
        if event.type() in (QEvent.Type.ParentChange, QEvent.Type.Show):
            self._attachToRow()
        return super().event(event)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """Keep the button group as tall as the menu bar row hosting it."""
        if obj is self._row and event.type() in (
            QEvent.Type.Resize,
            QEvent.Type.Show,
        ):
            self._syncRowHeight()
        return False

    ##
    #  Slots
    ##

    def _onMinimise(self) -> None:
        """Minimise the main window."""
        self.window().showMinimized()

    def _onMaximise(self) -> None:
        """Toggle between maximised and normal window state."""
        win = self.window()
        if win.isMaximized():
            win.showNormal()
        else:
            win.showMaximized()

    def _onClose(self) -> None:
        """Close the main window, running the normal close procedure."""
        self.window().close()

    ##
    #  Methods
    ##

    def refreshState(self) -> None:
        """Repaint the buttons after a window state change."""
        self.btnMax.update()

    def _attachToRow(self) -> None:
        """Watch the menu bar that currently hosts the button group."""
        row = self.parentWidget()
        if row is None or row is self._row:
            return
        if self._row is not None:
            self._row.removeEventFilter(self)
        self._row = row
        row.installEventFilter(self)
        self._syncRowHeight()

    def _syncRowHeight(self) -> None:
        """Match the height of the menu bar row."""
        row = self._row or self.parentWidget()
        if row is None:
            return
        rowH = row.height()
        if 0 < rowH <= _ROW_H_MAX and self.height() != rowH:
            self.setFixedHeight(rowH)
        # QMenuBar repositions its corner widget as part of handling the
        # resize, so the horizontal fix has to run after that, not before.
        QTimer.singleShot(0, self._alignToEdge)

    def _alignToEdge(self) -> None:
        """Pin the button group to the row's right edge.

        QMenuBar leaves a small style margin to the right of its corner
        widget, which kept the close button a few pixels short of the window
        edge. Native caption buttons sit flush, so the group is moved over it.
        The spacing between the three buttons is untouched.
        """
        row = self._row or self.parentWidget()
        if row is None:
            return
        posX = max(0, row.width() - self.width())
        if self.x() != posX or self.y() != 0:
            self.move(posX, 0)
            self.raise_()


class GuiMenuDragHandler(QObject):
    """Hand the menu bar's empty area over to the window manager for moving.

    Only presses on blank space are intercepted: a press on a menu title is
    left alone so the menus keep opening as before.
    """

    def __init__(self, gui: QWidget) -> None:
        super().__init__(gui)
        self._gui = gui

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """Start a native window move on a press in the menu bar's blank area."""
        eType = event.type()
        if eType not in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            return False

        if not isinstance(event, QMouseEvent):
            return False
        if event.button() != Qt.MouseButton.LeftButton:
            return False

        menuBar = self._gui.mainMenu
        if obj is not menuBar:
            return False

        pos = event.position().toPoint()
        if menuBar.actionAt(pos) is not None:
            return False

        if eType == QEvent.Type.MouseButtonDblClick:
            if self._gui.isMaximized():
                self._gui.showNormal()
            else:
                self._gui.showMaximized()
            return True

        handle = self._gui.windowHandle()
        if handle is not None:
            handle.startSystemMove()
            return True

        return False


class GuiEdgeResizer(QWidget):
    """Invisible strip along one window edge or corner.

    A frameless window has no system resize border, so each edge gets a thin
    widget that asks the window manager to start a native resize.
    """

    def __init__(self, gui: QWidget, edges: Qt.Edge) -> None:
        super().__init__(gui)
        self._edges = edges
        self.setObjectName("GuiEdgeResizer")

        cursor = Qt.CursorShape.ArrowCursor
        left = bool(edges & Qt.Edge.LeftEdge)
        right = bool(edges & Qt.Edge.RightEdge)
        top = bool(edges & Qt.Edge.TopEdge)
        bottom = bool(edges & Qt.Edge.BottomEdge)
        if (left and top) or (right and bottom):
            cursor = Qt.CursorShape.SizeFDiagCursor
        elif (right and top) or (left and bottom):
            cursor = Qt.CursorShape.SizeBDiagCursor
        elif left or right:
            cursor = Qt.CursorShape.SizeHorCursor
        elif top or bottom:
            cursor = Qt.CursorShape.SizeVerCursor
        self.setCursor(cursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Ask the window manager to resize from the matching edges."""
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemResize(self._edges)
                event.accept()
                return
        super().mousePressEvent(event)


def buildEdgeResizers(gui: QWidget) -> list[GuiEdgeResizer]:
    """Create the resize strips for a frameless window.

    The top edge is deliberately left out: the menu bar occupies that row and
    doubles as the drag handle for moving the window, so a transparent strip
    there would only swallow hover/click events from the menu titles and the
    caption buttons. Left/right/bottom plus the two bottom corners cover
    every resize direction that is actually needed.
    """
    bottom = Qt.Edge.BottomEdge
    left = Qt.Edge.LeftEdge
    right = Qt.Edge.RightEdge
    specs = [
        left,
        right,
        bottom | left,
        bottom,
        bottom | right,
    ]
    return [GuiEdgeResizer(gui, spec) for spec in specs]
