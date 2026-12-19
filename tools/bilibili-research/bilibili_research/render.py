"""Triple-format archive renderers: AI-friendly Markdown, RichDoc-compatible MDX, and standalone offline HTML."""

from __future__ import annotations

import base64
import datetime
import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


def _esc_html(text: Any) -> str:
    return html.escape(str(text or ""), quote=True)


def _esc_mdx(text: Any) -> str:
    """Escape characters that MDX v3 parses as JSX expressions or tags."""
    s = str(text or "")
    s = s.replace("{", "\\{").replace("}", "\\}")
    s = s.replace("<", "&lt;").replace(">", "&gt;")
    return s


def _yaml_quote(text: Any) -> str:
    s = str(text or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()
    return f'"{s}"'


def _sanitize_doc_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw).strip("-")
    return cleaned or "bilibili-archive"


def _fmt_num(n: int) -> str:
    if n >= 10000:
        return f"{n / 10000:.1f}万"
    return str(n)


def render_context_markdown(video: Dict[str, Any]) -> str:
    """Render clean, high-signal Markdown optimized as AI Agent context."""
    stats = video.get("stats") or {}
    view = int(stats.get("view") or 0)
    fav = int(stats.get("favorite") or 0)
    fav_rate = f"{(fav / view * 100):.1f}%" if view > 0 else "N/A"

    lines: List[str] = [
        f"# {video.get('title', '')}",
        "",
        f"- **BVID**: `{video.get('bvid', '')}` | **链接**: {video.get('url', '')}",
        f"- **UP 主**: {video.get('author', '')} | **发布时间**: {video.get('pubdate_str', '')} | **时长**: {video.get('duration_str', '')}",
        f"- **数据**: 播放 {_fmt_num(view)} / 收藏 {_fmt_num(fav)} ({fav_rate}) / 点赞 {_fmt_num(int(stats.get('like') or 0))} / 评论 {stats.get('reply', 0)}",
    ]
    tags = video.get("tags") or []
    if tags:
        lines.append(f"- **标签**: {', '.join(tags)}")

    links = video.get("links") or []
    lines.append("")
    lines.append("## 提取的项目与外部链接")
    if links:
        for lk in links:
            lines.append(f"- [{lk.get('kind', 'web')}] {lk.get('url', '')} *(来源: {lk.get('source', '')})*")
    else:
        lines.append("- （未在简介或已抓取评论中检测到外部链接）")

    desc = (video.get("description") or "").strip()
    lines.append("")
    lines.append("## 视频简介")
    lines.append(desc if desc else "（无简介）")

    chapters = video.get("chapters") or []
    if chapters:
        lines.append("")
        lines.append("## 视频章节（进度条分段）")
        for ch in chapters:
            lines.append(f"- `[{ch.get('timestamp', '00:00')}]` {ch.get('title', '')}")

    comments = video.get("comments") or []
    lines.append("")
    lines.append(f"## 高价值评论（状态: {video.get('comments_status', 'unknown')}）")
    if comments:
        for c in comments:
            pin = "[置顶] " if c.get("is_pinned") else ""
            imgs = c.get("images") or []
            img_note = f" [附图×{len(imgs)}]" if imgs else ""
            lines.append(f"- {pin}**{c.get('author', '')}** (赞 {c.get('like', 0)}){img_note}: {c.get('content', '').replace(chr(10), ' ')}")
            for u in imgs:
                lines.append(f"  - 附图: {u}")
            for sr in (c.get("sub_replies") or []):
                s_imgs = sr.get("images") or []
                s_note = f" [附图×{len(s_imgs)}]" if s_imgs else ""
                lines.append(f"  - ↳ **{sr.get('author', '')}** (赞 {sr.get('like', 0)}){s_note}: {sr.get('content', '').replace(chr(10), ' ')}")
    else:
        lines.append("- （暂无评论数据）")

    danmaku = video.get("danmaku") or []
    if danmaku:
        lines.append("")
        lines.append(f"## 弹幕精选（状态: {video.get('danmaku_status', '')}）")
        for dm in danmaku:
            lines.append(f"- `[{dm.get('timestamp', '00:00')}]` {dm.get('text', '')}")

    transcript = video.get("transcript") or []
    lines.append("")
    lines.append(f"## 视频口播 / 字幕（来源: {video.get('transcript_source', 'none')}）")
    if transcript:
        for seg in transcript:
            lines.append(f"- `[{seg.get('timestamp', '00:00')}]` {seg.get('text', '')}")
    else:
        lines.append("- （未获取到字幕；如需本地转写可在提取时加 `--asr`）")

    return "\n".join(lines) + "\n"


def render_richdoc_mdx(video: Dict[str, Any], doc_id: Optional[str] = None) -> str:
    """Render MDX compatible with richdoc-agent's Astro Content Collections schema."""
    bvid = str(video.get("bvid") or "video")
    resolved_id = _sanitize_doc_id(doc_id or f"bili-{bvid}")
    today = datetime.date.today().isoformat()
    stats = video.get("stats") or {}
    view = int(stats.get("view") or 0)
    fav = int(stats.get("favorite") or 0)
    like = int(stats.get("like") or 0)
    reply = int(stats.get("reply") or 0)
    fav_rate = f"{(fav / view * 100):.1f}%" if view > 0 else "N/A"

    tags = ["B站归档"] + [str(t) for t in (video.get("tags") or [])[:6]]
    tags_yaml = ", ".join(_yaml_quote(t) for t in tags)

    metrics = [
        {"label": "播放量", "value": _fmt_num(view), "sub": f"时长 {video.get('duration_str', '')}", "tone": "blue"},
        {"label": "收藏 / 收藏率", "value": _fmt_num(fav), "sub": f"收藏率 {fav_rate}", "tone": "emerald"},
        {"label": "点赞 / 评论", "value": f"{_fmt_num(like)} / {reply}", "sub": f"发布 {video.get('pubdate_str', '')}", "tone": "amber"},
        {"label": "外链 / 字幕", "value": f"{len(video.get('links') or [])} 条外链", "sub": str(video.get("transcript_source", "none")), "tone": "violet"},
    ]

    lines: List[str] = [
        "---",
        f"docId: {resolved_id}",
        f"title: {_yaml_quote(video.get('title', bvid))}",
        f"subtitle: {_yaml_quote('B站视频归档 · UP主 ' + str(video.get('author', '')) + ' · ' + bvid)}",
        'category: "B站视频归档"',
        f"tags: [{tags_yaml}]",
        f'updatedAt: "{today}"',
        'version: "1.0"',
        f"summary: {_yaml_quote((video.get('description') or video.get('title') or '')[:140])}",
        "---",
        "",
        "import { MetricGrid, Callout } from '@widgets';",
        "",
        f"<MetricGrid items={{{json.dumps(metrics, ensure_ascii=False)}}} />",
        "",
        '<Callout type="info" title="视频来源与外链线索">',
        f"原视频地址：[{bvid}]({video.get('url', '')})（UP 主：{_esc_mdx(video.get('author', ''))}，发布于 {_esc_mdx(video.get('pubdate_str', ''))}）。",
        "</Callout>",
        "",
        "## 提取的项目与外部链接",
        "",
    ]

    links = video.get("links") or []
    if links:
        for lk in links:
            u = lk.get("url", "")
            lines.append(f"- **[{_esc_mdx(lk.get('kind', 'web'))}]** [{_esc_mdx(u)}]({u})（来源：{_esc_mdx(lk.get('source', ''))}）")
    else:
        lines.append("- 暂未在简介或已抓取评论中检测到 GitHub / Gitee / 项目链接。")

    lines.extend([
        "",
        "## 视频简介",
        "",
        _esc_mdx(video.get("description") or "（无简介）"),
    ])

    chapters = video.get("chapters") or []
    if chapters:
        lines.extend(["", "## 视频章节（进度条分段）", ""])
        for ch in chapters:
            sec = int(ch.get("start") or 0)
            lines.append(f"- [[{ch.get('timestamp', '00:00')}]]({video.get('url', '')}?t={sec}) {_esc_mdx(ch.get('title', ''))}")

    lines.extend([
        "",
        "## 高价值评论摘录",
        "",
    ])

    comments = video.get("comments") or []
    if comments:
        for c in comments[:60]:
            pin = "【置顶】" if c.get("is_pinned") else ""
            content = _esc_mdx(c.get("content", "")).replace("\n", " ")
            imgs = c.get("images") or []
            img_note = f"（含 {len(imgs)} 张附图）" if imgs else ""
            lines.append(f"- {pin}**{_esc_mdx(c.get('author', ''))}**（赞 {c.get('like', 0)}）{img_note}：{content}")
            for sr in (c.get("sub_replies") or []):
                scontent = _esc_mdx(sr.get("content", "")).replace("\n", " ")
                lines.append(f"  - ↳ **{_esc_mdx(sr.get('author', ''))}**（赞 {sr.get('like', 0)}）：{scontent}")
    else:
        lines.append(f"- 未获取到评论（状态：`{_esc_mdx(video.get('comments_status', ''))}`）。")

    danmaku = video.get("danmaku") or []
    if danmaku:
        lines.extend(["", f"## 弹幕精选（{len(danmaku)} 条）", ""])
        for dm in danmaku[:80]:
            sec = int(float(dm.get("seconds") or 0))
            lines.append(f"- [[{dm.get('timestamp', '00:00')}]]({video.get('url', '')}?t={sec}) {_esc_mdx(dm.get('text', ''))}")

    lines.extend([
        "",
        "## 口播 / 字幕全文",
        "",
    ])
    transcript = video.get("transcript") or []
    if transcript:
        for seg in transcript:
            sec = int(float(seg.get("start") or 0))
            ts = seg.get("timestamp", "00:00")
            jump = f"{video.get('url', '')}?t={sec}"
            lines.append(f"- [[{ts}]]({jump}) {_esc_mdx(seg.get('text', ''))}")
    else:
        lines.append(f"- 未获取到字幕（状态：`{_esc_mdx(video.get('transcript_source', ''))}`）。")

    return "\n".join(lines) + "\n"


def render_standalone_html(video: Dict[str, Any], assets_dir: Optional[Path] = None) -> str:
    """Render a self-contained, offline-openable single-file rich HTML archive."""
    bvid = str(video.get("bvid") or "")
    url = str(video.get("url") or "")
    stats = video.get("stats") or {}
    view = int(stats.get("view") or 0)
    fav = int(stats.get("favorite") or 0)
    like = int(stats.get("like") or 0)
    reply = int(stats.get("reply") or 0)
    fav_rate = f"{(fav / view * 100):.1f}%" if view > 0 else "N/A"

    # External links cards
    links = video.get("links") or []
    if links:
        link_cards = "\n".join(
            f'<a class="link-card kind-{_esc_html(lk.get("kind", "web"))}" href="{_esc_html(lk.get("url", ""))}" target="_blank" rel="noopener noreferrer">'
            f'<span class="badge">{_esc_html(lk.get("kind", "web")).upper()}</span>'
            f'<span class="link-url">{_esc_html(lk.get("url", ""))}</span>'
            f'<span class="link-src">来源: {_esc_html(lk.get("source", ""))}</span>'
            f'</a>'
            for lk in links
        )
    else:
        link_cards = '<p class="muted">未在简介或已抓取评论中检测到外部链接。</p>'

    # Keyframes (inline base64 if present on disk)
    kf_html = ""
    keyframes = video.get("keyframes") or []
    if keyframes and assets_dir is not None:
        items = []
        for kf in keyframes:
            img_path = assets_dir / str(kf.get("path") or "")
            if img_path.is_file():
                b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
                sec = int(kf.get("seconds") or 0)
                items.append(
                    f'<figure class="kf-item">'
                    f'<img src="data:image/jpeg;base64,{b64}" alt="keyframe {_esc_html(kf.get("timestamp"))}" loading="lazy" />'
                    f'<figcaption><a href="{_esc_html(url)}?t={sec}" target="_blank" rel="noopener noreferrer">{_esc_html(kf.get("timestamp"))}</a></figcaption>'
                    f'</figure>'
                )
        if items:
            kf_html = f'<section class="card"><h2>关键帧预览</h2><div class="kf-grid">{"".join(items)}</div></section>'

    # Chapters (viewpoints)
    chapters = video.get("chapters") or []
    chapters_html = ""
    if chapters:
        ch_items = "".join(
            f'<li class="trans-row">'
            f'<a class="ts" href="{_esc_html(url)}?t={int(ch.get("start") or 0)}" target="_blank" rel="noopener noreferrer">{_esc_html(ch.get("timestamp", "00:00"))}</a>'
            f'<span>{_esc_html(ch.get("title", ""))}</span>'
            f'</li>'
            for ch in chapters
        )
        chapters_html = f'<section class="card"><h2>视频章节（进度条分段）</h2><ul class="clean">{ch_items}</ul></section>'

    # Comments (with nested sub-replies + attached images)
    comments = video.get("comments") or []
    if comments:
        packed_comments = []
        for c in comments:
            imgs = c.get("images") or []
            img_html = ""
            if imgs:
                img_links = " ".join(
                    f'<a class="img-pill" href="{_esc_html(u)}" target="_blank" rel="noopener noreferrer">查看评论附图 {idx} ↗</a>'
                    for idx, u in enumerate(imgs, 1)
                )
                img_html = f'<div class="img-row">{img_links}</div>'
            subs = c.get("sub_replies") or []
            sub_html = ""
            if subs:
                sub_lis = "".join(
                    f'<li class="sub-item"><strong>{_esc_html(sr.get("author", ""))}</strong> '
                    f'<span class="muted">赞 {int(sr.get("like") or 0)}</span>：{_esc_html(sr.get("content", ""))}</li>'
                    for sr in subs
                )
                sub_html = f'<ul class="sub-list">{sub_lis}</ul>'
            packed_comments.append(
                f'<li class="searchable-item">'
                f'<div class="meta-row">'
                f'{"<span class=\"pin\">置顶</span>" if c.get("is_pinned") else ""}'
                f'<strong>{_esc_html(c.get("author", ""))}</strong>'
                f'<span class="muted">赞 {int(c.get("like") or 0)}</span>'
                f'</div>'
                f'<p>{_esc_html(c.get("content", ""))}</p>'
                f'{img_html}'
                f'{sub_html}'
                f'</li>'
            )
        comment_items = "\n".join(packed_comments)
    else:
        comment_items = f'<li class="muted">未获取到评论（状态: {_esc_html(video.get("comments_status", ""))}）</li>'

    # Danmaku
    danmaku = video.get("danmaku") or []
    danmaku_html = ""
    if danmaku:
        dm_items = "\n".join(
            f'<li class="searchable-item trans-row">'
            f'<a class="ts" href="{_esc_html(url)}?t={int(float(dm.get("seconds") or 0))}" target="_blank" rel="noopener noreferrer">{_esc_html(dm.get("timestamp", "00:00"))}</a>'
            f'<span>{_esc_html(dm.get("text", ""))}</span>'
            f'</li>'
            for dm in danmaku
        )
        danmaku_html = f'<section class="card"><h2>弹幕精选（{_esc_html(video.get("danmaku_status", ""))}）</h2><ul class="clean">{dm_items}</ul></section>'

    # Transcript
    transcript = video.get("transcript") or []
    if transcript:
        trans_items = "\n".join(
            f'<li class="searchable-item trans-row">'
            f'<a class="ts" href="{_esc_html(url)}?t={int(float(seg.get("start") or 0))}" target="_blank" rel="noopener noreferrer">{_esc_html(seg.get("timestamp", "00:00"))}</a>'
            f'<span>{_esc_html(seg.get("text", ""))}</span>'
            f'</li>'
            for seg in transcript
        )
    else:
        trans_items = f'<li class="muted">未获取到字幕（状态: {_esc_html(video.get("transcript_source", ""))}）</li>'

    tags_html = "".join(f'<span class="tag">{_esc_html(t)}</span>' for t in (video.get("tags") or []))

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_esc_html(video.get("title", bvid))} - B站归档</title>
<style>
  :root {{
    --bg: #f8fafc; --card: #ffffff; --text: #0f172a; --muted: #64748b;
    --border: #e2e8f0; --accent: #2563eb; --accent-soft: #eff6ff; --good: #059669;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--text); line-height: 1.65; }}
  .wrap {{ max-width: 980px; margin: 0 auto; padding: 28px 20px 64px; }}
  header {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 24px; margin-bottom: 18px; }}
  h1 {{ margin: 0 0 8px; font-size: 1.45rem; line-height: 1.35; }}
  h2 {{ margin: 0 0 14px; font-size: 1.08rem; border-left: 4px solid var(--accent); padding-left: 10px; }}
  .sub {{ color: var(--muted); font-size: 0.92rem; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }}
  .sub a {{ color: var(--accent); text-decoration: none; font-weight: 600; }}
  .tags {{ margin-top: 12px; display: flex; flex-wrap: wrap; gap: 6px; }}
  .tag {{ background: #f1f5f9; color: #334155; font-size: 0.78rem; padding: 2px 9px; border-radius: 999px; }}
  .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin-bottom: 18px; }}
  .metric {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }}
  .metric .k {{ font-size: 0.8rem; color: var(--muted); }}
  .metric .v {{ font-size: 1.3rem; font-weight: 700; margin-top: 2px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-bottom: 18px; }}
  .link-card {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 10px 12px; border: 1px solid var(--border); border-radius: 10px; margin-bottom: 8px; text-decoration: none; color: var(--text); background: #fcfcfd; }}
  .link-card:hover {{ border-color: var(--accent); background: var(--accent-soft); }}
  .badge {{ font-size: 0.72rem; font-weight: 700; padding: 2px 7px; border-radius: 6px; background: #e2e8f0; color: #1e293b; }}
  .kind-github .badge {{ background: #111827; color: #fff; }}
  .kind-gitee .badge {{ background: #b91c1c; color: #fff; }}
  .link-url {{ font-family: ui-monospace, Consolas, monospace; font-size: 0.86rem; word-break: break-all; color: var(--accent); }}
  .link-src {{ margin-left: auto; font-size: 0.78rem; color: var(--muted); }}
  .desc {{ white-space: pre-wrap; margin: 0; font-size: 0.94rem; }}
  .search-box {{ width: 100%; padding: 9px 12px; border: 1px solid var(--border); border-radius: 9px; margin-bottom: 12px; font-size: 0.92rem; }}
  ul.clean {{ list-style: none; padding: 0; margin: 0; }}
  ul.clean li {{ padding: 8px 0; border-bottom: 1px solid #f1f5f9; }}
  ul.clean li:last-child {{ border-bottom: none; }}
  .meta-row {{ display: flex; gap: 8px; align-items: center; font-size: 0.86rem; margin-bottom: 4px; }}
  .pin {{ background: #fef3c7; color: #92400e; font-size: 0.72rem; font-weight: 700; padding: 1px 6px; border-radius: 5px; }}
  .sub-list {{ list-style: none; margin: 6px 0 2px 14px; padding: 8px 12px; border-left: 3px solid #cbd5e1; background: #f8fafc; border-radius: 0 8px 8px 0; }}
  .sub-item {{ font-size: 0.86rem; padding: 3px 0; border-bottom: none !important; }}
  .img-row {{ margin: 4px 0 6px; display: flex; flex-wrap: wrap; gap: 6px; }}
  .img-pill {{ font-size: 0.78rem; padding: 2px 8px; border-radius: 6px; background: #eff6ff; color: #1d4ed8; text-decoration: none; border: 1px solid #bfdbfe; }}
  .trans-row {{ display: flex; gap: 10px; align-items: baseline; font-size: 0.92rem; }}
  .ts {{ font-family: ui-monospace, Consolas, monospace; font-size: 0.82rem; color: var(--accent); text-decoration: none; min-width: 54px; }}
  .kf-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
  .kf-item {{ margin: 0; border: 1px solid var(--border); border-radius: 10px; overflow: hidden; background: #0f172a; }}
  .kf-item img {{ width: 100%; display: block; }}
  .kf-item figcaption {{ padding: 6px 10px; background: #fff; font-size: 0.82rem; }}
  .muted {{ color: var(--muted); font-size: 0.88rem; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>{_esc_html(video.get("title", bvid))}</h1>
    <div class="sub">
      <span>UP 主：<strong>{_esc_html(video.get("author", ""))}</strong></span>
      <span>发布：{_esc_html(video.get("pubdate_str", ""))}</span>
      <span>时长：{_esc_html(video.get("duration_str", ""))}</span>
      <a href="{_esc_html(url)}" target="_blank" rel="noopener noreferrer">在 B 站打开 ({_esc_html(bvid)}) ↗</a>
    </div>
    <div class="tags">{tags_html}</div>
  </header>

  <section class="metrics">
    <div class="metric"><div class="k">播放量</div><div class="v">{_fmt_num(view)}</div></div>
    <div class="metric"><div class="k">收藏量 / 收藏率</div><div class="v">{_fmt_num(fav)} <span class="muted">({fav_rate})</span></div></div>
    <div class="metric"><div class="k">点赞 / 评论</div><div class="v">{_fmt_num(like)} / {reply}</div></div>
    <div class="metric"><div class="k">提取外链</div><div class="v">{len(links)}</div></div>
  </section>

  <section class="card">
    <h2>提取的项目与外部链接</h2>
    {link_cards}
  </section>

  <section class="card">
    <h2>视频简介</h2>
    <p class="desc">{_esc_html(video.get("description") or "（无简介）")}</p>
  </section>

  {chapters_html}

  {kf_html}

  <section class="card">
    <h2>高价值评论（{_esc_html(video.get("comments_status", ""))}）</h2>
    <ul class="clean" id="comment-list">{comment_items}</ul>
  </section>

  {danmaku_html}

  <section class="card">
    <h2>口播 / 字幕（{_esc_html(video.get("transcript_source", ""))}）</h2>
    <input class="search-box" type="search" id="filter-input" placeholder="输入关键词实时筛选字幕与评论..." />
    <ul class="clean" id="transcript-list">{trans_items}</ul>
  </section>
</div>
<script>
(function() {{
  var input = document.getElementById('filter-input');
  if (!input) return;
  input.addEventListener('input', function() {{
    var q = input.value.trim().toLowerCase();
    var items = document.querySelectorAll('.searchable-item');
    for (var i = 0; i < items.length; i++) {{
      var txt = items[i].textContent.toLowerCase();
      items[i].style.display = (!q || txt.indexOf(q) !== -1) ? '' : 'none';
    }}
  }});
}})();
</script>
</body>
</html>
"""


def write_video_archive(
    video: Dict[str, Any],
    out_dir: Path,
    doc_id: Optional[str] = None,
) -> Dict[str, str]:
    """Write all 4 archive artifacts (JSON, AI Markdown, RichDoc MDX, standalone HTML)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "archive.json"
    md_path = out_dir / "context.md"
    mdx_path = out_dir / "report.mdx"
    html_path = out_dir / "report.html"

    json_path.write_text(json.dumps(video, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_context_markdown(video), encoding="utf-8")
    mdx_path.write_text(render_richdoc_mdx(video, doc_id=doc_id), encoding="utf-8")
    html_path.write_text(render_standalone_html(video, assets_dir=out_dir), encoding="utf-8")

    return {
        "json": str(json_path),
        "markdown": str(md_path),
        "mdx": str(mdx_path),
        "html": str(html_path),
    }


def write_topic_digest(
    topic_title: str,
    videos: Sequence[Dict[str, Any]],
    out_dir: Path,
    search_meta: Optional[Dict[str, Any]] = None,
    doc_id: Optional[str] = None,
) -> Dict[str, str]:
    """Aggregate multiple archived videos into a topic-level Markdown, RichDoc MDX, and offline HTML digest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    resolved_id = _sanitize_doc_id(doc_id or f"bili-topic-{today}")

    # Collect unique repo/external links across all videos
    repo_links: List[Dict[str, str]] = []
    seen_urls = set()
    for v in videos:
        for lk in (v.get("links") or []):
            u = str(lk.get("url") or "")
            if u.lower() not in seen_urls:
                seen_urls.add(u.lower())
                repo_links.append({
                    "url": u,
                    "kind": str(lk.get("kind") or "web"),
                    "from_bvid": str(v.get("bvid") or ""),
                    "from_title": str(v.get("title") or ""),
                })

    # 1. Markdown digest
    md_lines = [f"# {topic_title}", "", f"- 归档时间：{today}", f"- 收录视频：{len(videos)} 个", f"- 提取外部项目链接：{len(repo_links)} 条", ""]
    if repo_links:
        md_lines.append("## 汇总提取的项目链接")
        for rl in repo_links:
            md_lines.append(f"- [{rl['kind']}] {rl['url']} *(来自 {rl['from_bvid']} — {rl['from_title']})*")
        md_lines.append("")
    md_lines.append("## 视频明细")
    for idx, v in enumerate(videos, 1):
        st = v.get("stats") or {}
        md_lines.append(
            f"{idx}. **{v.get('title', '')}** (`{v.get('bvid', '')}`, UP: {v.get('author', '')}, "
            f"发布: {v.get('pubdate_str', '')}, 播放: {_fmt_num(int(st.get('view') or 0))}, 收藏: {_fmt_num(int(st.get('favorite') or 0))})"
        )
        if v.get("description"):
            md_lines.append(f"   - 简介：{str(v.get('description')).replace(chr(10), ' ')[:200]}")

    md_path = out_dir / "collection.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # 2. RichDoc MDX digest
    metrics = [
        {"label": "收录视频", "value": str(len(videos)), "sub": f"生成于 {today}", "tone": "blue"},
        {"label": "提取外链", "value": str(len(repo_links)), "sub": "含 GitHub / Gitee / 官网", "tone": "emerald"},
        {"label": "开源仓库链接", "value": str(sum(1 for r in repo_links if r["kind"] in ("github", "gitee"))), "sub": "自动从简介与评论提取", "tone": "amber"},
    ]
    mdx_lines = [
        "---",
        f"docId: {resolved_id}",
        f"title: {_yaml_quote(topic_title)}",
        f"subtitle: {_yaml_quote('B站专题检索与视频归档汇总 · ' + today)}",
        'category: "B站专题调研"',
        'tags: ["B站调研", "开源项目发现", "专题归档"]',
        f'updatedAt: "{today}"',
        'version: "1.0"',
        f"summary: {_yaml_quote(f'共归档 {len(videos)} 个视频，提取 {len(repo_links)} 条外部链接。')}",
        "---",
        "",
        "import { MetricGrid } from '@widgets';",
        "",
        f"<MetricGrid columns={{3}} items={{{json.dumps(metrics, ensure_ascii=False)}}} />",
        "",
        "## 提取的项目链接汇总",
        "",
    ]
    if repo_links:
        for rl in repo_links:
            mdx_lines.append(f"- **[{_esc_mdx(rl['kind'])}]** [{_esc_mdx(rl['url'])}]({rl['url']})（来源：`{rl['from_bvid']}` {_esc_mdx(rl['from_title'])}）")
    else:
        mdx_lines.append("- 暂未提取到外部项目链接。")
    mdx_lines.extend(["", "## 收录视频列表", ""])
    for idx, v in enumerate(videos, 1):
        st = v.get("stats") or {}
        mdx_lines.append(
            f"{idx}. [{_esc_mdx(v.get('title', ''))}]({v.get('url', '')}) — UP：{_esc_mdx(v.get('author', ''))}，"
            f"发布：{_esc_mdx(v.get('pubdate_str', ''))}，播放 {_fmt_num(int(st.get('view') or 0))} / 收藏 {_fmt_num(int(st.get('favorite') or 0))}"
        )

    mdx_path = out_dir / "collection.mdx"
    mdx_path.write_text("\n".join(mdx_lines) + "\n", encoding="utf-8")

    # 3. Standalone offline HTML digest
    rows_html = []
    for v in videos:
        st = v.get("stats") or {}
        vlinks = " ".join(
            f'<a class="pill" href="{_esc_html(lk.get("url", ""))}" target="_blank" rel="noopener noreferrer">{_esc_html(lk.get("kind", "web"))}</a>'
            for lk in (v.get("links") or [])[:4]
        )
        rows_html.append(
            f'<div class="vid-card">'
            f'<div class="vid-head"><a href="{_esc_html(v.get("url", ""))}" target="_blank" rel="noopener noreferrer">{_esc_html(v.get("title", ""))}</a></div>'
            f'<div class="vid-meta">UP: {_esc_html(v.get("author", ""))} · {_esc_html(v.get("pubdate_str", ""))} · 播放 {_fmt_num(int(st.get("view") or 0))} · 收藏 {_fmt_num(int(st.get("favorite") or 0))} · <code>{_esc_html(v.get("bvid", ""))}</code></div>'
            f'<p class="vid-desc">{_esc_html(str(v.get("description") or "")[:240])}</p>'
            f'<div class="vid-links">{vlinks}</div>'
            f'</div>'
        )
    repo_html = "".join(
        f'<li><span class="pill">{_esc_html(r["kind"])}</span> <a href="{_esc_html(r["url"])}" target="_blank" rel="noopener noreferrer">{_esc_html(r["url"])}</a> <span class="muted">({_esc_html(r["from_bvid"])})</span></li>'
        for r in repo_links
    ) or '<li class="muted">暂无外部链接</li>'

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_esc_html(topic_title)}</title>
<style>
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; background: #f8fafc; color: #0f172a; line-height: 1.6; }}
  .wrap {{ max-width: 1020px; margin: 0 auto; padding: 28px 20px 60px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px 22px; margin-bottom: 18px; }}
  h1 {{ margin: 0 0 8px; font-size: 1.5rem; }}
  h2 {{ margin: 0 0 12px; font-size: 1.1rem; border-left: 4px solid #2563eb; padding-left: 10px; }}
  .vid-card {{ border-bottom: 1px solid #f1f5f9; padding: 12px 0; }}
  .vid-card:last-child {{ border-bottom: none; }}
  .vid-head a {{ color: #0f172a; font-weight: 700; text-decoration: none; font-size: 1.02rem; }}
  .vid-head a:hover {{ color: #2563eb; }}
  .vid-meta {{ color: #64748b; font-size: 0.84rem; margin: 4px 0; }}
  .vid-desc {{ margin: 6px 0; font-size: 0.9rem; color: #334155; }}
  .pill {{ display: inline-block; font-size: 0.75rem; padding: 2px 8px; border-radius: 999px; background: #eff6ff; color: #1d4ed8; text-decoration: none; margin-right: 6px; }}
  .muted {{ color: #64748b; font-size: 0.85rem; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1>{_esc_html(topic_title)}</h1>
    <div class="muted">归档日期：{today} · 收录视频：{len(videos)} · 提取外链：{len(repo_links)}</div>
  </div>
  <div class="card">
    <h2>提取的开源项目与外部链接</h2>
    <ul>{repo_html}</ul>
  </div>
  <div class="card">
    <h2>收录视频明细</h2>
    {"".join(rows_html)}
  </div>
</div>
</body>
</html>
"""
    html_path = out_dir / "collection.html"
    html_path.write_text(html_doc, encoding="utf-8")

    return {
        "markdown": str(md_path),
        "mdx": str(mdx_path),
        "html": str(html_path),
    }
