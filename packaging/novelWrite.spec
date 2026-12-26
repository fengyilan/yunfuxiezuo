# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the onedir test build of novelWrite.

The technical name is always novelWrite; the product name is not baked
into the binary, the folder or the exe (see the release notes in the mail
thread). Assets land in the bundle root as <bundle>/assets, which is what
novelwriter/config.py expects when sys.frozen is set.
"""

import os

# Custom: 2026-12-25 产品对外名为「云桴写作」，打包产物目录与 exe 一并改名。
# 内部模块名仍是 novelwriter（包名），spec/入口脚本文件名也保持 novelWrite 不变，
# 只有产物名对用户可见。若中文名在本机打包链上出问题，退到 "yunfuxiezuo"。
APP_NAME = "云桴写作"

# Custom: webengine must never end up in the bundle. The native editor
# replaced the WebView2 layer, and the QtWebEngineCore.dll check is part
# of the release acceptance list.
EXCLUDES = [
    "pyqt6_webengine",
    "PyQt6.QtWebEngineCore",
    "PyQt6.QtWebEngineWidgets",
    "PyQt6.QtWebEngineQuick",
    "PyQt6.QtWebChannel",
    "PyQt6.QtQml",
    "PyQt6.QtQuick",
    "PyQt6.QtQuickWidgets",
    "PyQt6.QtQuick3D",
    "PyQt6.QtPdf",
    "PyQt6.QtPdfWidgets",
    "PyQt6.QtMultimedia",
    "PyQt6.QtMultimediaWidgets",
    "PyQt6.Qt3DCore",
    "PyQt6.QtBluetooth",
    "PyQt6.QtDesigner",
    "PyQt6.QtHelp",
    "PyQt6.QtSql",
    "PyQt6.QtTest",
    "tkinter",
]

datas = [
    (os.path.join("..", "novelwriter", "assets"), "assets"),
]

# Custom: 2026-12-26 让 exe 右键属性里有版本号。
# build.ps1 按本次注入的版本号生成这份资源清单（文件版本、产品版本、产品
# 名称、文件说明），公司名与版权留空；清单由脚本现生成，不进仓库。
# Custom: 2026-12-26 走 SPECPATH 定位，不能用 ".."，spec 执行时的进程工作
# 目录取决于调用方（从仓库根调 build.ps1 时 ".." 会指到仓库外一层，导致这里
# 判定为不存在、版本资源被静默跳过）。LICENSE 那段同理。
_versionInfo = os.path.normpath(os.path.join(SPECPATH, "version_info.txt"))
if not os.path.isfile(_versionInfo):
    _versionInfo = None

# Custom: GPL 要求分发二进制时随附许可证。两个都要带，文件名不改：
# LICENSE.md 是 GPL v3 全文（含云桴写作与上游 novelWriter 两段版权声明），
# LICENSE.txt 是包内嵌 Python 解释器的许可证。目标目录写 "."（PyInstaller 6
# 不接受空串），pyinstaller 6 的 onedir 布局里这就是 _internal 根。
for _lic in ("LICENSE.md", "LICENSE.txt"):
    _licPath = os.path.normpath(os.path.join(SPECPATH, "..", _lic))
    if os.path.isfile(_licPath):
        datas.append((_licPath, "."))
    else:
        print("WARNING: 没找到许可证文件 %s，本次构建不含它" % _licPath)

# Custom: 拼写检查的界面入口已撤除（中文没有词间空格，hunspell 按词查不动，
# 放出来用户点了会发现中文不查）。运行库与词典先不进包，包直接小 9.2 MB。
# 将来接回拼写检查或模型校核时，把这个开关改成 True，下面两处会一起生效，
# 其余逻辑原样保留。
SPELLCHECK_ENABLED = False

# Custom: 拼写检查用的是 pyenchant，而 novelwriter 是在函数体里 `import enchant`
# （core/spellcheck.py 与 tools/dictionaries.py 都是延迟导入），PyInstaller 的静态
# 分析扫不到，所以必须显式列进 hiddenimports，否则包里根本没有 enchant，
# 界面表现是「点了拼写检查没反应」——异常被 setLanguage() 的 except 吞掉了。
# 注意：构建解释器里也得装 pyenchant（只要有模块源码就行，DLL 走下面的
# datas 从 dev 的 lib 拷），否则这几个 hiddenimport 全是 not found。
HIDDEN_IMPORTS = [
    "enchant",
    "enchant._enchant",
    "enchant.errors",
    "enchant.utils",
    "enchant.pypwl",
    "enchant.tokenize",
    "enchant.tokenize.en",
    "enchant.checker",
] if SPELLCHECK_ENABLED else []

# Custom: pyenchant 3.3.0 的 wheel 自带一套 mingw64 版 enchant-2 运行库，放在
# lib/enchant/data/mingw64。整份搬是 50 MB（里面有大半是 ICU、tcl/tk、gcc、
# ncurses 和 .a/.la 文件），这里只搬 hunspell 提供者真正需要的那一组：
# 用 PE 导入表算出 libenchant-2.dll + enchant_hunspell.dll + libhunspell 的依赖
# 闭包，剪完 9.2 MB，实测能加载词典并正确判词。
# 词典不写死名字：share/enchant/hunspell 下的 *.dic/*.aff 全部带上，以后往
# dev 的 lib 里加一门语言（比如 zh_CN），重新打包会自动收进来。
ENCHANT_DATA = os.path.normpath(os.path.join(SPECPATH, "..", "lib", "enchant", "data", "mingw64"))
ENCHANT_LIBS = [
    "libenchant-2.dll",
    "libhunspell-1.7-0.dll",
    "libglib-2.0-0.dll",
    "libgmodule-2.0-0.dll",
    "libintl-8.dll",
    "libiconv-2.dll",
    "libpcre2-8-0.dll",
    "libwinpthread-1.dll",
    "libgcc_s_seh-1.dll",
    "libstdc++-6.dll",
]


def enchantDatas() -> list:
    """Collect the pyenchant runtime, if the dev environment has it.

    Returns an empty list when pyenchant is not installed, so that a build
    on a machine without it still produces a package (spelling just stays
    unavailable there).
    """
    if not os.path.isdir(ENCHANT_DATA):
        print("WARNING: 没找到 pyenchant 运行库 %s，本次构建不含拼写检查" % ENCHANT_DATA)
        return []

    entries = []
    for name in ENCHANT_LIBS:
        entries.append((
            os.path.join(ENCHANT_DATA, "bin", name),
            os.path.join("enchant", "data", "mingw64", "bin"),
        ))

    entries.append((
        os.path.join(ENCHANT_DATA, "lib", "enchant-2", "enchant_hunspell.dll"),
        os.path.join("enchant", "data", "mingw64", "lib", "enchant-2"),
    ))

    ordering = os.path.join(ENCHANT_DATA, "share", "enchant", "enchant.ordering")
    if os.path.isfile(ordering):
        entries.append((ordering, os.path.join("enchant", "data", "mingw64", "share", "enchant")))

    hunspell = os.path.join(ENCHANT_DATA, "share", "enchant", "hunspell")
    if os.path.isdir(hunspell):
        for name in sorted(os.listdir(hunspell)):
            if name.lower().endswith((".dic", ".aff")):
                entries.append((
                    os.path.join(hunspell, name),
                    os.path.join("enchant", "data", "mingw64", "share", "enchant", "hunspell"),
                ))

    return entries


if SPELLCHECK_ENABLED:
    datas += enchantDatas()

a = Analysis(
    ["novelWrite.py"],
    pathex=[".."],
    binaries=[],
    datas=datas,
    hiddenimports=HIDDEN_IMPORTS,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join("..", "novelwriter", "assets", "icons", "novelwriter.ico"),
    version=_versionInfo,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)
