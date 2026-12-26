"""
novelWriter - Version Info Widget
=================================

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

from datetime import datetime

from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from novelwriter import CONFIG, SHARED, __date__, __version__

logger = logging.getLogger(__name__)


class VersionInfoWidget(QWidget):
    """Custom: 版本与构建日期。

    上游这一块原本还挂着「发行说明」和「最新版本：立即检查」两个链接，
    它们分别指向 releases.novelwriter.io 和 saga-soft 的 GitHub API，
    拉回来的是别人的版本号。云桴没有自己的发布渠道，这套逻辑整体移除，
    现在只显示「版本 0.1.0  📅 2026/12/25」。

    版本号直接取 __version__ 原文，不过上游的 formatVersion()：
    那个函数会把 "0.1.0" 转成 "0.1 Patch 0"，语义不对。

    将来有了自有仓库，要恢复在线检查，改动点在三处：
      1. 这个类里加回一个 QLabel 与 linkActivated 槽
      2. novelwriter/constants.py 的 URL_RELEASES 换成自己的发布页
      3. 新增一个后台线程去查自己的 releases API
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        trVersion = self.tr("版本")

        # Labels
        iPx = SHARED.theme.baseIconHeight

        self._pixDate = QLabel(self)
        self._pixDate.setPixmap(SHARED.theme.getPixmap("calendar:default", iPx, iPx))

        self._lblVersion = QLabel(f"{trVersion} {__version__}", self)
        self._lblDate = QLabel(CONFIG.localDate(datetime.strptime(__date__, "%Y-%m-%d")), self)

        # Assemble
        self._info = QHBoxLayout()
        self._info.addWidget(self._lblVersion, 0)
        self._info.addSpacing(6)
        self._info.addWidget(self._pixDate, 0)
        self._info.addWidget(self._lblDate, 0)
        self._info.addStretch(1)
        self._info.setSpacing(2)
        self._info.setContentsMargins(0, 0, 0, 0)

        self._layout = QVBoxLayout()
        self._layout.addLayout(self._info)
        self._layout.setSpacing(8)
        self._layout.setContentsMargins(0, 0, 0, 0)

        self.setLayout(self._layout)
