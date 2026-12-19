# 新电脑接入与迁移

从本技能目录执行。Windows x64是实测基线；Python3.10+使用标准库；Windows PowerShell 5.1 或 PowerShell 7运行安装/启动助手。其他平台先核对官方构建和当前指南。

1. 完整迁移ZIP解压后有 `xiaohongshu-research/SKILL.md`，直接让AI读取即可，不必先安装进宿主。
2. 自动发现安装：`powershell.exe -NoProfile -File scripts/install-skill.ps1`（默认装入 `$CODEX_HOME/skills/xiaohongshu-research` 或 `~/.codex/skills/`）。传 `-All` 可装入 Codex、Claude Code、通用 `.agents/skills` 与 Antigravity，新开会话自动发现。目标目录已存在时脚本会报错，可直接读取本工具的 `SKILL.md`。
3. `python scripts/xhs.py verify-package` 核对包清单；`python scripts/xhs.py doctor` 检查环境；需要离线自检时运行 `python scripts/test_offline.py`。源码版没有 bundle 清单时明确说明未打包，不假装已验证。如需从源码重新打包迁移 ZIP，运行 `python scripts/build-bundle.py --output-dir <dir>`（加 `--include-binary <exe>` 生成含已校验程序的完整 Windows 包）。
4. 提供两条路线并采用用户选择，不因缺环境擅自替换已选路线。

## MCP最短路径

完整ZIP可含 `assets/runtime/windows-amd64/xiaohongshu-mcp-login-fix3.exe`，固定哈希在 `assets/versions.json`，无需Go编译。浏览器首次下载仍需要网络和时间。

```powershell
powershell.exe -NoProfile -File scripts/bootstrap-mcp.ps1
# 用户指定路径时：
powershell.exe -NoProfile -File scripts/bootstrap-mcp.ps1 -RuntimeDirectory "$env:LOCALAPPDATA/XhsResearch/mcp"
```

默认 `%LOCALAPPDATA%/XhsResearch/mcp`。用户要求目录不可写时告知并选择已授权可写路径，不假定E盘存在。源码包可 `-BinaryPath` 指向已验证程序；缺程序时 `-BuildFromSource`，需要Git、Go和网络，按固定commit+补丁构建，不取main替代。

启动输出端点/目录/日志。准备中可能正在下载浏览器，检查日志、分段等候并汇报，不重复启动。

```powershell
python scripts/xhs.py mcp health
python scripts/xhs.py mcp qr
# 展示返回目录里的qr.png，等待扫码；后续仍用qr命令读同一会话
python scripts/xhs.py mcp login --expected-user-id '用户授权账号的实际ID'
```

端口自定义时bootstrap用 `-Port`、CLI用 `--endpoint http://127.0.0.1:端口`。服务运行不等于客户端全局MCP注册；本CLI直接用真实协议，不必改宿主全局配置。跨客户端注册按其当前文档处理。

## EgoLite最短路径

[官方入口](https://lite.ego.app/)。Windows无官方shell安装脚本；AI可在授权范围下载核对安装器，系统权限提示和首次引导由用户完成，不绕过安全提示。首次引导可选择导入浏览器资料，不意味着本技能能自动导出Cookie。

完成onboarding后，新终端运行：

```powershell
ego-browser nodejs -e "console.log('ego-browser ready')"
ego-browser skill
```

完整读到 `[ego-browser:skill] end of guide`；截断则保存分段读，以当前guide为准。PATH没更新时先新终端，再发现Program Files实际版本完整路径。升级按当前guide与授权处理，之后重读。登录/验证码在同一space交接，见Ego手册。

## 包和验证边界

源码技能含补丁、版本/许可证、助手、参考资料及离线自测；不含浏览器、密码、Cookie、页面导出或缓存。完整迁移ZIP可多带已构建MCP程序，SHA256固定且带上游Apache-2.0许可证。它是本地修复构建，不是上游签名发行版；系统拦截由用户按实际提示决定。

[MCP v2.8.0发行说明](https://github.com/xpzouying/xiaohongshu-mcp/releases/tag/v2.8.0)和[ego入口](https://lite.ego.app/)于2026-12-08核对，不声明永远最新。新电脑的安装、下载、登录和跨平台差异需要实际验证。
