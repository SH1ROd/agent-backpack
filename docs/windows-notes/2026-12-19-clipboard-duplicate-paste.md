# Oink 与小米电脑管家剪贴板同步冲突导致截图重复、Claude Code 粘贴失败

- 记录日期：2026-12-19；下文时间均为北京时间（UTC+8）。
- 状态：已解决（用户关闭 Oink 剪贴板同步并移除小米剪贴板快捷键后，Alt+V 粘贴恢复正常）。
- 影响范围：两台 Windows 之间的剪贴板同步、小米剪贴板历史、VS Code 集成终端内的 Claude Code 图片粘贴。
- 信息范围：本地只读诊断与用户反馈的脱敏摘要，不附原始日志、主机名、设备标识或剪贴板内容。

## 结论摘要

同时开启 **Oink 跨 PC 剪贴板同步** 与 **两台 Windows 上的小米电脑管家跨端剪贴板** 时，两条同步链路会互相把对方写入剪贴板的内容当成新的本地复制再发回去，形成回环：

1. 本机截图写入剪贴板；
2. Oink 把图片同步到另一台 PC 并写入其剪贴板；
3. 另一台 PC 的小米剪贴板监听到该写入（不含小米的 `mi_data` 标记），作为“本地新复制”发布回来；
4. 本机小米剪贴板把远端内容写回本机剪贴板，覆盖原图；
5. Oink 再次检测到剪贴板变化并重新采集。

结果是小米剪贴板一次出现两张相同截图，且截图后剪贴板很快被替换成小米的远端延迟加载 DataObject；粘贴读取时触发跨机下载并可能失败。

另外，Claude Code 运行在 VS Code 集成终端中时，`Ctrl+V` 会被 VS Code 当作文本粘贴处理，需要使用 Claude Code 的 `chat:imagePaste`（例如 `Alt+V`）。但小米电脑管家默认也把 `Alt+V` 注册为剪贴板快捷键，会抢先触发小米剪贴板窗口；移除该快捷键后 `Alt+V` 才能正常把图片粘贴进 Claude Code。

## 环境

| 项目 | 实测结果 |
| --- | --- |
| Windows | Windows 11 Enterprise 23H2，内部版本 22631 |
| Oink | 常驻服务与 UI 运行，剪贴板同步（文本与图片）已开启 |
| 小米电脑管家 | `XiaomiPCManager` / `XiaomiClipboard` / `MiSmartShare` 运行，跨端剪贴板已开启 |
| 截图工具 | 系统截图（`Win+Shift+S`）与 PixPin 均可复现 |
| Claude Code | 2.1.353，运行在 VS Code 1.150.0 集成终端（PowerShell） |
| 相关日志 | `%LOCALAPPDATA%\Oink\Logs\oink.*.log`；`C:\ProgramData\MI\AIoT\Log\smart_share_log.txt`；`C:\ProgramData\MI\PCManager\logs\XiaomiClipboard\*.log` |

## 现象

- 系统截图或 PixPin 截图后，无法粘贴到 Claude Code 终端。
- 小米剪贴板历史里每截一张图会同时出现两张（同一张截图）。
- 不只是图片：复制文本后约 0.2–0.9 秒，本机剪贴板也可能被对端小米同步回来的内容覆盖。
- 小米剪贴板窗口打开后，列表里同一内容成对出现：本机 `LOCAL_DATA` 与来自另一台 PC 的 `REMOTE_DATA`。

## 证据（脱敏）

### 1. 一次截图的完整回环（16:18:56–16:19:00）

Oink 日志：

```text
16:18:56.865  检测到本地剪贴板变化，序列号 729
16:18:57.048–57.512  Oink 向对端发送 4,490,364 字节的 BMP 图片
16:18:57.678  剪贴板再次变化（序列号 730、739），Oink 重新采集并发布新 offer
```

小米 SmartShare 日志：

```text
16:18:56.863  HandleClipboardUpdated GetClipboardSequenceNumber : 729
16:18:56.913  PublishClipboardMsg event_id = 125（本机截图发布给其他设备）
16:18:57.563  收到来自另一台 PC 的远端事件 event_id = 102（图片）
16:18:57.677  SetCommonClipboardData：把远端内容写回本机剪贴板
16:19:00.152  读取剪贴板图片时触发 DataObject Get DATA_BITMAP，
              从对端下载 141,723 字节 BMP
16:19:00.199  HandleDataSyncNotify sync failed seq_id = 102
```

- 16:18:57.512 Oink 刚把截图送到对端，16:18:57.563 本机就收到对端小米发回的同类图片事件，时间差约 50ms，符合“对端 Oink 写剪贴板 → 对端小米当作本地复制发布回来”。
- 小米剪贴板目录为同一张截图留下两个 BMP 文件（均为 `1280x877`）：一个本地原图，一个从对端 PC 下载回来的副本；对应小米剪贴板界面中的“两张”。
- 当天 Oink 共记录 51 次 `system clipboard read failed reason="source_clipboard_unavailable"`，其中多次与本机小米回写剪贴板的时刻重合（如 16:21:39、16:23:17）。

### 2. 小米剪贴板本身支持多设备

同一时间段的小米日志显示，`clipboard_sync` 同时管理：

- 另一台 Windows PC（PC↔PC，`p2p=1`）；
- 手机设备（`device_type=1`），且日志中可见多台已信任的小米手机曾出现在 `clipboard_sync` 设备列表中。

因此关闭 Oink 剪贴板后，可以由小米电脑管家统一承担两台 Windows + 手机之间的剪贴板同步。小米对自身写入带有 `mi_data` 标记，并记录 `HandleClipboardUpdated ignore midata datatype`，不会像 Oink 写入那样触发对端小米再次发布。

### 3. Claude Code / VS Code 终端的按键冲突

- Claude Code 进程运行在 VS Code 集成终端的 PowerShell 中。
- Windows 下 VS Code 会拦截 `Ctrl+V` 作为终端文本粘贴；Claude Code 2.1.353 提供 `chat:imagePaste` 动作，可通过 `/keybindings` 绑定（例如 `Alt+V`）。
- 用户实测：按 `Alt+V` 时先触发了小米电脑管家的剪贴板快捷键（打开/弹出小米剪贴板），而不是粘贴图片；在小米电脑管家设置里移除该快捷键后，`Alt+V` 可正常把图片粘贴进 Claude Code。

## 根因

### 已证实

1. Oink 与小米电脑管家同时在两台 Windows 之间同步剪贴板。
2. 截图后，Oink 写入对端剪贴板的图片被对端小米剪贴板捕获并回传，本机小米再调用 `SetCommonClipboardData` 覆盖本机剪贴板（剪贴板序列号 729→739），Oink 随之重复采集。
3. 小米剪贴板界面的“两张”来自本机 `LOCAL_DATA` 与对端 `REMOTE_DATA` 两份同内容条目。
4. 覆盖后的剪贴板是延迟加载的远端 DataObject；粘贴时触发跨机下载并记录 `sync failed`，是粘贴失败的直接影响因素。
5. `Alt+V` 被小米电脑管家剪贴板快捷键占用，移除后 Claude Code 图片粘贴恢复。

### 推断 / 边界

- 不同小米电脑管家版本和不同设备的跨端剪贴板同时在线数量上限未做产品文档层面核实；四台设备同时在线时建议做一次端到端实测。
- Oink 的文件拖拽与剪贴板同步是不同功能；关闭剪贴板后建议单独验证拖拽。

## 处理方案

### 1. 只保留一套剪贴板同步（推荐）

保留小米电脑管家负责两台 Windows + 多台手机的剪贴板，关闭 Oink 的剪贴板同步：

1. **两台 Windows 都要手动关闭 Oink 的剪贴板同步**（文本和图片都关）。
   - Oink 配置保存在各机 `%LOCALAPPDATA%\Oink\` 下，没有云端账号配置同步，不能只关一台。
   - 键鼠共享不受影响；若文件拖拽是独立开关，可保留并验证。
2. 保持两台 Windows 上的小米电脑管家跨端剪贴板开启。
3. 重启/重新连接后做验证：截图 → 等待约 1 秒 → 粘贴；确认小米剪贴板只出现一张。

> 如果反过来保留 Oink 的 PC↔PC 剪贴板同步，则需在两台 Windows 上关闭小米剪贴板同步；这意味着手机端剪贴板同步也会一并失去。

### 2. 处理 Claude Code 的图片粘贴快捷键

1. 在 Claude Code 中使用 `/keybindings` 将 `chat:imagePaste` 绑定到合适按键（如 `Alt+V`），避免与 VS Code 的 `Ctrl+V` 冲突。
2. 在小米电脑管家设置中移除/改写占用 `Alt+V` 的剪贴板快捷键。
3. 或使用独立 Windows Terminal 测试 Claude Code 的图片粘贴。

## 验证结果

| 验证项 | 结果 |
| --- | --- |
| 两台 Windows 关闭 Oink 剪贴板同步 | 用户已操作 |
| 小米剪贴板不再出现两张 | 用户确认恢复正常 |
| 移除小米 `Alt+V` 快捷键后，Claude Code 中 `Alt+V` 粘贴截图 | 用户确认成功 |
| 两台手机 + 两台 Windows 同时在线剪贴板同步 | 建议后续按需实测 |
| Oink 键鼠共享、文件拖拽不受影响 | 建议按需验证 |

## 回退方式

- 如需恢复 Oink 剪贴板同步：在两台 Windows 重新开启 Oink 剪贴板相关开关，并同时在两台 Windows 关闭小米电脑管家剪贴板同步，避免再次重叠。
- 小米电脑管家快捷键可在原设置页重新添加；恢复后会再次与 `Alt+V` 冲突。
- 本次诊断只读取了进程、服务和日志，未修改注册表、系统设置或应用配置。

## 经验

1. **剪贴板同步只保留一个所有者。** 两个跨端剪贴板产品同时运行时，不只是功能重复，还会互相触发回环并覆盖剪贴板。
2. **检查对端，而不只是本机。** Oink 写入剪贴板不带小米的 `mi_data` 标记，会被对端小米误判为本地新复制；只关一端可能仍有单向回写，两端都要关。
3. **延迟剪贴板 DataObject 是隐蔽故障源。** 小米把远端内容写回本地后采用按需下载；本机任意程序读取 `CF_DIB` 都会触发网络请求，失败时表现为粘贴无内容。
4. **看剪贴板序列号判断回环。** 一次截图后 Windows 剪贴板序列号在 1 秒内连续跳变（729→739），是第三方回写的直接信号。
5. **终端快捷键冲突分两层。** 先解决 VS Code 对 `Ctrl+V` 的拦截，再解决系统级剪贴板软件对 `Alt+V` 的全局抢占。
6. **Oink 配置是本地的。** 多设备协同软件的新机部署或问题处理，要逐机检查设置，不能假设一端修改会同步。
