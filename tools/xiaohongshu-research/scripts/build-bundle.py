"""Build portable xiaohongshu-research migration ZIP bundles with SHA256 integrity manifest."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import zipfile

SKILL = Path(__file__).resolve().parents[1]
SHANGHAI = timezone(timedelta(hours=8), 'Asia/Shanghai')
ALLOWED_TOP = ['README.md', 'SKILL.md', 'agents', 'assets', 'references', 'scripts']
SKIP_NAMES = {'__pycache__', 'bundle-manifest.json'}
SKIP_SUFFIXES = {'.pyc', '.pyo', '.log', '.pid'}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect_source_files():
    files = {}
    for top in ALLOWED_TOP:
        p = SKILL / top
        if not p.exists():
            continue
        if p.is_file():
            files[p.relative_to(SKILL).as_posix()] = p.read_bytes()
        else:
            for item in sorted(p.rglob('*')):
                if not item.is_file():
                    continue
                if any(part in SKIP_NAMES for part in item.parts):
                    continue
                if item.suffix.lower() in SKIP_SUFFIXES:
                    continue
                if 'cookies' in item.name.lower():
                    continue
                rel = item.relative_to(SKILL).as_posix()
                # Exclude any stray prebuilt binary from source scan; full bundle adds it explicitly
                if rel.startswith('assets/runtime/'):
                    continue
                files[rel] = item.read_bytes()
    return files


def build_zip(output_dir: Path, binary_path: Path | None = None):
    versions = json.loads((SKILL / 'assets/versions.json').read_text(encoding='utf-8-sig'))
    ver = versions['skill_version']
    now = datetime.now(SHANGHAI)
    stamp = now.strftime('%Y-%m-%d_%H%M%S')
    built_at = now.strftime('%Y-%m-%d %H:%M:%S Asia/Shanghai')

    files = collect_source_files()
    variant = 'source'

    if binary_path is not None:
        binary_path = binary_path.resolve()
        if not binary_path.is_file():
            raise FileNotFoundError(f'Binary not found: {binary_path}')
        bin_bytes = binary_path.read_bytes()
        actual_hash = sha256_bytes(bin_bytes)
        expected_hash = versions['mcp']['binary_sha256'].lower()
        if actual_hash != expected_hash:
            raise ValueError(f'Binary SHA256 mismatch: expected {expected_hash}, got {actual_hash}')
        bin_rel = f"assets/runtime/windows-amd64/{versions['mcp']['binary_name']}"
        files[bin_rel] = bin_bytes
        variant = 'win64-full'

    manifest = {
        'skill_name': 'xiaohongshu-research',
        'skill_version': ver,
        'variant': variant,
        'built_at': built_at,
        'files': {k: sha256_bytes(v) for k, v in sorted(files.items())},
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    output_dir.mkdir(parents=True, exist_ok=True)
    zip_name = f'xiaohongshu-research-v{ver}-{stamp}-{variant}.zip'
    zip_path = output_dir / zip_name

    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel, data in sorted(files.items()):
            zf.writestr(f'xiaohongshu-research/{rel}', data)
        zf.writestr('xiaohongshu-research/bundle-manifest.json', manifest_bytes)

    zip_sha = sha256_bytes(zip_path.read_bytes())
    return {
        'ok': True,
        'variant': variant,
        'zip_path': str(zip_path.resolve()),
        'zip_bytes': zip_path.stat().st_size,
        'zip_sha256': zip_sha,
        'file_count': len(files) + 1,
        'built_at': built_at,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--include-binary', type=Path, help='Verified xiaohongshu-mcp-login-fix3.exe for full Windows migration ZIP')
    args = parser.parse_args()
    result = build_zip(args.output_dir, args.include_binary)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
