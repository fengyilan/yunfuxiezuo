"""
novelWriter - Custom Widget: Config Layout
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

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from novelwriter import SHARED
from novelwriter.common import qtVisualAlign
from novelwriter.constants import nwUnicode
from novelwriter.enum import nwState
from novelwriter.types import QtAlignLeftMiddle, QtFontNormal, QtFontSemiBold, QtHexArgb, QtScrollAsNeeded

DEFAULT_SCALE = 0.9


class NFixedPage(QFrame):
    """Extension: Fixed Page Widget.

    A custom widget that holds a layout. This is just a wrapper around a
    QFrame that sets the same frame style as the other Page widgets.
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)
        self.setFrameShadow(QFrame.Shadow.Sunken)
        self.setFrameShape(QFrame.Shape.StyledPanel)

    def setCentralLayout(self, layout: QLayout) -> None:
        """Set a layout as the central object."""
        self.setLayout(layout)

    def setCentralWidget(self, widget: QWidget) -> None:
        """Set a layout as the central object."""
        layout = QHBoxLayout()
        layout.addWidget(widget)
        self.setLayout(layout)


class NScrollablePage(QScrollArea):
    """Extension: Scrollable Page Widget.

    A custom widget that holds a layout within a scrollable area.
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)
        self._widget = QWidget(self)
        self.setWidget(self._widget)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtScrollAsNeeded)
        self.setVerticalScrollBarPolicy(QtScrollAsNeeded)
        self.setFrameShadow(QFrame.Shadow.Sunken)
        self.setFrameShape(QFrame.Shape.StyledPanel)

    def setCentralLayout(self, layout: QLayout) -> None:
        """Set the central layout of the scroll page."""
        self._widget.setLayout(layout)


class NScrollableForm(QScrollArea):
    """Extension: Scrollable Form Widget.

    A custom widget that creates a form within a scrollable area.
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)
        self._helpCol = QColor(0, 0, 0)
        self._fontScale = DEFAULT_SCALE
        self._first = True
        self._indent = 12

        # Custom: 标签对齐与节标题样式，只在设置页开启，其他窗口保持上游原样
        self._labelAlign = QtAlignLeftMiddle
        self._largeHeadings = False

        self._sections: dict[int, QLabel] = {}
        self._editableLabel: dict[str, QLabel] = {}
        self._editableHelp: dict[str, NColorLabel] = {}
        self._editableUnit: dict[str, QLabel] = {}
        self._index: dict[str, QWidget] = {}

        # Custom: 每个分组单独装在一个容器里，切分组时整页显示/隐藏，
        # 而不是把十四组设置排成一条长表单靠滚动找。_sectionBox 记容器，
        # _sectionLayout 记容器内部的布局（addRow 往这里写），
        # _labelSection 记每个设置项属于哪一页，供搜索时先切页再定位。
        self._sectionBox: dict[int, QWidget] = {}
        self._sectionLayout: dict[int, QVBoxLayout] = {}
        self._labelSection: dict[str, int] = {}
        self._buildSection: int | None = None
        self._shownSection: int | None = None

        self._layout = QVBoxLayout()
        self._layout.setSpacing(12)
        # Custom: addRow 当前要写进哪个布局。没有分组时是顶层，
        # 进了分组就指向那一页的容器布局。
        self._target: QVBoxLayout = self._layout

        # Custom: 卡片模式。开启后同一组内的设置项不再直接铺在页面上，而是
        # 装进一张无边框卡片（底色与圆角由调用方用 QSS 给），卡片上方一行
        # 分组小标题。默认关闭，其它窗口保持上游原样。
        self._cardMode = False
        self._cardName = "PrefCard"
        self._cardLabelName = "PrefGroupLabel"
        self._cardMargin: tuple[int, int, int, int] = (18, 14, 18, 14)
        self._card: QWidget | None = None
        self._cardLayout: QVBoxLayout | None = None
        self._cardHost: QVBoxLayout | None = None

        self._widget = QWidget(self)
        self._widget.setLayout(self._layout)

        self.setWidget(self._widget)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtScrollAsNeeded)
        self.setVerticalScrollBarPolicy(QtScrollAsNeeded)
        self.setFrameShadow(QFrame.Shadow.Sunken)
        self.setFrameShape(QFrame.Shape.StyledPanel)

    ##
    #  Properties
    ##

    @property
    def labels(self) -> list[str]:
        return list(self._index.keys())

    ##
    #  Setters
    ##

    def setHelpTextStyle(self, color: QColor, scale: float = DEFAULT_SCALE) -> None:
        """Set the text color for the help text."""
        self._helpCol = color
        self._fontScale = scale

    def setLabelText(self, key: str, text: str) -> None:
        """Set the text for the label."""
        if qLabel := self._editableLabel.get(key):
            qLabel.setText(text)

    def setHelpText(self, key: str, text: str) -> None:
        """Set the text for the help label."""
        if qHelp := self._editableHelp.get(key):
            qHelp.setText(text)

    def setUnitText(self, key: str, text: str) -> None:
        """Set the text for the unit label."""
        if qUnit := self._editableUnit.get(key):
            qUnit.setText(text)

    def setRowIndent(self, indent: int) -> None:
        """Set the indentation of each row."""
        self._indent = max(indent, 0)

    def setRowSpacing(self, spacing: int) -> None:
        """Custom: set the spacing between rows on every page."""
        self._layout.setSpacing(spacing)
        for boxLayout in self._sectionLayout.values():
            boxLayout.setSpacing(spacing)

    def setLargeHeadings(self, enabled: bool = True) -> None:
        """Custom: draw the page heading as the page title."""
        self._largeHeadings = enabled

    def setLabelAlignment(self, align: Qt.AlignmentFlag) -> None:
        """Custom: set the alignment of the setting labels."""
        self._labelAlign = align

    def setCardMode(
        self,
        enabled: bool = True,
        cardName: str = "PrefCard",
        margins: tuple[int, int, int, int] = (18, 0, 18, 0),
    ) -> None:
        """Custom: wrap each group of rows in a card widget.

        The card's background and radius come from the caller's stylesheet
        via the object name, so no colour is decided here.
        """
        self._cardMode = enabled
        self._cardName = cardName
        self._cardMargin = margins

    def setFormMargins(self, left: int, top: int, right: int, bottom: int) -> None:
        """Custom: set the outer margin of the scrollable form content."""
        self._layout.setContentsMargins(left, top, right, bottom)

    def _rowTarget(self) -> QVBoxLayout:
        """Custom: the layout the next row is appended to.

        In card mode each run of rows gets its own card, created on demand.
        """
        if not self._cardMode:
            return self._target
        if self._card is None:
            card = QWidget(self._widget)
            card.setObjectName(self._cardName)
            cardLayout = QVBoxLayout()
            cardLayout.setContentsMargins(*self._cardMargin)
            # Custom: 行距由每项自己的 16/16 内边距给，卡内不再叠一层间距
            cardLayout.setSpacing(0)
            card.setLayout(cardLayout)
            host = self._cardHost if self._cardHost is not None else self._target
            host.addWidget(card)
            self._card = card
            self._cardLayout = cardLayout
        if self._cardLayout is not None:
            return self._cardLayout
        return self._target

    ##
    #  Methods
    ##

    def setVisibleSection(self, identifier: int) -> None:
        """Show only the widgets that belong to the given section.

        Custom: the settings used to be one long scrollable form. Now each
        section is its own container, so switching the side bar swaps the
        visible page instead of just scrolling the single long list.
        """
        if identifier not in self._sectionBox:
            return
        for ident, box in self._sectionBox.items():
            box.setVisible(ident == identifier)
        self._shownSection = identifier
        self._layout.activate()
        if vBar := self.verticalScrollBar():  # pragma: no branch
            vBar.setValue(0)

    def scrollToSection(self, identifier: int) -> None:
        """Switch to the requested section."""
        self.setVisibleSection(identifier)

    def scrollToLabel(self, label: str) -> None:
        """Bring the setting named by label into view.

        Custom: the row may live on a page that is currently hidden, so the
        page is switched first and the row is then scrolled into view.
        """
        if label not in self._index:
            return
        widget = self._index[label]
        section = self._labelSection.get(label)
        if section is not None and section != self._shownSection:
            self.setVisibleSection(section)
        self._layout.activate()
        yPos = widget.mapTo(self._widget, QPoint(0, 0)).y() - 8
        if vBar := self.verticalScrollBar():  # pragma: no branch
            vBar.setValue(max(yPos, 0))

    def addGroupLabel(self, label: str, identifier: int | None = None) -> None:
        """Add a text label to separate groups of settings.

        Custom: when an identifier is given, the label also starts a new
        page. A container widget is created for it, and every following row
        is added to that container until the next page starts.
        """
        qLabel = QLabel(label, self)
        qLabel.setAlignment(qtVisualAlign(self, QtAlignLeftMiddle))
        qLabel.setContentsMargins(0, 4, 0, 4)

        if identifier is not None:
            # Custom: 换页等于换卡片，旧卡在这里关掉
            self._card = None
            self._cardLayout = None

        if identifier is not None and self._cardMode:
            # Custom: 卡片模式下的页主标题（22px/600、与第一组间距 20）
            qLabel.setObjectName("PrefHeading")
            qLabel.setContentsMargins(0, 0, 0, 20)
        elif identifier is not None and self._largeHeadings:
            # Custom: 每一页顶上的节标题放大成整页主标题
            headFont = QFont(SHARED.theme.guiFontB)
            headFont.setPointSizeF(headFont.pointSizeF() * 1.75)
            qLabel.setFont(headFont)
            qLabel.setContentsMargins(0, 8, 0, 16)
        else:
            qLabel.setFont(SHARED.theme.guiFontB)
            if self._cardMode and identifier is None:
                # Custom: 卡片上方的分组小标题（11.5/.40，与卡片间距 8、左缩进 2）
                qLabel.setObjectName("PrefGroupLabel")
                qLabel.setContentsMargins(2, 0, 0, 8)
                self._card = None
                self._cardLayout = None

        if identifier is not None:
            box = QWidget(self._widget)
            boxLayout = QVBoxLayout()
            boxLayout.setContentsMargins(0, 0, 0, 0)
            boxLayout.setSpacing(0 if self._cardMode else self._layout.spacing())
            box.setLayout(boxLayout)
            self._layout.addWidget(box)
            self._sections[identifier] = qLabel
            self._sectionBox[identifier] = box
            self._sectionLayout[identifier] = boxLayout
            self._buildSection = identifier
            boxLayout.addWidget(qLabel)
            if self._cardMode:
                # Custom: 页主标题之后开第一张卡，页内各组都落在自己的卡里
                self._cardHost = boxLayout
                self._target = self._rowTarget()
            else:
                self._target = boxLayout
            self._first = False
            return

        if self._cardMode:
            # Custom: 分组小标题自己落在卡外，之后另起一张卡
            host = self._cardHost if self._cardHost is not None else self._target
            if host.count():
                qLabel.setContentsMargins(2, 20, 0, 8)
            host.addWidget(qLabel)
            self._card = None
            self._cardLayout = None
            self._target = self._rowTarget()
            self._first = False
            return

        if not self._first:
            self._layout.addSpacing(20)
        self._layout.addWidget(qLabel)
        self._first = False

    def addRow(
        self,
        label: str | None,
        widget: QWidget | list[QWidget | int],
        helpText: str = "",
        unit: str | None = None,
        button: QWidget | None = None,
        editable: str | None = None,
        stretch: tuple[int, int] = (1, 0),
    ) -> None:
        """Add a label and a widget as a new row of the form."""
        row = QHBoxLayout()
        # Custom: 卡片模式下每项自带 16/18 的内边距（见 115 号稿二口径），
        # 行距靠内边距而不是压缩行距，一行高度约 70。
        if self._cardMode:
            row.setSpacing(20)
            row.setContentsMargins(0, 16, 0, 16)
        else:
            row.setSpacing(12)

        indent = 0 if self._cardMode else self._indent

        if isinstance(widget, list):
            wBox = QHBoxLayout()
            wBox.setContentsMargins(0, 0, 0, 0)
            if self._cardMode:
                # Custom: 一行里并排的几个控件之间留 10，别用行间距 20
                wBox.setSpacing(10)
            for item in widget:
                if isinstance(item, QWidget):
                    wBox.addWidget(item)
                elif isinstance(item, int):
                    wBox.addSpacing(item)
            qWidget = QWidget(self)
            qWidget.setLayout(wBox)
        else:
            qWidget = widget
        qWidget.setAccessibleName(label)

        qLabel = QLabel(label or "", self)
        qLabel.setAlignment(qtVisualAlign(self, self._labelAlign))
        qLabel.setIndent(indent)
        qLabel.setBuddy(qWidget)
        if self._cardMode:
            qLabel.setObjectName("PrefItemLabel")
        if editable:
            self._editableLabel[editable] = qLabel

        if helpText:
            qHelp = NColorLabel(
                str(helpText),
                self,
                color=self._helpCol,
                scale=self._fontScale,
                wrap=True,
                indent=indent,
            )
            qHelp.setAlignment(qtVisualAlign(self, self._labelAlign))
            qHelp.setBuddy(qWidget)
            if self._cardMode:
                qHelp.setObjectName("PrefHelpLabel")
            qWidget.setAccessibleDescription(helpText)
            labelBox = QVBoxLayout()
            labelBox.setSpacing(3)
            labelBox.addWidget(qLabel, 0)
            labelBox.addWidget(qHelp, 1)
            row.addLayout(labelBox, stretch[0])
            if editable:
                self._editableHelp[editable] = qHelp
        else:
            row.addWidget(qLabel, stretch[0])

        if isinstance(unit, str):
            qUnit = QLabel(unit, self)
            qUnit.setBuddy(qWidget)
            if self._cardMode:
                qUnit.setObjectName("PrefUnitLabel")
            qWidget.setAccessibleDescription(f"{unit}. {qWidget.accessibleDescription()}")
            box = QHBoxLayout()
            box.addWidget(qWidget, 1)
            box.addWidget(qUnit, 0)
            row.addLayout(box, stretch[1])
            if self._cardMode:
                # Custom: 控件与项名顶对齐，不跟整行垂直居中（115 号口径）
                box.setAlignment(Qt.AlignmentFlag.AlignTop)
                # Custom: 单位紧跟数字框，中间不留一段被拉伸的空档
                box.setSpacing(6)
                box.setStretch(0, 0)
            if editable:
                self._editableUnit[editable] = qUnit
        elif isinstance(button, QAbstractButton):
            box = QHBoxLayout()
            box.setSpacing(10 if self._cardMode else 6)
            box.addWidget(qWidget, 1)
            box.addWidget(button, 0)
            row.addLayout(box, stretch[1])
            if self._cardMode:
                box.setAlignment(Qt.AlignmentFlag.AlignTop)
                # Custom: 带按钮的行整体仍占一个控件宽度，输入框相应让出按钮位
                qWidget.setProperty("prefTrailButton", True)
        else:
            row.addWidget(qWidget, stretch[1])
            if self._cardMode:
                row.setAlignment(qWidget, Qt.AlignmentFlag.AlignTop)

        self._first = False
        self._rowTarget().addLayout(row)
        if label:
            key = label.strip()
            self._index[key] = qWidget
            if self._buildSection is not None:
                self._labelSection[key] = self._buildSection

    def finalise(self) -> None:
        """Finalise the layout when the form is built."""
        for boxLayout in self._sectionLayout.values():
            boxLayout.addStretch(1)
        self._layout.addStretch(1)
        # Custom: start on the first page; every other page stays hidden
        # until the side bar asks for it.
        if self._sectionBox:
            self.setVisibleSection(next(iter(self._sectionBox)))


class NColorLabel(QLabel):
    """Extension: A Coloured Label.

    A custom widget that draws a label in a specific colour, and
    optionally at a specific size, and word wrapped.
    """

    HELP_SCALE = DEFAULT_SCALE
    NORMAL_SCALE = 1.0
    HEADER_SCALE = 1.25

    _state = None

    def __init__(
        self,
        text: str,
        parent: QWidget,
        *,
        color: QColor | None = None,
        faded: QColor | None = None,
        error: QColor | None = None,
        scale: float = HELP_SCALE,
        wrap: bool = False,
        indent: int = 0,
        bold: bool = False,
    ) -> None:
        super().__init__(text, parent=parent)

        default = self.palette().windowText().color()
        self._color = color or default
        self._faded = faded or default
        self._error = error or default

        font = self.font()
        font.setPointSizeF(scale * font.pointSizeF())
        font.setWeight(QtFontSemiBold if bold else QtFontNormal)

        self.setTextFormat(Qt.TextFormat.RichText)
        self.setFont(font)
        self.setIndent(indent)
        self.setWordWrap(wrap)
        self.setColorState(nwState.NORMAL)

    def setTextColors(
        self,
        *,
        color: QColor | None = None,
        faded: QColor | None = None,
        error: QColor | None = None,
    ) -> None:
        """Set or update the text colours."""
        self._color = color or self._color
        self._faded = faded or self._faded
        self._error = error or self._error
        self._refreshTextColor()

    def setColorState(self, state: nwState) -> None:
        """Change the colour state."""
        if self._state is not state:
            self._state = state
            self._refreshTextColor()

    def _refreshTextColor(self) -> None:
        """Refresh the colour of the text on the label."""
        palette = self.palette()
        match self._state:
            case nwState.NORMAL:
                palette.setColor(QPalette.ColorRole.WindowText, self._color)
            case nwState.INACTIVE:
                palette.setColor(QPalette.ColorRole.WindowText, self._faded)
            case nwState.ERROR:
                palette.setColor(QPalette.ColorRole.WindowText, self._error)
            case _:  # pragma: no cover
                pass
        self.setPalette(palette)


class NPathColorLabel(NColorLabel):
    """Extension: A Coloured Label for Paths."""

    _crumbs: list[tuple[str, str]] | None = None

    def setText(self, value: str | list[tuple[str, str]]) -> None:
        """Set the text or a clickable crumb-trail of links."""
        if isinstance(value, str):
            self._crumbs = None
            super().setText(value)
        else:
            self._crumbs = value
            self._refreshTextColor()

    def _refreshTextColor(self) -> None:
        """Refresh the colour of the text on the label."""
        super()._refreshTextColor()
        if self._crumbs is not None:
            color = self.palette().windowText().color().name(QtHexArgb)
            style = f"color: {color}; text-decoration: none"
            inner = f"  {nwUnicode.U_RSAQUO}  ".join(
                reversed([f"<a href='#{h}' style='{style}'>{n}</a>" for h, n in self._crumbs])
            )
            super().setText(f"<font style='color: {color}'>{inner}</font>")


class NWrappedWidgetBox(QHBoxLayout):
    """Extension: A Text-Wrapped Widget Box.

    A custom layout box where a widget is wrapped in text labels on
    either side within a layout box. The widget is inserted at the {0}
    position so that it can be used for translation strings.
    """

    def __init__(self, text: str, widget: QWidget) -> None:
        super().__init__()
        before, _, after = text.partition(r"{0}")
        if before:
            self.addWidget(QLabel(before.rstrip()))
        self.addWidget(widget)
        if after:
            self.addWidget(QLabel(after.lstrip()))
