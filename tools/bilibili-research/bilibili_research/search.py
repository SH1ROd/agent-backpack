"""Multi-strategy Bilibili search with query expansion, deduplication, and open-source/indie ranking."""

from __future__ import annotations

import html
import math
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .wbi import BilibiliClient

TAG_RE = re.compile(r"<[^>]+>")

# Domain-agnostic modifier presets for discovering open-source projects, tools, and news.
PRESET_MODIFIERS: Dict[str, List[str]] = {
    "opensource": ["开源", "GitHub", "自研", "免费开源"],
    "indie": ["个人开发", "独立开发", "开源 工具", "自制 软件"],
    "review": ["对比", "测评", "替代", "推荐"],
    "news": ["发布", "更新", "教程", "新项目"],
}

# Built-in lightweight synonym clusters (generic tech categories; user can pass --synonyms too).
GENERIC_SYNONYM_GROUPS: List[Set[str]] = [
    {"截屏", "截图", "录屏", "贴图", "屏幕截图", "screenshot"},
    {"语音输入", "语音听写", "语音转文字", "口述输入", "离线语音", "语音输入法", "ASR", "dictation"},
    {"剪贴板", "剪切板", "粘贴板", "clipboard"},
    {"笔记", "知识库", "双链笔记", "富文本", "markdown"},
    {"开源", "GitHub", "Gitee", "免费开源", "open source"},
    {"离线", "本地部署", "本地运行", "纯本地", "offline"},
    {"桌面", "Windows", "Win11", "客户端", "桌面端"},
]

OPENSOURCE_SIGNALS = [
    ("github.com", 4.0),
    ("gitee.com", 3.5),
    ("github", 2.6),
    ("开源", 2.5),
    ("自研", 2.2),
    ("独立开发", 2.0),
    ("个人开发", 1.8),
    ("我做了一个", 2.2),
    ("我写了一个", 2.2),
    ("自己写", 1.8),
    ("自己做", 1.6),
    ("免费", 1.0),
    ("离线", 1.4),
    ("本地", 1.0),
    ("tauri", 1.8),
    ("rust", 1.2),
    ("electron", 1.0),
    ("python", 0.8),
    ("开源项目", 2.6),
    ("神器", 0.5),
]

NOISE_SIGNALS = [
    ("买课", -2.5),
    ("培训班", -2.5),
    ("接单", -2.0),
    ("代写", -2.5),
    ("毕业设计", -1.5),
    ("毕设", -1.5),
    ("闲鱼", -1.5),
]


def strip_html(text: str) -> str:
    if not text:
        return ""
    return html.unescape(TAG_RE.sub("", str(text))).strip()


def parse_duration_seconds(duration_str: str) -> int:
    """Parse Bilibili duration like '12:34' or '1:02:03' into seconds."""
    if not duration_str:
        return 0
    parts = [p.strip() for p in str(duration_str).split(":") if p.strip().isdigit()]
    if not parts:
        return 0
    total = 0
    for p in parts:
        total = total * 60 + int(p)
    return total


def expand_queries(
    seed_queries: Sequence[str],
    synonyms: Optional[Sequence[str]] = None,
    preset: Optional[str] = "opensource",
    max_queries: int = 12,
) -> List[str]:
    """Expand seed queries with synonyms, built-in semantic clusters, and discovery modifiers."""
    seeds = [q.strip() for q in seed_queries if q and q.strip()]
    if not seeds:
        return []

    expanded: List[str] = []
    seen: Set[str] = set()

    def _add(q: str) -> None:
        norm = re.sub(r"\s+", " ", q.strip())
        key = norm.lower()
        if norm and key not in seen and len(expanded) < max_queries:
            seen.add(key)
            expanded.append(norm)

    # 1. Original seeds first
    for s in seeds:
        _add(s)

    # 2. Explicit user synonyms
    for syn in (synonyms or []):
        if syn and syn.strip():
            _add(syn.strip())

    # 3. Preset modifiers combined with primary seed(s)
    modifiers = PRESET_MODIFIERS.get(preset or "", [])
    for mod in modifiers:
        for s in seeds[:2]:
            if mod.lower() not in s.lower():
                _add(f"{s} {mod}")

    # 4. Built-in semantic synonym substitutions on primary seed
    primary = seeds[0]
    for group in GENERIC_SYNONYM_GROUPS:
        matched_terms = [t for t in group if t.lower() in primary.lower()]
        if not matched_terms:
            continue
        matched = matched_terms[0]
        for alt in sorted(group):
            if alt.lower() == matched.lower():
                continue
            replaced = re.sub(re.escape(matched), alt, primary, flags=re.IGNORECASE)
            _add(replaced)
            if preset == "opensource" and "开源" not in replaced:
                _add(f"{replaced} 开源")

    return expanded


@dataclass
class SearchHit:
    bvid: str
    aid: int
    title: str
    author: str
    mid: int
    pubdate: int
    duration_sec: int
    play: int
    favorites: int
    review: int
    danmaku: int
    description: str
    tags: List[str] = field(default_factory=list)
    pic: str = ""
    url: str = ""
    matched_queries: List[str] = field(default_factory=list)
    matched_orders: List[str] = field(default_factory=list)
    score: float = 0.0
    score_breakdown: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def score_hit(
    hit: SearchHit,
    focus_terms: Sequence[str],
    prefer_indie: bool = True,
    now_ts: Optional[int] = None,
) -> Tuple[float, Dict[str, float]]:
    """Compute a transparent relevance + open-source + indie-discovery score."""
    now = int(time.time()) if now_ts is None else int(now_ts)
    haystack = " ".join([
        hit.title,
        hit.description,
        " ".join(hit.tags),
    ]).lower()

    # 1. Query recall coverage (multi-query match bonus)
    recall_score = min(4.0, 1.2 * len(hit.matched_queries) + 0.4 * len(hit.matched_orders))

    # 2. Focus term lexical match
    term_hits = 0.0
    for term in focus_terms:
        t = term.strip().lower()
        if not t:
            continue
        if t in hit.title.lower():
            term_hits += 1.6
        elif t in haystack:
            term_hits += 0.8
    term_score = min(6.0, term_hits)

    # 3. Open-source / indie builder signals
    os_score = 0.0
    for kw, weight in OPENSOURCE_SIGNALS:
        if kw in haystack:
            os_score += weight
    for kw, weight in NOISE_SIGNALS:
        if kw in haystack:
            os_score += weight
    os_score = max(-4.0, min(9.0, os_score))

    # 4. Freshness bonus (newer videos get higher score for discovering new projects)
    age_days = max(0.0, (now - hit.pubdate) / 86400.0) if hit.pubdate > 0 else 999.0
    if age_days <= 30:
        freshness_score = 3.0
    elif age_days <= 90:
        freshness_score = 2.4
    elif age_days <= 180:
        freshness_score = 1.8
    elif age_days <= 365:
        freshness_score = 1.2
    elif age_days <= 730:
        freshness_score = 0.6
    else:
        freshness_score = 0.1

    # 5. Engagement quality & indie sweet-spot
    play = max(1, hit.play)
    fav_ratio = hit.favorites / float(play)
    # High favorite-to-play ratio is a strong signal of practical utility tools!
    utility_score = min(4.0, fav_ratio * 45.0)

    indie_score = 0.0
    if prefer_indie:
        # Sweet spot: real engagement (200..80k plays) without letting generic 1M+ viral videos dominate
        if 150 <= play <= 80000:
            indie_score = 1.6
        elif 20 <= play < 150:
            indie_score = 1.0
        elif play > 300000:
            indie_score = -0.6
    else:
        indie_score = min(2.5, math.log10(play) * 0.4)

    total = round(recall_score + term_score + os_score + freshness_score + utility_score + indie_score, 3)
    breakdown = {
        "recall": round(recall_score, 2),
        "terms": round(term_score, 2),
        "opensource": round(os_score, 2),
        "freshness": round(freshness_score, 2),
        "utility_fav_ratio": round(utility_score, 2),
        "indie_balance": round(indie_score, 2),
    }
    return total, breakdown


def _search_single_query(
    client: BilibiliClient,
    keyword: str,
    order: str = "totalrank",
    page: int = 1,
    page_size: int = 20,
) -> List[Dict[str, Any]]:
    params = {
        "search_type": "video",
        "keyword": keyword,
        "order": order,
        "page": page,
        "page_size": page_size,
    }
    data = client.get_json(
        "https://api.bilibili.com/x/web-interface/wbi/search/type",
        params=params,
        use_wbi=True,
        referer="https://search.bilibili.com/",
    )
    code = data.get("code", -1)
    if code != 0:
        msg = data.get("message", "unknown error")
        raise RuntimeError(f"Bilibili search API returned code={code}: {msg}")
    data_obj = data.get("data") or {}
    if data_obj.get("v_voucher") and not data_obj.get("result"):
        raise RuntimeError(
            "Bilibili risk control triggered (v_voucher). "
            "Try increasing --min-interval or using --cookies-from-browser / --cookies-file."
        )
    result = data_obj.get("result") or []
    return result if isinstance(result, list) else []


def multi_search(
    client: BilibiliClient,
    seed_queries: Sequence[str],
    synonyms: Optional[Sequence[str]] = None,
    preset: Optional[str] = "opensource",
    orders: Sequence[str] = ("totalrank", "pubdate"),
    pages_per_query: int = 1,
    max_queries: int = 10,
    prefer_indie: bool = True,
    top_k: int = 40,
) -> Dict[str, Any]:
    """Run multi-query, multi-sort Bilibili video search, deduplicate, and rank."""
    queries = expand_queries(
        seed_queries=seed_queries,
        synonyms=synonyms,
        preset=preset,
        max_queries=max_queries,
    )
    hits_by_bvid: Dict[str, SearchHit] = {}
    errors: List[Dict[str, str]] = []

    # Extract focus tokens for scoring
    focus_terms: List[str] = []
    for q in list(seed_queries) + list(synonyms or []):
        for tok in re.split(r"[\s,，、/+]+", q.strip()):
            if len(tok) >= 2 and tok not in focus_terms:
                focus_terms.append(tok)

    for q in queries:
        for order in orders:
            for page in range(1, max(1, pages_per_query) + 1):
                try:
                    items = _search_single_query(client, q, order=order, page=page)
                except Exception as exc:
                    errors.append({"query": q, "order": order, "error": str(exc)})
                    continue

                for item in items:
                    bvid = str(item.get("bvid") or "").strip()
                    if not bvid:
                        continue
                    tags_raw = str(item.get("tag") or "")
                    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
                    pic = str(item.get("pic") or "")
                    if pic.startswith("//"):
                        pic = "https:" + pic

                    if bvid not in hits_by_bvid:
                        hits_by_bvid[bvid] = SearchHit(
                            bvid=bvid,
                            aid=int(item.get("aid") or 0),
                            title=strip_html(item.get("title") or ""),
                            author=str(item.get("author") or ""),
                            mid=int(item.get("mid") or 0),
                            pubdate=int(item.get("pubdate") or 0),
                            duration_sec=parse_duration_seconds(item.get("duration") or ""),
                            play=int(item.get("play") or 0),
                            favorites=int(item.get("favorites") or 0),
                            review=int(item.get("review") or 0),
                            danmaku=int(item.get("danmaku") or 0),
                            description=strip_html(item.get("description") or ""),
                            tags=tags,
                            pic=pic,
                            url=f"https://www.bilibili.com/video/{bvid}",
                        )
                    hit = hits_by_bvid[bvid]
                    if q not in hit.matched_queries:
                        hit.matched_queries.append(q)
                    if order not in hit.matched_orders:
                        hit.matched_orders.append(order)

    ranked: List[SearchHit] = []
    for hit in hits_by_bvid.values():
        score, breakdown = score_hit(hit, focus_terms=focus_terms, prefer_indie=prefer_indie)
        hit.score = score
        hit.score_breakdown = breakdown
        ranked.append(hit)

    ranked.sort(key=lambda h: (h.score, h.favorites, h.pubdate), reverse=True)
    if top_k > 0:
        ranked = ranked[:top_k]

    return {
        "seed_queries": list(seed_queries),
        "expanded_queries": queries,
        "orders": list(orders),
        "prefer_indie": prefer_indie,
        "total_unique": len(hits_by_bvid),
        "returned": len(ranked),
        "errors": errors,
        "results": [h.to_dict() for h in ranked],
    }
