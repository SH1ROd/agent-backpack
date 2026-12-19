"""Offline self-test suite for xiaohongshu-research skill (zero external network calls)."""
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile

SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / 'scripts'

spec = importlib.util.spec_from_file_location('xhs', SCRIPTS / 'xhs.py')
xhs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(xhs)

spec_b = importlib.util.spec_from_file_location('build_bundle', SCRIPTS / 'build-bundle.py')
build_bundle = importlib.util.module_from_spec(spec_b)
spec_b.loader.exec_module(build_bundle)


def test_links_and_versions():
    versions = json.loads((SKILL / 'assets/versions.json').read_text(encoding='utf-8-sig'))
    patch_file = SKILL / 'assets/v2.8.0-login-fix3.patch'
    assert patch_file.exists(), 'Missing MCP patch file'
    assert xhs.digest(patch_file) == versions['mcp']['patch_sha256'], 'Patch SHA256 mismatch'
    assert (SKILL / 'assets/LICENSE.xiaohongshu-mcp').exists(), 'Missing upstream license'
    assert (SKILL / 'assets/record.schema.json').exists(), 'Missing record schema'
    assert (SKILL / 'agents/openai.yaml').exists(), 'Missing openai.yaml'

    md_files = [SKILL / 'SKILL.md'] + sorted((SKILL / 'references').glob('*.md'))
    link_re = re.compile(r'\[[^\]]+\]\(([^)]+)\)')
    for md in md_files:
        text = md.read_text(encoding='utf-8')
        for target in link_re.findall(text):
            if target.startswith(('http://', 'https://', '#')):
                continue
            resolved = (md.parent / target.split('#')[0]).resolve()
            assert resolved.exists(), f'Broken link in {md.name}: {target}'


def test_normalize_and_audit():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. MCP JSON-RPC search + detail
        mcp_search_payload = {
            'feeds': [
                {
                    'id': 'note001',
                    'modelType': 'note',
                    'xsecToken': 'tok_abc',
                    'noteCard': {
                        'displayTitle': '杭州周末徒步路线',
                        'user': {'userId': 'u1', 'nickname': '徒步者'},
                        'interactInfo': {'likedCount': '12'},
                        'cover': {'urlDefault': 'http://sns-webpic-qc.xhscdn.com/a.webp'},
                    },
                }
            ]
        }
        mcp_search_raw = root / 'mcp-search.json'
        xhs.dump(mcp_search_raw, {'jsonrpc': '2.0', 'id': 2, 'result': {'content': [{'type': 'text', 'text': json.dumps(mcp_search_payload, ensure_ascii=False)}]}})
        mcp_search_rec = root / 'mcp-search.jsonl'
        rows = xhs.normalize(mcp_search_raw, mcp_search_rec, '2026-12-08 17:30:00')
        assert len(rows) == 1 and rows[0]['provenance']['content_pointer'] == '/result/content/0/text'
        assert xhs.audit(mcp_search_rec)['provenance_passed'] is True

        # 2. EgoLite native detail with targetComment, comment pictures, infoList WB_DFT
        ego_detail_raw = root / 'ego-detail.json'
        xhs.dump(ego_detail_raw, {
            'feed_id': 'note001',
            'data': {
                'note': {
                    'noteId': 'note001',
                    'title': '杭州小猪线',
                    'desc': '正文内容测试',
                    'time': 1765180800000,
                    'user': {'userId': 'u1', 'nickname': '作者'},
                    'interactInfo': {'commentCount': '2'},
                    'imageList': [
                        {
                            'infoList': [
                                {'imageScene': 'WB_PRV', 'url': 'http://sns-webpic-qc.xhscdn.com/prv.webp'},
                                {'imageScene': 'WB_DFT', 'url': 'http://sns-webpic-qc.xhscdn.com/dft.webp'},
                            ],
                            'urlPre': 'http://sns-webpic-qc.xhscdn.com/prv.webp',
                        }
                    ],
                },
                'comments': {
                    'hasMore': True,
                    'list': [
                        {
                            'id': 'c1',
                            'content': '一级评论',
                            'createTime': 1765180900000,
                            'userInfo': {'userId': 'u2', 'nickname': '评论者A'},
                            'subCommentCount': '1',
                            'pictures': [{'urlDefault': 'http://sns-webpic-qc.xhscdn.com/comment1.webp'}],
                            'subComments': [
                                {
                                    'id': 'c2',
                                    'content': '精确回复目标测试',
                                    'createTime': 1765181000000,
                                    'userInfo': {'userId': 'u1', 'nickname': '作者'},
                                    'targetComment': {'id': 'c1'},
                                }
                            ],
                        }
                    ],
                },
            },
        })
        ego_detail_rec = root / 'ego-detail.jsonl'
        rows = xhs.normalize(ego_detail_raw, ego_detail_rec, '2026-12-08 17:30:00')
        assert len(rows) == 3
        assert rows[2]['parent_record_id'] == 'c1'
        assert rows[2]['metrics']['target_comment_id'] == 'c1'
        assert xhs.media_url(rows[0]['media'][0]) == 'http://sns-webpic-qc.xhscdn.com/dft.webp'
        assert xhs.audit(ego_detail_rec)['provenance_passed'] is True

        # 3. Zero-comment post is valid
        zero_raw = root / 'zero-detail.json'
        xhs.dump(zero_raw, {
            'feed_id': 'note002',
            'data': {
                'note': {'noteId': 'note002', 'title': '零评论帖', 'desc': '无评论'},
                'comments': {'hasMore': False, 'list': []},
            },
        })
        zero_rec = root / 'zero.jsonl'
        rows_zero = xhs.normalize(zero_raw, zero_rec, '2026-12-08 17:30:00')
        assert len(rows_zero) == 1
        assert xhs.audit(zero_rec)['provenance_passed'] is True

        # 4. Negative checks: duplicate ID, missing ID, media domain allowlist
        dup_raw = root / 'dup.json'
        xhs.dump(dup_raw, {'feeds': [{'id': 'n1', 'modelType': 'note', 'noteCard': {}}, {'id': 'n1', 'modelType': 'note', 'noteCard': {}}]})
        try:
            xhs.records_from(dup_raw)
            raise AssertionError('Expected duplicate ID error')
        except ValueError as e:
            assert 'Duplicate' in str(e)

        bad_media_rec = root / 'bad-media.jsonl'
        rows[0]['media'] = [{'urlDefault': 'https://example.com/not-xhs.png'}]
        bad_media_rec.write_text(json.dumps(rows[0], ensure_ascii=False) + '\n', encoding='utf-8')
        m_res = xhs.media(bad_media_rec, root / 'media-out')
        assert m_res['images'] == 1 and m_res['saved'] == 0


def test_mock_mcp_transport_and_hold():
    png_1x1 = base64.b64encode(
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
        b'\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
    ).decode()

    class MockHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == '/health':
                body = json.dumps({'success': True, 'data': {'status': 'healthy'}}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
            elif self.path == '/api/v1/login/status':
                body = json.dumps({'success': True, 'data': {'is_logged_in': True, 'user_id': 'acc_123', 'username': 'Tester'}}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
            elif self.path == '/api/v1/login/qrcode':
                body = json.dumps({'success': True, 'data': {'is_logged_in': False, 'stage': 'security_verify', 'img': f'data:image/png;base64,{png_1x1}'}}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b'{"error":"not found"}')

        def do_POST(self):
            length = int(self.headers.get('Content-Length', 0))
            req = json.loads(self.rfile.read(length).decode('utf-8'))
            self.send_response(200)
            self.send_header('Mcp-Session-Id', 'sess-1')
            if req['method'] == 'initialize':
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'jsonrpc': '2.0', 'id': req['id'], 'result': {'protocolVersion': '2024-11-05'}}).encode())
            else:
                # Test SSE transport response
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                payload = {'feeds': [{'id': 'n99', 'modelType': 'note', 'noteCard': {'displayTitle': 'SSE测试'}}]}
                env = {'jsonrpc': '2.0', 'id': req['id'], 'result': {'content': [{'type': 'text', 'text': json.dumps(payload, ensure_ascii=False)}]}}
                self.wfile.write(('event: message\ndata: ' + json.dumps(env, ensure_ascii=False) + '\n\n').encode('utf-8'))

    server = HTTPServer(('127.0.0.1', 0), MockHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rt = root / 'rt'
            rt.mkdir()
            out = root / 'runs'
            ep = f'http://127.0.0.1:{port}'

            # Health, QR, Login, Search (SSE)
            for cmd in [
                [sys.executable, str(SCRIPTS / 'xhs.py'), 'mcp', 'health', '--endpoint', ep, '--runtime', str(rt), '--output', str(out)],
                [sys.executable, str(SCRIPTS / 'xhs.py'), 'mcp', 'qr', '--endpoint', ep, '--runtime', str(rt), '--output', str(out)],
                [sys.executable, str(SCRIPTS / 'xhs.py'), 'mcp', 'login', '--endpoint', ep, '--runtime', str(rt), '--output', str(out), '--expected-user-id', 'acc_123'],
                [sys.executable, str(SCRIPTS / 'xhs.py'), 'mcp', 'search', '--endpoint', ep, '--runtime', str(rt), '--output', str(out), '--keyword', '测试'],
            ]:
                p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', check=True)
                res = json.loads(p.stdout)
                assert res['ok'] is True
                if 'qr' in cmd:
                    assert Path(res['qr_file']).exists()
                if 'search' in cmd:
                    assert res['records'] == 1
                    assert xhs.audit(res['records_file'])['provenance_passed'] is True

            # Expected user ID mismatch must fail
            mismatch = subprocess.run(
                [sys.executable, str(SCRIPTS / 'xhs.py'), 'mcp', 'login', '--endpoint', ep, '--runtime', str(rt), '--output', str(out), '--expected-user-id', 'wrong_id'],
                capture_output=True, text=True, encoding='utf-8',
            )
            assert mismatch.returncode != 0

            # Access hold must block search/login/qr but allow health
            xhs.dump(rt / 'access-hold.json', {'active': True, 'reason': 'test-hold'})
            blocked = subprocess.run(
                [sys.executable, str(SCRIPTS / 'xhs.py'), 'mcp', 'search', '--endpoint', ep, '--runtime', str(rt), '--output', str(out), '--keyword', '测试'],
                capture_output=True, text=True, encoding='utf-8',
            )
            assert blocked.returncode != 0
            health_ok = subprocess.run(
                [sys.executable, str(SCRIPTS / 'xhs.py'), 'mcp', 'health', '--endpoint', ep, '--runtime', str(rt), '--output', str(out)],
                capture_output=True, text=True, encoding='utf-8', check=True,
            )
            assert json.loads(health_ok.stdout)['ok'] is True
    finally:
        server.shutdown()


def test_bundle_roundtrip_and_syntax():
    # PowerShell syntax check if pwsh available
    pwsh = shutil.which('pwsh')
    if pwsh:
        for ps1 in ['bootstrap-mcp.ps1', 'run-ego.ps1', 'install-skill.ps1']:
            path = str((SCRIPTS / ps1).resolve())
            code = f"$errors=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('{path}', [ref]$null, [ref]$errors); if($errors){{ $errors | ForEach-Object {{ Write-Error $_.Message }}; exit 1 }}"
            subprocess.run([pwsh, '-NoProfile', '-Command', code], check=True)

    # Bundle source ZIP roundtrip + verify-package
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        b = build_bundle.build_zip(root / 'dist', None)
        assert b['ok'] is True and Path(b['zip_path']).exists()
        extract_dir = root / 'unpacked'
        with zipfile.ZipFile(b['zip_path'], 'r') as zf:
            zf.extractall(extract_dir)
        unpacked_xhs = extract_dir / 'xiaohongshu-research/scripts/xhs.py'
        vp = subprocess.run([sys.executable, str(unpacked_xhs), 'verify-package'], capture_output=True, text=True, encoding='utf-8', check=True)
        v_res = json.loads(vp.stdout)
        assert v_res['bundled'] is True and v_res['files_verified'] >= 10


if __name__ == '__main__':
    test_links_and_versions()
    test_normalize_and_audit()
    test_mock_mcp_transport_and_hold()
    test_bundle_roundtrip_and_syntax()
    print(json.dumps({'ok': True, 'tests_passed': ['links_and_versions', 'normalize_and_audit', 'mock_mcp_transport_and_hold', 'bundle_roundtrip_and_syntax']}, ensure_ascii=False))
