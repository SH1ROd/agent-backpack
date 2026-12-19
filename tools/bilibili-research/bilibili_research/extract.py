"""Deep video extraction: metadata, links, chapters, danmaku, paginated comments + sub-replies + images, subtitles, local ASR & scene keyframes."""

from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .wbi import BilibiliClient

BVID_RE = re.compile(r"(BV[0-9A-Za-z]{10})")
URL_RE = re.compile(r"https?://[^\s<>\"'\]\)）}，。；！？]+", re.IGNORECASE)
GITHUB_BARE_RE = re.compile(r"(?:github\.com|gitee\.com)/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", re.IGNORECASE)
SHOWINFO_PTS_RE = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")


def parse_bvid(value: str) -> str:
    m = BVID_RE.search(value.strip())
    if not m:
        raise ValueError(f"Could not parse BV id from: {value}")
    return m.group(1)


def extract_links_from_text(text: str, source: str = "description") -> List[Dict[str, str]]:
    """Extract and classify external & meaningful Bilibili project/article URLs from text."""
    if not text:
        return []
    found: List[Dict[str, str]] = []
    seen = set()

    candidates: List[str] = []
    for match in URL_RE.findall(text):
        cleaned = match.rstrip(".,;:!?\"'）)】")
        candidates.append(cleaned)
    for match in GITHUB_BARE_RE.findall(text):
        cleaned = "https://" + match.rstrip(".,;:!?\"'）)】")
        candidates.append(cleaned)

    for url in candidates:
        low = url.lower()
        if "hdslb.com" in low:
            continue
        # Skip plain bilibili video/space/nav links, but KEEP toy/project/read/opus/b23.tv links
        if "bilibili.com" in low:
            if not any(seg in low for seg in ("/toy/", "/read/", "/opus/", "mall.bilibili.com")):
                continue
        if low in seen:
            continue
        seen.add(low)

        kind = "web"
        if "github.com/" in low:
            kind = "github"
        elif "gitee.com/" in low:
            kind = "gitee"
        elif "bilibili.com/toy/" in low:
            kind = "bili_project"
        elif "bilibili.com/read/" in low or "bilibili.com/opus/" in low:
            kind = "bili_article"
        elif "b23.tv/" in low:
            kind = "short_link"
        elif any(d in low for d in ("docs.", "readthedocs", "notion.", "yuque.", "feishu.")):
            kind = "docs"
        elif any(d in low for d in ("pan.baidu", "123pan", "quark.cn", "lanzou", "aliyundrive")):
            kind = "cloud_drive"
        found.append({"url": url, "kind": kind, "source": source})
    return found


def format_timestamp(seconds: float) -> str:
    sec = max(0, int(seconds))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _extract_comment_images(reply: Dict[str, Any]) -> List[str]:
    pics = (reply.get("content") or {}).get("pictures") or []
    urls: List[str] = []
    for p in pics:
        src = str((p or {}).get("img_src") or "").strip()
        if src:
            urls.append(src)
    return urls


def _fetch_subreplies(
    client: BilibiliClient,
    aid: int,
    root_rpid: int,
    max_subreplies: int = 5,
) -> List[Dict[str, Any]]:
    """Fetch second-level replies (楼中楼) for a root comment. max_subreplies=0 fetches up to 50."""
    subs: List[Dict[str, Any]] = []
    limit = 50 if max_subreplies == 0 else max_subreplies
    if limit < 0:
        return subs
    pn = 1
    try:
        while len(subs) < limit and pn <= 5:
            ps = min(20, limit - len(subs))
            data = client.get_json(
                "https://api.bilibili.com/x/v2/reply/reply",
                params={"type": 1, "oid": aid, "root": root_rpid, "pn": pn, "ps": ps},
                use_wbi=False,
                referer="https://www.bilibili.com/",
            )
            if data.get("code") != 0:
                break
            replies = (data.get("data") or {}).get("replies") or []
            if not replies:
                break
            for r in replies:
                if len(subs) >= limit:
                    break
                member = r.get("member") or {}
                content = (r.get("content") or {}).get("message") or ""
                subs.append({
                    "rpid": r.get("rpid"),
                    "author": member.get("uname") or "",
                    "like": int(r.get("like") or 0),
                    "ctime": int(r.get("ctime") or 0),
                    "content": content.strip(),
                    "images": _extract_comment_images(r),
                })
            if len(replies) < ps:
                break
            pn += 1
    except Exception:
        pass
    return subs


def _fetch_comments(
    client: BilibiliClient,
    aid: int,
    max_comments: int = 20,
    comment_pages: int = 1,
    include_subreplies: bool = False,
    max_subreplies: int = 5,
) -> Tuple[List[Dict[str, Any]], str]:
    """Fetch pinned & paginated top comments (comment_pages=0 / max_comments=0 pulls all up to safety cap)."""
    comments: List[Dict[str, Any]] = []
    seen_rpids = set()
    pages_fetched = 0
    cursor_next = 0
    max_pages = 50 if int(comment_pages) <= 0 else int(comment_pages)
    comment_cap = 2000 if int(max_comments) <= 0 else int(max_comments)
    status = "ok"

    def _pack(reply: Dict[str, Any], is_pinned: bool = False) -> Dict[str, Any]:
        member = reply.get("member") or {}
        content = (reply.get("content") or {}).get("message") or ""
        rcount = int(reply.get("rcount") or 0)
        inline_subs: List[Dict[str, Any]] = []
        for sr in (reply.get("replies") or []):
            sm = sr.get("member") or {}
            sc = (sr.get("content") or {}).get("message") or ""
            if sc.strip():
                inline_subs.append({
                    "rpid": sr.get("rpid"),
                    "author": sm.get("uname") or "",
                    "like": int(sr.get("like") or 0),
                    "ctime": int(sr.get("ctime") or 0),
                    "content": sc.strip(),
                    "images": _extract_comment_images(sr),
                })
        sub_cap = 50 if max_subreplies == 0 else max(0, max_subreplies)
        return {
            "rpid": reply.get("rpid"),
            "author": member.get("uname") or "",
            "like": int(reply.get("like") or 0),
            "ctime": int(reply.get("ctime") or 0),
            "rcount": rcount,
            "is_pinned": is_pinned,
            "content": content.strip(),
            "images": _extract_comment_images(reply),
            "sub_replies": inline_subs[:sub_cap] if sub_cap > 0 else [],
        }

    try:
        for page_idx in range(max_pages):
            if len(comments) >= comment_cap:
                break
            data = client.get_json(
                "https://api.bilibili.com/x/v2/reply/main",
                params={"type": 1, "oid": aid, "mode": 3, "next": cursor_next},
                use_wbi=False,
                referer="https://www.bilibili.com/",
            )
            if data.get("code") != 0 and page_idx == 0:
                data = client.get_json(
                    "https://api.bilibili.com/x/v2/reply",
                    params={"type": 1, "oid": aid, "sort": 2, "pn": 1, "ps": min(20, comment_cap)},
                    use_wbi=False,
                    referer="https://www.bilibili.com/",
                )
            if data.get("code") != 0:
                if page_idx == 0:
                    return [], f"restricted (code={data.get('code')}: {data.get('message', '')})"
                break

            pages_fetched += 1
            payload = data.get("data") or {}
            if page_idx == 0:
                top_block = payload.get("top") or {}
                upper_top = top_block.get("upper") or ((payload.get("top_replies") or [None])[0])
                if isinstance(upper_top, dict) and upper_top.get("rpid"):
                    packed = _pack(upper_top, is_pinned=True)
                    comments.append(packed)
                    seen_rpids.add(packed["rpid"])

            replies = payload.get("replies") or []
            if not replies:
                break
            for r in replies:
                if len(comments) >= comment_cap:
                    break
                rpid = r.get("rpid")
                if rpid in seen_rpids:
                    continue
                seen_rpids.add(rpid)
                comments.append(_pack(r, is_pinned=False))

            cursor = payload.get("cursor") or {}
            if cursor.get("is_end"):
                break
            next_val = cursor.get("next")
            if next_val is None or next_val == cursor_next:
                break
            cursor_next = int(next_val)

        if include_subreplies:
            for c in comments:
                if int(c.get("rcount") or 0) > len(c.get("sub_replies") or []) and c.get("rpid"):
                    fetched = _fetch_subreplies(client, aid, int(c["rpid"]), max_subreplies=max_subreplies)
                    if fetched:
                        c["sub_replies"] = fetched

        sub_total = sum(len(c.get("sub_replies") or []) for c in comments)
        img_total = sum(len(c.get("images") or []) for c in comments) + sum(
            len(sr.get("images") or []) for c in comments for sr in (c.get("sub_replies") or [])
        )
        status = f"ok (pages={pages_fetched}, main={len(comments)}, sub={sub_total}, images={img_total})"
    except Exception as exc:
        status = f"error ({exc})"
    return comments, status


def _fetch_player_subtitles_and_chapters(
    client: BilibiliClient,
    bvid: str,
    cid: int,
) -> Tuple[List[Dict[str, Any]], str, List[Dict[str, Any]]]:
    """Fetch CC/AI subtitles AND video progress-bar chapters (view_points) from player wbi v2."""
    chapters: List[Dict[str, Any]] = []
    try:
        data = client.get_json(
            "https://api.bilibili.com/x/player/wbi/v2",
            params={"bvid": bvid, "cid": cid},
            use_wbi=True,
            referer=f"https://www.bilibili.com/video/{bvid}",
        )
        if data.get("code") != 0:
            return [], f"unavailable (code={data.get('code')})", chapters

        pdata = data.get("data") or {}
        for vp in (pdata.get("view_points") or []):
            title = str(vp.get("content") or "").strip()
            start = int(vp.get("from") or 0)
            end = int(vp.get("to") or start)
            if title:
                chapters.append({
                    "title": title,
                    "start": start,
                    "end": end,
                    "timestamp": format_timestamp(start),
                })

        sub_block = pdata.get("subtitle") or {}
        sub_list = sub_block.get("subtitles") or []
        if not sub_list:
            note = "none" if client.auth_status.has_sessdata else "none_or_login_required"
            return [], note, chapters

        chosen = sub_list[0]
        for item in sub_list:
            lan = str(item.get("lan") or "").lower()
            if "zh" in lan:
                chosen = item
                break
        sub_url = str(chosen.get("subtitle_url") or "")
        if sub_url.startswith("//"):
            sub_url = "https:" + sub_url
        if not sub_url:
            return [], "empty_subtitle_url", chapters

        raw = client.get_raw(sub_url, referer=f"https://www.bilibili.com/video/{bvid}")
        sub_json = json.loads(raw.decode("utf-8"))
        segments: List[Dict[str, Any]] = []
        for seg in (sub_json.get("body") or []):
            text = str(seg.get("content") or "").strip()
            if not text:
                continue
            start = float(seg.get("from") or 0.0)
            end = float(seg.get("to") or start)
            segments.append({
                "start": round(start, 2),
                "end": round(end, 2),
                "timestamp": format_timestamp(start),
                "text": text,
            })
        return segments, f"bilibili_subtitle ({chosen.get('lan', 'unknown')})", chapters
    except Exception as exc:
        return [], f"error ({exc})", chapters


def parse_danmaku_xml(xml_bytes: bytes, max_danmaku: int = 150) -> List[Dict[str, Any]]:
    """Parse Bilibili XML danmaku payload into sorted, deduplicated timestamped items."""
    text = xml_bytes.decode("utf-8", errors="ignore")
    root = ET.fromstring(text)
    items: List[Dict[str, Any]] = []
    seen = set()
    for elem in root.findall("d"):
        content = (elem.text or "").strip()
        if not content:
            continue
        p_attr = (elem.attrib.get("p") or "").split(",")
        try:
            sec = float(p_attr[0]) if p_attr else 0.0
        except ValueError:
            sec = 0.0
        dedup_key = (int(sec // 3), content)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        items.append({
            "seconds": round(sec, 1),
            "timestamp": format_timestamp(sec),
            "text": content,
        })
    items.sort(key=lambda x: x["seconds"])
    if max_danmaku > 0 and len(items) > max_danmaku:
        # Evenly sample across the timeline so we preserve beginning, middle, and end
        step = len(items) / float(max_danmaku)
        items = [items[int(i * step)] for i in range(max_danmaku)]
    return items


def _fetch_danmaku(
    client: BilibiliClient,
    cid: int,
    max_danmaku: int = 150,
) -> Tuple[List[Dict[str, Any]], str]:
    """Fetch public XML danmaku for a video cid."""
    try:
        raw = client.get_raw(f"https://comment.bilibili.com/{cid}.xml", referer="https://www.bilibili.com/")
        # Bilibili comment.bilibili.com often returns raw deflate even without Content-Encoding: gzip
        if not raw.lstrip().startswith(b"<"):
            try:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            except zlib.error:
                raw = zlib.decompress(raw)
        items = parse_danmaku_xml(raw, max_danmaku=max_danmaku)
        return items, f"ok ({len(items)} items)"
    except Exception as exc:
        return [], f"error ({exc})"


def _transcribe_with_local_asr(
    bvid: str,
    asr_model: str = "small",
    asr_url: Optional[str] = None,
    cookies_file: Optional[str] = None,
    cookies_from_browser: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """Download audio via yt-dlp and transcribe via local faster-whisper or custom HTTP ASR."""
    yt_dlp = shutil.which("yt-dlp")
    if not yt_dlp:
        return [], "skipped (yt-dlp not found)"

    tmp_dir = tempfile.mkdtemp(prefix=f"bili_asr_{bvid}_")
    try:
        out_tpl = str(Path(tmp_dir) / "audio.%(ext)s")
        cmd = [
            yt_dlp,
            "-f", "bestaudio/best",
            "-x",
            "--audio-format", "wav",
            "--audio-quality", "0",
            "-o", out_tpl,
            f"https://www.bilibili.com/video/{bvid}",
        ]
        if cookies_file:
            cmd.extend(["--cookies", cookies_file])
        elif cookies_from_browser:
            cmd.extend(["--cookies-from-browser", cookies_from_browser])

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        wav_files = list(Path(tmp_dir).glob("*.wav"))
        if proc.returncode != 0 or not wav_files:
            return [], f"audio_download_failed (code={proc.returncode})"
        wav_path = wav_files[0]

        if asr_url:
            with open(wav_path, "rb") as fh:
                req = urllib.request.Request(
                    asr_url,
                    data=fh.read(),
                    headers={"Content-Type": "audio/wav"},
                    method="POST",
                )
            with urllib.request.urlopen(req, timeout=300) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            text = str(body.get("text") or "").strip()
            if text:
                return [{"start": 0.0, "end": 0.0, "timestamp": "00:00", "text": text}], "local_http_asr"
            return [], "local_http_asr_empty"

        try:
            from faster_whisper import WhisperModel  # type: ignore
        except ImportError:
            return [], "skipped (faster-whisper not installed)"

        def _run_whisper(device: str) -> Tuple[List[Dict[str, Any]], str]:
            model = WhisperModel(asr_model, device=device, compute_type="int8")
            raw_segments, info = model.transcribe(str(wav_path), vad_filter=True)
            segs: List[Dict[str, Any]] = []
            for seg in raw_segments:
                txt = seg.text.strip()
                if not txt:
                    continue
                segs.append({
                    "start": round(float(seg.start), 2),
                    "end": round(float(seg.end), 2),
                    "timestamp": format_timestamp(seg.start),
                    "text": txt,
                })
            lang = getattr(info, "language", "auto")
            return segs, f"faster_whisper ({asr_model}, device={device}, lang={lang})"

        try:
            return _run_whisper("auto")
        except Exception as auto_exc:
            if any(tok in str(auto_exc).lower() for tok in ("cublas", "cuda", "cudnn", "dll")):
                return _run_whisper("cpu")
            raise
    except Exception as exc:
        return [], f"asr_error ({exc})"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _extract_keyframes(
    bvid: str,
    out_dir: Path,
    max_frames: int = 8,
    duration_sec: int = 0,
    keyframe_mode: str = "scene",
    scene_threshold: float = 0.28,
    cookies_file: Optional[str] = None,
    cookies_from_browser: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """Download low-res video via yt-dlp and extract scene-change (or interval) keyframes via ffmpeg."""
    yt_dlp = shutil.which("yt-dlp")
    ffmpeg = shutil.which("ffmpeg")
    if not yt_dlp or not ffmpeg:
        return [], "skipped (yt-dlp or ffmpeg not found)"

    frames_dir = out_dir / "keyframes"
    frames_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix=f"bili_kf_{bvid}_")
    try:
        video_tpl = str(Path(tmp_dir) / "video.%(ext)s")
        cmd = [
            yt_dlp,
            "-f", "worstvideo[height>=360]/worst[ext=mp4]/worst",
            "-o", video_tpl,
            f"https://www.bilibili.com/video/{bvid}",
        ]
        if cookies_file:
            cmd.extend(["--cookies", cookies_file])
        elif cookies_from_browser:
            cmd.extend(["--cookies-from-browser", cookies_from_browser])

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        vid_files = [p for p in Path(tmp_dir).iterdir() if p.is_file()]
        if proc.returncode != 0 or not vid_files:
            return [], f"video_download_failed (code={proc.returncode})"
        vid_path = vid_files[0]

        count = max(1, min(16, max_frames))
        extracted: List[Dict[str, Any]] = []

        if keyframe_mode == "scene":
            scene_tmp = Path(tmp_dir) / "scenes"
            scene_tmp.mkdir(parents=True, exist_ok=True)
            vf = f"select='gt(scene,{scene_threshold})',scale=960:-1,showinfo"
            ff_cmd = [
                ffmpeg,
                "-y",
                "-i", str(vid_path),
                "-vf", vf,
                "-vsync", "vfr",
                "-q:v", "5",
                str(scene_tmp / "scene_%03d.jpg"),
            ]
            res = subprocess.run(ff_cmd, capture_output=True, text=True, timeout=180)
            pts_list = [float(m) for m in SHOWINFO_PTS_RE.findall(res.stderr or "")]
            scene_files = sorted(scene_tmp.glob("scene_*.jpg"))
            if len(scene_files) >= 2:
                # Subsample evenly if too many scene changes were detected
                indices = list(range(len(scene_files)))
                if len(indices) > count:
                    step = len(indices) / float(count)
                    indices = [int(i * step) for i in range(count)]
                for out_idx, src_idx in enumerate(indices, 1):
                    ts = int(pts_list[src_idx]) if src_idx < len(pts_list) else 0
                    dst = frames_dir / f"scene_{out_idx:02d}_{ts}s.jpg"
                    shutil.copy2(scene_files[src_idx], dst)
                    extracted.append({
                        "path": str(dst.relative_to(out_dir)).replace("\\", "/"),
                        "seconds": ts,
                        "timestamp": format_timestamp(ts),
                        "mode": "scene",
                    })
                return extracted, f"scene ({len(extracted)}/{len(scene_files)} detected)"

        # Fallback or explicit interval mode
        dur = max(10, duration_sec or 60)
        step = dur / float(count + 1)
        for idx in range(1, count + 1):
            ts = int(step * idx)
            out_img = frames_dir / f"frame_{idx:02d}_{ts}s.jpg"
            ff_cmd = [
                ffmpeg,
                "-y",
                "-ss", str(ts),
                "-i", str(vid_path),
                "-frames:v", "1",
                "-vf", "scale=960:-1",
                "-q:v", "5",
                str(out_img),
            ]
            subprocess.run(ff_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            if out_img.is_file() and out_img.stat().st_size > 0:
                extracted.append({
                    "path": str(out_img.relative_to(out_dir)).replace("\\", "/"),
                    "seconds": ts,
                    "timestamp": format_timestamp(ts),
                    "mode": "interval",
                })
        return extracted, f"interval ({len(extracted)} frames)"
    except Exception as exc:
        return [], f"keyframe_error ({exc})"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def extract_video(
    client: BilibiliClient,
    bvid_or_url: str,
    include_comments: bool = True,
    max_comments: int = 20,
    comment_pages: int = 1,
    include_subreplies: bool = False,
    max_subreplies: int = 5,
    include_danmaku: bool = False,
    max_danmaku: int = 150,
    enable_asr: bool = False,
    asr_model: str = "small",
    asr_url: Optional[str] = None,
    extract_keyframes: bool = False,
    max_frames: int = 8,
    keyframe_mode: str = "scene",
    assets_dir: Optional[Path] = None,
    cookies_file: Optional[str] = None,
    cookies_from_browser: Optional[str] = None,
) -> Dict[str, Any]:
    """Extract structured metadata, links, chapters, danmaku, comments, transcript, and optional keyframes."""
    bvid = parse_bvid(bvid_or_url)
    view_resp = client.get_json(
        "https://api.bilibili.com/x/web-interface/view",
        params={"bvid": bvid},
        use_wbi=False,
        referer=f"https://www.bilibili.com/video/{bvid}",
    )
    if view_resp.get("code") != 0:
        raise RuntimeError(f"Failed to fetch video view for {bvid}: code={view_resp.get('code')} {view_resp.get('message')}")

    v = view_resp.get("data") or {}
    aid = int(v.get("aid") or 0)
    cid = int(v.get("cid") or 0)
    stat = v.get("stat") or {}
    owner = v.get("owner") or {}
    pubdate = int(v.get("pubdate") or 0)
    pub_iso = (
        datetime.datetime.fromtimestamp(pubdate, tz=datetime.timezone(datetime.timedelta(hours=8)))
        .strftime("%Y-%m-%d %H:%M")
        if pubdate > 0
        else ""
    )

    tags: List[str] = []
    try:
        tag_resp = client.get_json(
            "https://api.bilibili.com/x/tag/archive/tags",
            params={"bvid": bvid},
            use_wbi=False,
            referer=f"https://www.bilibili.com/video/{bvid}",
        )
        if tag_resp.get("code") == 0:
            tags = [str(t.get("tag_name") or "").strip() for t in (tag_resp.get("data") or []) if t.get("tag_name")]
    except Exception:
        pass

    description = str(v.get("desc") or "").strip()
    links = extract_links_from_text(description, source="description")

    comments: List[Dict[str, Any]] = []
    comments_status = "skipped"
    if include_comments and aid > 0:
        comments, comments_status = _fetch_comments(
            client,
            aid,
            max_comments=max_comments,
            comment_pages=comment_pages,
            include_subreplies=include_subreplies,
            max_subreplies=max_subreplies,
        )
        seen_urls = {item["url"].lower() for item in links}
        for c in comments:
            src = "pinned_comment" if c.get("is_pinned") else "comment"
            for lk in extract_links_from_text(c.get("content", ""), source=src):
                if lk["url"].lower() not in seen_urls:
                    seen_urls.add(lk["url"].lower())
                    links.append(lk)
            for sr in (c.get("sub_replies") or []):
                for lk in extract_links_from_text(sr.get("content", ""), source="sub_reply"):
                    if lk["url"].lower() not in seen_urls:
                        seen_urls.add(lk["url"].lower())
                        links.append(lk)

    transcript: List[Dict[str, Any]] = []
    transcript_source = "no_cid"
    chapters: List[Dict[str, Any]] = []
    if cid > 0:
        transcript, transcript_source, chapters = _fetch_player_subtitles_and_chapters(client, bvid, cid)
    if not transcript and enable_asr:
        transcript, transcript_source = _transcribe_with_local_asr(
            bvid=bvid,
            asr_model=asr_model,
            asr_url=asr_url,
            cookies_file=cookies_file,
            cookies_from_browser=cookies_from_browser,
        )

    danmaku: List[Dict[str, Any]] = []
    danmaku_status = "skipped"
    if include_danmaku and cid > 0:
        danmaku, danmaku_status = _fetch_danmaku(client, cid, max_danmaku=max_danmaku)

    keyframes: List[Dict[str, Any]] = []
    keyframes_status = "skipped"
    if extract_keyframes and assets_dir is not None:
        keyframes, keyframes_status = _extract_keyframes(
            bvid=bvid,
            out_dir=assets_dir,
            max_frames=max_frames,
            duration_sec=int(v.get("duration") or 0),
            keyframe_mode=keyframe_mode,
            cookies_file=cookies_file,
            cookies_from_browser=cookies_from_browser,
        )

    pages = [
        {"page": p.get("page"), "part": p.get("part"), "duration": p.get("duration")}
        for p in (v.get("pages") or [])
    ]

    return {
        "schema_version": 2,
        "extracted_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "bvid": bvid,
        "aid": aid,
        "cid": cid,
        "url": f"https://www.bilibili.com/video/{bvid}",
        "title": str(v.get("title") or "").strip(),
        "author": str(owner.get("name") or "").strip(),
        "mid": int(owner.get("mid") or 0),
        "pubdate": pubdate,
        "pubdate_str": pub_iso,
        "duration_sec": int(v.get("duration") or 0),
        "duration_str": format_timestamp(int(v.get("duration") or 0)),
        "tname": str(v.get("tname") or ""),
        "pic": str(v.get("pic") or ""),
        "stats": {
            "view": int(stat.get("view") or 0),
            "like": int(stat.get("like") or 0),
            "coin": int(stat.get("coin") or 0),
            "favorite": int(stat.get("favorite") or 0),
            "share": int(stat.get("share") or 0),
            "reply": int(stat.get("reply") or 0),
            "danmaku": int(stat.get("danmaku") or 0),
        },
        "tags": tags,
        "description": description,
        "pages": pages,
        "chapters": chapters,
        "links": links,
        "comments_status": comments_status,
        "comments": comments,
        "danmaku_status": danmaku_status,
        "danmaku": danmaku,
        "transcript_source": transcript_source,
        "transcript": transcript,
        "keyframes_status": keyframes_status,
        "keyframes": keyframes,
    }
