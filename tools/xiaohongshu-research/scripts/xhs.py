"""Portable read-only XHS transport, raw-first records, media archive and audit."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SKILL = Path(__file__).resolve().parents[1]
SHANGHAI = timezone(timedelta(hours=8), 'Asia/Shanghai')
TOOLS = {'search': 'search_feeds', 'detail': 'get_feed_detail'}


def now():
    return datetime.now(SHANGHAI)


def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def data_home():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local/share') / 'XhsResearch'


def runtime_default():
    return data_home() / 'mcp'


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check_media_url(url):
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ''
    allowed = any(host == domain or host.endswith('.' + domain)
                  for domain in ('xhscdn.com', 'xiaohongshu.com'))
    if parts.scheme not in ('http', 'https') or parts.username is not None or not allowed:
        raise ValueError('Media URL outside XHS HTTP domains; inspect before fetching')


class MediaRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_media_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def pointer(value, path):
    for key in path.split('/')[1:]:
        key = key.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def decode(value):
    if value.get('error') or value.get('result', {}).get('isError'):
        raise ValueError('Service returned an error; see original response')
    if 'result' in value:
        for i, item in enumerate(value['result'].get('content', [])):
            if item.get('type') == 'text':
                try:
                    return json.loads(item['text']), f'/result/content/{i}/text', ''
                except json.JSONDecodeError:
                    pass
        return None, '', ''
    if 'success' in value:
        if not value['success']:
            raise ValueError('Service success=false; see original response')
        return value.get('data') or {}, '', '/data'
    return value, '', ''


def records_from(raw_file, at=None):
    raw_file = Path(raw_file).resolve()
    payload, content_pointer, prefix = decode(read(raw_file))
    if payload is None:
        return []
    captured = at or now().strftime('%Y-%m-%d %H:%M:%S')
    records = []

    def published(value):
        if not isinstance(value, (int, float)) or not value:
            return None
        return datetime.fromtimestamp(value/1000, SHANGHAI).strftime('%Y-%m-%d %H:%M:%S')

    def add(kind, key, item, path, parent=None, completeness='partial'):
        if not key:
            raise ValueError('Missing record ID; do not invent one')
        user = item.get('user') or item.get('userInfo') or {}
        metrics = dict(item.get('interactInfo') or {})
        if kind == 'comment':
            metrics.update({k: item[k] for k in ['likeCount', 'subCommentCount', 'subCommentHasMore', 'hasMore'] if k in item})
            metrics['target_comment_id'] = (item.get('targetComment') or {}).get('id')
        media = item.get('imageList') or item.get('pictures') or ([item['cover']] if item.get('cover') else [])
        records.append({'schema_version': '1.0', 'source': 'xiaohongshu', 'record_type': kind, 'record_id': str(key), 'captured_at': captured, 'title': item.get('title') or item.get('displayTitle') or None, 'content': item.get('desc') if kind == 'post' else item.get('content'), 'url': f'https://www.xiaohongshu.com/explore/{key}' if kind == 'post' else None, 'author': {'id': user.get('userId') or user.get('user_id') or None, 'name': user.get('nickname') or user.get('nickName') or None}, 'published_at': published(item.get('time') if kind == 'post' else item.get('createTime')), 'parent_record_id': parent, 'metrics': metrics, 'media': media, 'completeness': completeness, 'provenance': {'raw_file': str(raw_file), 'raw_sha256': digest(raw_file), 'content_pointer': content_pointer, 'json_pointer': prefix+path, 'original_capture_at': at}})

    if 'feeds' in payload:
        for i, feed in enumerate(payload['feeds']):
            if feed.get('modelType') == 'note':
                add('post', feed.get('id'), feed.get('noteCard') or {}, f'/feeds/{i}', completeness='search_summary')
    elif isinstance(payload.get('data', {}).get('note'), dict):
        data, path = payload['data'], '/data'
        note = data['note']
        note_id = note.get('noteId') or payload.get('feed_id')
        add('post', note_id, note, path+'/note', completeness='detail_with_partial_comments')

        def comments(items, location, parent):
            for i, comment in enumerate(items):
                current = f'{location}/{i}'
                add('comment', comment.get('id'), comment, current, str(parent))
                comments(comment.get('subComments') or [], current+'/subComments', comment['id'])
        comments(data.get('comments', {}).get('list') or [], path+'/comments/list', note_id)
    else:
        return []
    keys = [(r['record_type'], r['record_id']) for r in records]
    if len(set(keys)) != len(keys):
        raise ValueError('Duplicate IDs in one snapshot; raw retained for review')
    return records


def normalize(raw_file, output, at=None):
    rows = records_from(raw_file, at)
    output = Path(output)
    with output.open('x', encoding='utf-8', newline='\n') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False)+'\n')
    return rows


def audit(records_file):
    rows = [json.loads(line) for line in Path(records_file).read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    keys = [(r['source'], r['record_type'], r['record_id']) for r in rows]
    assert len(set(keys)) == len(keys), 'Duplicate IDs in snapshot'
    schema = read(SKILL/'assets/record.schema.json')
    try:
        import jsonschema
    except ImportError:
        jsonschema = None
    for row in rows:
        assert set(row) == set(schema['required']), 'Record shape mismatch'
        if jsonschema:
            jsonschema.validate(row, schema)
        provenance = row['provenance']
        path = Path(provenance['raw_file'])
        assert digest(path) == provenance['raw_sha256'], f'Raw changed: {path}'
        value = read(path)
        if provenance['content_pointer']:
            value = json.loads(pointer(value, provenance['content_pointer']))
        value = pointer(value, provenance['json_pointer'])
        assert row['record_id'] in (value.get('id'), value.get('noteId')), 'Pointer/ID mismatch'
        assert '\ufffd' not in (row['content'] or ''), 'Replacement character in text'
    return {'records': len(rows), 'provenance_passed': True, 'full_json_schema_checked': bool(jsonschema), 'note': 'jsonschema optional; without it, shape/ID/hash/pointer/text checks only'}


def envelope(raw):
    value = raw.decode('utf-8-sig')
    if value.lstrip().startswith(('event:', 'data:')):
        value = '\n'.join(line[5:].strip() for line in value.splitlines() if line.startswith('data:'))
    return json.loads(value)


def mcp(args):
    url = urllib.parse.urlparse(args.endpoint)
    if (url.scheme != 'http' or url.hostname not in ('127.0.0.1', 'localhost', '::1')
            or url.path not in ('', '/') or url.query or url.fragment or url.username is not None):
        raise ValueError('Only a loopback HTTP base endpoint is accepted')
    hold = Path(args.runtime)/'access-hold.json'
    if args.action != 'health' and hold.exists() and read(hold).get('active'):
        raise ValueError(f'Access hold active: {hold}; no website request sent')
    out = Path(args.output).resolve()/(now().strftime('%Y-%m-%d_%H%M%S_%f')+'-'+args.action)
    out.mkdir(parents=True, exist_ok=False)
    base = args.endpoint.rstrip('/')
    arguments = read(args.arguments_file) if args.arguments_file else {}
    if args.action == 'search' and not arguments:
        if not args.keyword:
            raise ValueError('search needs --keyword or --arguments-file')
        arguments = {'keyword': args.keyword}
    if args.action == 'detail' and not arguments:
        if not args.note_id or not args.xsec_token:
            raise ValueError('detail needs note ID and token from a saved search')
        arguments = {'feed_id': args.note_id, 'xsec_token': args.xsec_token, 'load_all_comments': True, 'limit': args.limit, 'click_more_replies': True, 'reply_limit': args.reply_limit, 'scroll_speed': 'slow'}
    at = now().strftime('%Y-%m-%d %H:%M:%S')
    dump(out/'request.json', {'at': at, 'endpoint': base, 'action': args.action, 'arguments': arguments})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirects())
    session = None
    counter = 0
    started = time.monotonic()

    def request(path, payload, label):
        nonlocal session
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if session:
            headers['Mcp-Session-Id'] = session
        req = urllib.request.Request(base+path, data=json.dumps(payload).encode() if payload is not None else None, headers=headers)
        try:
            with opener.open(req, timeout=args.timeout) as response:
                session = response.headers.get('Mcp-Session-Id', session)
                raw, status = response.read(), response.status
        except urllib.error.HTTPError as error:
            raw, status = error.read(), error.code
        (out/(label+'.http-body')).write_bytes(raw)
        data = envelope(raw)
        dump(out/(label+'.json'), data)
        if status >= 400:
            raise ValueError(f'Local service HTTP {status}; raw archived')
        return data

    def rpc(method, params, label):
        nonlocal counter
        counter += 1
        return request('/mcp', {'jsonrpc': '2.0', 'id': counter, 'method': method, 'params': params}, label)

    try:
        if args.action in ['health', 'login', 'qr']:
            route = {'health': '/health', 'login': '/api/v1/login/status', 'qr': '/api/v1/login/qrcode'}[args.action]
            response = request(route, None, 'response')
        else:
            rpc('initialize', {'protocolVersion': '2024-11-05', 'capabilities': {}, 'clientInfo': {'name': 'xhs-research-skill', 'version': '1.0.0'}}, 'initialize')
            response = rpc('tools/call', {'name': TOOLS[args.action], 'arguments': arguments}, 'response')
        payload, _, _ = decode(response)
        summary = {'ok': True, 'directory': str(out), 'elapsed_seconds': round(time.monotonic()-started, 3)}
        if args.action in ['qr', 'login']:
            data = response.get('data') or {}
            summary.update({key: data.get(key) for key in ['is_logged_in', 'stage', 'timeout', 'user_id', 'username'] if key in data})
            if data.get('img'):
                (out/'qr.png').write_bytes(base64.b64decode(data['img'].split(',', 1)[-1]))
                summary['qr_file'] = str(out/'qr.png')
            if args.expected_user_id and data.get('is_logged_in') and data.get('user_id') != args.expected_user_id:
                raise ValueError('Logged-in identity differs from authorized account; stop')
        rows = normalize(out/'response.json', out/'records.jsonl', at)
        summary.update(records=len(rows), records_file=str(out/'records.jsonl'))
        if args.action == 'detail' and payload:
            detail = payload.get('data') or {}
            comments = detail.get('comments') or {}
            roots = comments.get('list') or []
            summary.update(root_comments=len(roots), sub_replies=sum(len(c.get('subComments') or []) for c in roots), root_has_more=comments.get('hasMore'), completeness='partial', limits=['No full-collection claim; fixed MCP omits comment pictures and targetComment'])
        dump(out/'summary.json', summary)
        return summary
    except Exception as error:
        summary = {'ok': False, 'directory': str(out), 'error': str(error), 'elapsed_seconds': round(time.monotonic()-started, 3)}
        dump(out/'error.json', summary)
        print(json.dumps(summary, ensure_ascii=False))
        raise SystemExit(1)


def media_url(item):
    if not isinstance(item, dict):
        return None
    if item.get('urlDefault'):
        return item['urlDefault']
    for info in item.get('infoList') or []:
        if isinstance(info, dict) and info.get('imageScene') == 'WB_DFT' and info.get('url'):
            return info['url']
    if item.get('url'):
        return item['url']
    if item.get('urlPre'):
        return item['urlPre']
    for info in item.get('infoList') or []:
        if isinstance(info, dict) and info.get('url'):
            return info['url']
    return None


def find_ego_browser():
    found = shutil.which('ego-browser')
    if found:
        return found
    if os.name == 'nt':
        active_link = Path.home() / '.local/share/ego/active_version_dir/ego-browser.exe'
        if active_link.is_file():
            return str(active_link)
        roots = [
            Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Citro Labs' / 'ego lite' / 'Application',
            Path(os.environ.get('LOCALAPPDATA', '')) / 'Citro Labs' / 'ego lite' / 'Application',
        ]
        candidates = []
        for root in roots:
            if root.is_dir():
                for exe in root.glob('*/ego-browser.exe'):
                    parts = []
                    for seg in exe.parent.name.split('.'):
                        parts.append(int(seg) if seg.isdigit() else 0)
                    candidates.append((tuple(parts), str(exe)))
        if candidates:
            candidates.sort(reverse=True)
            return candidates[0][1]
    return None


def check_loopback_port(port):
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(('127.0.0.1', port)) == 0


def media(records_file, output):
    out = Path(output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    rows = [json.loads(line) for line in Path(records_file).read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    manifest = []
    seen = set()
    opener = urllib.request.build_opener(MediaRedirects())
    for row in rows:
        for item in row['media']:
            url = media_url(item)
            if not url or (row['record_id'], url) in seen:
                continue
            seen.add((row['record_id'], url))
            entry = {'owner': row['record_id'], 'url': url}
            try:
                check_media_url(url)
                req = urllib.request.Request(url, headers={'Referer': 'https://www.xiaohongshu.com/'})
                with opener.open(req, timeout=30) as response:
                    data = response.read()
                path = out/(hashlib.sha256(url.encode()).hexdigest()+'.image')
                path.write_bytes(data)
                entry.update(ok=True, file=str(path), sha256=digest(path), bytes=len(data))
                try:
                    from PIL import Image
                    with Image.open(path) as image:
                        image.verify()
                    entry['decode_checked'] = True
                except ImportError:
                    entry['decode_checked'] = False
            except Exception as error:
                entry.update(ok=False, error=str(error))
            manifest.append(entry)
            dump(out/'manifest.json', manifest)
    if not manifest:
        dump(out/'manifest.json', [])
    return {'images': len(manifest), 'saved': sum(i['ok'] for i in manifest), 'manifest': str(out/'manifest.json')}


def verify_package():
    path = SKILL/'bundle-manifest.json'
    if not path.exists():
        return {'bundled': False, 'note': 'Source skill; no ZIP integrity manifest'}
    manifest = read(path)
    for name, expected in manifest['files'].items():
        item = (SKILL/name).resolve()
        if not item.is_relative_to(SKILL) or digest(item) != expected:
            raise ValueError(f'Package hash mismatch: {name}')
    return {'bundled': True, 'files_verified': len(manifest['files']), 'built_at': manifest['built_at']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('doctor')
    sub.add_parser('verify-package')
    p = sub.add_parser('mcp')
    p.add_argument('action', choices=['health', 'login', 'qr', 'search', 'detail'])
    p.add_argument('--endpoint', default='http://127.0.0.1:18061')
    p.add_argument('--runtime', type=Path, default=runtime_default())
    p.add_argument('--output', type=Path, default=data_home() / 'runs')
    p.add_argument('--timeout', type=int, default=120)
    p.add_argument('--arguments-file', type=Path)
    p.add_argument('--keyword')
    p.add_argument('--note-id')
    p.add_argument('--xsec-token')
    p.add_argument('--limit', type=int, default=20)
    p.add_argument('--reply-limit', type=int, default=20)
    p.add_argument('--expected-user-id')
    p = sub.add_parser('normalize')
    p.add_argument('raw_file', type=Path)
    p.add_argument('--records', type=Path, required=True)
    p.add_argument('--captured-at')
    p = sub.add_parser('audit')
    p.add_argument('records_file', type=Path)
    p = sub.add_parser('media')
    p.add_argument('records_file', type=Path)
    p.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'doctor':
        versions = read(SKILL/'assets/versions.json')
        bundled_bin = SKILL/'assets/runtime/windows-amd64'/versions['mcp']['binary_name']
        rt_dir = runtime_default()
        hold_file = rt_dir/'access-hold.json'
        hold_active = bool(hold_file.exists() and read(hold_file).get('active'))
        result = {
            'platform': platform.platform(),
            'architecture': platform.machine(),
            'python': sys.version.split()[0],
            'skill': str(SKILL),
            'runtime_default': str(rt_dir),
            'commands': {c: shutil.which(c) for c in ['pwsh', 'git', 'go', 'ego-browser']},
            'ego_browser_detected': find_ego_browser(),
            'bundled_mcp_binary': {
                'present': bundled_bin.exists(),
                'path': str(bundled_bin),
                'sha256_matches': (digest(bundled_bin) == versions['mcp']['binary_sha256']) if bundled_bin.exists() else False,
            },
            'mcp_default_port_18061_listening': check_loopback_port(18061),
            'default_runtime_access_hold_active': hold_active,
            'runtime_versions': versions,
            'note': 'Local preflight only; no website requests, no cookies inspected',
        }
    elif args.command == 'verify-package':
        result = verify_package()
    elif args.command == 'mcp':
        result = mcp(args)
    elif args.command == 'normalize':
        result = {'records': len(normalize(args.raw_file, args.records, args.captured_at)), 'records_file': str(args.records.resolve())}
    elif args.command == 'audit':
        result = audit(args.records_file)
    else:
        result = media(args.records_file, args.output)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
