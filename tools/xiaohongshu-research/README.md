# 小红书检索与归档

搜索小红书笔记，采集正文、一级评论、子回复及可取得的图片。两条路线共用 JSONL 格式、原始文件定位和完整性审计。

| 路线 | 适用场景 |
| --- | --- |
| MCP | 通过固定接口做搜索和详情采集。需要启动本地服务并扫码登录。随附固定版本和登录修复补丁。 |
| EgoLite | 使用已登录的浏览器会话。采集器能保留可见的评论图片和精确回复目标。 |

## 本地自检

在 Backpack 根目录运行。需要 Python 3.10+，离线测试还需要 Node.js 和 PowerShell。

```powershell
python .\tools\xiaohongshu-research\scripts\xhs.py doctor
python .\tools\xiaohongshu-research\scripts\test_offline.py
```

按所选路线准备运行环境。Windows PowerShell 5.1 无法执行脚本时，如本机已安装且允许执行脚本，可用 `pwsh -NoProfile -File` 运行相同命令。Agent 可直接读取技能说明，自动发现的安装方式见新机接入文档。 [新机接入](references/new-machine.md) · [MCP 手册](references/mcp.md) · [EgoLite 手册](references/egolite.md) · [SKILL.md](SKILL.md)

默认采集目录为 `%LOCALAPPDATA%\XhsResearch\runs`。自定义输出时也请使用公开工作树之外的目录。二维码、登录状态、原始响应、诊断和图片仅保留在本地。 [数据格式与验收](references/data-contract.md)
