"""
novelWriter - Chinese Keyword Labels
====================================

Custom (3.1-02): the wording used for ``@`` keyword lines when the interface
language is Chinese. The stock labels come from ``nwLabels.KEY_NAME``, which
is also used by the keyword menus, the completer and the project settings, so
they are left alone. This table only affects what the viewer, the exports and
the print preview show for a keyword line, and only in a Chinese interface.

An English interface keeps the stock English labels (``Focus``, ``POV`` …).
"""

from __future__ import annotations

__all__ = ["KEY_LABELS_ZH"]


KEY_LABELS_ZH: dict[str, str] = {
    "@tag": "标签",
    "@pov": "视角人物",
    "@focus": "焦点",
    "@char": "出场人物",
    "@plot": "情节",
    "@time": "时间",
    "@location": "地点",
    "@object": "物品",
    "@entity": "条目",
    "@custom": "自定义",
    "@story": "故事",
    "@mention": "提及",
}
