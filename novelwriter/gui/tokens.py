# -*- coding: utf-8 -*-
"""Custom: 云桴写作 UI token。

规矩很简单：界面上出现的数只有两类——这里定义的，和由这里推出来的。
不要在界面文件里手写 454、96、40 这种"调出来的数"，调出来的数会散。

对齐靠机制：一个量决定其余（比如带键的行，输入框宽 = 字段宽 − 键宽 − 间距，
右缘自然齐）。判据在 tests/ui/cases_ui.py，规范正文在
_share/07-工程/云桴写作-UI规范-v1.md。

只放已经在第二处出现过的东西。想要新 token，先有第二处用例。
"""
from __future__ import annotations

# 栅格
# ====

# 表单里一个字段的宽度（左缘到右缘）
FIELD_W = 560
# 字段右侧那种单键（选择 / 换一个 / 浏览）的宽度
BTN_W = 96
# 输入框与该键之间的水平间距
FIELD_GAP_X = 10
# 带键的行里输入框的宽度——推导，不手填
ROW_FIELD_W = FIELD_W - BTN_W - FIELD_GAP_X

# 表单缩进：组标题 0，字段行 40（字段比组标题缩进一格）
SECTION_INDENT = 0
FIELD_INDENT = 40

# 竖向节奏
SECTION_GAP = 22  # 组与组之间
ROW_GAP = 14      # 字段行与字段行之间
LABEL_GAP = 7     # 标签与它下面的控件之间

# 控件
# ====

# 输入框、数字框、行内键，一律这个高，保证同一行的基线齐
CTRL_H = 40
# 输入框圆角
CTRL_RADIUS = 7
# 输入框左右内边距
CTRL_PAD_X = 10

# 字级：只留五级，不许多造第六级
FS_PAGE_TITLE = 22  # 页面标题
FS_SECTION = 12     # 组标题（一　这是哪本书）
FS_LABEL = 12       # 字段标签
FS_INPUT = 13       # 输入框正文
FS_NOTE = 12        # 说明、副行

# 颜色
# ====
# 一律取 palette 的墨色再按下面这架梯子取透明度。换主题自动跟着走，
# 不许在任何地方写死 rgb 值。

A_FILL = 0.02         # 输入框底色
A_BORDER = 0.16       # 控件边
A_BORDER_HOVER = 0.28
A_BORDER_FOCUS = 0.45
A_TEXT_LABEL = 0.62   # 字段标签
A_TEXT_BODY = 0.78    # 次键文字
A_TEXT_TITLE = 0.92   # 正文/标题
A_HOVER_BG = 0.07
A_PRESS_BG = 0.10

# 键序
# ====
# 底部动作栏一律「次键在左、主键在右」（取消 / 保存、取消 / 创建小说）。
BUTTON_ORDER = "cancel-left-primary-right"
