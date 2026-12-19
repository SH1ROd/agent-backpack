# Ubuntu / Linux 下的 Gitea 认证

本文是 [Gitea 认证指南](../../gitea-auth.md) 的 Linux 适配版。仓库自带的 `providers/gitea/connect.ps1` 是 Windows PowerShell 脚本；在 Ubuntu 上按本文在**你自己的交互终端**完成认证与只读验证。

> 红线：不要在聊天窗口、命令行参数、仓库 URL、脚本或 `.env` 中粘贴/保存密码、Token、Cookie 或 SSH 私钥。Agent 只检查成功/失败，不读取也不回显秘密。

## 1. 先区分三件事

| 层面 | 证明什么 | 自动影响其他层面？ |
| --- | --- | --- |
| Gitea Web 登录 | 浏览器会话已认证 | 否 |
| Git 传输认证（HTTPS / SSH） | 本机能 fetch/push 仓库 | 否 |
| Gitea API 认证 | 能调用 API（如列仓库） | 否 |

公开接入地址见 `manifests/sources.yaml`（HTTPS 端口 18443）。**SSH 端口不能从 HTTPS 端口猜测**，必须从 Gitea 仓库页面的 Clone 按钮或管理员处获取。

## 2. 推荐路径：SSH（长期个人电脑）

### 2.1 生成独立设备密钥（由你本人在终端执行）

```bash
ssh-keygen -t ed25519 -C "agent-backpack@$(hostname)" -f ~/.ssh/agent-backpack_ed25519
```

- 建议设置密钥口令；提示覆盖已有文件时先确认，不要直接同意。
- Agent 不生成密钥、不读取私钥；只有 `.pub` 公钥可以显示。

### 2.2 把公钥添加到 Gitea

```bash
cat ~/.ssh/agent-backpack_ed25519.pub
```

复制完整一行，在 Gitea 网页：**Settings → SSH / GPG Keys → Add Key**。

### 2.3 核对主机指纹并首次连接

从 Gitea 页面复制**一个具体私有仓库**的 SSH clone URL，确认其中的主机与端口。首次连接时核对服务器主机密钥指纹（通过你信任的渠道向管理员或 Gitea 页面核对）：

```bash
ssh -T -p <真实SSH端口> git@<gitea主机>
```

- **不要**直接输入 `yes`，也不要使用 `StrictHostKeyChecking=no` 或 `UserKnownHostsFile=/dev/null`。
- 指纹不一致时停止连接，排查网络/中间人或服务器变更。
- Gitea 可能不提供交互式 shell，命令返回非零不一定是认证失败；以页面授权结果和下一步 `git ls-remote` 为准。

可选：在 `~/.ssh/config` 中增加别名，减少重复参数（合并现有配置，不要覆盖）：

```sshconfig
Host gitea-agent-backpack
    HostName <gitea主机>
    User git
    Port <真实SSH端口>
    IdentityFile ~/.ssh/agent-backpack_ed25519
    IdentitiesOnly yes
```

### 2.4 只读验证（不克隆、不读取私有文件）

```bash
GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND='ssh -o BatchMode=yes' \
  git ls-remote --heads "<你的私有仓库 SSH clone URL>"
```

成功只说明该仓库可读；输出只用于检查退出码，不要把私有仓库名或分支清单写入公开文件或日志。

## 3. 备选路径：HTTPS

Ubuntu 24.04 本机当前只自带 `git-credential-cache`（内存、临时）与 `git-credential-store`（**明文落盘，不建议用于私人 Gitea**），未检测到 libsecret helper 或 Git Credential Manager。

1. 在 Gitea 网页复制具体私有仓库的 HTTPS clone URL（不要包含用户名或密码）。
2. 在可信交互终端执行：

   ```bash
   git ls-remote --heads "<HTTPS clone URL>"
   ```

   按提示在交互终端输入凭据；如需短期缓存，可自行评估后使用 `git config --global credential.helper cache`（不持久化到磁盘）。
3. 只读验证（不会再询问凭据）：

   ```bash
   GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=Never \
     git ls-remote --heads "<同一个 HTTPS clone URL>"
   ```

4. 不要把 Token 写进 remote URL 或 shell 历史。
5. 若需要系统钥匙串持久保存，请自行审阅并安装受信任的凭据助手，再由你在交互终端配置；Agent 不代改全局 Git 配置。

## 4. 克隆与私有工作区（认证通过后）

- 仅在确实需要时克隆**用户明确指定的单个仓库**。
- 目标目录必须在公开工作树（`agent-backpack`）之外，例如 `~/PrivateAgentAssets/<仓库名>`；目标已存在时停止，不覆盖。
- 克隆后不要自动执行仓库内的脚本、`post-install`、`npm` 脚本或二进制。

## 5. 错误分类速查

| 现象 | 含义 | 处理 |
| --- | --- | --- |
| `AuthRequiredOrFailed` / `Permission denied (publickey)` | 认证缺失或密钥未授权 | 在交互终端检查 `ssh-add -l`、公钥是否添加到正确账号 |
| `HostKeyFailure` / `REMOTE HOST IDENTIFICATION HAS CHANGED` | 主机密钥未知或变化 | 停止连接，核对指纹，不要盲目删除 `known_hosts` |
| `TlsFailure` / `SSL certificate problem` | 证书链或系统时间问题 | 修复证书/时间，禁止关闭 TLS 校验 |
| `Host not found` / DNS 失败 | 网络或 DNS | 检查网络与代理，不修改 hosts 绕过 |
| `Timeout` / `Connection refused` | 端口不可达或代理拦截 | 核对 SSH 端口（22 端口本机实测拒绝连接，不代表全部路径） |

## 6. 撤销与轮换

- 设备丢失：在 Gitea 撤销该设备的 SSH 公钥或 Token，必要时轮换其他已暴露密钥。
- 撤销远端权限不会删除本地副本，需要你自行清理。
