# EgoLite 路线操作手册（ego-browser）

基线快照：`2026-12-08 Asia/Shanghai`，实测版本 `ego lite 0.6.4.31` / `ego-browser usage guide v2.2.1 (windows)`。如新电脑安装了更新版本，**务必先完整读取当前机器 `ego-browser skill` 输出直到 `end of guide`**，以当前版本 API 为准。

## 1. 适用场景与边界

- **适合**：需要完整语境研究（保留楼中楼精确回复指向 `targetComment.id` 与评论图片 `pictures`）、需要灵活观察页面状态/处理筛选与交互、适配好后单轮执行速度较快（2026-12-08 第二轮配对基准 8.83 秒）。
- **代价与边界**：
  - 需要安装 EgoLite 桌面浏览器并由用户完成系统权限确认与首次隐私/体验引导。
  - 页面布局变更或浮层遮挡（如底部 `.interactions.engage-bar` 挡住 `.show-more` 按钮）时，需先留证再调整脚本。
  - **Cookie 隔离**：EgoLite 明确拒绝 `Network.getCookies`（`Reading cookies is not allowed`），**禁止尝试绕过或导出 Cookie 给 MCP**；两条路线各自独立登录。

## 2. 首次安装与环境自检

1. 官方入口：<https://lite.ego.app/>。
2. Windows 下无官方静默 shell 安装脚本；AI 可在授权后下载官方安装器并核对数字签名（发布者 `CITRO LABS PTE. LIMITED`），但 Windows UAC 权限提示与首次引导中的隐私/用户体验计划选项必须留给用户本人操作。
3. 用户完成引导并打开 EgoLite 后，在**新终端**验证 CLI：

```powershell
ego-browser nodejs -e "console.log('ego-browser ready')"
ego-browser skill
```

- 如果旧终端 `PATH` 未刷新，`scripts/run-ego.ps1` 会自动扫描 `C:\Program Files\Citro Labs\ego lite\Application\*\ego-browser.exe` 与 `%LOCALAPPDATA%\Citro Labs\ego lite\Application\*\ego-browser.exe`（按最新版本优先）。
- **PowerShell 调用铁律**：不要使用多行 `-e`、不要用双引号嵌套、不要用 `Get-Content | ego-browser nodejs`（PowerShell 5.1 会破坏中文并截断字符串）。永远写成 UTF-8 `.mjs` 文件后用单行调用：
  ```powershell
  ego-browser nodejs -e "await import('file:///C:/abs/path/to/entry.mjs')"
  ```
- **运行上下文铁律**：`ego-browser nodejs` 不继承当前 shell 的工作目录和环境变量（`process.env` 中不会有你临时设置的变量），脚本内所有文件读写必须使用**绝对路径**，所有参数必须写入脚本或绝对路径配置。

## 3. 使用内置便携脚本（推荐最短路径）

本技能自带 `scripts/run-ego.ps1` + `scripts/ego_collect.mjs`，已封装 2026-12-08 全部实测避坑逻辑（UTF-8 `.mjs` 包装、自动发现 `ego-browser.exe`、循环引用安全提取、等待 `firstRequestFinish` 支持零评论、`.interactions.engage-bar` 遮挡检测与居中滚动、失败现场留证、自动归一化）。

### 3.1 打开登录页并交还用户扫码

```powershell
# 1. 创建（或复用）一个 TaskSpace 打开小红书，并截图供确认
powershell.exe -NoProfile -File scripts/run-ego.ps1 -Action open-login -SpaceName 'xhs-research'

# 2. 需要用户扫码/短信/验证码时，务必先 handOff 再通知用户
powershell.exe -NoProfile -File scripts/run-ego.ps1 -Action handoff -SpaceId 1
```

- **单目标单 TaskSpace 原则**：整个任务复用同一个数字 `SpaceId`，等待用户登录或处理验证码期间**绝不关闭或另建新 TaskSpace**。
- 完成后让用户回复，再核对实际登录账号（不凭“已扫码”口头或页面关闭就假定登录了正确账号）：

```powershell
# 3. 核对当前登录的小红书号与昵称
powershell.exe -NoProfile -File scripts/run-ego.ps1 -Action check-identity -SpaceId 1 -ExpectedUserId '<小红书号或用户ID>'
```

### 3.2 搜索主题帖子

```powershell
powershell.exe -NoProfile -File scripts/run-ego.ps1 `
  -Action search `
  -SpaceId 1 `
  -Keyword '示例主题' `
  -MaxNotes 20

```

脚本会直接提取 `window.__INITIAL_STATE__.search.feeds`（兼容 `.value` / `._value`），先原样写入 `search.json`，再自动调用 `scripts/xhs.py normalize` 生成 `records.jsonl`。

### 3.3 拉取帖子正文、一级评论、子回复与图片

`NoteId` 与 `XsecToken` 必须来自同一次已保存的 `search.json`：

```powershell
powershell.exe -NoProfile -File scripts/run-ego.ps1 `
  -Action detail `
  -SpaceId 1 `
  -NoteId '<feed.id>' `
  -XsecToken '<feed.xsecToken>' `
  -MaxRoots 20 `
  -ReplyLimit 20

```

随后审计并下载正文与评论图片：

```powershell
python scripts/xhs.py audit "$env:LOCALAPPDATA/XhsResearch/runs/<批次目录>/records.jsonl"
python scripts/xhs.py media "$env:LOCALAPPDATA/XhsResearch/runs/<批次目录>/records.jsonl" --output "$env:LOCALAPPDATA/XhsResearch/runs/<批次目录>/media"
```

### 3.4 结束任务空间

```powershell
# 保留结果页 p1 供用户查看，或传 -KeepPages @() 全部关闭
powershell.exe -NoProfile -File scripts/run-ego.ps1 -Action finish -SpaceId 1 -KeepPages 'p1'
```

## 4. 关键避坑与现场排障（2026-12-08 实测封装）

1. **避免序列化整棵 `window.__INITIAL_STATE__.note`**：
   - Vue 响应式对象含循环引用，直接 `JSON.stringify(window.__INITIAL_STATE__.note)` 会报错。
   - 必须只导出当前帖子条目：`window.__INITIAL_STATE__.note.noteDetailMap[noteId]`。
2. **正文出现 ≠ 评论就绪，且零评论是合法状态**：
   - 必须等待 `entry.comments?.firstRequestFinish === true && entry.comments?.loading === false`（或已加载列表非空且非 loading），不能以 `comments.list.length >= 10` 作为通用等待条件，否则零评论或少评论帖子必然超时。
3. **底部浮层遮挡“展开回复”按钮**：
   - 2026-12-08 实测：小红书底部固定栏 `.interactions.engage-bar` 会挡住 `.show-more` 按钮导致点击失败。
   - `ego_collect.mjs` 在每次点击 `.show-more` 前用 `document.elementFromPoint(cx, cy)` 检测点击点是否被遮挡；若被遮挡则 `el.scrollIntoView({ block: 'center' })` 再正常点击。
4. **自定义探索与页面变化恢复**：
   - 若小红书改版导致内置脚本选择器失效，先阅读失败目录自动落盘的 `error.snapshot.txt`、`page.html` 与 `error.png`，定位真实 DOM 变化后再修复，禁止盲目重试循环。
   - 记住 `ego-browser` 不是完整 Playwright：不要臆造 `locator()` / `getByRole()` / `route()`；不支持的操作改用 `page.evaluate()` 或 `page.cdp()`。
   - 仅指针操作（`click` / `dblclick` / `hover` / `dragAndDrop` / `mouse.click` / `mouse.move` / `mouse.wheel`）支持 `label` 选项；`fill` / `press` / `waitForSelector` 等禁止传 `label`。
5. **只读与风控红线**：
   - 不发帖、不点赞、不收藏、不评论、不私信；遇到 `300013`、验证码频繁拦截或账号警告立即停止并交由用户处理，不自动切 MCP 或换号规避。
