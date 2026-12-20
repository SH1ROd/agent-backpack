# Ubuntu Clash Verge / TUN 使用与排障

> 2026-12-20 记录。适用于 Ubuntu 24.04 + Clash Verge Rev 2.4.4 + verge-mihomo + systemd-resolved(X11)。

## 常见故障

### 1. 打开 Clash 后全系统像断网，关掉 Clash 后部分网站恢复

典型组合：
```text
mode: global
GLOBAL 选择: DIRECT
TUN: enable
DNS: https://1.1.1.1/dns-query + respect-rules: true
```

TUN 接管系统流量和 DNS 后，DNS 查询按 Global/DIRECT 走直连访问 `1.1.1.1:443`；在国内网络该地址被阻断，导致所有域名解析失败。关掉 Clash 后直连恢复，但 Google 等仍无法直连。

### 2. Clash 停止后仍上不了网

Linux TUN 使用 `ip rule` / table 2022 和 fake-ip DNS；如果核心异常停止，可能残留：
- `ip rule` 优先级 9000–9010
- table 2022
- `/etc/resolv.conf` 中 `198.18.0.2` / `fdfe:dcba:9876::2`

此时即使 Clash 已关闭，系统解析也可能异常。

### 3. service 模式与自愈脚本

Clash Verge 的 TUN 需要 root，所以 Linux 上通常使用 `clash-verge-service` 启动 root 内核 `verge-mihomo`：
- 普通用户 `ss -ltnp` 看不到 root 内核 PID
- `/proc/<pid>/comm` 中 `clash-verge-service` 会截断为 `clash-verge-ser`
- `tools/ubuntu-login-heal/login-heal.sh` 已针对这个情况处理：
  - 端口被监听 + 有 `verge-mihomo` 进程时，service 模式视为正常
  - 父进程以 `clash-verge` 开头的不当作孤儿清理

## 推荐配置（长期稳定）

1. 日常使用 **Rule 模式**，不要停在 `Global + DIRECT`。
2. 需要浏览器代理时，`Rule + 系统代理`（`127.0.0.1:7897`）即可；TUN 只按需开启。
3. 如使用 TUN，同时保持 `mode: rule`。
4. **DNS 做直连兜底**（本机通过 Clash Verge 的 Script 覆盖实现，保存于 profile 的 `script` 文件）：
   ```js
   function main(config, profileName) {
     if (config && config.dns) {
       config.dns.enable = true;
       config.dns.nameserver = ['223.5.5.5', '119.29.29.29'];
       config.dns['default-nameserver'] = ['223.5.5.5', '119.29.29.29'];
       config.dns['proxy-server-nameserver'] = ['223.5.5.5', '119.29.29.29'];
       config.dns['respect-rules'] = false;
       config.dns.fallback = [];
     }
     return config;
   }
   ```
   这样即使误切到 Global/DIRECT，DNS 仍然使用国内可达的直连 DNS，不会导致全系统解析失败。注意此覆盖在订阅 profile 的 Script 中，重新订阅/切换 profile 时需要重新确认。
5. 不要用 `kill -9` 强杀 Clash；退出 Clash 尽量从托盘/菜单正常退出。

## 排查命令

```bash
# 看监听与代理进程（root 内核 PID 在普通用户下可能不可见）
ss -ltnp | grep 7897
ps -eo pid,user,comm,args | grep -E 'clash|verge-mihomo'

# 看 TUN 接口与策略路由
ip link show | grep -E 'Meta|tun'
ip rule show

# 看 DNS
cat /etc/resolv.conf
resolvectl status

# 验证
curl -sS -o /dev/null -w '%{http_code}\n' --proxy http://127.0.0.1:7897 https://www.google.com
curl -sS -o /dev/null -w '%{http_code}\n' https://api.deepseek.com
```

## 清理残留 TUN 规则

先正常关闭 Clash 的 TUN/Clash，再执行：

```bash
sudo bash tools/ubuntu-login-heal/cleanup-tun-rules.sh
```

该脚本会拒绝在 `Meta` TUN 接口仍存在时执行，避免误删正在使用的规则。它清理 `ip rule` 9000/9001/9002/9010，清空 table 2022，并重启 `systemd-resolved`。

## 为什么 Windows 较少遇到

- Windows 使用 WinTUN 驱动，适配器关闭时路由/DNS 通常自动回收；
- Linux 使用 policy routing + systemd-resolved，异常停止时更容易残留；
- Windows 通常没有本仓库这套 Linux 登录自愈脚本，不会出现 service PID 不可见导致的误重载/误清理；
- 但 `Global + DIRECT + TUN + 1.1.1.1 DoH` 的配置问题在 Windows 同样可能发生。
