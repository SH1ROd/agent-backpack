# 数据归档、溯源、完整性与验收规范

基线版本：`schema_version: "1.0"`（定义见 `assets/record.schema.json`），所有时间戳统一使用 `Asia/Shanghai`。

## 1. 批次目录与原始优先原则

每次采集（搜索、详情、登录检查、媒体下载）必须写入**独立批次目录**，严禁覆盖历史批次：

- 目录命名：`YYYY-MM-DD_HHMMSS_<微秒>-<action>`（或 `YYYY-MM-DD_HHMMSS-<action>`）。
- 本地时间格式：`YYYY-MM-DD HH:mm:ss`；原生响应中的毫秒时间戳保留在原始 JSON 中，不原地改写。
- 典型文件结构：
  - `request.json`：动作、参数、采集时间、端点或 SpaceId。
  - `response.http-body` / `initialize.http-body`（MCP）：原始 HTTP 响应字节（支持 JSON 与 SSE）。
  - `response.json`（MCP）或 `search.json` / `detail.json`（EgoLite）：原始结构化响应。
  - `records.jsonl`：每行一条符合 `assets/record.schema.json` 的 UTF-8 JSON 记录。
  - `summary.json` / `timing.json`：耗时、记录数、完整度标记与已知缺口。
  - `error.json`（及失败时的 `error.snapshot.txt`、`page.html`、`error.png`）：失败证据；失败批次不生成伪造记录。
  - `media/` + `media/manifest.json`：实际下载到本地的图片字节、SHA256 和解码校验结果。

## 2. 统一记录字段与双层溯源指针

每条记录包含 `assets/record.schema.json` 要求的 15 个必需字段：

| 字段 | 说明 |
|---|---|
| `schema_version` | 固定 `"1.0"` |
| `source` | 固定 `"xiaohongshu"` |
| `record_type` | `"post"` 或 `"comment"` |
| `record_id` | 真实帖子 ID 或评论 ID；缺失则报错，绝不编造 |
| `captured_at` | 本次快照采集时间（`YYYY-MM-DD HH:mm:ss`，Asia/Shanghai） |
| `title` / `content` | 正文或评论文本；未知为 `null`，不保留 `\ufffd` 乱码 |
| `url` | 帖子规范链接 `https://www.xiaohongshu.com/explore/<id>`；评论为 `null` |
| `author` | `{ "id": string\|null, "name": string\|null }`，未知留 `null` |
| `published_at` | 由原生毫秒时间戳换算至 Asia/Shanghai；未知留 `null` |
| `parent_record_id` | 帖子为 `null`；一级评论指向帖子 ID；子回复指向所属一级评论 ID（线程根） |
| `metrics` | 互动指标；评论含 `likeCount`、`subCommentCount`、`subCommentHasMore`、`hasMore` 及 `target_comment_id` |
| `media` | 原生图片元数据列表（正文 `imageList`、评论 `pictures` 或搜索 `cover`） |
| `completeness` | 明确标注 `search_summary` / `detail_with_partial_comments` / `partial` 等 |
| `provenance` | `raw_file`、`raw_sha256`、`content_pointer`、`json_pointer`、`original_capture_at` |

### 双层指针规则（MCP vs EgoLite）

- **MCP JSON-RPC 响应**：原始 `response.json` 是 JSON-RPC envelope，业务 JSON 作为字符串嵌在 `result.content[i].text` 中。因此：
  - `content_pointer` = `/result/content/0/text`（先定位并二次 `json.loads`）
  - `json_pointer` = 解码后业务对象内的 JSON Pointer（如 `/feeds/0`、`/data/note`、`/data/comments/list/0/subComments/1`）
- **EgoLite 原生导出**：`search.json` / `detail.json` 直接是业务 JSON：
  - `content_pointer` = `""`
  - `json_pointer` = `/feeds/0` 或 `/data/note` 或 `/data/comments/list/0`

### 线程根与精确回复目标分离

- `parent_record_id` 表示**所属一级评论（楼层根）**。
- `metrics.target_comment_id` 表示**这条子回复实际 @/回复的具体评论 ID**（来自原生 `targetComment.id`）。
- EgoLite 原生导出会保留 `target_comment_id` 与评论 `pictures`；当前固定 MCP 输出不含这两项，`target_comment_id` 必为 `null`。**严禁根据顺序猜测“这条回复是在回复谁”。**

## 3. 图片与多媒体规则

- 只保存图片 URL **不算**完成图片归档；需要用 `python scripts/xhs.py media <records.jsonl> --output <dir>` 下载到本地并写入 `manifest.json`（含 SHA256 与 Pillow 解码检查状态）。
- `xhs.py media` 仅允许 `xhscdn.com` 与 `xiaohongshu.com` 域名，防止 SSRF 或外链污染；优先选取 `urlDefault` 或 `infoList` 中 `WB_DFT` 原图而非缩略图 `urlPre`。
- 如帖子或评论图片中包含关键文字信息，先读图或 OCR，并在分析结论中关联本地原图文件。

## 4. 完整性审计与防误判规则

运行 `python scripts/xhs.py audit <records.jsonl>` 会校验：
1. 单快照内 `(source, record_type, record_id)` 无重复；
2. 必需字段齐全（若本机安装 `jsonschema` 则同步执行完整 Schema 校验）；
3. `provenance.raw_file` 的实时 SHA256 与 `raw_sha256` 一致；
4. 按 `content_pointer` + `json_pointer` 回溯到原始 JSON，节点 ID 与 `record_id` 一致；
5. 文本无 `\ufffd` 解码替换字符。

**即使上述审计通过，仍必须遵守以下边界**：
- 分页滚到底、`hasMore=false`、或唯一 ID 数刚好等于页面声明评论数，**都不能单独作为“全量无遗漏”证明**（平台可能折叠、限流、删除或限制未登录可见范围）。
- 只要 `hasMore=true`、存在超过 `reply_limit` 被跳过的长回复线程、或存在未展开的 `subCommentHasMore=true`，就必须标为 `partial` 并在报告中列出缺口清单。
- 跨批次去重以 `(source, record_type, record_id)` 为键，合并时兼顾时间与完整度，**不得用空的 `search_summary` 覆盖已取得的 `detail` 快照**，也不把历史快照独有评论直接判为“已删除”。

## 5. 面向研究的语境分析与交付清单

- 先广覆盖保留候选再筛选，不凭标题或关键词摘一句断章取义。
- 读完整对话上下文，明确区分：**原作者（OP）**、**普通评论者**、**亲历事实**、**他人转述**、**猜测/主观感受**、**问句**；排除“蹲/同问”、广告和借楼噪音。
- 外部帖子观点不自动升级为个人知识库中的已确认事实；若同步到项目知识库，须遵循项目的同步日志规范并同时引用原始文件与采集批次。

### 每次任务交付必含项

1. 研究主题、时间/地区范围与所选路线（MCP 或 EgoLite）；
2. 实际核对的登录账号身份（非猜测）；
3. 采集数量统计：搜索候选数、详情数、一级评论数、子回复数、已保存/校验图片数；
4. 活动耗时与（如有）故障诊断恢复耗时（不隐瞒首次失败）；
5. 原始文件、结构化 `records.jsonl`、审计结果与媒体 `manifest.json` 路径；
6. 显式缺口清单（`hasMore`、跳过的大线程、未采详情候选、缺图或缺失字段如 MCP 无评论图/`targetComment`）；
7. 运行态收尾状态（EgoLite TaskSpace 是否已 `finish` 及保留页；MCP 服务是保留运行还是已停止）。
