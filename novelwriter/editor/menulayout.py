"""Custom: the editor context menu, described by a JSON file.

Anchored in 028: the author should be able to reorder the menu, rename a
card in it, or pull one card out of the submenu and put it on the top
level, without anyone touching code.

The layout lives next to ``novelwriter.toml`` as ``menu_layout.json``. It
is read on every popup with an mtime check, so saving the file takes effect
on the next right click, and a broken or missing file never breaks the
menu: the built in default is used, and the one entry that cannot be read
is skipped and reported once.

Node types::

    {"kind": "separator"}
    {"kind": "action", "id": "paste"}
    {"kind": "card", "key": "@char"}
    {"kind": "card", "key": "@char", "label": "主角"}
    {"kind": "group", "items": ["@char", "@pov"]}
    {"kind": "group", "items": ["@char", "separator", "@pov"]}
    {"kind": "submenu", "label": "插入卡片", "children": [...]}
    {"kind": "context"}                      editor's own entries (url, tag)
    {"kind": "context", "scope": "spelling"} spell check block

A group lays its cards out flat at the level it sits on; a submenu is one
more level down. ``context`` is where the entries that only exist for some
cursors go, so the config never has to know whether a tag is under the
mouse.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from novelwriter import CONFIG

if TYPE_CHECKING:
    from PyQt6.QtWidgets import QMenu


##
#  The Built In Layout
##

# Custom: the shape the menu has when there is no config file. Cards are
# grouped the way a scene header reads; the author's own cards can be
# pulled out of the submenu by copying a line of this into their file.
DEFAULT_LAYOUT: dict[str, Any] = {
    "version": 2,
    "context_menu": [
        {
            "kind": "submenu",
            "label": "插入卡片",
            "children": [
                {"kind": "group", "items": ["@char", "@pov", "@focus", "@mention"]},
                {"kind": "separator"},
                {"kind": "group", "items": ["@location", "@object", "@entity"]},
                {"kind": "separator"},
                {"kind": "group", "items": ["@plot", "@time", "@custom"]},
            ],
        },
        {"kind": "context"},
        {"kind": "separator"},
        {"kind": "action", "id": "deleteEmpty"},
        {"kind": "action", "id": "mergeParagraph"},
        {"kind": "action", "id": "clearFormat"},
        {"kind": "action", "id": "splitDocument"},
        {"kind": "separator"},
        {"kind": "action", "id": "cut"},
        {"kind": "action", "id": "copy"},
        {"kind": "action", "id": "paste"},
        {"kind": "action", "id": "selectAll"},
        {"kind": "action", "id": "selectWord"},
        {"kind": "action", "id": "selectParagraph"},
        {"kind": "context", "scope": "spelling"},
    ],
}

FILE_NAME = "menu_layout.json"

# Cached parse of the file, keyed on the mtime so a save is picked up on
# the next popup without watching anything
_cache: dict[str, Any] = {"mtime": None, "layout": None}


def layoutPath() -> Path:
    """Return the path of the menu layout file."""
    return CONFIG.confPath(FILE_NAME)


def loadLayout() -> tuple[dict[str, Any], str]:
    """Return the layout to use, and a problem message if any.

    The message is empty when the file was read fine or is simply absent;
    it is meant for the status bar and fires only on a real error.
    """
    path = layoutPath()
    try:
        mtime = path.stat().st_mtime
    except OSError:
        _cache["mtime"] = None
        _cache["layout"] = None
        return DEFAULT_LAYOUT, ""

    if _cache["mtime"] == mtime and _cache["layout"] is not None:
        return _cache["layout"], ""

    try:
        with open(path, encoding="utf-8") as inFile:
            data = json.load(inFile)
    except (OSError, ValueError):
        _cache["mtime"] = mtime
        _cache["layout"] = DEFAULT_LAYOUT
        return DEFAULT_LAYOUT, f"{FILE_NAME} 有误，已用默认布局"

    if not isinstance(data, dict) or not isinstance(data.get("context_menu"), list):
        _cache["mtime"] = mtime
        _cache["layout"] = DEFAULT_LAYOUT
        return DEFAULT_LAYOUT, f"{FILE_NAME} 结构不对，已用默认布局"

    _cache["mtime"] = mtime
    _cache["layout"] = data
    return data, ""


def clearCache() -> None:
    """Forget the cached layout."""
    _cache["mtime"] = None
    _cache["layout"] = None


##
#  Rendering
##

AddAction = Callable[["QMenu", str], bool]
AddCard = Callable[["QMenu", str, str], bool]
AddContext = Callable[["QMenu", str], None]


def render(
    menu: QMenu,
    nodes: list[Any],
    addAction: AddAction,
    addCard: AddCard,
    addContext: AddContext,
) -> list[str]:
    """Build the menu from the layout nodes.

    Returns the list of nodes that could not be rendered, so the caller can
    say so once. Nothing in here raises: a bad node is skipped and the rest
    of the menu is built as usual.
    """
    problems: list[str] = []
    for node in nodes:
        if not isinstance(node, dict):
            problems.append(str(node))
            continue
        kind = node.get("kind")
        if kind == "separator":
            _separator(menu)
        elif kind == "action":
            if not addAction(menu, str(node.get("id", ""))):
                problems.append(f"动作 {node.get('id')}")
        elif kind == "card":
            if not _addCard(menu, node, addCard):
                problems.append(f"卡片 {node.get('key')}")
        elif kind == "group":
            items = node.get("items")
            if not isinstance(items, list):
                problems.append("组")
                continue
            for item in items:
                if item == "separator" or (isinstance(item, dict) and item.get("kind") == "separator"):
                    _separator(menu)
                elif isinstance(item, str):
                    if not addCard(menu, item, ""):
                        problems.append(f"卡片 {item}")
                elif isinstance(item, dict):
                    if not _addCard(menu, item, addCard):
                        problems.append(f"卡片 {item.get('key')}")
                else:
                    problems.append(str(item))
        elif kind == "submenu":
            label = str(node.get("label") or "插入卡片")
            children = node.get("children")
            if not isinstance(children, list):
                problems.append(f"子菜单 {label}")
                continue
            subMenu = menu.addMenu(label)
            subMenu.setObjectName(f"CardInsertMenu-{uuid.uuid4().hex[:8]}")
            problems.extend(render(subMenu, children, addAction, addCard, addContext))
        elif kind == "context":
            addContext(menu, str(node.get("scope") or ""))
        else:
            problems.append(f"节点类型 {kind}")
    return problems


def _addCard(menu: QMenu, node: dict, addCard: AddCard) -> bool:
    """Add one card node, honouring a label override."""
    key = str(node.get("key") or "")
    if not key:
        return False
    return addCard(menu, key, str(node.get("label") or ""))


def _separator(menu: QMenu) -> None:
    """Add a separator unless the menu is empty or already ends with one."""
    actions = menu.actions()
    if actions and not actions[-1].isSeparator():
        menu.addSeparator()


##
#  Dumping
##

def dumpLayout() -> str:
    """Return the layout that is in use, as JSON text.

    Card nodes get their resolved label added, so the output can be saved
    as ``menu_layout.json`` and edited: the author sees the wording they
    will get, not only the keyword.
    """
    from novelwriter.editor.cardinsert import KIND_BY_TAG

    layout, _ = loadLayout()
    nodes = _normalise(layout.get("context_menu", []), KIND_BY_TAG)
    return json.dumps(
        {"version": 2, "context_menu": nodes},
        ensure_ascii=False,
        indent=2,
    )


def _normalise(nodes: list[Any], labels: dict[str, str]) -> list[Any]:
    """Copy the nodes, filling in the card labels."""
    out: list[Any] = []
    for node in nodes:
        if not isinstance(node, dict):
            out.append(node)
            continue
        kind = node.get("kind")
        if kind == "card":
            key = str(node.get("key") or "")
            item = {"kind": "card", "key": key}
            item["label"] = str(node.get("label") or labels.get(key, ""))
            out.append(item)
        elif kind == "group":
            items: list[Any] = []
            for sub in node.get("items") or []:
                if isinstance(sub, str) and sub != "separator":
                    items.append({"kind": "card", "key": sub, "label": labels.get(sub, "")})
                elif isinstance(sub, dict):
                    key = str(sub.get("key") or "")
                    items.append({
                        "kind": "card",
                        "key": key,
                        "label": str(sub.get("label") or labels.get(key, "")),
                    })
                else:
                    items.append(sub)
            out.append({"kind": "group", "items": items})
        elif kind == "submenu":
            out.append({
                "kind": "submenu",
                "label": str(node.get("label") or ""),
                "children": _normalise(node.get("children") or [], labels),
            })
        else:
            out.append(dict(node))
    return out
