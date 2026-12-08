# Android 应用清单数据快照

> 这些数据来自设备所有者本人的手机，经其明确同意后公开。
> 包含已安装应用、使用时长等信息；如你只是从公开仓库拿到本目录，请注意它描述的是他人的设备。

## 快照

- 设备：Xiaomi 17 Pro（`25098PN5AC`），Android 16 / HyperOS OS 3.0
- 采集时间：2026-12-09 00:07（+08:00）
- 范围：662 个已安装包；其中 290 个桌面应用、287 个第三方应用
- `2026-12-09/` 下的文件：
  - `apps.json` / `apps.csv`：全量应用元数据、权限、APK 大小、使用统计
  - `categories.md` / `categories.json` / `categories.csv`：12 个类别下的 298 个应用
  - `launcher_apps_tsv.txt`：290 个桌面应用的中间清单

## 字段与口径

- 应用名从 APK 解析，优先中文；无桌面图标的 375 个系统组件只保留元数据，未提取名称、未参与分类。
- `usage.daily` 来自系统内存中的当日统计。采集时手机于 18:07 重启，因此 daily 只覆盖 `18:07 – 00:03`。
- `usage.yearly` 覆盖 `2026/10/14 – 2026/12/09`，可视为长期累计。
- HyperOS 的 weekly/monthly 与 daily 相同，参考价值有限。
- 原始 `dumpsys` 输出未提交，如需复核可在本地用 `tools/android-app-inventory/` 重新采集。

## 重新采集

见 [`../../tools/android-app-inventory/README.md`](../../tools/android-app-inventory/README.md)。
