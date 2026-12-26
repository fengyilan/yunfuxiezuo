"""
novelWriter - GUI About Dialog
==============================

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

from typing import TYPE_CHECKING

from PyQt6.QtWidgets import QDialogButtonBox, QLabel, QVBoxLayout, QWidget

from novelwriter import SHARED, __version__
from novelwriter.common import formatLink
from novelwriter.enum import nwStandardButton
from novelwriter.extensions.modified import NDialog
from novelwriter.types import QtAlignCenter, QtRoleDestruct

if TYPE_CHECKING:
    from PyQt6.QtGui import QCloseEvent

logger = logging.getLogger(__name__)


class GuiAbout(NDialog):
    """GUI: About 云桴写作 Dialog.

    Custom: 参照 Effie 的关于窗口改的垂直居中版式 —— 大图标、产品名、版本号，
    底部版权与许可一行，不再展示上游的赞助名单与贡献者清单。
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        logger.debug("Create: GuiAbout")
        self.setObjectName("GuiAbout")

        self.setWindowTitle("版本说明")
        self.resize(580, 620)

        # 图标
        self.nwLogo = QLabel(self)
        self.nwLogo.setPixmap(SHARED.theme.getPixmap("novelwriter", 176, 176))
        self.nwLogo.setAlignment(QtAlignCenter)

        # 产品名（转曲文字 logo，不依赖本机字体）
        self.nwName = QLabel(self)
        self.nwName.setPixmap(SHARED.theme.getDecoration("nw-text", h=54))
        self.nwName.setAlignment(QtAlignCenter)

        # 版本号
        self.nwVersion = QLabel(f"版本 {__version__}", self)
        self.nwVersion.setAlignment(QtAlignCenter)
        verFont = self.nwVersion.font()
        verFont.setPointSizeF(verFont.pointSizeF() * 1.2)
        self.nwVersion.setFont(verFont)

        # 版权
        self.nwCopyright = QLabel("版权所有 © 2026 冯逸岚", self)
        self.nwCopyright.setAlignment(QtAlignCenter)

        self.nwRights = QLabel("保留所有权利", self)
        self.nwRights.setAlignment(QtAlignCenter)

        # 许可声明（GPL v3 合规要求，保留）
        self.nwLicence = QLabel(
            "本项目基于 novelWriter，遵循 "
            + formatLink("https://www.gnu.org/licenses/gpl-3.0.html", "GPL v3.0"),
            self,
        )
        self.nwLicence.setOpenExternalLinks(True)
        self.nwLicence.setAlignment(QtAlignCenter)

        # 按钮
        self.btnClose = SHARED.theme.getStandardButton(nwStandardButton.CLOSE, self)
        self.btnClose.clicked.connect(self.closeDialog)

        self.btnBox = QDialogButtonBox(self)
        self.btnBox.addButton(self.btnClose, QtRoleDestruct)

        # 组装：上下各一段伸张，把图标组压在中间偏上，版权与许可沉到底部
        self.outerBox = QVBoxLayout()
        self.outerBox.addStretch(1)
        self.outerBox.addWidget(self.nwLogo, 0, QtAlignCenter)
        self.outerBox.addSpacing(20)
        self.outerBox.addWidget(self.nwName, 0, QtAlignCenter)
        self.outerBox.addSpacing(12)
        self.outerBox.addWidget(self.nwVersion, 0, QtAlignCenter)
        self.outerBox.addStretch(1)
        self.outerBox.addWidget(self.nwCopyright, 0, QtAlignCenter)
        self.outerBox.addWidget(self.nwRights, 0, QtAlignCenter)
        self.outerBox.addSpacing(10)
        self.outerBox.addWidget(self.nwLicence, 0, QtAlignCenter)
        self.outerBox.addSpacing(14)
        self.outerBox.addWidget(self.btnBox, 0, QtAlignCenter)
        self.outerBox.addSpacing(10)

        self.setLayout(self.outerBox)
        self.setSizeGripEnabled(False)

        logger.debug("Ready: GuiAbout")

    def __del__(self) -> None:  # pragma: no cover
        """Class destructor."""
        logger.debug("Delete: GuiAbout")

    ##
    #  Events
    ##

    def closeEvent(self, event: QCloseEvent) -> None:
        """Capture the close event and perform cleanup."""
        event.accept()
        self.softDelete()
