"""Offline unit tests for Bilibili Research Toolkit (no network or credentials required)."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
if str(TOOL_ROOT) not in sys.path:
    sys.path.insert(0, str(TOOL_ROOT))

from bilibili_research.auth import interpret_poll_code
from bilibili_research.extract import extract_links_from_text, format_timestamp, parse_bvid, parse_danmaku_xml
from bilibili_research.render import (
    render_context_markdown,
    render_richdoc_mdx,
    render_standalone_html,
    write_topic_digest,
    write_video_archive,
)
from bilibili_research.search import SearchHit, expand_queries, parse_duration_seconds, score_hit
from bilibili_research.wbi import extract_wbi_key_from_url, get_mixin_key, sign_wbi_params


class TestWbiSigning(unittest.TestCase):
    def test_extract_key_and_sign_deterministic(self) -> None:
        img_key = extract_wbi_key_from_url("https://i0.hdslb.com/bfs/wbi/7cd084941338484aae1ad9425b84077c.png")
        sub_key = extract_wbi_key_from_url("https://i0.hdslb.com/bfs/wbi/4932caff0ff746eab6f01bf08b70ac45.png")
        self.assertEqual(img_key, "7cd084941338484aae1ad9425b84077c")
        self.assertEqual(sub_key, "4932caff0ff746eab6f01bf08b70ac45")
        self.assertEqual(len(get_mixin_key(img_key + sub_key)), 32)

        signed = sign_wbi_params({"keyword": "开源!工具*", "page": 1}, img_key, sub_key, wts=1700000000)
        self.assertEqual(signed["keyword"], "开源工具")
        self.assertEqual(signed["wts"], "1700000000")
        self.assertRegex(signed["w_rid"], r"^[0-9a-f]{32}$")


class TestSearchExpansionAndScoring(unittest.TestCase):
    def test_expand_queries_includes_synonyms_and_modifiers(self) -> None:
        queries = expand_queries(["截屏工具"], synonyms=["开源贴图"], preset="opensource", max_queries=10)
        self.assertIn("截屏工具", queries)
        self.assertIn("开源贴图", queries)
        self.assertTrue(any("GitHub" in q or "开源" in q for q in queries))
        self.assertTrue(any("截图" in q for q in queries))
        self.assertLessEqual(len(queries), 10)

    def test_parse_duration(self) -> None:
        self.assertEqual(parse_duration_seconds("05:12"), 312)
        self.assertEqual(parse_duration_seconds("1:02:03"), 3723)
        self.assertEqual(parse_duration_seconds(""), 0)

    def test_score_prefers_opensource_indie_over_noisy_spam(self) -> None:
        now = 1797000000
        indie_hit = SearchHit(
            bvid="BV1indie00001",
            aid=1,
            title="我用Rust写了一个免费开源的离线截屏工具，已上传GitHub",
            author="indie_dev",
            mid=10,
            pubdate=now - 86400 * 10,
            duration_sec=240,
            play=4200,
            favorites=450,
            review=60,
            danmaku=20,
            description="开源地址 https://github.com/example/snaptool",
            tags=["开源", "截屏", "GitHub"],
            matched_queries=["截屏工具 开源", "截图工具 GitHub"],
            matched_orders=["totalrank", "pubdate"],
        )
        spam_hit = SearchHit(
            bvid="BV1spam000002",
            aid=2,
            title="毕业设计代写培训班买课送截屏软件",
            author="spammer",
            mid=20,
            pubdate=now - 86400 * 600,
            duration_sec=60,
            play=500000,
            favorites=100,
            review=5,
            danmaku=1,
            description="私信买课接单",
            tags=["培训班"],
            matched_queries=["截屏工具"],
            matched_orders=["totalrank"],
        )
        s_indie, _ = score_hit(indie_hit, focus_terms=["截屏", "开源"], prefer_indie=True, now_ts=now)
        s_spam, _ = score_hit(spam_hit, focus_terms=["截屏", "开源"], prefer_indie=True, now_ts=now)
        self.assertGreater(s_indie, s_spam + 6.0)


class TestExtractionHelpers(unittest.TestCase):
    def test_parse_bvid_and_links(self) -> None:
        self.assertEqual(parse_bvid("https://www.bilibili.com/video/BV1Ab411c7mD/?p=1"), "BV1Ab411c7mD")
        self.assertEqual(parse_bvid("BV1Ab411c7mD"), "BV1Ab411c7mD")
        with self.assertRaises(ValueError):
            parse_bvid("not-a-bvid")

        text = (
            "项目开源在 https://github.com/example/demo-tool "
            "镜像 gitee.com/example/demo-tool "
            "文档 https://docs.example.com/guide "
            "作品页 https://www.bilibili.com/toy/demo-app "
            "短链 https://b23.tv/abc123 "
            "普通视频 https://www.bilibili.com/video/BV1Ab411c7mD"
        )
        links = extract_links_from_text(text, source="description")
        kinds = {lk["kind"] for lk in links}
        self.assertIn("github", kinds)
        self.assertIn("gitee", kinds)
        self.assertIn("docs", kinds)
        self.assertIn("bili_project", kinds)
        self.assertIn("short_link", kinds)
        self.assertFalse(any("/video/BV1Ab411c7mD" in lk["url"] for lk in links))
        self.assertEqual(format_timestamp(3665), "01:01:05")

    def test_parse_danmaku_xml(self) -> None:
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?><i>'
            '<d p="12.5,1,25,16777215,1700000000,0,abc,1">太强了</d>'
            '<d p="13.0,1,25,16777215,1700000001,0,def,2">太强了</d>'
            '<d p="5.2,1,25,16777215,1700000002,0,ghi,3">开源牛逼</d>'
            '</i>'
        ).encode("utf-8")
        items = parse_danmaku_xml(xml, max_danmaku=50)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["text"], "开源牛逼")
        self.assertEqual(items[1]["text"], "太强了")


class TestRenderers(unittest.TestCase):
    def _sample_video(self) -> dict:
        return {
            "schema_version": 1,
            "extracted_at": "2026-12-17 09:00:00",
            "bvid": "BV1Sample0001",
            "aid": 12345,
            "cid": 67890,
            "url": "https://www.bilibili.com/video/BV1Sample0001",
            "title": "自研开源工具 <Demo> {v1}",
            "author": "示例UP",
            "mid": 999,
            "pubdate": 1797000000,
            "pubdate_str": "2026-12-10 12:00",
            "duration_sec": 185,
            "duration_str": "03:05",
            "tname": "软件应用",
            "pic": "",
            "stats": {"view": 5000, "like": 320, "coin": 120, "favorite": 410, "share": 30, "reply": 42, "danmaku": 18},
            "tags": ["开源", "工具"],
            "description": "开源仓库：https://github.com/example/demo-tool",
            "pages": [],
            "chapters": [{"title": "核心演示", "start": 10, "end": 60, "timestamp": "00:10"}],
            "links": [{"url": "https://github.com/example/demo-tool", "kind": "github", "source": "description"}],
            "comments_status": "ok",
            "comments": [{
                "rpid": 1, "author": "测试用户", "like": 25, "ctime": 0, "is_pinned": True,
                "content": "非常好用 <script>alert(1)</script>",
                "images": ["https://example.com/comment-shot.jpg"],
                "sub_replies": [{"rpid": 2, "author": "楼中楼用户", "like": 3, "ctime": 0, "content": "已补充文档链接"}],
            }],
            "danmaku_status": "ok (1 items)",
            "danmaku": [{"seconds": 15.0, "timestamp": "00:15", "text": "这个界面好丝滑"}],
            "transcript_source": "bilibili_subtitle (zh-CN)",
            "transcript": [{"start": 12.0, "end": 16.0, "timestamp": "00:12", "text": "这个工具完全离线运行。"}],
            "keyframes_status": "skipped",
            "keyframes": [],
        }

    def test_triple_archive_output_and_escaping(self) -> None:
        video = self._sample_video()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "BV1Sample0001"
            paths = write_video_archive(video, out_dir)
            for p in paths.values():
                self.assertTrue(Path(p).is_file())

            md = Path(paths["markdown"]).read_text(encoding="utf-8")
            self.assertIn("https://github.com/example/demo-tool", md)
            self.assertIn("[00:12]", md)

            mdx = Path(paths["mdx"]).read_text(encoding="utf-8")
            self.assertRegex(mdx, r"docId:\s+[a-zA-Z0-9_-]+")
            self.assertIn("import { MetricGrid, Callout } from '@widgets';", mdx)
            self.assertNotIn("<script>", mdx)

            html_text = Path(paths["html"]).read_text(encoding="utf-8")
            self.assertNotIn("<script>alert(1)</script>", html_text)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_text)
            self.assertIn("楼中楼用户", html_text)
            self.assertIn("核心演示", html_text)
            self.assertIn("这个界面好丝滑", html_text)
            self.assertIn("comment-shot.jpg", html_text)
            self.assertIn("楼中楼用户", md)
            self.assertIn("核心演示", md)
            self.assertIn("这个界面好丝滑", md)
            self.assertIn("https://www.bilibili.com/video/BV1Sample0001?t=12", html_text)

            digest = write_topic_digest("示例专题", [video], Path(tmp) / "topic")
            for p in digest.values():
                self.assertTrue(Path(p).is_file())


class TestAuthHelpers(unittest.TestCase):
    def test_poll_code_mapping(self) -> None:
        self.assertEqual(interpret_poll_code(0), "confirmed")
        self.assertEqual(interpret_poll_code(86101), "waiting_scan")
        self.assertEqual(interpret_poll_code(86090), "scanned_waiting_confirm")
        self.assertEqual(interpret_poll_code(86038), "expired")


if __name__ == "__main__":
    unittest.main()
