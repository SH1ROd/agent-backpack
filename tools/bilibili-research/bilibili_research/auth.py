"""Official Bilibili Web QR code login, status check, and logout.

Security guarantees:
- Saves cookies strictly outside any git repository (~/.bilibili-research/cookies.txt by default).
- Never prints, logs, or returns raw cookie values (SESSDATA, bili_jct, etc.).
- Temporary QR image (if generated) is deleted immediately after login finishes or exits.
"""

from __future__ import annotations

import gzip
import http.cookiejar
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

from .wbi import DEFAULT_UA

DEFAULT_COOKIE_DIR = Path.home() / ".bilibili-research"
DEFAULT_COOKIE_PATH = DEFAULT_COOKIE_DIR / "cookies.txt"

QR_GENERATE_URL = "https://passport.bilibili.com/x/passport-login/web/qrcode/generate"
QR_POLL_URL = "https://passport.bilibili.com/x/passport-login/web/qrcode/poll"
NAV_URL = "https://api.bilibili.com/x/web-interface/nav"


def resolve_default_cookie_path(custom_path: Optional[str] = None) -> Path:
    if custom_path:
        return Path(custom_path).expanduser().resolve()
    return DEFAULT_COOKIE_PATH


def _http_get_json(opener: urllib.request.OpenerDirector, url: str) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": DEFAULT_UA,
            "Referer": "https://www.bilibili.com/",
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip",
        },
    )
    with opener.open(req, timeout=20) as resp:
        data = resp.read()
        if resp.headers.get("Content-Encoding", "").lower() == "gzip":
            data = gzip.decompress(data)
        return json.loads(data.decode("utf-8"))


def interpret_poll_code(code: int) -> str:
    """Map Bilibili QR poll status code to a readable state name."""
    mapping = {
        0: "confirmed",
        86101: "waiting_scan",
        86090: "scanned_waiting_confirm",
        86038: "expired",
    }
    return mapping.get(int(code), f"unknown_{code}")


def _render_qr_terminal(url: str) -> Optional[str]:
    """Render a compact Unicode half-block QR code for Windows Terminal / PowerShell."""
    try:
        import qrcode  # type: ignore
    except ImportError:
        return None
    qr = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_L)
    qr.add_data(url)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    lines = []
    # Pair two rows per text line using Unicode upper/lower half blocks for compact square rendering
    for r in range(0, len(matrix), 2):
        row1 = matrix[r]
        row2 = matrix[r + 1] if r + 1 < len(matrix) else [False] * len(row1)
        chars = []
        for top, bot in zip(row1, row2):
            if top and bot:
                chars.append("█")
            elif top and not bot:
                chars.append("▀")
            elif not top and bot:
                chars.append("▄")
            else:
                chars.append(" ")
        lines.append("".join(chars))
    return "\n".join(lines)


def _save_qr_png(url: str, path: Path) -> bool:
    try:
        import qrcode  # type: ignore
    except ImportError:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    img = qrcode.make(url)
    img.save(str(path))
    return True


def run_qr_login(
    cookie_path: Optional[str] = None,
    open_image: bool = False,
    timeout_sec: int = 180,
) -> Dict[str, Any]:
    """Run interactive Bilibili Web QR code login in the user's own terminal."""
    target_path = resolve_default_cookie_path(cookie_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    jar = http.cookiejar.MozillaCookieJar(str(target_path))
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    gen_resp = _http_get_json(opener, QR_GENERATE_URL)
    if gen_resp.get("code") != 0:
        raise RuntimeError(f"Failed to generate Bilibili QR code: code={gen_resp.get('code')}")
    gen_data = gen_resp.get("data") or {}
    qr_url = str(gen_data.get("url") or "")
    qrcode_key = str(gen_data.get("qrcode_key") or "")
    if not qr_url or not qrcode_key:
        raise RuntimeError("Bilibili QR generate response missing url or qrcode_key.")

    qr_png = target_path.parent / "login_qr.png"
    try:
        ascii_qr = _render_qr_terminal(qr_url)
        if ascii_qr:
            print("\n请使用手机「哔哩哔哩 App」扫描下方二维码登录：\n")
            print(ascii_qr)
        else:
            print("\n当前环境未安装 qrcode 库，请用手机 B 站扫码工具打开以下官方登录链接：")
            print(qr_url)

        if open_image and _save_qr_png(qr_url, qr_png):
            print(f"\n已生成本地临时二维码图片：{qr_png}（登录结束后自动删除）")
            if hasattr(os, "startfile"):
                try:
                    os.startfile(str(qr_png))  # type: ignore[attr-defined]
                except OSError:
                    pass

        print("\n等待扫码确认（最多 180 秒，按 Ctrl+C 可取消）...")
        deadline = time.monotonic() + max(30, int(timeout_sec))
        last_state = ""
        while time.monotonic() < deadline:
            time.sleep(2.0)
            poll_url = f"{QR_POLL_URL}?{urllib.parse.urlencode({'qrcode_key': qrcode_key})}"
            poll_resp = _http_get_json(opener, poll_url)
            poll_data = poll_resp.get("data") or {}
            state = interpret_poll_code(int(poll_data.get("code", -1)))

            if state != last_state:
                if state == "scanned_waiting_confirm":
                    print("已扫码，请在手机上点击「确认登录」...")
                elif state == "expired":
                    return {"ok": False, "state": "expired", "message": "二维码已过期，请重新运行 login。"}
                last_state = state

            if state == "confirmed":
                jar.save(str(target_path), ignore_discard=True, ignore_expires=True)
                try:
                    os.chmod(target_path, 0o600)
                except OSError:
                    pass
                has_sess = any(c.name == "SESSDATA" and bool(c.value) for c in jar)
                return {
                    "ok": has_sess,
                    "state": "confirmed",
                    "has_sessdata": has_sess,
                    "cookie_path": str(target_path),
                    "message": "登录成功，凭据已保存到本机仓库外目录。" if has_sess else "扫码完成但未获取到 SESSDATA。",
                }

        return {"ok": False, "state": "timeout", "message": "等待扫码超时，请重试。"}
    finally:
        try:
            if qr_png.exists():
                qr_png.unlink()
        except OSError:
            pass


def check_login_status(cookie_path: Optional[str] = None) -> Dict[str, Any]:
    """Check whether the saved cookie file is present and valid without exposing any cookie value."""
    target_path = resolve_default_cookie_path(cookie_path)
    if not target_path.is_file():
        return {
            "logged_in": False,
            "cookie_file_exists": False,
            "cookie_path": str(target_path),
        }

    jar = http.cookiejar.MozillaCookieJar(str(target_path))
    jar.load(ignore_discard=True, ignore_expires=True)
    has_sess = any(c.name == "SESSDATA" and bool(c.value) for c in jar)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    try:
        nav = _http_get_json(opener, NAV_URL)
        data = nav.get("data") or {}
        is_login = bool(data.get("isLogin"))
        return {
            "logged_in": is_login,
            "has_sessdata": has_sess,
            "cookie_file_exists": True,
            "cookie_path": str(target_path),
            "account_hint": str(data.get("uname") or "") if is_login else "",
        }
    except Exception as exc:
        return {
            "logged_in": False,
            "has_sessdata": has_sess,
            "cookie_file_exists": True,
            "cookie_path": str(target_path),
            "error": str(exc),
        }


def logout(cookie_path: Optional[str] = None) -> Dict[str, Any]:
    """Remove local saved Bilibili cookie file."""
    target_path = resolve_default_cookie_path(cookie_path)
    if target_path.is_file():
        target_path.unlink()
        return {"removed": True, "cookie_path": str(target_path)}
    return {"removed": False, "cookie_path": str(target_path)}
