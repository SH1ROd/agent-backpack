# Ubuntu fcitx5 + Rime（雾凇拼音）配置

> 2026-12-19 在 Ubuntu 24.04.3 LTS / X11 实测记录。用于替代搜狗 Linux（fcitx4，官方最新仍是 4.2.1.145，不支持 fcitx5），并解决 VS Code 集成终端 + fcitx4 + 搜狗下“单个汉字提交变成空格”的问题。

## 1. 为什么迁移

- 搜狗 Linux 4.2.1.145 绑定 **fcitx4 + Xorg**，无官方 fcitx5 版本；
- fcitx4/搜狗自绘预编辑窗口，VS Code 集成终端（xterm.js）在提交单字时可能丢掉 keypress 字符；
- fcitx5 + Rime 走标准输入协议，维护活跃，配置可版本管理、可离线使用。

建议组合：`fcitx5` + `fcitx5-rime` + `rime-ice`（雾凇拼音），并启用 `librime-plugin-lua`（雾凇日期/时间等 Lua 功能需要）。

## 2. 备份与安装

迁移前备份旧输入法配置（示例）：

```bash
backup_dir="$HOME/ime-backup"
mkdir -p "$backup_dir"
tar -czf "$backup_dir/sogou-fcitx4-$(date +%Y%m%d-%H%M%S).tar.gz" \
  -C "$HOME" .config/sogoupinyin .config/fcitx .xinputrc
# 保留原搜狗安装包，便于回滚：
# /home/sh1ro/下载/sogoupinyin_4.2.1.145_amd64.deb
```

安装 fcitx5 / Rime / 前端 / Lua 插件，并卸载冲突的搜狗与 fcitx4：

```bash
sudo apt-get update
sudo apt-get purge -y \
  sogoupinyin fcitx fcitx-bin fcitx-config-common fcitx-config-gtk \
  fcitx-data fcitx-frontend-all fcitx-frontend-gtk2 fcitx-frontend-gtk3 \
  fcitx-frontend-qt5 fcitx-frontend-qt6 fcitx-module-dbus \
  fcitx-module-kimpanel fcitx-module-lua fcitx-module-quickphrase-editor5 \
  fcitx-module-x11 fcitx-modules fcitx-ui-classic
sudo apt-get install -y \
  fcitx5 fcitx5-rime fcitx5-frontend-all fcitx5-config-qt librime-plugin-lua
im-config -n fcitx5
```

要求 `im-config` 写入 `~/.xinputrc`：

```text
run_im fcitx5
```

## 3. 部署雾凇拼音

`rime-ice` 需要 librime ≥ 1.8.5 且包含 librime-lua；Ubuntu 24.04 的 `librime-plugin-lua 1.10.0` 已满足。

```bash
rm -rf "$HOME/.local/share/fcitx5/rime"
mkdir -p "$HOME/.local/share/fcitx5/rime"
curl -fL -o /tmp/rime-ice-full.zip \
  https://mirror.nju.edu.cn/github-release/iDvel/rime-ice/LatestRelease/full.zip
# 安全解压（检查路径穿越）可参考部署记录；随后预构建：
rime_deployer --build \
  "$HOME/.local/share/fcitx5/rime" /usr/share/rime-data \
  "$HOME/.local/share/fcitx5/rime/build"
```

也可以从 GitHub Release 的 `full.zip` 获取；具体以 [rime-ice](https://github.com/iDvel/rime-ice) 当前安装说明为准。部署后确认：
- `~/.local/share/fcitx5/rime/build/rime_ice.table.bin` 已生成（约 58 MB）
- `default.yaml` 中 `schema_list` 包含 `rime_ice`

## 4. 配置 fcitx5

参考模板见 [tools/ubuntu-rime-config](../../../tools/ubuntu-rime-config/README.md)。

### 4.1 默认启用 Rime 并设置快捷键

`~/.config/fcitx5/profile`（默认输入法 Rime，保留英文键盘）：

```ini
[Groups/0]
Name=Default
Default Layout=us
DefaultIM=rime

[Groups/0/Items/0]
Name=keyboard-us
Layout=

[Groups/0/Items/1]
Name=rime
Layout=

[GroupOrder]
0=Default
```

`~/.config/fcitx5/config`：

```ini
[Behavior]
ActiveByDefault=True

[Hotkey]
EnumerateWithTriggerKeys=True
EnumerateSkipFirst=False

[Hotkey/TriggerKeys]
0=Control+space
1=Zenkaku_Hankaku
2=Alt+Shift_L
3=Alt+Shift_R

[Hotkey/AltTriggerKeys]
0=
```

说明：
- `ActiveByDefault=True`：新输入框默认进入 Rime（避免登录后看起来像输入法没启动）；
- `Alt+Shift`：在 Rime（中文输入法）与 `keyboard-us`（英文键盘）之间切换，模拟原来的语言键盘切换；
- `[Hotkey/AltTriggerKeys] 0=` **清空**默认的 `Shift_L`：禁止 fcitx5 把单按 Shift 当成切换英文键盘；此时 Shift 交给 Rime 内部切换中/英文（`rime-ice` 的 `default.yaml` 中 `ascii_composer/switch_key/Shift_L: commit_code`）。若左 Shift 已够用，右 Shift 仍是 `noop`。
- 修改后重启 fcitx5（`fcitx5 -r -d`）或注销重新登录。

### 4.2 自定义日期/时间：`rq` / `sj`

`rime-ice` 的 `lua/date_translator.lua` 默认：
- `rq` → `YYYY-MM-DD`（第一候选已符合习惯）
- `sj` → `HH:MM`、`HH:MM:SS` 等

如需恢复本项目原先的会话命名习惯 `sj` → `YYYY-MM-DD_HHMMSS`，修改 `lua/date_translator.lua` 的 `M.time` 分支，在 `%H:%M` 前增加：

```lua
yield_cand(seg, os.date('%Y-%m-%d_%H%M%S', current_time))
```

补丁文件见 [tools/ubuntu-rime-config/rime-ice-sj-date.patch](../../../tools/ubuntu-rime-config/rime-ice-sj-date.patch)。注意：**更新/重装 rime-ice 会覆盖该文件，需要重新应用补丁**，然后执行 `rime_deployer --build ...` 或重启 fcitx5/重新部署。

验收入口：
- 输入 `rq`：第一候选 `YYYY-MM-DD`
- 输入 `sj`：第一候选 `YYYY-MM-DD_HHMMSS`
- `zhong`：候选出现“中”

## 5. 登录自愈

本机还有 [tools/ubuntu-login-heal](../../../tools/ubuntu-login-heal/README.md) 登录自愈脚本，负责：
- 若 fcitx5 未在 GNOME 登录时自动启动，则启动 `fcitx5 -d`（本机实测需要）；
- 清理 TTY 已删除的残留 Claude 进程；
- 修复 Clash Verge 7897 端口绑定竞争（重载配置并校验监听 PID）。

安装：`bash tools/ubuntu-login-heal/install.sh`（写入 `~/.local/bin` 与 `~/.config/autostart`，无需 sudo）。

## 6. 验收

```bash
pgrep -a -x fcitx5
fcitx5-remote
fcitx5-remote -n    # 期望 rime
fcitx5-diagnose | grep -A3 'Rime\|GTK\|Qt'
```

并在 VS Code 集成终端 / Claude Code 输入框测试：
- 输入单个 `你` / `中` 不再变成空格
- `Alt+Shift` 切换中文输入法 / 英文键盘
- 中文状态下按 `Shift` 只切换 Rime 内部中英，不切到 keyboard-us

## 7. 回滚

```bash
sudo apt-get purge -y fcitx5 fcitx5-rime fcitx5-frontend-all fcitx5-config-qt librime-plugin-lua
sudo apt-get install -y /home/sh1ro/下载/sogoupinyin_4.2.1.145_amd64.deb
im-config -n fcitx
# 恢复 ~/ime-backup/sogou-fcitx4-*.tar.gz 与 ~/.config/fcitx、~/.config/sogoupinyin
# 删除 ~/.config/fcitx5（如不再使用）
```

然后注销重新登录。
