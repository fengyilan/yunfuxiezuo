# -*- coding: utf-8 -*-
"""离屏 UI 自检的运行底座。

为什么要有这个：0.4 第一、二轮验收里，有 5 条缺陷是「点了没反应」这一类
——三角不伸缩、右键全部折叠不收自身、活动状态看不出变化。这类问题截图
验不出来，因为截图只记录一帧静止画面。这个底座用 QMouseEvent 直接把点击
送进控件，再断言控件状态，才测得到。

约定：
- 一律 offscreen 跑，不弹窗、不占用真实桌面；
- 只读打开测试工程，不碰船长的真实项目；
- 断言失败直接抛 AssertionError，由 run_checks.py 汇总。
"""
from __future__ import annotations

import os
import sys

from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

DEV_ROOT = Path(__file__).resolve().parents[2]
if str(DEV_ROOT) not in sys.path:
    sys.path.insert(0, str(DEV_ROOT))

TEST_PROJECT: Path | None = None

FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyhl.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
)


class Context:
    """一次会话：应用、主窗、工程树、出图目录。"""

    def __init__(self, app, main, tree, shotDir: Path | None) -> None:
        self.app = app
        self.main = main
        self.tree = tree
        self.shotDir = shotDir

    ##
    #  Helpers
    ##

    def pump(self, rounds: int = 8) -> None:
        for _ in range(rounds):
            self.app.processEvents()

    def shot(self, name: str) -> Path | None:
        """存一张图，返回路径；没有出图目录就跳过。"""
        if self.shotDir is None:
            return None
        self.shotDir.mkdir(parents=True, exist_ok=True)
        path = self.shotDir / f"{name}.png"
        self.main.grab().save(str(path))
        return path

    def shotWidget(self, widget, name: str) -> Path | None:
        if self.shotDir is None:
            return None
        self.shotDir.mkdir(parents=True, exist_ok=True)
        path = self.shotDir / f"{name}.png"
        widget.grab().save(str(path))
        return path


def resolveProject() -> Path:
    """测试工程路径：只认环境变量 YF_TEST_PROJECT。

    仓库里不留任何机器路径。路径不存在时抛一句说得清的 RuntimeError，
    不往 SHARED.error 里走——离屏没人点，弹窗就等于卡死。
    """
    raw = os.environ.get("YF_TEST_PROJECT", "").strip()
    if not raw:
        raise RuntimeError(
            "没有指定测试工程：请先设环境变量 YF_TEST_PROJECT，指向一个 nwProject.nwx"
            "（也可以指向工程目录，会自动补 nwProject.nwx）。"
        )
    path = Path(raw).expanduser()
    if path.is_dir():
        path = path / "nwProject.nwx"
    if not path.is_file():
        raise RuntimeError(f"测试工程不存在：{path}（YF_TEST_PROJECT 指错了？）")
    return path


def start(theme: str = "light", shotDir: Path | None = None, locale: str = "zh_CN") -> Context:
    """起一个离屏会话并打开测试工程。

    Custom: 2026-12-30 补一句 `initLocalisation`。真实启动时 guimain 会调它
    装语言包，这里漏了 —— 那等于整轮自检都在英文界面下跑，而界面上会露出的
    中文（状态两字、四档状态名）根本测不到。
    """
    from PyQt6.QtCore import QStandardPaths
    from PyQt6.QtGui import QFont, QFontDatabase
    from PyQt6.QtWidgets import QApplication

    global TEST_PROJECT

    TEST_PROJECT = resolveProject()

    app = QApplication.instance() or QApplication([])

    for face in FONT_CANDIDATES:
        if os.path.isfile(face):
            QFontDatabase.addApplicationFont(face)
    app.setFont(QFont("Microsoft YaHei", 9))
    QStandardPaths.setTestModeEnabled(True)
    # Custom: 测试模式的配置目录常是空的，initConfig 会直接报 WinError 3
    for loc in (
        QStandardPaths.StandardLocation.AppLocalDataLocation,
        QStandardPaths.StandardLocation.AppDataLocation,
    ):
        Path(QStandardPaths.writableLocation(loc)).mkdir(parents=True, exist_ok=True)

    from novelwriter import CONFIG, SHARED
    from novelwriter.enum import nwTheme

    CONFIG.initConfig()
    CONFIG.guiLocale = locale
    CONFIG.initLocalisation(app)
    CONFIG.themeMode = nwTheme.DARK if theme == "dark" else nwTheme.LIGHT

    from novelwriter.gui.theme import GuiTheme

    SHARED.initTheme(GuiTheme())
    SHARED.initSharedData(None)

    # 打桩：离屏没人点模态框。索引重建提示、锁定提示这类一律走打印，
    # 否则 openProject 会停在 SHARED.warn 上把整轮卡死（guimain.py:623）。
    SHARED.warn = lambda *a, **k: print("WARN:", *a, flush=True)
    SHARED.error = lambda *a, **k: print("ERROR:", *a, flush=True)
    SHARED.info = lambda *a, **k: print("INFO:", *a, flush=True)
    SHARED.question = lambda *a, **k: print("QUESTION:", *a, flush=True) or True

    # 上一轮被强杀会留下锁，先清掉再开，不然又要弹「项目已锁定」
    for lock in TEST_PROJECT.parent.glob("nwProject.lock*"):
        lock.unlink(missing_ok=True)

    from novelwriter.guimain import GuiMain
    from novelwriter.gui.projtree import GuiProjectTree

    main = GuiMain()
    main.resize(1440, 900)
    main.show()
    app.processEvents()

    if not main.openProject(TEST_PROJECT):
        raise RuntimeError(f"打不开测试工程：{TEST_PROJECT}")

    for _ in range(30):
        app.processEvents()

    tree = main.findChildren(GuiProjectTree)[0]
    return Context(app, main, tree, shotDir)


##
#  事件注入
##


def rowCenterPoint(view, index):
    """行中心点（viewport 坐标系）。"""
    from PyQt6.QtCore import QPoint

    rect = view.visualRect(index)
    return QPoint(rect.left() + max(6, rect.width() // 3), rect.center().y())


def arrowPoint(view, index):
    """分组行折叠三角的位置（跟 projrow.paint 里的 x 口径一致）。"""
    from PyQt6.QtCore import QPoint

    from novelwriter.gui.projrow import L_GROUP

    rect = view.visualRect(index)
    return QPoint(rect.left() + L_GROUP, rect.center().y())


def _send(view, kind, point, button=None, buttons=None) -> None:
    from PyQt6.QtCore import QEvent, QPointF, Qt
    from PyQt6.QtGui import QMouseEvent
    from PyQt6.QtWidgets import QApplication

    left = Qt.MouseButton.LeftButton if button is None else button
    held = left if buttons is None else buttons
    local = QPointF(point)
    globalPos = QPointF(view.viewport().mapToGlobal(point))
    event = QMouseEvent(
        kind, local, globalPos, left, held, Qt.KeyboardModifier.NoModifier
    )
    QApplication.sendEvent(view.viewport(), event)


def click(view, point) -> None:
    """按下+抬起，送进 viewport。"""
    from PyQt6.QtCore import QEvent, Qt

    _send(view, QEvent.Type.MouseButtonPress, point)
    _send(view, QEvent.Type.MouseButtonRelease, point, buttons=Qt.MouseButton.NoButton)


def doubleClick(view, point) -> None:
    """双击（press / dblclick / release）。"""
    from PyQt6.QtCore import QEvent, Qt

    _send(view, QEvent.Type.MouseButtonPress, point)
    _send(view, QEvent.Type.MouseButtonDblClick, point)
    _send(view, QEvent.Type.MouseButtonRelease, point, buttons=Qt.MouseButton.NoButton)


##
#  小工具
##


def imageDiff(left, right) -> int:
    """两张 QImage 里不同的像素个数（尺寸不同直接算全差）。"""
    from PyQt6.QtGui import QImage

    if left.size() != right.size():
        return left.width() * left.height()
    w, h = left.width(), left.height()
    a = left.convertToFormat(QImage.Format.Format_ARGB32)
    b = right.convertToFormat(QImage.Format.Format_ARGB32)
    diff = 0
    for y in range(h):
        for x in range(w):
            if a.pixel(x, y) != b.pixel(x, y):
                diff += 1
    return diff
