# ChatGPT Android Remote 入口缺失，更新手机 App 后恢复

- 记录日期：2026-12-04；下文时间均为北京时间（UTC+8）。
- 状态：远程聊天已恢复，已验证手机发送和回复显示；常规入口重入、重启后保持连接及长期稳定性待验证。
- 影响范围：Android ChatGPT 访问 Windows 桌面主机的 Remote 功能。
- 信息范围：本次本地诊断与用户反馈的脱敏摘要，不附原始日志、截图、设备标识、私人路径或会话凭证。

## 结论摘要

手机能够扫码配对，Remote 设置页显示主机及“远程会话进行中”，但侧边栏没有 Remote／Codex 入口，首页只有“聊天”和“工作”。通过 ADB 启动 Remote 深链接可打开主机的远程页面。进入具体聊天时，曾出现消息加载占位块。

用户随后更新 Android ChatGPT。更新前版本为 `1.2026.209`（build `2620919`），更新后通过 ADB 补核为 `1.2026.328`（build `2632815`）。用户从手机发送后续消息，当前会话收到消息及附件，手机截图也显示了上一条完整回复，证明远程聊天双向通信已恢复。

**处理结果已证实，底层根因仍是推断。** 旧版 Android 客户端的导航、兼容性或状态恢复问题最值得怀疑；无法区分是新版代码修复，还是更新带来的进程重启、状态刷新。未验证服务端 Feature Flag，不能把“灰度不一致”写成已确认根因。

## 环境与时间线

| 项目 | 实测结果 |
| --- | --- |
| Windows 桌面安装包 | `OpenAI.Codex 26.1123.13983.0` |
| 桌面程序 | 包内 `app/ChatGPT.exe`；另有 Codex 和辅助进程运行 |
| Android 系统 | Android 16 |
| 更新前手机 App | `1.2026.209`，build `2620919` |
| 更新前最后更新时间 | 2026-08-04 02:20:51 |
| 更新后手机 App | `1.2026.328`，build `2632815` |
| 更新后最后更新时间 | 2026-12-04 00:59:15 |
| 诊断命令执行环境 | Agent 自带 PowerShell 7.6.9；不代表用户手动终端或系统默认 Shell |

本次按事件顺序记录；不把截图时钟当作精确操作时间：

1. 用户报告扫码配对成功、设置页显示会话进行中，常规导航入口缺失；截图确认首页和侧边栏现象。
2. 执行 Windows 只读检查，发现客户端运行正常，同时存在历史 WebSocket、TLS 和本地 Work 执行链路错误。
3. 用户授权 ADB 调试。ADB 中同时存在手机与另一台设备；按手机型号在内部选择目标，未操作其他设备，未公开序列号。
4. 读取旧版 App 信息；用 Remote 深链接打开远程页面，UI 层级确认主机名及“项目”“聊天”区域。返回离开后，再次深链接仍可打开该页。
5. 用户展示具体远程聊天页，消息区仍有灰色加载占位块；此时不判定完整恢复。
6. 用户报告更新 App 后可用，并从手机发送消息和截图。截图显示完整回复，支持双向通信恢复。
7. 编写报告时通过 ADB 补核更新后版本和更新时间；没有重新执行任务或做持久连接测试。

## Windows 诊断证据

### 客户端、进程与服务

- `Get-AppxPackage` 确认桌面安装包版本。
- ChatGPT、Codex 及辅助进程正在运行。
- 发现运行中的 Codex Sandbox 服务；未发现独立命名的 Remote 服务。仅凭没有独立服务，不能判断 Remote 缺失或未运行。
- `ChatGPT.exe` 文件版本显示为 `158.0.8127.89`，不应把它当成桌面产品的 App 包版本。

### Remote 控制请求与连接异常

| 时间或类别 | 脱敏事件摘要 | 能证明什么／不能证明什么 |
| --- | --- | --- |
| 12 月 4 日 00:38、00:43 | `remoteControl/pairing/start` 返回 `errorCode=null` | 配对启动请求成功返回；不能单独证明配对完成 |
| 诊断前的 Remote 控制记录 | 状态读取、启用、客户端列表请求返回无错误；存在既有撤销和重新配对记录 | 属于诊断前历史；本次 Agent 未撤销设备或重新配对 |
| 多个时段 | `connection-failed`；WebSocket 异常关闭 `1006` | 存在连接波动，不能直接对应手机入口消失 |
| 多个时段 | `Client network socket disconnected before secure TLS connection was established` | 曾在 TLS 建立前断开；不是证书校验失败的充分证据 |
| 12 月 3 日部分时段 | 本地 Work executor rendezvous 返回 `401`、`rejectionReason=expired` | 执行链路存在过期拒绝；不能外推为手机账号失效或配对失败 |
| 12 月 4 日 00:50:06 | `hostId=durable`、`state=connected`，随后恢复事件完成 | 该链路随后恢复；不能等同于 Android Remote 端到端验收 |

这些异常主要出现在 `durable`／本地 Work 执行链路。没有足够证据把它们认定为 Android Remote 的握手异常。诊断不以简单匹配到数字 `401`／`403` 的行数作为 HTTP 认证错误数。

### 代理、DNS 与 HTTPS

- 系统用户代理已启用，本地监听进程为 Mihomo；Agent 进程与用户环境存在 HTTP／HTTPS／ALL_PROXY 设置。
- WinHTTP 为直连。不同组件可能使用不同代理路径，配置差异本身不等于故障。
- `chatgpt.com` DNS 解析成功；经既有本地代理执行 HTTPS HEAD，收到 HTTP 200。
- 两次 `curl.exe` 探测返回工具错误 `43`，不作为网络不可用的证据；HTTP 200 来自 `Invoke-WebRequest`。
- 防火墙三种配置均显示未启用，本次没有修改。
- 普通 HTTPS 成功不代表 WebSocket 长连接、具体中继和持续会话均正常。

## Android 实验与证据边界

用户明确授权 ADB 调试和实验后，执行了版本查询、深链接解析与启动、UI 层级读取，以及应用进程的有限 logcat 读取。

深链接 `com.openai.chat://codex/open` 被系统解析到 ChatGPT 的深链接 Activity，启动返回 `Status: ok`。UI 层级出现 Remote、目标主机、“项目”和“聊天”，未检测到已列入检查的连接错误文字。临时 UI 文件在读取后删除，未把完整 UI 内容写入公开仓库。

这证明 Remote 页面能够打开，但当时尚未发送远程任务。之后用户截图中的灰色占位块，说明聊天内容仍可能正在加载；不能仅凭主机绿点或会话标题判断同步正常。

有限 logcat 窗口没有发现可确认的应用崩溃或 TLS 异常，不能排除历史问题。字符串命中可能来自无关组件，因此未将其直接当作 Remote 错误。

## 根因判断

| 判断 | 置信度与依据 |
| --- | --- |
| Android 导航／状态恢复问题与入口缺失相关 | 高：常规入口缺失时，深链接仍能打开 Remote；公开同类报告相似 |
| 旧版 App 与本次故障相关 | 中高：旧版长期未更新，更新后用户确认恢复；缺少单变量复现实验 |
| Windows 存在过连接稳定性问题 | 高：有具体错误与恢复记录；与入口缺失的因果关系未证实 |
| 服务端 Feature Flag 或工作空间配置异常 | 待实际验证：未读取认证存储或绕过访问边界检查 |
| 二维码配对彻底失败是主要原因 | 当前证据不支持：设置页存在配对状态，远程页可打开，后续通信成功 |

没有复现降级后的故障，也没有读取客户端实现或服务端配置，因此不声称某个版本中的某项修复就是唯一根因。

## 最终处理与验收

用户更新手机 ChatGPT；Agent 没有执行安装。更新后版本已补核，更新渠道未单独核验。

| 验收项 | 结果 |
| --- | --- |
| 手机进入具体远程聊天 | 已验证 |
| 手机发送消息与附件，当前会话收到 | 已验证；发送端来自手机由用户说明 |
| 完整回复在手机显示，灰色占位消失 | 用户截图验证 |
| 常规侧边栏入口恢复、退出后重新进入 | 待实际验证 |
| 新建远程任务、执行命令、审批操作 | 本次恢复验收未单独测试 |
| 重启两端后连接保持、长期稳定性 | 待实际验证 |

没有清除应用数据、修改 Feature Flag、重置登录、关闭安全设置或为恢复而重新配对。未修改 Windows 系统代理、环境变量、执行策略、注册表、服务或防火墙。

## 排查命令类别与临时绕过

以下是实际执行检查的代表命令，使用占位符替代私人路径及设备标识，并非可直接复制执行的批量恢复脚本。原诊断在输出前筛选或脱敏日志、环境变量及 UI；不要把完整原始输出直接粘贴到公开 Issue。

```powershell
# Windows 只读检查：安装包、进程、服务、连接和代理
Get-AppxPackage *OpenAI*
Get-Process
Get-Service
Get-NetTCPConnection
Get-NetFirewallProfile
Get-ExecutionPolicy -List
netsh winhttp show proxy
Resolve-DnsName chatgpt.com
# 另用 Get-ItemProperty 读取系统代理，用环境变量 API 仅输出是否存在及安全元数据。
# 用 Get-ChildItem 定位日志；Select-String 筛选事件后，仅展示脱敏摘要。

# Android 只读检查：设备列表原始结果仅在进程内部用于选择目标
adb devices
adb -s <PHONE_SERIAL> shell getprop ro.build.version.release
adb -s <PHONE_SERIAL> shell dumpsys package com.openai.chatgpt
adb -s <PHONE_SERIAL> shell cmd package resolve-activity --brief -a android.intent.action.VIEW -d "com.openai.chat://codex/open" -p com.openai.chatgpt
adb -s <PHONE_SERIAL> logcat -d -t 1500 --pid=<APP_PID>

# 用户授权后的页面导航实验：会打开手机界面；不是纯查询命令
adb -s <PHONE_SERIAL> shell am start -W -a android.intent.action.VIEW -d "com.openai.chat://codex/open" -p com.openai.chatgpt
```

深链接是本次实测可用的临时入口，不能保证未来版本持续兼容。若长按手机应用图标存在 Remote 快捷方式，也可先用它进入；本次没有单独验证该快捷方式。

仓库要求的 `powershell.exe -NoProfile -File .\bootstrap\doctor.ps1` 因脚本执行策略返回 `UnauthorizedAccess`，没有完成环境诊断。Agent 未使用绕过参数或修改策略，后续独立只读命令的结果不应表述为 doctor 通过。

## 回退与复发处理

- ADB 实验仅改变页面导航并短暂生成 UI 文件；临时文件已删除，没有持久配置需要回退。
- 本次没有备份旧 APK，也未测试安全降级路径，不建议为复现而卸载或清除数据。
- 若再次出现入口缺失，先记录两端版本、更新时间、截图和现象，再区分“入口不可见”“页面打不开”“内容加载失败”“任务无法发送”。
- 如深链接可进入而常规入口不可见，保留配对，优先检查客户端更新和导航行为。
- 如内容或任务加载失败，按同一时间窗口对照 Android 与 Windows 日志；先分清 Remote 和本地 Work 链路，再做网络或认证判断。
- 复发时继续检查常规入口重入、重启后保持连接及长期稳定性；任何安装、配对或系统设置变更均另行授权。

## 经验与参考

1. 配对设置页显示活跃，不等于远程聊天完整可用；主机在线、页面能打开、消息能加载和双向通信要分别验证。
2. 更新前后记录实际 App 版本和更新时间；应用包版本与内嵌程序文件版本需要区分。
3. 先确认错误属于哪条链路，不能把同一天所有 WebSocket／401 错误都归到手机 Remote。
4. 用户原先提供的外部分析只作为线索。尤其“高概率 Feature Flag”不应未经验证升级为结论。
5. 本报告保留恢复证据和未知项，不保留原始截图、设备序列号、主机名、账号、私人路径或日志标识。

本次诊断时查阅的资料如下；公开 Issue 是报告者的复现记录，不是官方对本机根因或修复的确认：

- [OpenAI Remote connections](https://learn.chatgpt.com/docs/remote-connections)：支持平台、两端更新、账号和工作空间要求。
- [OpenAI ChatGPT 与 Codex changelog](https://learn.chatgpt.com/docs/changelog)：产品及 Remote 相关发布信息。
- [openai/codex #42489：Android Remote 导航入口缺失](https://github.com/openai/codex/issues/42489)：同类现象，以及快捷入口／深链接的用户报告。
- [openai/codex #42063：Remote 入口停留在设置页](https://github.com/openai/codex/issues/42063)：配对、设置页与实际远程工作页行为不同的用户报告。
