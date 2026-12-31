# UI 自检（tests/ui）

给「点了到底有没有反应」这类缺陷用的。截图只能验一帧，交互必须发事件再断言。

## 跑

在 `dev` 目录下：

```
python -m tests.ui.run_checks
python -m tests.ui.run_checks --theme dark
python -m tests.ui.run_checks --shots C:\Temp\ui_shots
python -m tests.ui.run_checks --only 三角
```

退出码：0 全过，1 有用例失败，2 起不来。

一键跑两套主题、顺带出图：`_share\08-工具\界面自检.bat`

## 为什么不是 pytest

`dev\lib` 里的 PyQt6 不含 `QtTest`，机器上也没有 pytest / pytest-qt。为了不给锚机和帆机各装一套依赖，
这里用自带的 `run_checks.py` 当跑轮器，事件用 `QMouseEvent` + `QApplication.sendEvent` 直接送进
`viewport()`，效果一样。

## 加一条用例

1. 在 `cases_tree.py`（或新开 `cases_xxx.py`）里写一个函数，签名 `def case_xxx(ctx) -> None`；
2. 用 `AssertionError` 报错，消息写**看得见的现象**，不要写「断言失败」；
3. 到 `run_checks.py` 的 `CASES` 里登记，名字带上验收单编号。

`ctx` 提供：`app / main / tree / pump() / shot() / shotWidget()`。

## 用例要能证明自己会红

新写的用例，先故意把注入坐标挪偏（或把期望取反），确认它**会 FAIL**，再改回来。
假绿的用例比没有用例更坏——这次第一轮验收就是被「图看着没问题」骗过去的。

`prove_fail.py` 是现成的阴性自证脚本样例（在临时目录，未入仓）。

## 注意

- 一律 offscreen，不占用桌面，不弹窗；
- 只读打开 `E:\yunfuxiezuo\测试工程`，不要指向船长的真实项目；
- 跑前先删 `测试工程\nwProject.lock`，否则 `openProject` 会弹「项目已锁定」并卡死。
