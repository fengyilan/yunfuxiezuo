"""
云桴写作 - 中文回退词条
====================================

Custom addition. The bundled ``nw_zh_CN.qm`` catalog does not cover every
string the program uses, so Qt falls back to the English source text for
those. This map supplies Chinese text for them, and is consulted by the
translator wrapper in ``config.py`` after the bundled catalogs have failed.

Only strings that the catalogs actually miss belong here; anything else
must go through the catalog files as usual.
"""

from __future__ import annotations

import re

ZH_FALLBACK: dict[str, str] = {

    # Generic / shared
    "Common": "通用",
    "Constant": "常量",
    "Stats": "统计",
    "Units": "单位",
    "More": "更多",
    "Advanced": "高级",
    "Button": "按钮",
    "Details": "详情",
    "View": "查看",
    "Edit": "编辑",
    "Uses": "引用",
    "Filters": "筛选",
    "Root Folders": "根文件夹",
    "Content": "内容",
    "Column": "列",
    "Columns": "列",
    "Count": "计数",
    "Statistics": "统计",
    "Problems": "问题",
    "Builds": "导出",
    "Goals": "目标",
    "Story View": "故事视图",
    "StoryViews": "故事视图",
    "Link": "链接",
    "Link Text": "链接文字",
    "URL": "网址",

    # Preferences
    "If off, only shows novel word count.": "关闭后只统计小说正文的字数。",
    "Force right-to-left layout": "强制从右到左排版",
    "If off, layout direction is determined by the display language.": (
        "关闭后，排版方向由界面语言决定。"
    ),
    "Hides the entire document footer.": "隐藏整个文档页脚。",
    'Minimal document header in "Focus Mode"': "聚焦模式下的极简文档页头",
    "Hides the title and most buttons.": "隐藏标题和大部分按钮。",
    'Show writing goal in "Focus Mode"': "在聚焦模式下显示写作目标",
    "Keeps the goal progress in the status bar.": "在状态栏保留目标进度。",
    "Ask before exiting NovelWrite": "退出前询问",
    "Backup frequency": "备份频率",
    "Keeps one backup for each time period.": "每个时间段各保留一份备份。",
    "Tab size": "制表符宽度",
    "Line height": "行高",
    "The relative line height in the editor and viewer.": "编辑器与查看器中的相对行高。",
    "Shows the line of the cursor in a different background colour.": (
        "用不同的背景色标出光标所在行。"
    ),
    "Use Unix line endings for all project files": "所有项目文件使用 Unix 换行符",

    # Project Settings
    "Enable right-to-left text support": "启用从右到左文本支持",
    "Improves RTL text handling in editor and manuscript.": (
        "改善编辑器与稿件中的 RTL（从右到左）文本处理。"
    ),
    "Writing Goals": "写作目标",
    "Project target": "项目总目标",
    "Set to zero to disable.": "设为 0 表示关闭。",
    "Daily writing goal": "每日写作目标",
    "Count characters instead of words": "按字数而不是词数统计",
    "Planned completion date": "计划完成日期",
    "Calculate daily goal automatically": "自动计算每日目标",
    "Calculates daily goal based on project target and date.": (
        "根据项目总目标和计划日期推算每日目标。"
    ),
    "Included Novel Root Folders": "计入统计的小说根文件夹",
    "Ignore case for keywords": "关键词忽略大小写",

    # Project handling
    "This project is a backup copy. Do you want to make it a separate project "
    "so novelWriter can tell it apart from the original?": (
        "这个项目是一份备份副本。要把它转为独立项目，好让云桴写作把它和原项目区分开吗？"
    ),
    "This project appears to be a copy of another project. It was either copied "
    "outside of novelWriter, or is a backup copy. Do you want to make it a "
    "separate project so novelWriter can tell them apart?": (
        "这个项目看起来是另一个项目的副本：可能是在云桴写作之外复制的，也可能是备份副本。"
        "要把它转为独立项目，好让云桴写作把两者区分开吗？"
    ),
    "Backup from: {0}": "备份来源：{0}",

    # Editor and viewer
    "This document has been changed outside of NovelWrite while it was open. "
    "Overwrite the file on disk?": (
        "这份文档在打开期间被外部修改过。要用当前内容覆盖磁盘上的文件吗？"
    ),
    "Spell checking requires the package {0}. It does not appear to be installed.": (
        "拼写检查需要 {0} 包，但没有检测到它已经安装。"
    ),
    "Auto-Replace Symbols": "自动替换符号",
    "Markdown Link": "Markdown 链接",
    "Format as Bullet List": "转为无序列表",
    "Format as Numbered List": "转为有序列表",
    "Zoom Out": "缩小",
    "Reset Zoom": "重置缩放",
    "Zoom In": "放大",
    "Show Tabs and Spaces": "显示制表符与空格",
    "Show Line Endings": "显示换行符",
    "Enable First Line Indent for Novel Documents": "小说文档启用首行缩进",
    "NORMAL": "普通",
    "INSERT": "插入",
    "VISUAL": "可视",
    "V-LINE": "可视行",
    "Horizontal Rule": "水平分隔线",
    "Include Sub-Heading Counts": "包含子标题字数",
    "Set Children to ...": "将子项设为...",

    # Insert menu
    "En Space": "半角空格",
    "Em Space": "全角空格",

    # Main menu and dialogs
    "About NovelWrite": "关于云桴写作",
    "The NovelWrite Website": "云桴写作官网",
    "NovelWrite is ready ...": "云桴写作已就绪 ...",
    "The project is already open by another instance of NovelWrite, and is "
    "therefore locked. Override lock and continue anyway?": (
        "该项目已在另一个云桴写作中打开，因而现在被锁定。是否覆盖锁定并继续？"
    ),
    "Note: If the program or the computer previously crashed, the lock can "
    "safely be overridden. However, overriding it is not recommended if the "
    "project is open in another instance of NovelWrite. Doing so may corrupt "
    "the project.": (
        "注意：如果程序或计算机在此前崩溃，你可以安全地覆盖锁定。然而，如果项目是在另一个 "
        "云桴写作中打开的，则不建议覆盖它。这样做可能会损坏该项目。"
    ),
    "Some changes will not be applied until NovelWrite has been restarted.": (
        "部分改动需要重启云桴写作后才会生效。"
    ),
    "Do you want to exit NovelWrite?": "要退出云桴写作吗？",
    'Loaded theme "{0}" by {1}': "已载入主题“{0}”，作者 {1}",
    "You are now running NovelWrite version {0}.": "当前运行的云桴写作版本为 {0}。",

    # Status bar
    "Reset Daily Progress": "重置今日进度",
    "Do you want to reset the daily progress count?": "要重置今日进度计数吗？",
    "Daily Progress: {0}/{1}": "今日进度：{0}/{1}",
    "Project Progress: {0}/{1}": "全书进度：{0}/{1}",

    # Outline
    "Outline View Settings": "大纲视图设置",
    "Add to column": "加入列",
    "Remove from column": "从列中移除",
    "Rename column": "重命名列",
    "Add column": "新增列",
    "Remove column": "删除列",
    "Page {0}": "第 {0} 页",

    # Search
    "{0} matches": "{0} 个匹配",

    # Story view
    "Export the story view data": "导出故事视图数据",
    "Manage Views": "管理视图",
    "Add a new view": "新建视图",
    "Delete current view": "删除当前视图",
    "Duplicate current view": "复制当前视图",
    "Edit current view": "编辑当前视图",
    "Refresh current view": "刷新当前视图",
    "Highlight Reference": "高亮引用",
    "Delete view '{0}'?": "删除视图“{0}”？",

    # Manuscript build
    "<{0}> in {1}": "{1} 中的 <{0}>",

    # Chapter export
    "Export ...": "导出…",
    "Export Selected ...": "导出选中章节…",
    "Selected {0} Chapters": "已选 {0} 章",
    # Manuscript build settings: labels the bundled catalog never translated
    "Include tags and references": "包含标签与引用",
    "Ignore these keys": "忽略这些键",
    "Insert note root folder labels as titles": "笔记根文件夹名作为标题插入",
    "Justify text on manual line breaks": "手动换行也两端对齐",
    "Show status label under headings": "在标题下显示状态标签",
    "Top and bottom margins": "上下边距",
    "Left and right margins": "左右边距",
    "Inner and outer margins": "内外边距",
    "Gutter margin": "装订线边距",
    "Double-sided pages": "双面排版",
    "Page header for even pages": "偶数页页眉",
    "EPUB Options": "EPUB 选项",
    "Nested table of contents": "嵌套目录",

    # Constants: export formats, filters, page breaks, backup periods
    "Flat Open Document (.fodt)": "扁平开放文档（.fodt）",
    "HTML 5 (.html)": "HTML 5（.html）",
    "Electronic Publication E-book (.epub)": "电子出版物电子书（.epub）",
    "Standard Markdown (.md)": "标准 Markdown（.md）",
    "JSON + HTML 5 (.json)": "JSON + HTML 5（.json）",
    "Per Session": "每次会话",
    "Per Day": "每天",
    "Per Week": "每周",
    "Per Month": "每月",
    "Document Filters": "文档筛选",
    "Content Filters": "内容筛选",
    "Novel documents": "小说文档",
    "Project notes": "项目笔记",
    "Inactive documents": "未启用文档",
    "Headings": "标题",
    "Body text paragraphs": "正文段落",
    "Tags and references": "标签与引用",
    "Comments and footnotes": "注释与脚注",
    "No Break": "不强制分页",
    "Any Page": "任意页",
    "Odd Page": "奇数页",

    # Constants: document state and statistics
    "Story Structure": "故事结构",
    "Saved": "已保存",
    "Unsaved": "未保存",
    "Missing Auto-Replace Keys": "缺失的自动替换键",
    "Characters in dialogue": "对话字数",
    "Dialogue": "对话",
    "characters": "字符",
    "words": "词",
    "lines": "行",
    # Custom: editor context menu cleanup tools
    "Remove Blank Lines": "删除空行",
    "Merge Into One Paragraph": "合为一段",
    "Clear Formatting": "清除格式",
    "Select the text you want to clean up first.": "请先选中要处理的文字。",
}
# Custom: the Chinese catalog calls the manuscript feature "构建", but the
# interface consistently calls it "导出" instead. These are the entries that
# cannot be mapped by a plain word replacement.
ZH_RENAME: dict[str, str] = {
    "构建手稿": "导出手稿",
    "手稿构建": "导出手稿",
}


def zhRename(text: str) -> str:
    """Rename the manuscript build wording to export wording."""
    if not text:
        return text
    if (renamed := ZH_RENAME.get(text)) is not None:
        return renamed
    if "构建" in text:
        text = text.replace("构建", "导出")
    # Custom: 2026-12-25 产品对外名为「云桴写作」。
    # 译文其实来自 nw_zh_CN.qm，里面写的是上游名 novelWriter，而
    # config.py 的翻译包装器会先把 novelWriter 换成 NovelWrite（1.0 时期
    # 想统一的内部名）。两者都会在界面上露出英文名，这里统一收口成
    # 对外产品名。只动译文，不动 ZH_FALLBACK 的 key——key 必须和源码、
    # .qm 里的英文原文对得上，改了查表就失效。
    if "NovelWrite" in text or "novelWriter" in text:
        text = text.replace("novelWriter", "云桴写作").replace("NovelWrite", "云桴写作")
        # 译文里产品名两侧原本有英文习惯的空格（"另一个 XXX 的实例"），
        # 换成中文名后这些空格在中文里是错的，只在两侧都是中文时收掉；
        # 中英混排的句子保留空格。
        text = re.sub(
            r"(?<=[\u4e00-\u9fff])\s*(云桴写作)\s*(?=[\u4e00-\u9fff\u3000-\u303f\uff01-\uff65])",
            r"\1",
            text,
        )
        # Custom: 2026-12-25 船长指出「实例」是内部术语，用户看不懂。
        # 「该项目已被另一个 X 的实例打开」本来是说「别的窗口里已经开着它」，
        # 改说成「已在另一个 X 中打开」；两条覆盖带「的」和不带「的」两种
        # 译文形态（.qm 与 ZH_FALLBACK 的措辞不同）。
        text = text.replace("已被另一个云桴写作的实例打开", "已在另一个云桴写作中打开")
        text = text.replace("已被另一个云桴写作实例打开", "已在另一个云桴写作中打开")
    return text

