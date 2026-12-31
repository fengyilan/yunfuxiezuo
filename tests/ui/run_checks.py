# -*- coding: utf-8 -*-
"""UI 自检入口。

用法（在 dev 目录下）：
    python -m tests.ui.run_checks
    python -m tests.ui.run_checks --theme dark
    python -m tests.ui.run_checks --shots C:\\Temp\\ui_shots
    python -m tests.ui.run_checks --only 三角

失败会以非零退出码返回，方便放进一键脚本里当门槛。
"""
from __future__ import annotations

import argparse
import sys
import traceback

from pathlib import Path

from . import cases_doc, cases_row, cases_status, cases_tree, cases_ui, harness

# 一条用例对一条验收缺陷，名字里带编号
CASES = [
    ("01 三角点击开合", cases_tree.case_arrow_toggles),
    ("01b 点三角不选中", cases_tree.case_arrow_click_does_not_select),
    ("05/08 全部折叠连自身", cases_tree.case_collapse_from_index_includes_self),
    ("07 双击整枝展开", cases_tree.case_double_click_expands_branch),
    ("03 活动状态可见", cases_tree.case_active_mark_is_visible),
    ("UI-1 字段左缘同源", cases_ui.case_form_left_edges),
    ("UI-2 带键行右缘对齐", cases_ui.case_form_right_edges),
    ("UI-3 行高一致", cases_ui.case_form_row_heights),
    ("T-A 状态开关关掉", cases_row.case_status_switch_off),
    ("T-B 重要性开关关掉", cases_row.case_importance_switch_off),
    ("T-C 名称超宽出省略", cases_row.case_name_elides_when_narrow),
    ("C-001 树两态", cases_doc.case_single_vs_opened_row),
    ("C-003 关文档后顶条空", cases_doc.case_strip_hides_when_no_doc),
    ("C-004 状态列与字数", cases_status.case_status_column_empty),
    ("S-4 默认四档", cases_status.case_four_status_defaults),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="云桴写作 UI 自检")
    parser.add_argument("--theme", default="light", choices=("light", "dark"))
    parser.add_argument("--shots", default="", help="出图目录，留空则不出图")
    parser.add_argument("--only", default="", help="只跑名字里含该串的用例")
    args = parser.parse_args(argv)

    shotDir = Path(args.shots) if args.shots else None
    try:
        ctx = harness.start(args.theme, shotDir)
    except Exception:
        print("[ERROR] 起不来：")
        traceback.print_exc()
        return 2

    print(f"主题 {args.theme}｜工程 {harness.TEST_PROJECT}")
    total = 0
    failed = 0
    for name, case in CASES:
        if args.only and args.only not in name:
            continue
        total += 1
        try:
            case(ctx)
            print(f"[PASS] {name}")
        except AssertionError as exc:
            failed += 1
            print(f"[FAIL] {name} :: {exc}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"[ERR ] {name} :: {type(exc).__name__}: {exc}")
            traceback.print_exc()

    print(f"——— {total - failed}/{total} 通过 ———")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
