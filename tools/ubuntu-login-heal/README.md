# Ubuntu 登录自愈脚本

用于处理 Ubuntu 注销/登录后常见的两个残留问题：

1. **Claude Code 残留进程**：注销后旧的 `claude` TUI 进程可能停在已删除的 TTY 上；下次 VS Code 启动时会被 `claude agents --json` 误判为活动会话，导致 Claude Session Restore 跳过恢复。
2. **Clash Verge 端口竞争**：注销/重新登录过快时，新 `verge-mihomo` 内核可能因 `127.0.0.1:7897` 短暂被占用而启动失败，之后不会重试，Chrome 会报 `ERR_PROXY_CONNECTION_FAILED`。

## 行为

- 启动 `fcitx5`：若登录后 fcitx5 未运行则启动（解决 GNOME X11 下 fcitx5 未自动拉起导致“输入法没了”）。
- 只清理 **标准输入 TTY 已删除/缺失** 的 `claude` 进程；正常交互会话（`/dev/pts/N`）不会被触碰。
- 清理父进程不是 `clash-verge*` 的孤儿 `verge-mihomo` 进程；父进程为 `clash-verge` 或 `clash-verge-service`（comm 截断为 `clash-verge-ser`）的正常内核不会被触碰。
- 登录后等待并校验 `127.0.0.1:7897` 的监听进程是否为当前最新的 `verge-mihomo`；service 模式下内核 PID 对普通用户不可见时，端口已监听且存在内核即视为正常，不会重复重载。
- 检测无 `Meta` 接口时残留的 TUN `ip rule` 并记录日志，提示使用 `cleanup-tun-rules.sh` 清理（清理需要 sudo，不自动执行）。
- 不修改系统级配置，不需要 sudo。
- 日志：`~/.local/state/agent-backpack/login-heal.log`

辅助脚本 `cleanup-tun-rules.sh`：在 Clash TUN 正常关闭后手动清理残留规则（需要 sudo）。

## 安装（用户级）

在仓库根目录执行：

```bash
bash tools/ubuntu-login-heal/install.sh
```

会创建：

- `~/.local/bin/agent-backpack-login-heal` → 指向本仓库脚本的符号链接
- `~/.config/autostart/agent-backpack-login-heal.desktop` → 登录自启动项

如果移动了仓库路径，重新执行一次 `install.sh` 即可。

## 手动验证

```bash
bash tools/ubuntu-login-heal/login-heal.sh
cat ~/.local/state/agent-backpack/login-heal.log
ss -ltn | grep 127.0.0.1:7897
```

## 卸载

```bash
rm -f ~/.local/bin/agent-backpack-login-heal ~/.config/autostart/agent-backpack-login-heal.desktop
```
