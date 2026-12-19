# Ubuntu 新电脑 AI 编程环境配置攻略（实战防踩坑版）

**修订日期：2026-12-19**｜适用 Ubuntu 24.04 LTS 桌面版，兼顾 22.04、ARM64 和无 GUI 服务器。

> 本版根据一次 Ubuntu 24.04.3 LTS / x86_64 的真实安装记录整理：nvm 0.40.3、Node v26.15.1、npm 11.21.3、Claude Code 2.1.353、CC Switch 4.0.58。前四项及 CC Switch 安装已通过实际日志验证，DeepSeek 在 CC Switch 中已显示使用中；最终 Claude Code 对话和文件创建仍需执行验收。版本号仅为当次实例，不要求以后安装相同版本。

![安装总览](../assets/flow.png)

## 0. 开始之前：先了解路线

Node.js / npm → Git → Claude Code → doctor 检测 → CC Switch → DeepSeek → 对话及编程验收。

- 按 **Ctrl + Alt + T** 打开终端；只复制代码块中的命令，不要复制终端提示符。
- 粘贴快捷键通常是 Ctrl + Shift + V；sudo 输入密码时不显示字符属于正常现象。
- 每一节执行成功后再进入下一节。命令报错时先看本节排错，不要反复盲装。
- 预计 15–30 分钟，取决于网络。DeepSeek API 按量付费，不要求购买 Claude 会员；官方订阅特有功能并不包含在内。
- 已安装某一项可以跳过安装，但要验证版本。不要为了配置环境升级整台电脑。

## 1. 确认系统与 CPU 架构

```bash
lsb_release -ds
uname -m
dpkg --print-architecture
```

这次实际结果：

```text
Ubuntu 24.04.3 LTS
x86_64
amd64
```

![架构选择示意](../assets/architecture.png)

**必须根据系统架构选择 CC Switch 安装包，而不是看版本号随意下载。**

| uname -m | dpkg 架构 | GitHub 下载标识 |
|---|---|---|
| x86_64 | amd64 | Linux-x86_64.deb 或 amd64.deb |
| aarch64 | arm64 | Linux-arm64.deb 或 aarch64.deb |

`No LSB modules are available.` 不影响后续配置。

## 2. 安装 curl、Git 和证书

```bash
sudo apt update
sudo apt install -y curl git ca-certificates
```

检查：

```bash
curl --version
git --version
```

实际安装过程中 apt 已更新若干包，最后重新出现终端提示符。以下提示不等于失败：

| 看到的日志 | 应对 |
|---|---|
| 有 712 个软件包可以升级 | 不影响本次安装；另择时间维护更新 |
| Docker 软件源不支持 i386，跳过索引 | 架构提示，不必增删架构 |
| rehash: warning ... ca-certificates.crt | 若后续证书处理完成且 curl 正常，不用额外修复 |
| 正在设置 git / curl | 软件已经进入正常安装阶段 |

如出现真正的 E: 错误、TLS 失败或软件下载失败，先处理网络、软件源或系统时间；不要关闭 SSL 校验。不要执行不必要的全量升级。

## 3. 安装 nvm 和 Node.js LTS

![Ubuntu 安装路线](../assets/ubuntu.png)

Ubuntu 用户在 [Node.js 下载页](https://nodejs.org/zh-cn/download) 看到 Linux + nvm + npm 时，直接使用终端安装即可，无需再下载 MSI、压缩包或 apt 安装另一套 Node.js。

### 3.1 下载并运行 nvm 官方安装脚本

以下固定版本与本次成功记录一致；未来可从 [nvm 官方 README](https://github.com/nvm-sh/nvm#installing-and-updating) 获取更新版本。脚本来自官方仓库，建议先审阅后运行。

```bash
curl -fsSLo /tmp/nvm-install.sh https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh
less /tmp/nvm-install.sh
```

按 q 退出查看，然后：

```bash
bash /tmp/nvm-install.sh
source ~/.bashrc
nvm --version
```

若提示 nvm 找不到，关闭并重新打开终端，或手动加载：

```bash
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"
nvm --version
```

### 3.2 安装并启用 LTS

```bash
nvm install --lts
nvm alias default 'lts/*'
nvm use --lts
```

正常日志会显示下载、校验通过、正在使用 Node 及 npm 版本、默认别名设置完成。安装过程中出现 Git 分离 HEAD 提示通常是 nvm 检出固定版本的正常情况。

### 3.3 验收

```bash
nvm --version
node -v
npm -v
git --version
command -v node
npm config get prefix
```

Node 路径应位于自己的 `~/.nvm/versions/node/` 下，而不是 /usr/bin 中的另一套旧 Node。nvm 管理的 npm 全局安装不需要 sudo。切换 Node 大版本后，全局包通常需要重新安装。

**网络慢？** 先确认终端能访问 GitHub 和 Node.js 官方下载服务。npm 下载慢可以临时使用镜像（镜像不一定及时同步 Claude Code 的平台二进制包）：

```bash
npm config set registry https://registry.npmmirror.com
# 遇到镜像包缺失或安装失败时恢复官方源：
npm config set registry https://registry.npmjs.org
```

## 4. 安装 Claude Code：重点处理 npm 脚本授权

### 4.1 正常安装

```bash
npm -v
npm install -g @anthropic-ai/claude-code@latest
claude --version
```

### 4.2 本次真实踩坑：install-scripts 警告

![npm 授权与检测示意](../assets/npm-doctor.png)

当 npm 输出 `npm warn install-scripts`，并点名 `@anthropic-ai/claude-code` 的 postinstall 时，即使 `claude --version` 已经能运行，仍建议按 npm 提示仅对官方包做一次授权安装：

```bash
npm install -g @anthropic-ai/claude-code@latest --allow-scripts=@anthropic-ai/claude-code
claude --version
```

本次重新安装后输出 changed 2 packages，版本仍为 2.1.353。这不是安装了两个 Claude Code，而是 npm 更新了包及其依赖。

- 仅授权所需的官方包，不要全局放开所有第三方安装脚本。
- npm 11 的新版本更新通知可以忽略，不需要为安装 Claude Code 特意升级 npm。
- 若新机器 npm 已经是 12.x，postinstall 可能默认不运行。上面的单次授权适合手动安装；后续自动更新也可能需要配置用户 allow-scripts。先阅读 [官方 npm 12 专项说明](https://code.claude.com/docs/en/troubleshoot-install#fix-an-npm-12-install)，保留已授权包，不要覆盖已有列表。npm 12.0.x 与后续版本的行为有差别。也可改用官方独立安装，避免重复安装两套客户端。
- 如组织管控禁止运行安装脚本，应遵守策略，不自行绕过。

## 5. 使用 claude doctor 做环境检查

```bash
claude --version
command -v claude
claude doctor
```

本次实际检查关键项（省略个人路径及非关键内容）：

```text
2.1.353 (Claude Code)
Running: npm-global (2.1.353)
Platform: linux-x64
Search: OK (bundled)
ANTHROPIC_BASE_URL: not set
No installation issues found.
```

| 输出 | 是否需要处理 |
|---|---|
| No installation issues found | 安装检查通过，可以继续 |
| Path 位于 ~/.nvm/... 且文件名 claude.exe | 本次 Linux npm 安装出现此内部文件名；只要架构和运行检测正常，不代表误装 Windows |
| Config install method: not set | 此次不影响安装 |
| no usable credentials / Not signed in | 尚未配置 API，不需要提前登录官方账号 |
| Remote Control requires subscription | 属于官方订阅功能，与 DeepSeek 基本编程无关 |
| API / Sign-in HTTP 200 via https_proxy | 只证明相关官方服务通过代理可响应，不代表 DeepSeek 已可用 |
| ANTHROPIC_BASE_URL not set | 还没配置 DeepSeek 是正常的 |
| Shell start not timed | 可在受信任项目目录中再测 |

如果版本号不正常或 doctor 真正报安装错误，先修复再继续：

```bash
source ~/.bashrc
nvm use --lts
command -v claude
npm list -g --depth=0
```

如果找不到二进制，按官方 npm 12 / optional dependencies 排错文档检查。不要用 sudo npm 或随意清空 ~/.claude。

## 6. 安装 CC Switch（最容易选错架构）

### 6.1 下载

```bash
xdg-open https://github.com/farion1231/cc-switch/releases/latest
```

在 GitHub Releases 的 Assets 展开完整文件列表。Ubuntu 使用 .deb，**x86_64 系统选择 Linux-x86_64.deb（也有版本命名 amd64.deb）**。不要下载 arm64、AppImage、MSI、DMG 或 Source code 来代替本节的 DEB。

本次实际版本：
- 正确：`CC-Switch-v4.0.58-Linux-x86_64.deb`
- 错误：`CC-Switch-v4.0.58-Linux-arm64.deb`

未来版本号会变化，按当前官方发布页选择。

### 6.2 安装前检查包架构（强烈推荐）

先进入实际下载目录，中文系统通常为 ~/下载，英文系统通常为 ~/Downloads：

```bash
cd "$(xdg-user-dir DOWNLOAD)"
ls -lh *.deb
```

无 xdg-user-dir 时直接 cd ~/下载 或 cd ~/Downloads。

下面是本次文件名实例。其他版本请替换为实际文件名；输入文件名前几个字母可按 Tab 补全。

```bash
pkg="./CC-Switch-v4.0.58-Linux-x86_64.deb"
dpkg-deb -f "$pkg" Package Version Architecture
dpkg --print-architecture
```

只有包 Architecture 与系统架构一致才安装。这条带保护的命令会在架构不匹配或文件不可读时停止：

```bash
if [ "$(dpkg-deb -f "$pkg" Architecture)" = "$(dpkg --print-architecture)" ]; then
  sudo apt install "$pkg"
else
  echo "安装包架构不匹配或文件不存在，请重新下载。"
fi
```

若 apt 询问是否继续，先查看计划变更，确认后输入 Y。不要用 dpkg --force-all 等命令强制安装。

![DEB 安装实战](../assets/deb-result.png)

### 6.3 错误日志与处理

**坑 A：错误下载 ARM64**。此前 apt 提示 cc-switch:arm64 缺少 libssl3t64:arm64、libayatana-appindicator、libwebkit2gtk、libgtk 等依赖，最终 E: 无法修正错误。根因是架构选错，不是必须安装这些 ARM64 依赖。

解决：重新下载 x86_64 的 DEB；不要添加 ARM64 架构，不要删除系统库、强制安装或盲目修复依赖。错包可以留着，也可确认后手动删除。

**坑 B：正确包安装后末尾 _apt 权限提示**。若已出现 正在设置 cc-switch (4.0.58)，随后仅看到 N: 无法被用户 _apt 访问、以根用户运行下载，且安装状态为 installed，则已安装成功。这是 apt 无法以沙盒用户读取本地下载文件的提示，不是应用启动失败。无需 chmod 777。

**真正的同架构依赖失败**：先确认 apt update 是否成功、系统发行版是否受支持；检查具体包缺失及 [CC Switch 官方安装说明](https://github.com/farion1231/cc-switch/blob/main/docs/user-manual/en/1-getting-started/1.2-installation.md)。Ubuntu 22.04/24.04 可检查 WebKitGTK 4.1、glibc 和 GTK 依赖。只有确实缺少对应包时才安装，如 `sudo apt install libwebkit2gtk-4.1-0`。不需要为此强制升级整个系统。

### 6.4 验证并打开

```bash
dpkg-query -W -f='${Status} ${Version} ${Architecture}\n' cc-switch
command -v cc-switch
cc-switch
```

预期状态为 install ok installed，架构 amd64（ARM 机器则 arm64）。也可以按 Super 键搜索 CC Switch 并打开。GUI 应由普通用户运行，不能加 sudo。若点击没反应，用终端启动查看具体错误。

没有桌面环境的 Ubuntu Server：跳过 CC Switch，直接使用第 10 节手动配置；SSH 不必额外安装 GUI。

## 7. 获取 DeepSeek API Key

![API Key 申请](../assets/key.png)

1. 登录 [DeepSeek 开放平台](https://platform.deepseek.com/)。
2. 查看余额，按实际需求充值；与 DeepSeek 网页聊天账号额度不是同一回事。
3. 打开 [API Keys](https://platform.deepseek.com/api_keys)，创建名为 Claude Code 的密钥。
4. 将密钥安全保管，只粘贴到本机的 CC Switch。截图与日志不得包含完整密钥。若泄露，应立即撤销并重新生成。

## 8. 配置 CC Switch 与 DeepSeek

![供应商配置](../assets/provider.png)

1. 顶部选择 Claude Code，而不是 Claude Desktop、Codex。
2. 点击添加供应商，选择 DeepSeek 预设；没有预设则自定义。
3. 填写 API Key，确保供应商走 DeepSeek Anthropic 兼容接口。
4. 核对下面的参数。若预设还有协议字段，选 Anthropic Messages。
5. 保存、点击启用。在本次 v4.0.58 实际界面中，顶部为直连模式，DeepSeek 卡片显示使用中并显示余额。
6. 已有正确供应商时，不要重复添加。

| 配置项 | 内容 |
|---|---|
| 名称 | DeepSeek |
| API Base URL | https://api.deepseek.com/anthropic |
| API Key | 自己在平台创建的 Key |
| 主模型 / Sonnet / Opus | deepseek-flash[1m] |
| Haiku / 子代理 | deepseek-flash |
| 推理强度 | max（官方示例，可根据需求调整） |

API 地址不能填 OpenAI 格式的 /v1，也不要在末尾再加 /v1/messages。模型配置依据 [DeepSeek 官方 Claude Code 接入文档](https://api-docs.deepseek.com/zh-cn/quick_start/agent_integrations/claude_code/)（2026-12-19 核对）。[1m] 是 Claude Code 上下文标记。配置示例见 [deepseek-settings.example.json](../settings/deepseek-settings.example.json)，仅含占位密钥。

**注意：显示使用中、余额正常，只代表供应商已启用和余额读取成功，不等于 AI 编程请求一定成功。** 重启 Claude Code 后还要验收。

## 9. 端到端验收：必须真的让 AI 回答并运行文件

### 9.1 创建独立项目

不要直接在下载目录、HOME 或 / 下给 AI 写文件权限。

```bash
mkdir -p ~/Projects/claude-demo
cd ~/Projects/claude-demo
git init
npm init -y
claude
```

主题任选，确认只信任自己建的测试目录。如果出现自定义 API Key 提示，确认供应商正确后选择允许。如果强制跳转官方登录，暂停，见第 11 节。

### 9.2 验证对话

在 Claude Code 交互界面中输入（不是 Bash）：

```text
你好，请用简体中文回复，回答 2+3 等于多少。
```

能得到正常回复后输入 `/status` 查看当前模型和连接信息，必要时用 `/model` 核对模型。再查看 DeepSeek 平台的调用/用量记录（可能有短暂延迟）；不要仅凭模型自我介绍判断供应商。

### 9.3 验证文件修改和命令执行

给 Claude Code 发送：

> 在当前项目目录创建 index.js，输出 Hello World、Node.js 版本和当前系统时间，再执行 node index.js 检查结果。不要修改项目之外的任何文件。

检查 Claude Code 申请的文件编辑、命令权限，符合本任务才批准。完成后 /exit 退出，在 Bash 中执行：

```bash
ls -l index.js
node index.js
git status --short
```

应输出 Hello World、版本、时间；文件存在、能运行、平台有对应调用记录，才算整个环境通过测试。

## 10. 备用方案：不用 CC Switch 手动配置

仅在 CC Switch 无法使用、Ubuntu Server 无 GUI 等情况下使用。长期建议统一由工具或配置文件管理，避免彼此覆盖。

### 10.1 永久配置（用户级）

```bash
mkdir -p ~/.claude
chmod 700 ~/.claude
if [ -f ~/.claude/settings.json ]; then
  cp -p ~/.claude/settings.json ~/.claude/settings.json.bak.$(date +%Y%m%d-%H%M%S)
fi
umask 077
nano ~/.claude/settings.json
```

将 [deepseek-settings.example.json](../settings/deepseek-settings.example.json) 的内容粘贴进去并替换占位符；如果是旧文件，合并 env 字段而不是覆盖旧配置。Ctrl+O、回车保存；Ctrl+X 退出。然后：

```bash
chmod 600 ~/.claude/settings.json
python3 -m json.tool ~/.claude/settings.json >/dev/null
```

没有 JSON 错误才启动 claude。备份也可能包含密钥，同样需要保护。

### 10.2 临时测试（不写入配置文件）

在 Bash 中执行。通过隐藏输入读取密钥，避免真实值进入 shell 命令历史：

```bash
read -rsp 'DeepSeek API Key: ' ANTHROPIC_AUTH_TOKEN
echo
export ANTHROPIC_AUTH_TOKEN
unset ANTHROPIC_API_KEY
export ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic
export ANTHROPIC_MODEL='deepseek-flash[1m]'
export ANTHROPIC_DEFAULT_OPUS_MODEL='deepseek-flash[1m]'
export ANTHROPIC_DEFAULT_SONNET_MODEL='deepseek-flash[1m]'
export ANTHROPIC_DEFAULT_HAIKU_MODEL=deepseek-flash
export CLAUDE_CODE_SUBAGENT_MODEL=deepseek-flash
export CLAUDE_CODE_EFFORT_LEVEL=max
export CLAUDE_CODE_AUTO_COMPACT_WINDOW=786432
claude
```

只对当前终端及子进程生效；退出测试终端后失效。不建议把 Key 写到 ~/.bashrc。

## 11. 登录、代理、鉴权与配置冲突排查

| 问题 | 排查 |
|---|---|
| 401 | Key 错误、失效、空格或其他供应商凭证冲突 |
| 402 | DeepSeek API 余额不足 |
| 400 / 404 | 地址、协议、模型是否符合 DeepSeek 官方文档 |
| 429 | 降低并发，等待后重试 |
| 5xx / 超时 | 服务状态、终端代理、网络；避免连续重试产生额外费用 |
| 一直要求登录 | 检查供应商启用、认证字段与实际用户配置；CC Switch 若提供跳过首次启动确认可按需启用，不要为第三方 API 被迫登录 |
| 切换供应商未生效 | 退出旧 Claude Code 会话，检查冲突变量，重新启动 |
| 退出 CC Switch 后无法调用 | 确认是不是直连模式；若经过 CC Switch 本地代理，则需保持代理运行 |

先检查变量名，不显示密钥：

```bash
compgen -e | grep -Ei '^(ANTHROPIC_|CLAUDE_CODE_|(http|https|all|no)_proxy$)' || true
```

若确认与 CC Switch 冲突，打开一个新终端；只清除旧供应商相关变量，别清除工作所需的代理：

```bash
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL ANTHROPIC_MODEL
unset ANTHROPIC_DEFAULT_OPUS_MODEL ANTHROPIC_DEFAULT_SONNET_MODEL ANTHROPIC_DEFAULT_HAIKU_MODEL
unset CLAUDE_CODE_SUBAGENT_MODEL
```

检查 .bashrc、.profile 等有没有旧 export，如有则先备份再删除对应行。项目级或组织托管配置也可能覆盖用户设置；不擅自修改受管策略。

可以用以下命令测试 DeepSeek 主机是否能返回 HTTP 响应（无 API Key、不产生模型调用；即使返回 401/404 也只说明网络层已有响应）：

```bash
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' --connect-timeout 10 --max-time 20 https://api.deepseek.com/anthropic
```

若为 HTTP 000 或 TLS/DNS 错误，先排查系统网络或现有代理。不要关闭证书校验。真正的 API 验证必须完成第 9 节。

## 12. 日常使用与维护

```bash
cd ~/Projects/claude-demo
claude
```

常用：/help（帮助）、/status（状态）、/model（模型）、/init（项目 CLAUDE.md）、/compact（压缩上下文）、/clear（新对话）、/exit（退出），终端 claude -c（继续最近会话），claude doctor（检测）。

npm 方式升级 Claude Code 时，先退出会话，再 `npm install -g @anthropic-ai/claude-code@latest`；需脚本授权则按第 4 节。更新 CC Switch 时下载同架构新 DEB，并先备份重要配置；不要把含密钥的配置备份上传公开仓库。

## 13. 安装验收清单

- [ ] 系统架构 uname -m / dpkg 已确认
- [ ] curl、Git、nvm、Node.js、npm 版本正常
- [ ] Claude Code 能显示版本，脚本授权警告已处理
- [ ] claude doctor 无安装问题
- [ ] CC Switch DEB 架构与 dpkg 一致
- [ ] dpkg-query 显示 install ok installed
- [ ] CC Switch 能打开、DeepSeek 显示使用中
- [ ] API 地址、模型、密钥及余额正确
- [ ] Claude Code 能回复中文
- [ ] AI 能创建 index.js 并成功运行
- [ ] DeepSeek 平台实际用量与测试对应

## 官方资料

- [Node.js](https://nodejs.org/zh-cn/download) · [nvm](https://github.com/nvm-sh/nvm)
- [Claude Code 安装](https://code.claude.com/docs/en/setup) · [安装排错](https://code.claude.com/docs/en/troubleshoot-install)
- [CC Switch 官方仓库](https://github.com/farion1231/cc-switch) · [发布页](https://github.com/farion1231/cc-switch/releases/latest)
- [DeepSeek Claude Code 接入](https://api-docs.deepseek.com/zh-cn/quick_start/agent_integrations/claude_code/) · [计费](https://api-docs.deepseek.com/zh-cn/quick_start/pricing)

配图为依据真实日志制作的离线示意，非软件截图；实际版本/UI 可能变化。此文档并未在另一台新 Ubuntu 机器重复执行，也未代为验证真实 API 请求。
