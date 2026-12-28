# Build the onedir test package of novelWrite.
#
# Usage, from anywhere:
#   pwsh -File D:\novelwriter\yunfuxiezuo-dev\packaging\build.ps1
#   pwsh -File ...\build.ps1 -Version 0.1.1 -Target D:\yunfuxiezuo-release-0.1.1
#
# 版本档位（船长 2026-12-25 定，锚 045）：
#   开发版 0.1.2  只在 dev 源码里，不打包
#   测试版 0.1.1  打包冻结，开发告一段落交船长
#   用户版 0.1.0  对外发布，本脚本默认值
#
# Everything heavy (pip cache, temp, work dir, dist dir) stays on D, since
# the C drive on this machine is nearly full. The zip never goes into the
# repository; only this script and the spec do.

param(
    [string]$Python = 'D:\novelWriter\_build\python\python.exe',
    # 注入到包里的版本号：默认 0.1.0（用户版），打测试版传 0.1.7、0.1.8。
    [string]$Version = '0.1.0',
    # 档位：dev 开发版 / test 测试版 / stable 用户版。
    # 只写进包内 meta.toml 的 type 字段，供「版本说明」显示；不影响版本号。
    [ValidateSet('dev', 'test', 'stable')]
    [string]$Kind = 'test',
    # 主题口径（船长 2026-12-27 定）：
    #   release 对外发布包，只带白名单 12 套（默认）
    #   full    自用与测试包，源码里有多少带多少（现为 101 套）
    # 同一个脚本切，不靠手工往产物目录里复制。
    [ValidateSet('release', 'full')]
    [string]$Themes = 'release',
    # 产物目录，故意与自用运行目录 D:\yunfuxiezuo 分开：
    # 若两者共用同一目录，打一次包就把自用档的版本号冲成别的号。
    # 打测试版用 -Target D:\yunfuxiezuo-release-0.1.1，别往 -release 上盖。
    [string]$Target = 'D:\yunfuxiezuo-release'
)

$ErrorActionPreference = 'Stop'

$Repo = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$Build = 'D:\novelWriter\_build'
$env:PIP_CACHE_DIR = Join-Path $Build 'pip-cache'
$env:TEMP = Join-Path $Build 'tmp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null

$spec = Join-Path $Repo 'packaging\novelWrite.spec'
$dist = Join-Path $Build 'dist'
$work = Join-Path $Build 'work'

# 版本号注入：git 里的 __version__ 是 dev 号（0.1.2），打出来的包必须是指定档位
# （默认 0.1.0 用户版，-Version 0.1.1 为测试版）。
# PyInstaller 直接编译源码，所以只能先临时改、打完无论如何还原——
# 绝不能让打包用的号留在工作区里被提交。
$relVer = $Version
$initPy = Join-Path $Repo 'novelwriter\__init__.py'
$origInit = Get-Content -LiteralPath $initPy -Raw -Encoding UTF8
$patched = $origInit -replace '__version__(\s*)= "0\.1\.\d+"', "__version__`$1= `"$relVer`""
Set-Content -LiteralPath $initPy -Value $patched -NoNewline -Encoding UTF8
"发布号注入: $relVer"

# 版本资源（Custom 2026-12-26，船长要求 exe 右键属性里有版本号）。
# 只填文件版本、产品版本、产品名称、文件说明四类；公司名、版权、商标一律留空。
# 这份清单每次打包现生成，PyInstaller 通过 spec 的 version= 参数读取，不进仓库。
$v4 = @($relVer -split '\.')
while ($v4.Count -lt 4) { $v4 += '0' }
$v4 = @($v4[0], $v4[1], $v4[2], $v4[3])
$vTuple = ($v4 -join ', ')
$vDot = ($v4 -join '.')
$verInfo = @"
# 由 build.ps1 每次打包现生成，不进仓库。
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=($vTuple),
    prodvers=($vTuple),
    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('080404b0', [
        StringStruct('FileDescription', '云桴写作 · 一个小说作者工具'),
        StringStruct('FileVersion', '$vDot'),
        StringStruct('InternalName', 'yunfuxiezuo'),
        StringStruct('OriginalFilename', '云桴写作.exe'),
        StringStruct('ProductName', '云桴写作'),
        StringStruct('ProductVersion', '$vDot')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"@
$verInfoPath = Join-Path $Repo 'packaging\version_info.txt'
Set-Content -LiteralPath $verInfoPath -Value $verInfo -Encoding UTF8
"版本资源: 文件版本 $vDot / 产品名 云桴写作"

# 构建信息（Custom 2026-12-26）。程序启动时读 assets/meta.toml 显示在「版本说明」
# 里，源码里那份是上游原版数据（2026-11-30 / windows-setup / github），直接打进包
# 会让用户以为这是上游官方安装包。这里按当次打包写入真实值，打完在 finally 里还原
# 源码那份，绝不让打包数据留在工作区被提交。
$metaPath = Join-Path $Repo 'novelwriter\assets\meta.toml'
$origMeta = $null
if (Test-Path -LiteralPath $metaPath) {
    $origMeta = Get-Content -LiteralPath $metaPath -Raw -Encoding UTF8
}
$stamp = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz')
$metaText = @"
[Build]
timestamp = "$stamp"
type = "$Kind"
format = "portable"
install_source = "local"
"@
Set-Content -LiteralPath $metaPath -Value $metaText -Encoding UTF8
"构建信息: $stamp / $Kind / portable / local"

$start = Get-Date
$code = 1
try {
    & $Python -m PyInstaller `
        --noconfirm `
        --clean `
        --distpath $dist `
        --workpath $work `
        $spec
    $code = $LASTEXITCODE
} finally {
    Set-Content -LiteralPath $initPy -Value $origInit -NoNewline -Encoding UTF8
    if ($null -ne $origMeta) {
        Set-Content -LiteralPath $metaPath -Value $origMeta -NoNewline -Encoding UTF8
    }
}
$elapsed = (Get-Date) - $start
if ($code -ne 0) {
    throw "PyInstaller failed with exit code $code"
}

# 产物目录名来自 spec 的 APP_NAME（现为「云桴写作」），跟着一起改。
$out = Join-Path $dist '云桴写作'
"构建耗时: {0:mm\:ss} ({1:N1} 秒)" -f $elapsed, $elapsed.TotalSeconds
"产物目录: $out"
$size = (Get-ChildItem $out -Recurse -File | Measure-Object -Property Length -Sum).Sum
"产物大小: {0:N1} MB" -f ($size / 1MB)

# The webengine check is an acceptance item, not a nicety.
$webEngine = Get-ChildItem $out -Recurse -Filter 'QtWebEngineCore.dll' -ErrorAction SilentlyContinue
if ($webEngine) {
    throw "产物里出现 QtWebEngineCore.dll：$($webEngine.FullName)"
}
"webengine 检查: 目录里没有 QtWebEngineCore.dll"

if (Test-Path -LiteralPath $Target) {
    Remove-Item -LiteralPath $Target -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $Target | Out-Null
Copy-Item -Path (Join-Path $out '*') -Destination $Target -Recurse -Force
# The desktop shortcut takes its icon from the install root, and the copy
# above wipes the target first, so put it back on every build.
# 根上这份图标是给桌面快捷方式引用的，名字跟 exe 一起用产品名；
# 包内资源 _internal\assets\icons\novelwriter.ico 是 PyInstaller 的原始资源，不动。
$ico = Join-Path $Target '_internal\assets\icons\novelwriter.ico'
if (Test-Path -LiteralPath $ico) {
    Copy-Item -LiteralPath $ico -Destination (Join-Path $Target '云桴写作.ico') -Force
}

# 主题口径由 -Themes 决定（船长 2026-12-27 定，白名单 2026-12-28 定为 13 套）：
#   release（默认）对外发布只带 13 套，清单见 _share\对外主题白名单-13套-20261228.md
#   full           自用与测试包带全量，源码里有几套带几套
# 两种情况都只裁 $Target 这个产物，不动源码。
$themeDir = Join-Path $Target '_internal\assets\themes'
if (-not (Test-Path -LiteralPath $themeDir)) {
    throw "产物里找不到主题目录: $themeDir"
}
if ($Themes -eq 'release') {
    # 13 套：6 浅 + 6 深 + 两套云桴自制。两个官方默认必须留（找不到配置时回退用）；
    # grey_light 与 primer_light 底色同为 #FFFFFF、sultana_night 与 dark_arts 同为深紫，
    # 按底色命名无法区分，不随包（文件留在源码里）。
    $keepThemes = @(
        'yunfu_light.toml', 'yunfu.toml',
        'default_light.toml', 'default_dark.toml',
        'friendly_summer.toml', 'otium_light.toml', 'chalky_soil.toml', 'primer_light.toml',
        'waterlily_dark.toml', 'nord.toml', 'catppuccin_mocha.toml', 'tomorrow_night.toml',
        'dark_arts.toml'
    )
    $missing = @($keepThemes | Where-Object { -not (Test-Path -LiteralPath (Join-Path $themeDir $_)) })
    if ($missing.Count -gt 0) {
        throw "白名单主题在产物里缺失: $($missing -join ', ')"
    }
    $cut = 0
    Get-ChildItem -LiteralPath $themeDir -Filter '*.toml' -File | ForEach-Object {
        if ($keepThemes -notcontains $_.Name) {
            Remove-Item -LiteralPath $_.FullName -Force
            $cut++
        }
    }
    "主题: release 口径，保留 $($keepThemes.Count) 套，移除 $cut 套"
} else {
    $allThemes = (Get-ChildItem -LiteralPath $themeDir -Filter '*.toml' -File).Count
    "主题: full 口径，全量保留 $allThemes 套"
}

"已装到: $Target"
$disk = Get-PSDrive D
"D 盘剩余: {0:N2} GB" -f ($disk.Free / 1GB)
