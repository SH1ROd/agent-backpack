"""Command-line interface for Bilibili Research Toolkit."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import List, Optional

from .auth import DEFAULT_COOKIE_PATH, check_login_status, logout, run_qr_login
from .extract import extract_video
from .render import write_topic_digest, write_video_archive
from .search import multi_search
from .wbi import BilibiliClient


def _add_auth_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--cookies-file",
        default=None,
        help="Optional path to a local Netscape cookie file (auto-uses ~/.bilibili-research/cookies.txt if present).",
    )
    parser.add_argument(
        "--cookies-from-browser",
        default=None,
        help="Optional browser name for yt-dlp cookie export (e.g. firefox, edge, chrome).",
    )
    parser.add_argument(
        "--anonymous",
        action="store_true",
        help="Force anonymous mode even if a saved login cookie file exists.",
    )
    parser.add_argument(
        "--min-interval",
        type=float,
        default=1.2,
        help="Minimum seconds between HTTP requests (default: 1.2).",
    )


def _resolve_cookie_file(args: argparse.Namespace) -> Optional[str]:
    if getattr(args, "anonymous", False):
        return None
    if args.cookies_file:
        return args.cookies_file
    if not args.cookies_from_browser and DEFAULT_COOKIE_PATH.is_file():
        return str(DEFAULT_COOKIE_PATH)
    return None


def _make_client(args: argparse.Namespace) -> BilibiliClient:
    return BilibiliClient(
        cookies_file=_resolve_cookie_file(args),
        cookies_from_browser=None if getattr(args, "anonymous", False) else args.cookies_from_browser,
        min_interval=args.min_interval,
    )


def cmd_login(args: argparse.Namespace) -> int:
    res = run_qr_login(
        cookie_path=args.cookie_path,
        open_image=args.open_image,
        timeout_sec=args.timeout,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


def cmd_status(args: argparse.Namespace) -> int:
    res = check_login_status(cookie_path=args.cookie_path)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_logout(args: argparse.Namespace) -> int:
    res = logout(cookie_path=args.cookie_path)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_menu(args: argparse.Namespace) -> int:
    """Interactive terminal menu launched by bili-tool.bat (immune to cmd.exe UTF-8 parsing bugs)."""
    import os

    repo_root = Path(__file__).resolve().parents[3]
    default_out = repo_root / ".agent-backpack.local" / "bilibili-research"

    def _ask(prompt: str, default: str = "") -> str:
        try:
            val = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            return default
        return val if val else default

    def _maybe_open(path_str: str) -> None:
        if Path(path_str).is_file():
            ans = _ask(f"归档完成！是否立即用浏览器打开 {Path(path_str).name}？(Y/n): ", "y")
            if ans.lower() != "n" and hasattr(os, "startfile"):
                try:
                    os.startfile(path_str)  # type: ignore[attr-defined]
                except OSError:
                    pass

    while True:
        print("\n" + "=" * 60)
        print("  Bilibili Research Toolkit - 一键工具箱")
        print("=" * 60)
        print("  [1] 扫码登录 B 站（自动弹出二维码）")
        print("  [2] 查看当前登录状态")
        print("  [3] 退出登录（删除本地 Cookie）")
        print("  ----------------------------------------------------------")
        print("  [4] 搜索 B 站开源项目 / 视频（多策略扩展 + 新品加权）")
        print("  [5] 深度归档单个视频（JSON + MD + RichDoc MDX + 离线 HTML）")
        print("  [6] 一键批量搜索 + 归档前 N 个视频 + 生成专题汇总页")
        print("  ----------------------------------------------------------")
        print("  [0] 退出")
        print("=" * 60)
        choice = _ask("请输入编号并回车: ", "0")

        try:
            if choice == "0":
                return 0
            elif choice == "1":
                res = run_qr_login(open_image=True)
                print(json.dumps(res, ensure_ascii=False, indent=2))
            elif choice == "2":
                res = check_login_status()
                print(json.dumps(res, ensure_ascii=False, indent=2))
            elif choice == "3":
                res = logout()
                print(json.dumps(res, ensure_ascii=False, indent=2))
            elif choice == "4":
                kw = _ask("请输入搜索关键词（例如: 开源截屏工具）: ")
                if not kw:
                    continue
                syn = _ask("可选同义词（直接回车跳过）: ")
                argv = ["search", kw, "--preset", "opensource", "--orders", "totalrank,pubdate", "--top", "25"]
                if syn:
                    argv.extend(["-s", syn])
                main(argv)
            elif choice == "5":
                target = _ask("请输入 BV 号或 B 站视频链接: ")
                if not target:
                    continue
                cmode = _ask("评论拉取深度 [1=仅首页 / 2=前3页+楼中楼 / 3=全量评论+楼中楼] (默认2): ", "2")
                dm = _ask("是否拉取弹幕？(Y/n): ", "y").lower() != "n"
                asr = _ask("无字幕时是否启用本地 ASR 语音转写？(y/N): ", "n").lower() == "y"
                kf = _ask("是否截取画面变化关键帧？(y/N): ", "n").lower() == "y"
                ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
                out_dir = default_out / f"video-{ts}"
                argv = ["archive", target, "-o", str(out_dir)]
                if cmode == "2":
                    argv.extend(["--max-comments", "60", "--comment-pages", "3", "--include-subreplies", "--max-subreplies", "5"])
                elif cmode == "3":
                    argv.extend(["--max-comments", "0", "--comment-pages", "0", "--include-subreplies", "--max-subreplies", "0"])
                if dm:
                    argv.append("--danmaku")
                if asr:
                    argv.extend(["--asr", "--asr-model", "small"])
                if kf:
                    argv.extend(["--keyframes", "--keyframe-mode", "scene", "--max-frames", "8"])
                main(argv)
                _maybe_open(str(out_dir / "report.html"))
            elif choice == "6":
                kw = _ask("请输入专题搜索关键词: ")
                if not kw:
                    continue
                syn = _ask("可选同义词（直接回车跳过）: ")
                topn = _ask("归档前几个视频（默认 6）: ", "6")
                ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
                out_dir = default_out / f"topic-{ts}"
                argv = ["batch", kw, "--archive-top", topn, "-o", str(out_dir)]
                if syn:
                    argv.extend(["-s", syn])
                main(argv)
                _maybe_open(str(out_dir / "collection.html"))
            else:
                print("无效选项，请输入 0-6。")
        except Exception as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
        _ask("\n按回车返回主菜单...")


def cmd_search(args: argparse.Namespace) -> int:
    client = _make_client(args)
    orders = [o.strip() for o in args.orders.split(",") if o.strip()]
    result = multi_search(
        client=client,
        seed_queries=args.query,
        synonyms=args.synonym or [],
        preset=None if args.preset == "none" else args.preset,
        orders=orders,
        pages_per_query=args.pages,
        max_queries=args.max_queries,
        prefer_indie=not args.no_indie_boost,
        top_k=args.top,
    )
    result["auth_mode"] = client.auth_status.mode

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Expanded queries ({len(result['expanded_queries'])}): {', '.join(result['expanded_queries'])}")
        print(f"Unique videos: {result['total_unique']} | Returned: {result['returned']} | Errors: {len(result['errors'])}")
        print("-" * 88)
        for idx, hit in enumerate(result["results"], 1):
            pub = (
                datetime.datetime.fromtimestamp(hit["pubdate"]).strftime("%Y-%m-%d")
                if hit.get("pubdate")
                else "????-??-??"
            )
            print(
                f"{idx:2d}. [{hit['score']:5.2f}] {hit['bvid']} | {pub} | "
                f"play={hit['play']} fav={hit['favorites']} | {hit['title']}"
            )
            print(f"    UP: {hit['author']} | matched: {', '.join(hit['matched_queries'][:3])}")
    return 0


def cmd_archive(args: argparse.Namespace) -> int:
    client = _make_client(args)
    resolved_ck = _resolve_cookie_file(args)
    out_root = Path(args.out)
    video = extract_video(
        client=client,
        bvid_or_url=args.target,
        include_comments=not args.no_comments,
        max_comments=args.max_comments,
        comment_pages=args.comment_pages,
        include_subreplies=args.include_subreplies,
        max_subreplies=args.max_subreplies,
        include_danmaku=args.danmaku,
        max_danmaku=args.max_danmaku,
        enable_asr=args.asr,
        asr_model=args.asr_model,
        asr_url=args.asr_url,
        extract_keyframes=args.keyframes,
        max_frames=args.max_frames,
        keyframe_mode=args.keyframe_mode,
        assets_dir=out_root,
        cookies_file=resolved_ck,
        cookies_from_browser=None if args.anonymous else args.cookies_from_browser,
    )
    paths = write_video_archive(video, out_dir=out_root, doc_id=args.doc_id)
    summary = {
        "auth_mode": client.auth_status.mode,
        "bvid": video["bvid"],
        "title": video["title"],
        "chapters_found": len(video["chapters"]),
        "links_found": len(video["links"]),
        "comments_found": len(video["comments"]),
        "comments_status": video["comments_status"],
        "danmaku_found": len(video["danmaku"]),
        "transcript_segments": len(video["transcript"]),
        "transcript_source": video["transcript_source"],
        "keyframes_found": len(video["keyframes"]),
        "keyframes_status": video["keyframes_status"],
        "outputs": paths,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    client = _make_client(args)
    resolved_ck = _resolve_cookie_file(args)
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)

    orders = [o.strip() for o in args.orders.split(",") if o.strip()]
    search_res = multi_search(
        client=client,
        seed_queries=args.query,
        synonyms=args.synonym or [],
        preset=None if args.preset == "none" else args.preset,
        orders=orders,
        pages_per_query=args.pages,
        max_queries=args.max_queries,
        prefer_indie=not args.no_indie_boost,
        top_k=args.top,
    )
    (out_root / "search_results.json").write_text(
        json.dumps(search_res, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    archived_videos = []
    for hit in search_res["results"][: args.archive_top]:
        bvid = hit["bvid"]
        vdir = out_root / "videos" / bvid
        try:
            video = extract_video(
                client=client,
                bvid_or_url=bvid,
                include_comments=not args.no_comments,
                max_comments=args.max_comments,
                comment_pages=args.comment_pages,
                include_subreplies=args.include_subreplies,
                max_subreplies=args.max_subreplies,
                include_danmaku=args.danmaku,
                max_danmaku=args.max_danmaku,
                enable_asr=args.asr,
                asr_model=args.asr_model,
                asr_url=args.asr_url,
                extract_keyframes=args.keyframes,
                max_frames=args.max_frames,
                keyframe_mode=args.keyframe_mode,
                assets_dir=vdir,
                cookies_file=resolved_ck,
                cookies_from_browser=None if args.anonymous else args.cookies_from_browser,
            )
            write_video_archive(video, out_dir=vdir)
            archived_videos.append(video)
        except Exception as exc:
            print(f"[WARN] Failed to archive {bvid}: {exc}", file=sys.stderr)

    digest_paths = write_topic_digest(
        topic_title=args.title or ("B站检索专题：" + " / ".join(args.query)),
        videos=archived_videos,
        out_dir=out_root,
        search_meta=search_res,
        doc_id=args.doc_id,
    )
    print(json.dumps({
        "unique_hits": search_res["total_unique"],
        "archived_count": len(archived_videos),
        "digest": digest_paths,
    }, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bilibili-research",
        description="Bilibili open-source project discovery, video extraction, and rich local archiving.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # login / status / logout
    p_login = sub.add_parser("login", help="Official Bilibili Web QR code login (saves cookies outside git).")
    p_login.add_argument("--open-image", action="store_true", help="Also open a temporary local QR PNG image.")
    p_login.add_argument("--cookie-path", default=None, help="Custom cookie file path (default: ~/.bilibili-research/cookies.txt).")
    p_login.add_argument("--timeout", type=int, default=180, help="QR scan timeout in seconds (default: 180).")
    p_login.set_defaults(func=cmd_login)

    p_status = sub.add_parser("status", help="Check saved Bilibili login status without printing secrets.")
    p_status.add_argument("--cookie-path", default=None)
    p_status.set_defaults(func=cmd_status)

    p_logout = sub.add_parser("logout", help="Delete saved local Bilibili cookie file.")
    p_logout.add_argument("--cookie-path", default=None)
    p_logout.set_defaults(func=cmd_logout)

    p_menu = sub.add_parser("menu", help="Launch interactive terminal menu.")
    p_menu.set_defaults(func=cmd_menu)

    # search
    p_search = sub.add_parser("search", help="Multi-query semantic/synonym search with open-source/indie ranking.")
    p_search.add_argument("query", nargs="+", help="Seed search query(ies).")
    p_search.add_argument("-s", "--synonym", action="append", help="Additional synonym or related query phrase.")
    p_search.add_argument("--preset", choices=["opensource", "indie", "review", "news", "none"], default="opensource")
    p_search.add_argument("--orders", default="totalrank,pubdate", help="Comma-separated sort orders (totalrank,pubdate,click,stow).")
    p_search.add_argument("--pages", type=int, default=1, help="Pages per query/order (default: 1).")
    p_search.add_argument("--max-queries", type=int, default=10, help="Max expanded queries (default: 10).")
    p_search.add_argument("--top", type=int, default=30, help="Max results to return (default: 30).")
    p_search.add_argument("--no-indie-boost", action="store_true", help="Disable indie/low-view sweet-spot weighting.")
    p_search.add_argument("--out", default=None, help="Save full JSON results to this file.")
    p_search.add_argument("--json", action="store_true", help="Print full JSON to stdout.")
    _add_auth_args(p_search)
    p_search.set_defaults(func=cmd_search)

    # archive (single video)
    p_arc = sub.add_parser("archive", help="Extract and archive a single Bilibili video to JSON + Markdown + RichDoc MDX + offline HTML.")
    p_arc.add_argument("target", help="BVID (e.g. BV1xx...) or Bilibili video URL.")
    p_arc.add_argument("-o", "--out", required=True, help="Output directory (should be outside public git tree).")
    p_arc.add_argument("--doc-id", default=None, help="Optional RichDoc docId override.")
    p_arc.add_argument("--no-comments", action="store_true")
    p_arc.add_argument("--max-comments", type=int, default=20, help="Max main comments (0 = all up to safety cap).")
    p_arc.add_argument("--comment-pages", type=int, default=1, help="Comment pages to fetch via cursor.next (0 = all up to 50 pages).")
    p_arc.add_argument("--include-subreplies", action="store_true", help="Also fetch second-level replies (楼中楼).")
    p_arc.add_argument("--max-subreplies", type=int, default=5, help="Max sub-replies per main comment (0 = all up to 50).")
    p_arc.add_argument("--danmaku", action="store_true", help="Also fetch XML danmaku (弹幕).")
    p_arc.add_argument("--max-danmaku", type=int, default=150, help="Max danmaku items to keep (default: 150).")
    p_arc.add_argument("--asr", action="store_true", help="Fallback to yt-dlp + local ASR when online subtitles are absent.")
    p_arc.add_argument("--asr-model", default="small", help="faster-whisper model size (default: small).")
    p_arc.add_argument("--asr-url", default=None, help="Optional custom local HTTP ASR endpoint URL.")
    p_arc.add_argument("--keyframes", action="store_true", help="Extract keyframes via yt-dlp + ffmpeg.")
    p_arc.add_argument("--keyframe-mode", choices=["scene", "interval"], default="scene", help="Keyframe strategy (default: scene).")
    p_arc.add_argument("--max-frames", type=int, default=8)
    _add_auth_args(p_arc)
    p_arc.set_defaults(func=cmd_archive)

    # batch (search + archive top N + topic digest)
    p_batch = sub.add_parser("batch", help="Search, archive top-N videos, and generate a topic digest (MD + RichDoc MDX + HTML).")
    p_batch.add_argument("query", nargs="+", help="Seed search query(ies).")
    p_batch.add_argument("-s", "--synonym", action="append", help="Additional synonym or related query phrase.")
    p_batch.add_argument("-o", "--out", required=True, help="Output directory (should be outside public git tree).")
    p_batch.add_argument("--title", default=None, help="Topic digest title.")
    p_batch.add_argument("--doc-id", default=None, help="Optional RichDoc docId for collection.mdx.")
    p_batch.add_argument("--preset", choices=["opensource", "indie", "review", "news", "none"], default="opensource")
    p_batch.add_argument("--orders", default="totalrank,pubdate")
    p_batch.add_argument("--pages", type=int, default=1)
    p_batch.add_argument("--max-queries", type=int, default=8)
    p_batch.add_argument("--top", type=int, default=30)
    p_batch.add_argument("--archive-top", type=int, default=6, help="Number of top-ranked videos to deeply archive.")
    p_batch.add_argument("--no-indie-boost", action="store_true")
    p_batch.add_argument("--no-comments", action="store_true")
    p_batch.add_argument("--max-comments", type=int, default=15)
    p_batch.add_argument("--comment-pages", type=int, default=1)
    p_batch.add_argument("--include-subreplies", action="store_true")
    p_batch.add_argument("--max-subreplies", type=int, default=5)
    p_batch.add_argument("--danmaku", action="store_true")
    p_batch.add_argument("--max-danmaku", type=int, default=100)
    p_batch.add_argument("--asr", action="store_true")
    p_batch.add_argument("--asr-model", default="small")
    p_batch.add_argument("--asr-url", default=None)
    p_batch.add_argument("--keyframes", action="store_true")
    p_batch.add_argument("--keyframe-mode", choices=["scene", "interval"], default="scene")
    p_batch.add_argument("--max-frames", type=int, default=6)
    _add_auth_args(p_batch)
    p_batch.set_defaults(func=cmd_batch)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    # Ensure UTF-8 stdout on Windows PowerShell 5.1
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
