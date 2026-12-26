"""Custom: card insertion menu.

Every card the author can insert is defined in exactly one place in this
module: the label the author sees, the tag written to the text, the root
the card belongs to, and the one line saying what that tag means. The
context menu, the completer popup and the hover card all read from here,
so renaming a card later is a one-line change (see the planning document,
section 3.3).

The menu is flat: a card kind is one click away from the right click, in
the order and grouping the author reads a scene's header in (element,
people, places and things, story). There is no "insert a card" level and
no "attach to an existing card" level; attaching is what inserting a card
kind means in the body text.

The menu never lists the cards themselves. A project with a hundred
characters and a thousand props would turn that into an unusable popup,
and the editor already has the right tool for picking one: after the tag
prefix is written, the command completer pops up with every card of that
kind and filters as the author types. The menu only writes the prefix.

Nothing in here writes to the project tree or creates documents; it only
inserts the tag itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from PyQt6.QtWidgets import QMenu

from novelwriter.common import qtAddAction, qtLambda
from novelwriter.constants import nwItemClass, nwKeyWords

if TYPE_CHECKING:
    from novelwriter.editor.editor import GuiDocEditor


# Custom: what a tag keyword means, taken from the table in section 3.2 of
# the planning document plus the two keys that table missed. The text is
# not drawn in the document; it is shown where the author actually needs
# it, in the completer popup and in the hover card.
CARD_NOTE: dict[str, str] = {
    nwKeyWords.TAG_KEY: "给一个东西起名",
    nwKeyWords.POV_KEY: "这章的视角人物",
    nwKeyWords.FOCUS_KEY: "这一章主要写谁",
    nwKeyWords.CHAR_KEY: "这章谁出场",
    nwKeyWords.PLOT_KEY: "推进哪条线",
    nwKeyWords.TIME_KEY: "故事内时间",
    nwKeyWords.WORLD_KEY: "这一场发生在哪里",
    nwKeyWords.OBJECT_KEY: "这一场用到什么",
    nwKeyWords.ENTITY_KEY: "这一场涉及哪个势力",
    nwKeyWords.CUSTOM_KEY: "自定义标签",
    nwKeyWords.STORY_KEY: "引用小说结构（不是卡）",
    nwKeyWords.MENTION_KEY: "提到但未出场",
}


@dataclass(frozen=True)
class CardKind:
    """One insertable card."""

    label: str
    tag: str
    itemClass: nwItemClass | None

    @property
    def note(self) -> str:
        return CARD_NOTE.get(self.tag, "")


# Custom: the order here is the order of the menu, grouped the way a scene
# header reads. The four character cards stay separate entries: they mean
# different things, and merging them costs an extra click and invites
# wrong picks.
CARD_GROUPS: tuple[tuple[CardKind, ...], ...] = (
    (
        CardKind("人物卡", nwKeyWords.CHAR_KEY, nwItemClass.CHARACTER),
        CardKind("视角人物卡", nwKeyWords.POV_KEY, nwItemClass.CHARACTER),
        CardKind("焦点人物卡", nwKeyWords.FOCUS_KEY, nwItemClass.CHARACTER),
        CardKind("提及人物卡", nwKeyWords.MENTION_KEY, nwItemClass.CHARACTER),
    ),
    (
        CardKind("地点卡", nwKeyWords.WORLD_KEY, nwItemClass.WORLD),
        CardKind("物品卡", nwKeyWords.OBJECT_KEY, nwItemClass.OBJECT),
        CardKind("组织卡", nwKeyWords.ENTITY_KEY, nwItemClass.ENTITY),
    ),
    (
        CardKind("情节卡", nwKeyWords.PLOT_KEY, nwItemClass.PLOT),
        CardKind("时间线卡", nwKeyWords.TIME_KEY, nwItemClass.TIMELINE),
        CardKind("自定义卡", nwKeyWords.CUSTOM_KEY, nwItemClass.CUSTOM),
    ),
)

CARD_KINDS: tuple[CardKind, ...] = tuple(kind for group in CARD_GROUPS for kind in group)

# Custom: the roots a document can be created in and still be a card. A
# document made straight under one of these is the card itself, so it gets
# an ``@tag:`` line (see gui/projtree.py). Built from the table above so a
# new card kind cannot forget to join.
CARD_ROOTS: tuple[nwItemClass, ...] = tuple(
    kind.itemClass for kind in CARD_KINDS if kind.itemClass is not None
)

# Custom: the element card is not in the menu. ``@tag`` is a registration,
# not a reference: it stores the class of the root the definition sits in
# (core/index.py:489), so a ``@tag`` written in the body of a novel gets
# class NOVEL and can never match a ``@char`` reference, and the body has
# no candidates for it either (getKeyWordTags does not look up @tag). It
# stays known to the labels so the hover card and the completer can still
# name it, and definitions are written through the Format menu instead.
ELEMENT_KIND = CardKind("元素卡", nwKeyWords.TAG_KEY, None)

# Custom: keywords that are not cards but still deserve the same one line
# of explanation in the completer, because they sit in the same list.
KEY_LABEL: dict[str, str] = {
    nwKeyWords.STORY_KEY: "故事结构",
}

# Custom: tag keyword -> the label the author knows it by. Built from the
# tables above so a rename never has to be repeated anywhere else.
KIND_BY_TAG: dict[str, str] = {kind.tag: kind.label for kind in CARD_KINDS}
KIND_BY_TAG[ELEMENT_KIND.tag] = ELEMENT_KIND.label
KIND_BY_TAG.update(KEY_LABEL)


def labelForTag(tag: str) -> str:
    """Return "人物卡 · 这章谁出场" for a tag keyword.

    The completer and the hover card both show this line, so the wording
    lives here and nowhere else. An unknown keyword gets an empty string.
    """
    key = tag.strip().lower()
    kind = KIND_BY_TAG.get(key, "")
    note = CARD_NOTE.get(key, "")
    return f"{kind} · {note}" if kind and note else kind


def kindLabel(tag: str) -> str:
    """Return "人物卡" for a tag keyword, or an empty string.

    Used where only the name of the kind fits, like the context menu entry
    that creates the card's note: "新建人物卡" reads, "为标签创建笔记"
    does not.
    """
    return KIND_BY_TAG.get(tag.strip().lower(), "")


def addCardAction(editor: GuiDocEditor, menu: QMenu, tag: str, label: str = "") -> bool:
    """Add one card kind to a menu, and say whether the tag was known.

    ``label`` overrides the wording, which is what lets the author rename a
    card in ``menu_layout.json`` without touching this table. The entry only
    writes the tag prefix; the card itself is picked from the completer,
    which lists and filters the cards of that kind without any size limit.
    """
    key = tag.strip().lower()
    kind = KIND_BY_TAG.get(key, "")
    if not kind:
        return False
    action = qtAddAction(menu, label or kind)
    note = CARD_NOTE.get(key, "")
    if note:
        action.setToolTip(f"{note}（写 {key}: 后从候选里选）")
    action.triggered.connect(qtLambda(editor.insertCardTag, key))
    return True


def addCardMenu(editor: GuiDocEditor, ctxMenu: QMenu) -> None:
    """Add the card kinds to a menu, flat, in the default grouping.

    The editor itself builds its menu from ``menu_layout.json`` now, so this
    is the plain version of that default: one separator between the groups,
    so the author can find a kind by shape as well as by name. The element
    card is left out on purpose, see the note on ``ELEMENT_KIND``.
    """
    for index, group in enumerate(CARD_GROUPS):
        if index > 0 and ctxMenu.actions():
            ctxMenu.addSeparator()
        for kind in group:
            addCardAction(editor, ctxMenu, kind.tag)
