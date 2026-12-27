"""List local candidates from documentation only. Never import or execute a candidate."""
import argparse
import json
import os
from pathlib import Path
import sys

DOCS = ("SKILL.md", "README.md", "pyproject.toml", "package.json")
SKIP = {"node_modules", "dist", "build", "venv", "__pycache__", "target"}
LIMIT = 32768


def ignored(path):
    return (path.name.startswith(".") or path.name in SKIP or path.is_symlink()
            or getattr(path, "is_junction", lambda: False)())


def describe(folder, words):
    docs, parts = [], []
    for name in DOCS:
        path = folder / name
        if not path.is_file() or ignored(path):
            continue
        with path.open("rb") as f:
            data = f.read(LIMIT + 1)
        docs.append(name)
        parts.append(data[:LIMIT].decode("utf-8-sig", "replace").casefold())
    if not docs:
        return None
    content = "\n".join(parts)
    name = folder.name.casefold()
    matched = [w for w in words if w in name or w in content]
    return dict(path=str(folder), docs=docs, matches=matched,
                score=sum(3 if w in name else 1 for w in matched))


def scan(roots, words):
    seen, results, notices = set(), [], []
    for root in roots:
        if not root.is_dir() or ignored(root):
            notices.append(f"Skipped missing or linked root: {root}")
            continue
        try:
            folders = [root] + sorted(p for p in root.iterdir()
                                      if not ignored(p) and p.is_dir())
        except OSError as exc:
            notices.append(str(exc))
            continue
        for folder in folders:
            try:
                key = folder.resolve()
                if key.name == "ego-web-workflows" or key in seen:
                    continue
                seen.add(key)
                entry = describe(folder, words)
                if entry:
                    results.append(entry)
            except OSError as exc:
                notices.append(str(exc))
    results.sort(key=lambda r: (-r["score"], r["path"]))
    return results, notices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms", nargs="*", help="Site names, aliases or capability terms")
    parser.add_argument("--root", type=Path, action="append",
                        help="Tool or collection directory. Repeat to replace default roots.")
    args = parser.parse_args()
    roots = args.root
    if not roots:
        cwd = Path.cwd()
        roots = [cwd / "tools", cwd / "skills", cwd.parent / "agent-backpack" / "tools"]
        bundled = Path(__file__).resolve().parents[2]
        if bundled.name == "tools":
            roots.insert(0, bundled)
        roots = list(dict.fromkeys(r for r in roots if r.is_dir()))
        if os.getenv("AGENT_BACKPACK_HOME"):
            roots.append(Path(os.environ["AGENT_BACKPACK_HOME"]) / "tools")
    terms = list(dict.fromkeys(t.casefold() for t in args.terms if t.strip()))
    candidates, notices = scan(roots, terms)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(dict(roots=list(map(str, roots)), candidates=candidates,
                          notices=notices), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
