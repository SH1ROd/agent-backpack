# Bilibili Research Toolkit

面向开源项目发现、技术资讯检索与本地富文本归档的 B 站研究工具（Python 标准库核心，零强制第三方依赖）。

## 核心能力

1. **多策略语义/同义词扩展检索（`search`）**
   - 自动将核心关键词结合内置同义词簇与开源发现词（`开源`、`GitHub`、`自研`、`免费开源` 等）展开；
   - 支持合并多种排序通道（`totalrank` 综合、`pubdate` 最新发布、`click` 播放、`stow` 收藏）并按 `BV` 号自动去重；
   - 内置**开源项目与小众新品加权评分**：识别简介/标签中的 `github.com`、`gitee.com`、开源/自研信号与高收藏率，避免被纯营销号淹没。

2. **视频内容深度提取（`archive`）**
   - 提取视频元数据、标签、简介、分 P 信息，并自动扫描简介与评论中的 **GitHub / Gitee / 文档 / 官网链接**；
   - 提取置顶评论与高赞评论（匿名受限时自动降级提示）；
   - **三层口播提取**：优先抓 B 站在线字幕（CC / AI 字幕）→ 无字幕且加 `--asr` 时通过本机 `yt-dlp` + `faster-whisper`（或自定义本地 HTTP ASR 接口）转写 → 否则明确保留元数据与评论；
   - 可选加 `--keyframes` 通过 `yt-dlp` + `ffmpeg` 抽取关键帧截图用于界面可视化归档。

3. **三形态本地归档输出**
   - `archive.json`：完整结构化数据；
   - `context.md`：去噪后的高信息密度 Markdown，适合直接作为 AI Agent 上下文；
   - `report.mdx`：兼容 Astro + MDX 富文本工作区（如 RichDoc 类项目），自带 `MetricGrid`、`Callout` 组件与标准 frontmatter；
   - `report.html`：零依赖单文件离线 HTML（双击即可打开，支持评论/字幕实时检索、B 站时间戳一键跳转、内联关键帧）。

## 快速使用

> 输出目录建议放在 `.agent-backpack.local/` 或公开仓库目录之外，不要把个人调研产物提交到公开仓库。

### 0. Windows 一键双击脚本（免敲命令）

- 双击 [`bili-tool.bat`](bili-tool.bat)：打开交互式菜单（扫码登录 / 查状态 / 退出登录 / 搜开源项目 / 单视频归档 / 批量专题归档，归档完可直接一键打开离线 HTML）。
- 双击 [`bili-login.bat`](bili-login.bat)：直接弹出二维码一键扫码登录。

### 1. 多策略搜索开源项目（以截屏工具为例）

```powershell
python .\tools\bilibili-research\cli.py search "截屏工具" -s "开源截图软件" -s "贴图工具" --preset opensource --orders totalrank,pubdate --top 25
```

### 2. 归档单个视频（生成 JSON + Markdown + MDX + 离线 HTML）

```powershell
python .\tools\bilibili-research\cli.py archive BV1xxxxxxxxx -o .\.agent-backpack.local\bili-archive\BV1xxxxxxxxx
```

若视频无内置字幕，需本地语音转写并提取关键帧：

```powershell
python .\tools\bilibili-research\cli.py archive BV1xxxxxxxxx -o .\.agent-backpack.local\bili-archive\BV1xxxxxxxxx --asr --asr-model small --keyframes
```

### 3. 一键批量搜索 + 归档前 N 个视频 + 专题汇总

```powershell
python .\tools\bilibili-research\cli.py batch "开源截屏工具" -s "免费截图软件" --archive-top 6 -o .\.agent-backpack.local\bili-topic-screenshot
```

## 登录态与安全边界

- **默认匿名可用**：自动初始化匿名 `buvid3` 与 WBI 签名，可直接检索视频、拉取简介、标签和首页部分热评。
- **官方二维码扫码登录（推荐，解锁在线字幕与完整评论翻页）**：
  在你**自己的独立终端**运行：

  ```powershell
  # 终端直接显示二维码（加 --open-image 可同时弹出本地临时二维码图片）
  python .\tools\bilibili-research\cli.py login --open-image

  # 查看当前登录态（不打印任何 Cookie 值）
  python .\tools\bilibili-research\cli.py status

  # 退出并删除本地保存的 Cookie 文件
  python .\tools\bilibili-research\cli.py logout
  ```

  登录态默认保存在公开仓库之外的 `%USERPROFILE%\.bilibili-research\cookies.txt`，后续执行 `search` / `archive` / `batch` 时自动生效；如需临时强制匿名可加 `--anonymous`。
- **拉取多页评论与楼中楼二级回复**：

  ```powershell
  python .\tools\bilibili-research\cli.py archive BV1xxxxxxxxx -o .\.agent-backpack.local\bili-archive\BV1xxxxxxxxx --max-comments 80 --comment-pages 4 --include-subreplies --max-subreplies 5
  ```

- **绝不泄露凭据**：工具不会打印、记录或序列化 Cookie 值；请勿把 Cookie 文件或私人调研报告提交到公开仓库。

## 运行离线单元测试

```powershell
python -m unittest discover -s .\tools\bilibili-research\tests -v
```
