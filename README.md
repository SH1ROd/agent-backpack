# Agent Backpack

> Your portable AI agent toolkit. Build once, carry everywhere.

中文名：**AI 智能体背包** —— 面向 Windows 的个人 AI 能力与环境恢复入口，并附带 Ubuntu 新机环境配置攻略。

Agent Backpack 是一个**公开引导层 + 私有能力索引 + 适配执行层**的项目。它本身不保存任何私人凭据，而是帮助你在新电脑上：

1. 由 Agent 读取公开说明，完成只读环境诊断；
2. 由你亲自在可信的交互界面完成 Gitea 认证；
3. 按需、经你明确授权后，恢复私人 Git 仓库、Skills、MCP、CLI 与配置；
4. 全程不把密码、Token、Cookie 或 SSH 私钥交给聊天窗口。

> **公开仓库不是访问私人资源的凭据。** 任何人拿到本仓库地址，也只能获得公开文档与脚本；私人资源由私人 Gitea / NAS 的服务端权限控制。

---

## 快速开始（人类）

要求：Windows 10/11，自带 Windows PowerShell 5.1 即可；Git 为可选但推荐。

```powershell
git clone https://github.com/SH1ROd/agent-backpack.git
cd agent-backpack

# 只读环境诊断（不会修改系统）
powershell.exe -NoProfile -File .\bootstrap\doctor.ps1

# 查看初始化计划（默认 Plan，不做任何变更）
powershell.exe -NoProfile -File .\bootstrap\windows.ps1

# 离线自检
powershell.exe -NoProfile -File .\tests\smoke.ps1
```

机器可读诊断：

```powershell
powershell.exe -NoProfile -File .\bootstrap\doctor.ps1 -OutputFormat Json -NoNetwork
```

---

## 把仓库交给 Agent（一句话）

在任意具备命令执行能力的 Agent（Codex、Claude Code、DSh 等）中发送：

```text
Read AGENTS.md and docs/getting-started-windows.md from this repository.
Start with read-only environment diagnostics and explain a plan.
Do not access private Gitea or modify the machine until I explicitly approve.
If private resources are needed, guide me through authentication in a
trusted interactive interface; never ask me to paste secrets into chat.
```

预期行为：先 `plan` / `doctor`，列出缺失工具与拟变更项，等待你确认；需要私人资源时，引导你本人在浏览器或独立终端完成认证。

---

## 目录结构

```text
agent-backpack/
├── README.md
├── AGENTS.md                     # 跨 Agent 入口与操作规则
├── CLAUDE.md                     # Claude Code 兼容入口（指向 AGENTS.md）
├── .gitignore
├── bootstrap/
│   ├── doctor.ps1                # 只读环境诊断（PS 5.1 兼容）
│   └── windows.ps1               # 用户确认式初始化（默认仅计划）
├── providers/
│   └── gitea/
│       ├── connect.ps1           # 认证引导 + 只读连通性验证
│       ├── discover.ps1          # API 元数据发现（V1 未实现，显式返回）
│       └── clone.ps1             # 用户确认的单仓只读克隆
├── manifests/
│   ├── sources.yaml              # 公开接入元信息（无秘密）
│   ├── capabilities.example.yaml # 通用能力定义示例（无私人仓库名）
│   └── schema.md                 # 字段、版本与安全规则
├── adapters/
│   ├── codex/README.md
│   ├── claude-code/README.md
│   └── generic/README.md         # DSh 等未知 Agent 遵循通用入口
├── docs/
│   ├── getting-started-windows.md
│   ├── powershell-7.md
│   ├── gitea-auth.md
│   ├── private-resources.md
│   ├── security.md
│   ├── troubleshooting.md
│   ├── guides/                   # Ubuntu / Windows 新机环境配置攻略
│   ├── tools/                    # Windows 常用工具新机适配指南
│   └── windows-notes/            # Windows 小问题经验记录
├── tests/
│   ├── smoke.ps1                 # 离线 smoke test
│   └── fixtures/                 # 仅伪数据
└── tools/
    ├── vscode-claude-session-restore/  # 多会话自动恢复 VS Code 扩展
    ├── ubuntu-login-heal/              # Ubuntu 登录自愈脚本（Clash 代理端口 / 残留 Claude 进程）
    ├── ubuntu-rime-config/             # Ubuntu fcitx5 + Rime 配置模板与 sj 日期补丁
    ├── bilibili-research/              # B 站开源项目检索、视频提取与富文本归档工具
    ├── ego-web-workflows/             # 跨站调研、工具发现与浏览器操作技能
    └── xiaohongshu-research/           # 小红书双路线检索、采集与归档
```

---

## 能力现状（V1 / P0）

| 模块 | 状态 |
| --- | --- |
| `doctor.ps1` 只读诊断、JSON 输出、沙箱自检 | 已实现 |
| `windows.ps1` 初始化计划 / 受限 Apply | 已实现（默认 Plan） |
| Gitea HTTPS 认证引导与只读 `git ls-remote` 验证 | 已实现（需用户提供仓库 URL） |
| Gitea SSH 认证引导 | 已实现（引导，不自动生成密钥） |
| 单个私有仓库克隆（显式授权） | 已实现 |
| Gitea API 元数据发现 | 未实现（返回 `NotImplemented`） |
| 私有能力安装 / 验证 | 未实现（仅定义 schema） |
| NAS 大型资产下载 | 未实现（仅预留描述） |

未实现的模块会明确报告“未实现 / 需要授权”，不会静默成功。

---

## 辅助工具：多会话自动恢复

[`tools/vscode-claude-session-restore/`](tools/vscode-claude-session-restore/README.md) 是一个可打包的 VS Code 扩展：

- 定期和关闭前调用 `claude agents --json`，自动发现当前工作区的活动 Claude Code 会话；
- 下次打开工作区时，为每个会话创建终端并执行 `claude --resume <sessionId>`；
- 不需要为每个 session 手工维护命令；`/rename` 不影响恢复，`/branch` 产生的新会话会以新 ID 自动纳入快照；
- 默认只在受信任工作区启用，自动恢复的额外参数（例如 `--dangerously-skip-permissions`）需要你在设置中显式配置。

它属于本仓库的可选工具，不影响 `doctor.ps1` / bootstrap 的安全边界。

### B 站开源项目检索与富文本归档工具

[`tools/bilibili-research/`](tools/bilibili-research/README.md) 是一个基于 Python 标准库（可选搭配本机 `yt-dlp` / `ffmpeg` / 本地 ASR）的 B 站研究与归档工具：

- 支持同义词与开源特征词扩展搜索、多排序召回、去重及小众/新项目加权评分；
- 自动提取视频元数据、简介与评论中的 GitHub/Gitee 链接、置顶与高赞评论、在线字幕（或可选本地 ASR 转写）及关键帧；
- 同时输出 AI 易读的 `context.md` / `archive.json`、兼容富文本工作区的 `report.mdx`，以及双击可离线打开的单文件 `report.html`。

---

### EgoLite 跨站调研与工具选择

[新机接入和离线发现](tools/ego-web-workflows/README.md) · [Agent 入口](tools/ego-web-workflows/SKILL.md)

先按任务查找已有专用工具，再用 EgoLite 补查动态页面或完成已授权的交互。支持直接阅读，也可按需复制到单个 Agent 的技能目录。无需改动 bootstrap，不附带浏览器或登录状态。

---

### 小红书检索与归档工具

小红书工具提供本地 MCP 和 EgoLite 浏览器两条路线，可搜索笔记、采集正文和评论，并把结果整理成可追溯的 JSONL 记录。两条路线共用归档校验，首次接入需单独准备运行环境和登录。 [工具入口](tools/xiaohongshu-research/README.md)

---

## 新机环境配置攻略（Ubuntu / Windows）

新电脑恢复 AI 编程环境（Node.js + Claude Code + CC Switch + DeepSeek）及 Ubuntu Git / GitHub 首次配置：

- [攻略索引](docs/guides/README.md)
- **Ubuntu**：[快速配置清单](docs/guides/ubuntu/quick-start.md) · [完整攻略](docs/guides/ubuntu/claude-code-deepseek.md) · [Git & GitHub 首次配置](docs/guides/ubuntu/git-github.md)
- **Windows**：[完整攻略](docs/guides/windows/claude-code-deepseek.md)
- [DeepSeek settings.json 模板](docs/guides/settings/deepseek-settings.example.json)（仅含占位密钥）

---

## Windows 工具适配指南

记录个人日常 Windows 工具的新机快速安装、校验、共存配置与验收清单：

- [Oink 双 Windows 协同适配指南](docs/tools/oink.md)
- [搜狗输入法自定义短语：时间戳快捷输入](docs/tools/sogou-input-method.md)
- [VS Code 必装扩展](docs/tools/vscode-extensions.md)
- [VS Code 自定义快捷键](docs/tools/vscode-keybindings.md)

---

## Windows 经验笔记

按“现象 → 证据 → 前因后果 → 处理 → 回退 → 经验”的格式记录容易被 Windows 更新重置的小问题，便于以后快速判断和复用处理步骤。

- [2026-12-19 Oink 与小米电脑管家剪贴板同步冲突导致截图重复、Claude Code 粘贴失败](docs/windows-notes/2026-12-19-clipboard-duplicate-paste.md)
- [2026-12-04 ChatGPT Android Remote 入口缺失，更新手机 App 后恢复](docs/windows-notes/2026-12-04-chatgpt-android-remote.md)
- [2026-11-28 Windows 11 25H2 更新后右键菜单恢复为新样式](docs/windows-notes/2026-11-28-windows11-context-menu.md)
- [笔记索引与写作规范](docs/windows-notes/README.md)

---

## 认证与安全边界

- 登录 Gitea 网页 ≠ Git 传输已认证 ≠ Gitea API 已认证，三者相互独立。
- 私人仓库访问必须由你本人完成认证；Agent 只检查成功/失败，不读取、不回显秘密。
- 私有仓库默认克隆到公开工作树**之外**的受控目录（如 `%USERPROFILE%\PrivateAgentAssets`），绝不进入本仓库。
- 克隆后不会自动执行仓库内的脚本、post-install 或 npm 脚本。
- 认证失败时不会关闭 TLS 校验、不会跳过 SSH 主机密钥检查、不会降级为明文凭据。

详细说明见 [docs/security.md](docs/security.md)、[docs/gitea-auth.md](docs/gitea-auth.md)。

---

## 平台

- 首选 Windows 10/11，最低 Windows PowerShell 5.1。
- Ubuntu 新机配置（Git / GitHub / Node.js / Claude Code / DeepSeek）见 [新机环境配置攻略](docs/guides/README.md)；本仓库的管理脚本仍以 Windows PowerShell 5.1 为目标环境。
- PowerShell 7 推荐但不是前置条件；检测到 `pwsh` 仅作报告，不自动安装。
- PowerShell 7 的安装方式、以及 Claude Code / Codex 实际使用哪个 shell，见 [docs/powershell-7.md](docs/powershell-7.md)。
- 脚本不修改系统全局设置、注册表、环境变量、防火墙或执行策略。

---

## 开发与测试

```powershell
powershell.exe -NoProfile -File .\tests\smoke.ps1
```

`tests/smoke.ps1` 执行：脚本语法解析、PS 5.1 编码检查、doctor JSON 校验、中文/空格路径读写、危险模式扫描、秘密模式扫描、单仓克隆越界防护测试。全部离线，不需要任何凭据。

---

## 许可证

许可证尚未确定（TODO）。在添加许可证之前，本项目不授予复制、修改或再分发授权。你可以在审核后自行选择许可证。

---

## 免责声明

本项目是个人环境恢复工具，按“现状”提供。使用前请自行审阅脚本；不要在不受信任的环境中执行来源不明的二次修改版本。
