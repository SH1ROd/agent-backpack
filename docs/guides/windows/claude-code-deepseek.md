# Windows 新电脑 AI 编程环境配置攻略（防踩坑版）

> 修订日期：2026-12-19。Windows 部分基于旧版加强，未在实际 Windows 机器重新验证。

> 适用：Windows 10/11 原生 PowerShell（不是 WSL）。预计 15--30 分钟（不含下载与注册等待）。采用 Node.js LTS + npm 安装 Claude Code + DeepSeek 官方 API 直连。图为操作示意，非真实截图。

![安装总览](../assets/flow.png)

## 1. 安装 Node.js、npm 和 Git

![系统安装路线](../assets/windows.png)

按 Win 键搜索 PowerShell，打开后执行：

``` powershell
winget install --id OpenJS.NodeJS.LTS -e
winget install --id Git.Git -e
```

如果 winget 不可用，访问 [Node.js](https://nodejs.org/zh-cn/download) 下载 LTS MSI，访问 [Git](https://git-scm.com/download/win) 下载安装包，均保持默认选项（包括 PATH）。关闭并重新打开终端。

验证（每条都应输出版本号）：

``` powershell
node -v
npm -v
git --version
```

国内网络慢时可选 `npm config set registry https://registry.npmmirror.com`；恢复官方源：`npm config set registry https://registry.npmjs.org`。

## 2. 安装 Claude Code

``` powershell
npm install -g @anthropic-ai/claude-code@latest
claude --version
claude doctor
```

### 处理 npm install-scripts 警告

若安装提示 Claude Code 的 postinstall 未授权，可仅授权官方包并重新检查：

```powershell
npm install -g @anthropic-ai/claude-code@latest --allow-scripts=@anthropic-ai/claude-code
claude --version
claude doctor
```

npm 更新通知可先忽略。npm 12.x 默认可能跳过安装脚本，后续更新若失败请参考 [官方 npm 12 专项排错](https://code.claude.com/docs/en/troubleshoot-install#fix-an-npm-12-install)，保留已有包授权列表，不要全局允许全部脚本。

doctor 显示安装无问题即可继续。尚未登录、没有凭证、ANTHROPIC_BASE_URL 未设置属于配置 DeepSeek 前的正常状态；官方 API HTTP 200 并不代表 DeepSeek 已连接。若出现 PowerShell 执行策略报错，优先使用 npm.cmd / claude.cmd。

先不要登录 Claude 账号。后续更新可重复 npm 安装命令。若 npm 安装失败，可参考 [Claude Code 官方安装文档](https://code.claude.com/docs/en/setup) 使用独立安装方式，避免重复安装。

## 3. 获取 DeepSeek API Key

![密钥获取](../assets/key.png)

1.  打开 [DeepSeek 开放平台](https://platform.deepseek.com/) 注册或登录。
2.  检查余额，按需充值；无需 Claude Pro 会员。
3.  打开 [API Keys](https://platform.deepseek.com/api_keys)，创建名为 Claude Code 的密钥并复制。
4.  密钥仅在本机配置，不要提交 Git 或发送给他人。

## 4. 安装 CC Switch

先在 PowerShell 执行 `[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture`，确认 X64 或 Arm64。选择安装包时不要混淆架构。

打开 [CC Switch Releases](https://github.com/farion1231/cc-switch/releases/latest)，在 Assets 中下载 Windows MSI（普通电脑 x64，ARM 电脑 ARM64）。双击安装并从开始菜单启动。也可使用官方便携版。

## 5. 添加 DeepSeek 供应商（核心）

![供应商配置](../assets/provider.png)

选择 Claude Code → 添加供应商 → DeepSeek 预设（没有则自定义）→ 填写 API Key → 检查以下配置 → 保存并启用。若有接口格式选项，选 Anthropic Messages。

| 字段 | 值 |
|---|---|
| 名称 | DeepSeek |
| API Base URL | `https://api.deepseek.com/anthropic` |
| API Key | 自己创建的密钥 |
| 主模型 / Sonnet / Opus | `deepseek-flash[1m]` |
| Haiku / 子代理 | `deepseek-flash` |

不要在 Base URL 末尾添加 `/v1/messages`。以下是 Claude Code settings.json 格式，若 CC Switch 支持 JSON 编辑可参考；不要同时设置不同的认证密钥。

``` json
{
  "env": {
    "ANTHROPIC_AUTH_TOKEN": "sk-替换为自己的密钥",
    "ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic",
    "ANTHROPIC_MODEL": "deepseek-flash[1m]",
    "ANTHROPIC_DEFAULT_OPUS_MODEL": "deepseek-flash[1m]",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "deepseek-flash[1m]",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "deepseek-flash",
    "CLAUDE_CODE_SUBAGENT_MODEL": "deepseek-flash",
    "CLAUDE_CODE_EFFORT_LEVEL": "max",
    "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "786432"
  }
}
```

其中 `[1m]` 是 Claude Code 上下文标记；压缩窗口和推理强度采用 DeepSeek 官方示例。若未来模型变化，请以官方接入文档为准。

## 6. 启动并验收

``` powershell
New-Item -ItemType Directory -Force "$HOME\claude-demo"
cd "$HOME\claude-demo"
git init
npm init -y
claude
```

信任自己创建的目录。如果要求登录，检查 CC Switch 是否已启用供应商，并寻找跳过首次运行确认的选项（不同版本名称可能不同）。输入 `你好，请用中文回答`，再输入 `/status` 查看状态。接着输入：

> 请创建 index.js，输出 Hello World，并运行它。

检查授权提示后允许操作。退出 Claude Code 后运行 `node index.js`，预期输出 `Hello World`。最后到 DeepSeek 平台查看实际调用记录；不要仅凭模型自我介绍判断接入成功。CC Switch 显示使用中或读取余额也不能证明真实推理通过。

## 7. 备用：不用 CC Switch 手动配置

配置路径：`$HOME\.claude\settings.json`。已有文件先备份，合并 env 字段，不要覆盖其他配置。

``` powershell
New-Item -ItemType Directory -Force "$HOME\.claude"
if (Test-Path "$HOME\.claude\settings.json") {
  Copy-Item "$HOME\.claude\settings.json" "$HOME\.claude\settings.json.bak.$(Get-Date -Format yyyyMMdd-HHmmss)"
}
notepad "$HOME\.claude\settings.json"
```

粘贴第 5 节 JSON，替换密钥并保存。重新运行 claude。长期使用时只选一种配置管理方式，避免冲突。

## 8. 常见问题

-   PowerShell 禁止 npm.ps1：使用 `npm.cmd` 和 `claude.cmd`，或执行 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`（了解影响后再确认）。
-   找不到命令：执行 `where.exe node`、`where.exe claude`、`npm config get prefix`，确认 PATH 包含实际全局目录，通常为 `%APPDATA%\npm`。
-   Git Bash 找不到：确认 `C:\Program Files\Git\bin\bash.exe` 存在，再执行 `$env:CLAUDE_CODE_GIT_BASH_PATH="C:\Program Files\Git\bin\bash.exe"`。
-   401：检查密钥、空格及旧认证变量；402：检查余额；400/404：检查接口格式、地址及模型；429：降低并发并稍后重试。
-   切换供应商不生效：退出 Claude Code，检查是否存在旧 ANTHROPIC 环境变量，清除冲突后重开终端；不要打印密钥。
-   网络超时：检查网络、代理和 DNS；npm 下载慢与 API 请求慢是不同问题。
-   费用：以 DeepSeek 平台实际扣费为准。

## 9. 日常使用

进入项目目录执行 `claude`；`/init` 生成项目说明；`/model` 查看模型；`/compact` 压缩上下文；`/clear` 清空会话；`/exit` 退出。`claude -c` 继续最近会话，`claude doctor` 检查环境。

建议在 CLAUDE.md 中约定：使用中文、先理解项目再修改、危险命令先确认、不泄露密钥、不擅自推送代码、修改后执行测试。

## 10. 验收清单

-   [ ] node、npm、git 版本正常
-   [ ] claude --version 正常
-   [ ] claude doctor 无安装问题，脚本授权警告已处理
-   [ ] CC Switch 已安装（无桌面服务器可跳过）
-   [ ] DeepSeek 密钥和余额可用
-   [ ] 供应商已启用，地址和模型正确
-   [ ] Claude Code 能对话、创建文件并运行 Node.js
-   [ ] DeepSeek 平台有对应调用记录

## 官方资料

-   [Node.js](https://nodejs.org/zh-cn/download)
-   [Claude Code](https://code.claude.com/docs/en/setup)
-   [CC Switch](https://github.com/farion1231/cc-switch)
-   [DeepSeek 官方接入教程](https://api-docs.deepseek.com/zh-cn/quick_start/agent_integrations/claude_code/)
-   [DeepSeek 计费](https://api-docs.deepseek.com/zh-cn/quick_start/pricing)

说明：配置参考官方资料，未在实际 Windows / Ubuntu 机器执行验证；安装界面及版本可能变化。
