# Ubuntu Git & GitHub 首次配置教程

> 适用场景：新电脑、Ubuntu 重装、首次使用 GitHub。默认使用 SSH 进行日常开发。

## 1. 安装 Git

```bash
sudo apt update
sudo apt install git openssh-client -y
git --version
```

## 2. 配置 Git 用户信息

```bash
git config --global user.name "SH1ROd"
git config --global user.email "你的GitHub邮箱"
git config --global init.defaultBranch main
git config --global core.quotepath false
git config --global --list
```

邮箱建议使用 GitHub 已验证邮箱，或 GitHub Settings → Emails 中提供的 noreply 邮箱。提交身份与 SSH 登录身份是两回事。

## 3. 配置 SSH 密钥

### 3.1 检查已有密钥

```bash
ls -al ~/.ssh
```

如果已有 `id_ed25519` 和 `id_ed25519.pub`，可以复用，不要随意覆盖已有私钥。

### 3.2 生成密钥（仅在需要时）

```bash
ssh-keygen -t ed25519 -C "你的GitHub邮箱"
```

默认路径为 `~/.ssh/id_ed25519`。建议设置密钥密码；如果提示覆盖已有文件，先确认用途，不要直接同意。

| 文件 | 用途 |
|---|---|
| `id_ed25519` | 私钥，绝不能上传或分享 |
| `id_ed25519.pub` | 公钥，可以添加到 GitHub |
| `known_hosts` | 保存已信任的服务器主机密钥 |

### 3.3 加载密钥

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
ssh-add -l
```

重启或开启新会话后，可能需要重新加载密钥。

### 3.4 添加公钥到 GitHub

```bash
cat ~/.ssh/id_ed25519.pub
```

复制完整的一行，打开 https://github.com/settings/keys ，点击 New SSH key。

- Title：例如 `sh1ro-ubuntu`
- Key type：Authentication Key
- Key：刚才复制的公钥

点击 Add SSH key。

### 3.5 测试连接（重要）

```bash
ssh -T git@github.com
```

首次连接可能提示 `The authenticity of host ... can't be established`。

**不要直接输入 yes。** 先通过 GitHub 官方文档核对提示中的密钥类型及 SHA256 指纹：

https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints

完全一致才输入 `yes`。如果不一致，输入 `no` 并检查网络、代理和 SSH 配置。

认证成功示例：

```text
Hi SH1ROd! You've successfully authenticated, but GitHub does not provide shell access.
```

GitHub 不提供交互式 shell，因此该测试即使认证成功也可能返回退出码 1，属于正常情况。

## 4. 克隆已有仓库

```bash
mkdir -p ~/Projects
cd ~/Projects
git clone git@github.com:SH1ROd/agent-backpack.git
cd agent-backpack
git remote -v
git status
```

也可以使用自己的项目目录，例如 `~/projects`。

公开仓库也可使用 HTTPS：

```bash
git clone https://github.com/SH1ROd/agent-backpack.git
```

私有仓库需要对应账号具有访问权限。

## 5. 将本地新项目上传到 GitHub

先在 https://github.com/new 创建空仓库。如果本地已有项目，不要同时勾选初始化 README、许可证和 .gitignore，以免产生独立提交历史。

在本地项目目录执行（仅适用于尚未初始化的项目）：

```bash
git init -b main
# 先创建并检查 .gitignore
git status
git add .
git diff --cached --stat
git diff --cached
git commit -m "Initial commit"
git remote add origin git@github.com:SH1ROd/你的仓库名.git
git push -u origin main
```

若项目已有 Git 历史，先检查 `git status` 和 `git remote -v`，不必重复初始化。

## 6. 日常开发流程

```bash
git status
git switch main
git pull --ff-only
git switch -c feat/my-feature
# 修改代码后
git status
git diff
git add 路径/文件名
git diff --cached
git commit -m "feat: add new feature"
git push -u origin feat/my-feature
```

然后在 GitHub 创建 Pull Request，将功能分支合并到 main。合并完成后：

```bash
git switch main
git pull --ff-only
git branch -d feat/my-feature
```

以上假设默认分支为 main，实际项目可能使用 master 或其他分支。若本地有未提交修改，先妥善处理再切换分支。

## 7. 配置 .gitignore，避免泄露隐私

根据项目实际技术栈选择忽略项，例如：

```gitignore
.env
.env.*
!.env.example
node_modules/
.venv/
__pycache__/
*.pyc
dist/
*.log
```

不要提交 API Key、Token、密码、SSH 私钥等。`.gitignore` 不会自动取消已跟踪文件的跟踪。

如果秘密已经提交，立即撤销或轮换凭据，再处理 Git 历史；仅删除文件或新增忽略规则是不够的。

## 8. 常见报错与排查

### Permission denied (publickey)

```bash
ssh-add -l
ssh-add ~/.ssh/id_ed25519
ssh -vT git@github.com
```

检查公钥是否添加到正确 GitHub 账号、私钥是否加载，以及 SSH 是否选择了正确密钥。不要公开完整调试日志中的敏感信息。

### 主机指纹异常或 REMOTE HOST IDENTIFICATION HAS CHANGED

停止连接，通过可信网络核对官方指纹及变更公告。不要盲目删除 known_hosts 或关闭 StrictHostKeyChecking。确认是合法变更后才更新对应记录。

### Repository not found

检查仓库地址、账号访问权限及 SSH 登录账号：

```bash
git remote -v
ssh -T git@github.com
```

### remote origin already exists

```bash
git remote -v
# 确认需要更换地址后执行
git remote set-url origin git@github.com:SH1ROd/你的仓库名.git
```

### push rejected / non-fast-forward

```bash
git status
git fetch origin
git log --oneline --graph --all -20
```

先检查本地和远程历史。如果只是本地落后，可以 `git pull --ff-only`；若双方都有提交，根据团队约定合并或 rebase。不要为了消除报错直接强制推送。

### SSH 22 端口连接超时

若网络允许，可尝试 GitHub 官方 SSH over HTTPS port：

```bash
ssh -T -p 443 git@ssh.github.com
```

同样需要核对官方主机指纹。确认可用后，可以在 `~/.ssh/config` 中配置（注意合并已有配置）：

```sshconfig
Host github.com
    HostName ssh.github.com
    Port 443
    User git
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
```

### HTTPS 不接受账号密码

GitHub Git HTTPS 认证需要支持的凭据，例如 Personal Access Token 或 GitHub CLI 登录，不使用账号登录密码。不要把 Token 写进仓库 URL 或提交到代码中。

## 9. Git 常用命令速查

| 命令 | 功能 |
|---|---|
| `git status` | 查看工作区状态 |
| `git diff` | 查看未暂存修改 |
| `git diff --cached` | 查看待提交修改 |
| `git add 文件名` | 暂存指定文件 |
| `git commit -m "说明"` | 提交到本地 |
| `git push` | 推送提交 |
| `git pull --ff-only` | 仅允许快进更新 |
| `git fetch` | 获取远程更新，不合并 |
| `git log --oneline` | 查看提交历史 |
| `git branch -a` | 查看分支 |
| `git switch 分支名` | 切换分支 |
| `git switch -c 分支名` | 创建并切换分支 |
| `git restore --staged 文件名` | 取消暂存，保留工作区修改 |
| `git stash push -u` | 临时保存修改及未跟踪文件 |
| `git stash pop` | 恢复最近一次 stash，可能产生冲突 |

谨慎使用 `git reset --hard`、`git clean -fd`、`git push --force`，它们可能造成数据丢失或覆盖远程历史。

## 10. 新电脑配置检查清单

- [ ] 安装 Git 和 OpenSSH
- [ ] 设置 Git 用户名和邮箱
- [ ] 检查或生成 SSH 密钥
- [ ] 将公钥添加到 GitHub
- [ ] 核对官方 SSH 主机指纹
- [ ] `ssh -T git@github.com` 认证成功且账号正确
- [ ] 克隆仓库并检查远程地址
- [ ] 检查 `.gitignore` 和敏感信息
- [ ] 按项目约定创建分支、提交并推送

## 官方参考资料

- [GitHub SSH 文档](https://docs.github.com/en/authentication/connecting-to-github-with-ssh)
- [GitHub SSH 主机指纹](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints)
- [Git 官方中文教程](https://git-scm.com/book/zh/v2)

> 本教程以单个 GitHub 账号、Ubuntu、SSH 和 main 分支为默认场景。命令未在你的电脑上实际执行；邮箱、目录、仓库名和分支请按实际情况替换。
