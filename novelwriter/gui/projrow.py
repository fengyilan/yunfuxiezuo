# NovelWriter
"""Custom: 项目树的行怎么画（0.4 口径，锚 116 + 稿八）。

左栏按 116 号口径改成「书名行 + 单树」：

* 分组（卷 / 人物 / 地点 …）      缩进 10、行高 26、11.5px、透明度 .40、不可选中
* 章（H2 文档）                   缩进 36、行高 29、12.5px、透明度 .75
* 场景（H3 及更深）               缩进 50、行高 29、12.5px、透明度 .75
* 卡片（非小说根下的条目）        缩进 22 + 8px 圆点、行高 29、透明度 .62

右侧 16 留白里放两样东西：分组放数量（「6 章 · 2.8 万字」/「8 张」），
章放状态两字（固定 34px 列右对齐）。活动行改用 2px 竖条 + 一层很淡的底，
不再是原来那块深色带。

图标与折叠三角恢复（0.4.1 起）：纯文字树在实机上没有层次，分组行认不出是分组，
条目行只剩一个空心圆。现在分组行给折叠三角 + 类型图标，章/场景/条目行给类型图标，
缩进仍保留，层级由「缩进 + 图标 + 三角」三样一起表达。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import QPointF, QRect, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPainterPath,
    QPalette,
)
from PyQt6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem

from novelwriter.gui.rowdelegate import RowColourDelegate, accentColour, faintColour

if TYPE_CHECKING:
    from novelwriter.models.itemmodel import ProjectNode

# 行高与缩进（116 号的数）
H_GROUP = 26
H_ROW = 29
L_GROUP = 10
L_CHAPTER = 36
L_SCENE = 50
L_CARD = 22
PAD_R = 16
STATUS_W = 28

# 图标与折叠三角（分组行的三角占 TRI_W，图标统一 ICON_SIZE，后面留 GAP_ICON）
ICON_SIZE = 14
TRI_W = 9
GAP_ICON = 7

# 字号（稿八 CSS 的 px，按逻辑像素直接给）
F_GROUP = 11.5
F_CHAPTER = 12.5
F_CARD = 12.5
F_STATUS = 11
F_COUNT = 10.5

KIND_GROUP = "group"
KIND_CHAPTER = "chapter"
KIND_SCENE = "scene"
KIND_CARD = "card"

# 状态两字的透明度。Custom: 2026-12-30 船长定「就用一种　靠文字就行　而且不占视觉」，
# 四档一律同浓度。原来那张按状态名取浓淡的 STATUS_ALPHA 表已删：名字用户能改，
# 改回去就突然变浓，出分歧谁都想不到是这张表。浓度直接写在取用处（见 tailAlpha）。
STATUS_NONE = {"", "不显示", "无", "未写"}

# 重要性形状 → 竖条数。上游用同色不同形状区分级别，只画颜色等于没画。
# Custom: 2026-12-30 默认四档改用 BARS_1~4（一条到四条竖条）。旧 key 必须留着：
# 老工程里存的就是 SQUARE/BLOCK_*，删了老工程树上的条数会退成一条或没了。
_IMPORT_BARS = {
    "BARS_1": 1,
    "BARS_2": 2,
    "BARS_3": 3,
    "BARS_4": 4,
    "SQUARE": 1,
    "BLOCK_1": 1,
    "BLOCK_2": 2,
    "BLOCK_3": 3,
    "BLOCK_4": 4,
    "STAR": 1,
    "CIRCLE_T": 1,
}


def _font(size: float, *, bold: bool = False, spacing: float = 0.0) -> QFont:
    """按逻辑像素给字号，字族跟着主题的界面字体。"""
    font = QFont(QApplication.font())
    font.setPixelSize(max(1, round(size)))
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    if spacing:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return font


def _rowKind(node: ProjectNode) -> str:
    """判断一行属于哪一类：分组 / 章 / 场景 / 卡片。"""
    item = node.item
    if item.isRootType() or item.isFolderType():
        return KIND_GROUP
    if item.itemClass.name != "NOVEL":
        return KIND_CARD
    heading = item.mainHeading or ""
    if heading == "H1":
        return KIND_GROUP
    if heading == "H2":
        return KIND_CHAPTER
    if heading:
        return KIND_SCENE
    return KIND_CHAPTER


def _depth(node: ProjectNode) -> int:
    """行在树里的深度（根为 0）。"""
    depth = 0
    parent = node.parent()
    while parent is not None:
        depth += 1
        parent = parent.parent()
    return depth


def _wordText(count: int) -> str:
    """字数文案：不足一万给整数，上了万给一位小数加「万」。"""
    if count >= 10000:
        return f"{count / 10000:.1f} 万字"
    return f"{count} 字"


class ProjectRowDelegate(RowColourDelegate):
    """Custom: 项目树的行画法。"""

    # 探针用：记录每行实际落笔的位置与判定出的类型
    lastPaints: dict[str, tuple[int, int, str]] = {}
    # 探针用：记录每行名称区实际拿到多宽（关开关后这段要变宽，见 tests/ui）
    lastNameW: dict[str, int] = {}
    # Custom: 2026-12-30 状态两字列实际写了什么（空串表示这行没设状态）。
    # 只给用例断言用（C-004），不参与绘制。
    lastStatusText: dict[str, str] = {}

    def kindOf(self, index) -> str:  # noqa: ANN001
        """Expose the row kind for the tree (hit tests, click toggles)."""
        return _rowKind(self.node(index))

    def node(self, index) -> ProjectNode | None:  # noqa: ANN001
        """The node behind an index."""
        model = self._tree.model()
        if model is None or not index.isValid():
            return None
        getter = getattr(model, "node", None)
        return getter(index) if callable(getter) else None

    ##
    #  Size
    ##

    def sizeHint(self, option: QStyleOptionViewItem, index) -> object:  # noqa: N802, ANN001
        """行高按类型给。"""
        size = super().sizeHint(option, index)
        node = self.node(index)
        height = H_GROUP if node is not None and _rowKind(node) == KIND_GROUP else H_ROW
        size.setHeight(max(height, 0))
        return size

    ##
    #  Paint
    ##

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:  # noqa: ANN001
        """整行自己画：底色、竖条、文字、右侧数量或状态。"""
        if index.column() != 0:
            return  # 所有内容都画在第 0 列（其余列已隐藏）
        node = self.node(index)
        if node is None:
            return

        opt = QStyleOptionViewItem(option)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        kind = _rowKind(node)
        rect = opt.rect
        handle = node.item.itemHandle
        isActive = handle is not None and handle == self._activeHandleOf()
        isSelected = bool(opt.state & QStyle.StateFlag.State_Selected)
        # Custom: item.isActive 是右键「切换活动状态」写的那个标记，
        # 0.3.1 在右侧有勾选框，0.4 一直没画——点了菜单看着没反应。
        itemActive = bool(node.item.isActive)

        text = QApplication.palette().color(QPalette.ColorRole.WindowText)

        if isActive:
            painter.fillRect(rect, self._activeBand(text))
            stem = QRect(rect.left(), rect.top() + 6, 2, max(0, rect.height() - 12))
            painter.fillRect(stem, self._colour(text, 0.92))
        elif isSelected:
            painter.fillRect(rect, faintColour())
        elif bool(opt.state & QStyle.StateFlag.State_MouseOver):
            # 悬停：极淡一层，比选中带轻，鼠标离开后树会自己重绘
            painter.fillRect(rect, self._colour(text, 0.035))

        # 名字
        left = {
            KIND_GROUP: L_GROUP,
            KIND_CHAPTER: L_CHAPTER,
            KIND_SCENE: L_SCENE,
            KIND_CARD: L_CARD,
        }[kind]
        # Custom: 第四层以下每深一层再退 12。原来只有三档缩进，卷/章/场景
        # 再往下全挤在同一列，看着像「四层以后的文件不见了」。
        extra = max(0, _depth(node) - 3)
        if extra:
            left += min(extra * 12, max(0, (rect.width() - left - 90) // 2))
        dark = text.lightness() > 140  # 深色主题的界面文字是浅的
        alpha = {
            KIND_GROUP: 0.62 if dark else 0.58,
            KIND_CHAPTER: 0.92 if dark else 0.88,
            KIND_SCENE: 0.92 if dark else 0.88,
            KIND_CARD: 0.86 if dark else 0.82,
        }[kind]
        if isActive:
            alpha = 0.96

        # 折叠三角：只有分组行有，而且真的有子节点
        if kind == KIND_GROUP and node.children:
            idx = self._indexOf(node)
            self._paintArrow(
                painter,
                rect,
                rect.left() + L_GROUP,
                bool(idx.isValid() and self._tree.isExpanded(idx)),
                text,
            )

        # 类型图标：分组行排在三角右边，其余行直接落在缩进处。
        # 透明度跟着本行的文字档走，图标才不会比名字更抢。
        iconX = rect.left() + left + (TRI_W if kind == KIND_GROUP else 0)
        icon = node.item.getMainIcon()
        if not icon.isNull():
            iconRect = QRect(
                iconX,
                rect.center().y() - ICON_SIZE // 2,
                ICON_SIZE,
                ICON_SIZE,
            )
            painter.setOpacity(
                1.0 if isActive else (0.85 if kind == KIND_GROUP else 1.0)
            )
            icon.paint(
                painter,
                iconRect,
                Qt.AlignmentFlag.AlignCenter,
                QIcon.Mode.Normal,
                QIcon.State.Off,
            )
            painter.setOpacity(1.0)

        bold = False
        spacing = 0.3 if kind == KIND_GROUP else 0.0
        font = _font(
            {KIND_GROUP: F_GROUP, KIND_CHAPTER: F_CHAPTER, KIND_SCENE: F_CHAPTER, KIND_CARD: F_CARD}[kind],
            bold=bold,
            spacing=spacing,
        )
        painter.setFont(font)
        metrics = QFontMetrics(font)

        xText = iconX + ICON_SIZE + GAP_ICON
        ProjectRowDelegate.lastPaints[node.item.itemName] = (rect.left(), left, kind)

        # 右侧从右往左排：状态两字 → 重要性色块 → 活动点
        right = rect.right() - PAD_R
        cursor = right
        tailW = 0
        tailText = ""
        tailFont = None
        tailAlpha = 0.0
        if kind == KIND_GROUP:
            tailText = self._groupCount(node)
            tailFont = _font(F_COUNT)
            tailAlpha = 0.32
        elif kind == KIND_CHAPTER and (self._showStatus()):
            status = self._statusOf(node)
            if status in STATUS_NONE:
                tailText = ""
            else:
                tailText = status
                # Custom: 四档一律同浓度（船长 2026-12-30），不再按状态名取透明度。
                tailAlpha = 0.54
            tailFont = _font(F_STATUS)
        if tailFont is not None:
            tailW = STATUS_W if kind == KIND_CHAPTER else QFontMetrics(tailFont).horizontalAdvance(tailText)
            cursor -= tailW
        # Custom: 记下这行右侧写了什么，供 C-004 用（章节行是状态两字，分组行
        # 是数量文案）。用例读这个字典，不去调内部格式化函数。
        ProjectRowDelegate.lastStatusText[node.item.itemName] = tailText

        # 重要性：0.3.1 右侧那个小方块的对应物。上游四项重要性常常同色，
        # 靠形状区分（一个方块到四个方块），所以这里按条数画，不能只画颜色。
        # Custom: 只给卡片画。小说文档右键只有「设置状态」（没有设置重要性），
        # 在章节行上再挂一条恒为第一档的紫条，等于摆了个设不了的东西
        # （船长 2026-12-29「章节只有2种属性，却有3个图标」）。
        importance = (
            self._importMark(node)
            if kind == KIND_CARD and self._showImportance()
            else None
        )
        if importance is not None:
            colour, bars = importance
            markW = bars * 3 + (bars - 1) * 2
            # Custom: 三个标记（活动点 / 重要性条 / 状态字）之间收一收，
            # 原来各留 8，串起来显得空（船长 2026-12-29「这三个间距是不是有点大」）。
            cursor -= markW + 5
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(colour)
            top = rect.center().y() - 5
            for bar in range(bars):
                painter.drawRect(QRect(cursor + bar * 5, top, 3, 10))
            cursor -= 5

        # 活动标记：右键「切换活动状态」写在 item.isActive，0.3.1 有勾选框，
        # 0.4 用右侧一个实心点。点太小、太淡等于没画（实测只变 25 个像素）。
        if itemActive and self._showActive():
            # Custom: 活动点与重要性条之间由 18 收到 12，跟上面同一口径
            cursor -= 12
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._colour(text, 0.62))
            painter.drawEllipse(QRect(cursor - 7, rect.center().y() - 3, 7, 7))
            painter.setBrush(Qt.BrushStyle.NoBrush)

        nameRect = QRect(xText, rect.top(), max(0, cursor - xText - 10), rect.height())
        ProjectRowDelegate.lastNameW[node.item.itemName] = nameRect.width()
        name = node.item.itemName
        elided = metrics.elidedText(name, Qt.TextElideMode.ElideRight, nameRect.width())
        painter.setPen(self._colour(text, alpha))
        painter.drawText(
            nameRect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            elided,
        )

        # 搜索命中的那一段提亮 + 下划线
        self._paintMatch(painter, nameRect, metrics, name, elided, text, isActive)

        if tailFont is not None:
            painter.setFont(tailFont)
            tailMetrics = QFontMetrics(tailFont)
            if tailText:
                painter.setPen(self._colour(text, tailAlpha))
                tailRect = QRect(right - tailW, rect.top(), tailW, rect.height())
                painter.drawText(
                    tailRect,
                    int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                    tailText,
                )
            elif kind == KIND_CHAPTER:
                # 未写：留一个很淡的点
                dot = QRect(right - 3, rect.center().y() - 2, 4, 4)
                painter.setPen(self._colour(text, 0.10))
                painter.setBrush(self._colour(text, 0.10))
                painter.drawEllipse(dot)
                painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.restore()

    ##
    #  Internals
    ##

    def _colour(self, base: QColor, alpha: float) -> QColor:
        colour = QColor(base)
        colour.setAlphaF(max(0.0, min(1.0, alpha)))
        return colour

    def _paintArrow(
        self,
        painter: QPainter,
        rect: QRect,
        x: int,
        expanded: bool,
        text: QColor,
    ) -> None:
        """折叠三角：展开朝下、收起朝右，颜色跟分组行的文字同档。"""
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._colour(text, 0.58))
        cy = float(rect.center().y())
        path = QPainterPath()
        if expanded:
            path.moveTo(QPointF(x, cy - 2.0))
            path.lineTo(QPointF(x + 7.0, cy - 2.0))
            path.lineTo(QPointF(x + 3.5, cy + 2.6))
        else:
            path.moveTo(QPointF(x + 1.6, cy - 4.0))
            path.lineTo(QPointF(x + 6.2, cy))
            path.lineTo(QPointF(x + 1.6, cy + 4.0))
        path.closeSubpath()
        painter.drawPath(path)
        painter.restore()

    def _activeBand(self, text: QColor) -> QColor:
        """活动行的底：文字色 5.5%，比选中行的淡带更轻。"""
        return self._colour(text, 0.055)

    def _showStatus(self) -> bool:
        from novelwriter import CONFIG

        return bool(CONFIG.showStatusColumn)

    def _showActive(self) -> bool:
        """Custom: 活动点（130）。开关关掉后行尾不画点，宽度跟着回收。"""
        from novelwriter import CONFIG

        return bool(CONFIG.showActiveColumn)

    def _showImportance(self) -> bool:
        """Custom: 重要性竖条（130）。新建的这一项，默认开。"""
        from novelwriter import CONFIG

        return bool(CONFIG.showImportanceColumn)

    def _statusOf(self, node: ProjectNode) -> str:
        # Custom: 2026-12-30 134 C-004 跑出来的缺陷——没设过状态的章节，
        # getImportStatus() 会回落到状态表的第一个默认档，于是每一章都顶着
        # 同一个档名（旧默认是「新建」，四档改名后就是「大纲」），等于替船长
        # 认了状态。未设定状态的行，这里就该是空的。
        # 合并注（锚 2026-12-30）：锚侧在同一处也做了判空，理由是 itemStatus
        # 表的第一项 key 为 None、直接查表会把「新建」当成默认值画上去
        # （船长 2026-12-29「这里传值不是咱们设定的」）。两版行为一致，
        # 注释取帆版，锚侧理由留这一行备查。
        if not node.item.itemStatus:
            return ""
        text, _ = node.item.getImportStatus()
        return (text or "").strip()

    def _importMark(self, node: ProjectNode) -> tuple[QColor, int] | None:
        """重要性的颜色与条数；没设过就不画。

        Custom: 上游这四项重要性常常同一个颜色，靠形状（一个方块到四个
        方块）区分。只画颜色的话，右键「设置重要性为…」换了一级，界面上
        一点动静都没有（2026-12-29 船长报的就是这个，实测只变 25 个像素）。
        """
        key = node.item.itemImport
        if not key:
            return None
        from novelwriter import SHARED

        entry = SHARED.project.data.itemImport[key]
        if entry is None or not getattr(entry, "name", ""):
            return None
        colour = QColor(entry.color)
        colour.setAlphaF(0.85)
        shape = getattr(entry, "shape", "")
        shapeName = getattr(shape, "name", str(shape)).upper()
        bars = _IMPORT_BARS.get(shapeName, 1)
        return colour, bars

    def _groupWords(self, node: ProjectNode) -> int:
        """分组右侧的数量。

        Custom: 中文口径下算字数（charCount），英文口径下才算词数。上游一律
        用 wordCount，中文整段只会被算成几十个词，树上数字和作者自己数的
        对不上（船长 2026-12-29「字数统计不对」）。
        """
        from novelwriter import CONFIG

        item = node.item
        total = (item.charCount or 0) if CONFIG.useCharCount else (item.wordCount or 0)
        for child in node.children:
            total += self._groupWords(child)
        return total

    def _chapterCount(self, node: ProjectNode) -> int:
        total = 0
        for child in node.children:
            if _rowKind(child) == KIND_CHAPTER:
                total += 1
            total += self._chapterCount(child)
        return total

    def _groupCount(self, node: ProjectNode) -> str:
        """分组右侧：书稿根/卷给字数（折叠时带章数），卡片根给张数。"""
        cls = node.item.itemClass.name
        if cls in ("CHARACTER", "WORLD", "OBJECT", "PLOT", "TIMELINE", "ENTITY", "CUSTOM"):
            return f"{self._leafCount(node)} 张"
        if cls == "ARCHIVE":
            return f"{self._leafCount(node)} 份"
        if cls in ("TEMPLATE", "TRASH"):
            return f"{self._leafCount(node)} 个"

        words = self._groupWords(node)
        index = self._indexOf(node)
        expanded = index.isValid() and self._tree.isExpanded(index)
        chapters = self._chapterCount(node)
        if expanded or not chapters:
            return _wordText(words)
        return f"{chapters} 章 · {_wordText(words)}"

    def _leafCount(self, node: ProjectNode) -> int:
        total = 0
        for child in node.children:
            if child.children:
                total += self._leafCount(child)
            else:
                total += 1
        return total

    def _indexOf(self, node: ProjectNode):  # noqa: ANN201
        model = self._tree.model()
        getter = getattr(model, "indexFromNode", None)
        if callable(getter):
            return getter(node)
        getter = getattr(model, "indexFromHandle", None)
        if callable(getter):
            return getter(node.item.itemHandle)
        return self._tree.rootIndex()

    def _paintMatch(
        self,
        painter: QPainter,
        rect: QRect,
        metrics: QFontMetrics,
        name: str,
        elided: str,
        text: QColor,
        isActive: bool,
    ) -> None:
        """把命中的字提亮并加下划线。"""
        needle = getattr(self._tree, "searchText", "")
        if not needle or elided != name:
            return
        lower = name.lower()
        pos = lower.find(needle.lower())
        if pos < 0:
            return
        x0 = metrics.horizontalAdvance(name[:pos])
        width = metrics.horizontalAdvance(name[pos : pos + len(needle)])
        if width <= 0:
            return
        colour = self._colour(text, 0.95 if not isActive else 1.0)
        painter.save()
        painter.setPen(colour)
        font = QFont(painter.font())
        font.setUnderline(True)
        painter.setFont(font)
        clip = QRect(rect.left() + x0, rect.top(), width, rect.height())
        painter.setClipRect(clip)
        painter.drawText(
            rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            name,
        )
        painter.restore()
