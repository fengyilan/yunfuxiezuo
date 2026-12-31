"""
novelWriter - Custom Widget: Paged SideBar
==========================================

This file is a part of novelWriter.

Copyright (C) 2023 Veronica Berglyd Olsen and novelWriter contributors.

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

from PyQt6.QtCore import QPoint, QRectF, QSize, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QPainter, QPaintEvent, QPolygon
from PyQt6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QLabel,
    QStyleOptionToolButton,
    QToolBar,
    QToolButton,
    QWidget,
)

from novelwriter import SHARED
from novelwriter.types import (
    QtAlignLeft,
    QtMouseOver,
    QtNoBrush,
    QtNoPen,
    QtPaintAntiAlias,
    QtSizeExpanding,
    QtSizeFixed,
)


class NPagedSideBar(QToolBar):
    """Extensions: Paged Side Bar.

    A side bar widget that holds buttons that mimic tabs. It is designed
    to be used in combination with a QStackedWidget for options panels.
    """

    buttonClicked = pyqtSignal(int)

    def __init__(
        self,
        parent: QWidget,
        rowScale: float = 1.7,
        flat: bool = False,
        labelScale: float | None = None,
    ) -> None:
        """Custom: rowScale 放大每行高度，flat 换成扁平样式——选中项
        白底加左侧竖条、不画箭头。labelScale 单独控制分组标题的行高，
        标题要比按钮矮一截，否则整栏排不下。默认值保持上游原样，其他
        窗口不受影响。
        """
        super().__init__(parent=parent)

        self._labelCol = None
        self._rowScale = rowScale
        self._labelScale = rowScale if labelScale is None else labelScale
        self._flat = flat
        self._spacerHeight = self.fontMetrics().height() // 2
        self._buttons: dict[int, _PagedToolButton] = {}

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._group.buttonClicked.connect(self._buttonClicked)

        self.setMovable(False)
        self.setOrientation(Qt.Orientation.Vertical)

        stretch = QWidget(self)
        stretch.setSizePolicy(QtSizeExpanding, QtSizeExpanding)
        self._stretchAction = self.addWidget(stretch)

    def button(self, buttonId: int) -> _PagedToolButton:
        """Return a specific button."""
        return self._buttons[buttonId]

    def setLabelColor(self, color: QColor) -> None:
        """Set the text color for the labels."""
        self._labelCol = color
        for widget in self.children():
            if isinstance(widget, _NPagedToolLabel):
                widget.setTextColor(color)

    def applySpecStyles(
        self,
        *,
        textCol: QColor,
        hoverCol: QColor,
        onCol: QColor,
        textOnCol: QColor,
        itemHeight: int,
        itemFontPx: int,
        groupCol: QColor,
        groupHeight: int,
        groupFontPx: int,
    ) -> None:
        """Custom: apply the settings-page look to items and group labels.

        Selected items are a rounded translucent block with bright text;
        group labels are small and dim, sitting close to the item below.
        """
        for button in self._buttons.values():
            font = button.font()
            font.setPixelSize(itemFontPx)
            button.setFont(font)
            button.setFixedHeight(itemHeight)
            button.setSpecStyle(hoverCol, onCol, textCol, textOnCol, padX=12)
        for action in self.actions():
            if isinstance(widget := action.defaultWidget(), _NPagedToolLabel):
                font = widget.font()
                font.setPixelSize(groupFontPx)
                widget.setFont(font)
                widget.setSpecStyle(groupCol, groupHeight, padX=12, padBottom=6)

    def addLabel(self, text: str) -> None:
        """Add a new label to the toolbar."""
        label = _NPagedToolLabel(self, self._labelCol, rowScale=self._labelScale)
        label.setText(text)
        self.insertWidget(self._stretchAction, label)

    def addButton(self, text: str, buttonId: int = -1) -> None:
        """Add a new button to the toolbar."""
        button = _PagedToolButton(self, rowScale=self._rowScale, flat=self._flat)
        button.setText(text)
        button.setAccessibleName(text)
        self.insertWidget(self._stretchAction, button)
        self._group.addButton(button, id=buttonId)
        self._buttons[buttonId] = button

    def setSelected(self, buttonId: int) -> None:
        """Set the selected button."""
        if button := self._group.button(buttonId):
            button.setChecked(True)

    ##
    #  Private Slots
    ##

    @pyqtSlot("QAbstractButton*")
    def _buttonClicked(self, button: QAbstractButton) -> None:
        """Handle a button click in the group and emit its id."""
        buttonId = self._group.id(button)
        if buttonId != -1:
            self.buttonClicked.emit(buttonId)


class _PagedToolButton(QToolButton):
    __slots__ = (
        "_aH", "_bH", "_flat", "_tM",
        "_specCol", "_specOnCol", "_specText", "_specTextOn", "_specPadX",
    )

    def __init__(self, parent: QWidget, rowScale: float = 1.7, flat: bool = False) -> None:
        super().__init__(parent=parent)

        self.setSizePolicy(QtSizeExpanding, QtSizeFixed)
        self.setCheckable(True)
        self._flat = flat

        fH = self.fontMetrics().height()
        self._bH = round(fH * rowScale)
        self._tM = (self._bH - fH) // 2
        self._aH = 2 * fH // 7
        self.setFixedHeight(self._bH)

        # Custom: 设置页专用的规格样式（圆角块、无左竖条），未设置时走原样
        self._specCol: QColor | None = None
        self._specOnCol: QColor | None = None
        self._specText: QColor | None = None
        self._specTextOn: QColor | None = None
        self._specPadX = 12

    def setSpecStyle(
        self,
        hoverCol: QColor | None = None,
        onCol: QColor | None = None,
        textCol: QColor | None = None,
        textOnCol: QColor | None = None,
        padX: int = 12,
    ) -> None:
        """Custom: switch this button to the settings-page look."""
        self._specCol = hoverCol
        self._specOnCol = onCol
        self._specText = textCol
        self._specTextOn = textOnCol
        self._specPadX = padX
        self.update()

    def sizeHint(self) -> QSize:
        """Return a size hint that includes the arrow."""
        return super().sizeHint() + QSize(4 * self._aH, 0)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Overload the paint event to draw a simple, left aligned text
        label, with a highlight when selected and a transparent base
        colour when hovered.
        """
        opt = QStyleOptionToolButton()
        opt.initFrom(self)

        painter = QPainter(self)
        painter.setRenderHint(QtPaintAntiAlias, True)
        painter.setPen(QtNoPen)
        painter.setBrush(QtNoBrush)

        width = self.width()
        height = self.height()
        palette = self.palette()

        # Custom: 设置页规格——选中是暖白 .10 的圆角块、字全亮；悬停极淡；
        # 不画左侧竖条，也不再拿 base/highlight 那套系统色。
        if self._specOnCol is not None and self._specText is not None:
            if self.isChecked():
                painter.setBrush(self._specOnCol or self._specCol or palette.base())
                painter.drawRoundedRect(0, 0, width, height, 6, 6)
                textCol = self._specTextOn or palette.text().color()
            else:
                if opt.state & QtMouseOver == QtMouseOver:  # pragma: no cover
                    if self._specCol is not None:
                        painter.setBrush(self._specCol)
                        painter.drawRoundedRect(0, 0, width, height, 6, 6)
                textCol = self._specText
            painter.setPen(textCol)
            painter.drawText(
                QRectF(self._specPadX, 0, width - 2 * self._specPadX, height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self.text(),
            )
            painter.end()
            return

        # Custom: 扁平样式——选中是整行白底加左侧竖条，不画箭头，
        # 悬停是极淡的一层高亮，整体更接近成品软件的设置页。
        if self._flat:
            if self.isChecked():
                painter.setBrush(palette.base())
                painter.drawRect(0, 0, width, height)
                painter.setBrush(palette.highlight())
                painter.drawRect(0, 0, 3, height)
            elif opt.state & QtMouseOver == QtMouseOver:  # pragma: no cover
                hoverCol = palette.highlight().color()
                hoverCol.setAlpha(38)
                painter.setBrush(hoverCol)
                painter.drawRect(0, 0, width, height)

            painter.setPen(palette.text().color())
            painter.drawText(
                QRectF(20, 0, width - 32, height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self.text(),
            )
            painter.end()
            return

        if opt.state & QtMouseOver == QtMouseOver:  # pragma: no cover
            painter.setBrush(SHARED.theme.activeBase)
            painter.drawRoundedRect(0, 0, width, height, 4, 4)

        if self.isChecked():
            painter.setBrush(palette.highlight())
            painter.setOpacity(0.8)
            painter.drawRoundedRect(0, 0, width, height, 4, 4)
            textCol = palette.highlightedText().color()
        else:
            textCol = palette.text().color()

        tW = width - 24
        tH = height - 2 * self._tM

        painter.setPen(textCol)
        painter.setOpacity(1.0)
        painter.drawText(QRectF(12, self._tM, tW, tH), QtAlignLeft, self.text())

        tC = self.height() // 2
        if self.isRightToLeft():
            aB = self._aH + 12
            aT = 12
        else:
            aB = self.width() - self._aH - 12
            aT = aB + self._aH

        if self.isChecked():
            painter.setBrush(textCol)

        painter.drawPolygon(
            QPolygon([
                QPoint(aB, tC - self._aH),
                QPoint(aT, tC),
                QPoint(aB, tC + self._aH),
            ])
        )
        painter.end()


class _NPagedToolLabel(QLabel):
    __slots__ = ("_bH", "_tM", "_textCol", "_specBottom", "_specPadX")

    def __init__(
        self,
        parent: QWidget,
        textColor: QColor | None = None,
        rowScale: float = 1.7,
    ) -> None:
        super().__init__(parent=parent)

        self.setSizePolicy(QtSizeExpanding, QtSizeFixed)

        fH = self.fontMetrics().height()
        self._bH = round(fH * rowScale)
        self._tM = (self._bH - fH) // 2
        self.setFixedHeight(self._bH)

        self._textCol = textColor or self.palette().text().color()

        # Custom: 设置页规格——文字贴底、左右内缩由调用方给
        self._specBottom = 0
        self._specPadX = 4

    def setSpecStyle(self, textColor: QColor, height: int, padX: int = 12, padBottom: int = 6) -> None:
        """Custom: switch this group label to the settings-page look."""
        self._textCol = textColor
        self._specPadX = padX
        self._specBottom = padBottom
        fH = self.fontMetrics().height()
        self._bH = height
        self._tM = max(height - padBottom - fH, 0)
        self.setFixedHeight(height)
        self.update()

    def setTextColor(self, textColor: QColor | None = None) -> None:
        """Set a new text colour."""
        self._textCol = textColor or self.palette().text().color()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Overload the paint event to draw a simple, left aligned text
        label that matches the button style.
        """
        tW = self.width() - 2 * self._specPadX
        tH = self.height() - self._tM

        painter = QPainter(self)
        painter.setRenderHint(QtPaintAntiAlias, True)
        painter.setPen(QtNoPen)
        painter.setPen(self._textCol)
        painter.setOpacity(1.0)
        painter.drawText(QRectF(self._specPadX, self._tM, tW, tH), QtAlignLeft, self.text())
        painter.end()
