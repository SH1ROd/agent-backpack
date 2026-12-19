# MCP 路线操作手册（xiaohongshu-mcp v2.8.0 + login-fix3）

基线快照：`2026-12-08 Asia/Shanghai`，上游 `xpzouying/xiaohongshu-mcp@v2.8.0`（commit `795641f9ef051d8514b0ded54caf5a1658ce01b2`）叠加本地修复补丁 `assets/v2.8.0-login-fix3.patch`。

## 1. 适用场景与边界

- **适合**：固定结构的只读搜索与帖子详情拉取、无头后台运行、需要固定 JSON-RPC 接口复用、重启后复用本机 Cookie 会话。
- **不适合 / 已知缺口**：
  - 当前固定版 Go `Comment` 结构体未定义 `targetComment` 和评论 `pictures` 字段，因此输出中**不含精确回复目标和评论图片**；如需完整楼中楼指向或评论配图，改选 EgoLite 路线。
  - 默认无头静默运行；故障时**不得**自动切回有界面浏览器或操纵用户桌面。
  - 每次 `search_feeds` / `get_feed_detail` 内部会启动或操作浏览器并触发多页评论/资源请求，**一次工具调用 ≠ 一次网站 HTTP 请求**。

## 2. 启动或构建本机服务

以下均从本技能目录执行。默认运行目录 `%LOCALAPPDATA%/XhsResearch/mcp`，默认端口 `18061`（仅绑定 `127.0.0.1`）。

```powershell
# 情况 A：使用完整迁移 ZIP（内含已校验 Windows 程序）或运行目录已有程序
powershell.exe -NoProfile -File scripts/bootstrap-mcp.ps1

# 情况 B：指定自定义可写运行目录或端口
powershell.exe -NoProfile -File scripts/bootstrap-mcp.ps1 -RuntimeDirectory 'D:/Tools/XhsResearch/mcp' -Port 18061

# 情况 C：源码版需要从固定 commit + 补丁编译（需 Git、Go、网络）
powershell.exe -NoProfile -File scripts/bootstrap-mcp.ps1 -BuildFromSource

# 情况 D：指向已有已校验二进制文件
powershell.exe -NoProfile -File scripts/bootstrap-mcp.ps1 -BinaryPath 'C:/path/to/xiaohongshu-mcp-login-fix3.exe'

# 重启或停止（脚本会校验进程路径，不会误杀无关进程）
powershell.exe -NoProfile -File scripts/bootstrap-mcp.ps1 -Restart
powershell.exe -NoProfile -File scripts/bootstrap-mcp.ps1 -Stop
```

注意：
- 首次启动时，上游 v2.8.0 会自动下载约 140–190 MB 的配套浏览器到 `%LOCALAPPDATA%/xiaohongshu-mcp/browser/` 并校验 SHA256。如果 `/health` 暂未就绪，先查看运行目录最新 `*.stderr.log`，分段等待并告知用户进度，不要重复启动多个实例。
- 若运行目录存在 `access-hold.json` 且 `"active": true`，`bootstrap-mcp.ps1` 与 `scripts/xhs.py mcp` 会拒绝发出网站请求；先向用户说明原因，不得绕过。
- 用户指定路径被系统权限拒绝时，不要反复提权，直接与用户确认改用可写目录。

## 3. 登录与身份核对（两段验证经验）

```powershell
# 1. 健康检查
python scripts/xhs.py mcp health

# 2. 检查当前会话是否已登录（重启后通常可直接复用）
python scripts/xhs.py mcp login --expected-user-id '<用户授权账号ID>'

# 3. 未登录时获取二维码（无头，默认超时 120s；返回 qr.png 路径）
python scripts/xhs.py mcp qr --timeout 40
```

**必须遵守的登录经验（2026-12-08 实测血泪总结）**：

1. **区分“安全验证页”与“普通登录弹窗”**：
   - 未登录或风控校验时，小红书可能跳转到 `/website-login/captcha`（二维码位于 `.qrcode-container .qrcode-img`），而非普通弹窗（`.login-container .qrcode-img`）。
   - `login-fix3` 同时识别两类二维码，保留同一待扫码浏览器页面（10 分钟有效期），并在超时或异常时将 `url/html/png` 写入运行目录 `login-diagnostics/`。
2. **安全验证后可能回到游客首页**：
   - 用户扫完“安全验证”二维码后，页面可能只是回到未登录的游客首页（仍有 `button#login-btn`），并未真正建立账号会话。`login-fix3` 会在游客首页自动点击登录按钮再取真正的登录二维码，因此用户可能需要**先扫一次安全验证、再扫一次登录确认**。
3. **禁止靠表象宣称已登录**：
   - 不凭 URL 变化、二维码消失或手机端提示“已确认”就宣称登录成功。
   - 必须看到 `mcp login` 返回 `is_logged_in: true`、运行目录会话文件已保存，且 `user_id` 与用户授权的账号一致（可用 `--expected-user-id` 强校验）。
4. **二维码过期处理**：
   - 二维码有效期约 1 分钟；等待用户确认后再次调用 `mcp qr` 复用同一浏览器会话读取最新状态或新码，不要频繁重启服务销毁正在等待的会话。

## 4. 只读采集命令

### 4.1 主题搜索

```powershell
# 简单关键词
python scripts/xhs.py mcp search --keyword '示例主题'

# 含复杂筛选或避免 shell 中文转义问题时，使用 UTF-8 JSON 参数文件
python scripts/xhs.py mcp search --arguments-file './search-args.json'
```

### 4.2 帖子详情、评论与子回复

`note-id` 与 `xsec-token` **必须来自同一次已保存的搜索结果**（配对使用）：

```powershell
python scripts/xhs.py mcp detail `
  --note-id '<feed.id>' `
  --xsec-token '<feed.xsecToken>' `
  --limit 20 `
  --reply-limit 20

```

参数文件示例（`detail-args.json`，UTF-8）：

```json
{
  "feed_id": "<feed.id>",
  "xsec_token": "<feed.xsecToken>",
  "load_all_comments": true,
  "limit": 20,
  "click_more_replies": true,
  "reply_limit": 20,
  "scroll_speed": "slow"
}
```

### 4.3 审计与图片归档

每次 `mcp search` / `mcp detail` 成功时会自动写入原始响应与 `records.jsonl`。随后执行：

```powershell
python scripts/xhs.py audit "$env:LOCALAPPDATA/XhsResearch/runs/<批次目录>/records.jsonl"
python scripts/xhs.py media "$env:LOCALAPPDATA/XhsResearch/runs/<批次目录>/records.jsonl" --output "$env:LOCALAPPDATA/XhsResearch/runs/<批次目录>/media"
```

## 5. 节奏、风控与排障

- **无安全阈值保证**：低频（如串行单并发、调用后等待 180 秒、每批最多 3 帖、`scroll_speed: "slow"`）只是保守策略，不是平台允许额度。
- **遇限制立即停止**：出现 `300013`、账号违规/疑似自动化预警、持续验证码或明确访问限制时，立即停止该账号采集，向运行目录写入 `access-hold.json`（`{"active": true, "at": "...", "reason": "..."}`），保留现场证据并告知用户；不得自动切到 EgoLite、切换代理或换号绕过。
- **分层排障**：不要把本地 HTTP 500 或客户端超时直接判成封号。按顺序检查：① 服务进程与 `*.stderr.log` → ② `login-diagnostics/` 页面截图与 HTML → ③ 网络/代理（注意：客户端访问 loopback 时已禁用系统 HTTP 代理，但服务内浏览器访问小红书仍走系统/代理网络，Clash 全局绕境外曾导致国内页面超时）→ ④ 登录态是否过期。
- **跨电脑与全局 MCP 说明**：本技能通过 `scripts/xhs.py` 直接走真实 MCP JSON-RPC + 本地 REST 接口，不依赖也不修改宿主的全局 MCP 配置。如需在其他客户端注册全局 MCP，按对应客户端当前文档配置。
