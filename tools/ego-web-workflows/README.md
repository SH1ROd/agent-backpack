# EgoLite 跨站调研与工具选择

**直接使用**　从 Backpack 根目录读取 AGENTS.md 并按其要求诊断。任何能读文件的 Agent 都可直接阅读 [SKILL.md](SKILL.md) 和[工具选择策略](references/tool-routing.md)。无需先安装到 Agent 目录。其他 Agent 不识别 Codex 元数据时，可直接给它以下任务说明。

> 读取 tools/ego-web-workflows/SKILL.md。先检查现有能力，找能完成本次任务的专用工具。用一条只读样本验证，再按需用 EgoLite 补查，并说明来源和缺口。

## 离线发现

从仓库根目录执行，需要 Python 3.9+ 标准库。无需浏览器或账号。

```powershell
python .\tools\ego-web-workflows\scripts\discover.py bilibili 字幕
python .\tools\ego-web-workflows\scripts\discover.py --root .\tools 小红书 评论
```

预期分别在 candidates 中看到 bilibili-research、xiaohongshu-research。仓库改名或从外部目录调用时，随仓库保留的脚本仍会查找同级工具。单独安装后从 Backpack 根目录运行，或用 --root 指定实际工具目录。评分只代表说明文字匹配度。仅在本地查看输出，分享前去除私人路径。

## 实际浏览

浏览器操作需要另外准备官方 ego lite、ego-browser CLI 和官方技能。运行 `ego-browser skill` 读取当前版本指南，再按[启动与续接](references/runtime.md)操作。缺依赖时先报告，按仓库规则获得授权后再安装。登录、验证码由本人在可信界面处理。脚本、截图、原始响应与会话记录存放在公开工作树之外。

## 可选安装

希望宿主自动发现技能时，先审阅脚本，选一个目标预览。获得用户对该目标的批准后才去掉 -WhatIf。示例用 Windows PowerShell 5.1，若执行策略限制且机器已有允许使用的 PowerShell 7，可改用 pwsh。不要修改执行策略。

```powershell
powershell.exe -NoProfile -File .\tools\ego-web-workflows\scripts\install-skill.ps1 -Target codex -WhatIf
```

- codex 使用 CODEX_HOME 下的 skills，未指定时用 ~/.codex/skills。
- claude、agents、antigravity 分别使用 ~/.claude/skills、~/.agents/skills、~/.gemini/antigravity/skills。
- custom 要求 -Destination 指向尚不存在的技能目录，末级建议名为 ego-web-workflows。

只复制清单内的 11 份文件。目标已存在即停止，不覆盖。复制完成后让宿主重新发现技能，或直接读取目标 SKILL.md。已有版本先比较差异，按需备份。回退时仅移除本次新建且确认无其他改动的技能目录。仓库与已安装副本各自独立，更新需重新核对。
