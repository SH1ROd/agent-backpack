# Ubuntu 新电脑快速配置清单

> 2026-12-19 整理。完整操作、原理与故障处理见 [Ubuntu AI 编程环境配置攻略](claude-code-deepseek.md)。
> 适用于 Ubuntu 24.04 LTS（兼顾 22.04、ARM64 和无 GUI 服务器）新机复装。

## 配置路线

1. 确认系统架构
2. 安装基础工具并配置 Git / GitHub SSH
3. 安装 nvm、Node.js LTS 与 Claude Code
4. 安装 CC Switch，接入 DeepSeek
5. 端到端验收（对话 + 创建并运行文件 + 平台用量）

## 1. 基础环境

```bash
lsb_release -ds
uname -m
dpkg --print-architecture
sudo apt update
sudo apt install -y curl git ca-certificates openssh-client
git --version
```

Git 用户信息、SSH 密钥与 GitHub 首次配置见 [Git & GitHub 首次配置教程](git-github.md)。配置完成后可克隆本仓库：

```bash
mkdir -p ~/Projects
cd ~/Projects
git clone git@github.com:SH1ROd/agent-backpack.git
```

## 2. nvm 与 Node.js LTS

按完整教程第 3 节审阅并安装 nvm，然后执行：

```bash
nvm install --lts
nvm alias default 'lts/*'
nvm use --lts
node -v
npm -v
git --version
```

Node 应位于 `~/.nvm/versions/node/` 下，nvm 管理的 npm 全局安装不需要 sudo。

## 3. Claude Code

```bash
npm install -g @anthropic-ai/claude-code@latest
claude --version
claude doctor
```

如遇 install-scripts 警告，执行：

```bash
npm install -g @anthropic-ai/claude-code@latest --allow-scripts=@anthropic-ai/claude-code
claude --version
claude doctor
```

**停止条件：** doctor 必须无安装问题。npm 12 的长期授权按完整教程第 4 节处理。

## 4. CC Switch

打开 <https://github.com/farion1231/cc-switch/releases/latest>。

![架构选择](../assets/architecture.png)

x86_64 = amd64；ARM64 / aarch64 为另外一种架构。进入下载目录，替换为实际文件名：

```bash
cd "$(xdg-user-dir DOWNLOAD)"
pkg="./CC-Switch-v4.0.58-Linux-x86_64.deb"
dpkg-deb -f "$pkg" Package Version Architecture
if [ "$(dpkg-deb -f "$pkg" Architecture)" = "$(dpkg --print-architecture)" ]; then
  sudo apt install "$pkg"
else
  echo "请下载对应架构的 DEB"
fi
dpkg-query -W -f='${Status} ${Version} ${Architecture}\n' cc-switch
```

打开 cc-switch，查找 Claude Code → DeepSeek → 直连 → 填写 API Key → 保存启用。

## 5. DeepSeek 与验收

- [API Key 页面](https://platform.deepseek.com/api_keys)
- Base URL：`https://api.deepseek.com/anthropic`
- 主模型：`deepseek-flash[1m]`（如模型变化以官方文档为准）
- [完整 JSON 模板](../settings/deepseek-settings.example.json)

```bash
mkdir -p ~/Projects/claude-demo
cd ~/Projects/claude-demo
git init
npm init -y
claude
```

输入中文测试提示、`/status`，授权创建 `index.js` 并运行，再去 DeepSeek 平台核对用量。

## 检查清单

- [ ] 系统架构 `uname -m` / `dpkg --print-architecture` 已确认
- [ ] 基础环境通过：curl、Git、SSH、nvm、Node.js、npm 版本正常
- [ ] Git 用户信息已配置，SSH 公钥已添加到 GitHub
- [ ] 已核对 GitHub 官方 SSH 主机指纹，`ssh -T git@github.com` 成功
- [ ] `claude --version` 正常，`claude doctor` 无安装问题
- [ ] CC Switch DEB 架构匹配且 `install ok installed`
- [ ] CC Switch 能打开，DeepSeek 显示使用中
- [ ] API 地址、模型、密钥及余额正确
- [ ] 对话、文件创建、Node 执行及实际 API 用量全部验证

特别提醒：不加 sudo 安装 npm 包；不要下载 ARM64 错包；出现 `_apt N:` 权限提示先核对 installed 状态；不要在截图、日志或仓库中公开 API Key。
