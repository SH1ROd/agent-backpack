# android-app-inventory

通过 adb **只读**采集 Android 已安装应用清单：包元数据、权限、APK 大小、应用名、使用时长，并按类别分组。

不依赖 Android SDK / aapt / androguard：应用名由自带的纯 Python AXML + ARSC 解析器从 APK 的 `AndroidManifest.xml` 与 `resources.arsc` 中解析。

## 依赖

- Python 3（Windows 上用 `python -I` 运行）
- adb（platform-tools）
- 手机已开启无线调试或 USB 调试，且本机已授权

## 使用

```powershell
# 0. 连接（无线调试时）
adb pair <IP>:<配对端口> <六位配对码>   # 首次配对
adb connect <IP>:<调试端口>

# 1. 采集全量元数据与使用统计
python -I collect_apps.py --serial <IP>:<端口> --outdir <输出目录> --jobs 6

# 2. 用 split APK 补全应用名，并统计 base+split 总大小
python -I fill_labels.py --serial <IP>:<端口> --outdir <输出目录> --jobs 6

# 3. 分类
python -I categorize.py --outdir <输出目录>
```

输出：

- `apps.json` — 全量结构化数据
- `apps.csv` — 扁平表（UTF-8 BOM，Excel 可直接打开）
- `categories.md` / `categories.json` / `categories.csv` — 分类结果

## 说明

- `collect_apps.py` 读取 `dumpsys package`、`dumpsys usagestats`、`pm list packages`、`cmd package query-activities`，不修改设备。
- `axml_arsc.py` 支持标准与 Android 14+ 的 sparse / offset16 / compact entry 资源表格式。
- `categorize.py` 里的 `MAP` 决定分类；按需修改后重跑第 3 步即可。
- 使用统计口径由系统 `dumpsys usagestats` 决定：`daily` 可能只覆盖当前开机时段，`yearly` 才是长期累计。详见数据目录下的 README。
