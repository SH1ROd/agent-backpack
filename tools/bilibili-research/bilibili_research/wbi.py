"""Bilibili HTTP client, anonymous buvid3 bootstrap, WBI signing, and safe cookie loading.

Security notes:
- Never logs, prints, or serializes cookie values.
- Supports anonymous access by default.
- Optional cookie loading only reads from an explicit local Netscape cookie file
  (stored outside git) or exports via yt-dlp when explicitly requested by the user.
"""

from __future__ import annotations

import gzip
import hashlib
import http.cookiejar
import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from functools import reduce
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def get_mixin_key(orig: str) -> str:
    """Compute Bilibili WBI mixin key from img_key + sub_key."""
    return reduce(lambda s, i: s + orig[i], MIXIN_KEY_ENC_TAB, "")[:32]


def sign_wbi_params(
    params: Dict[str, Any],
    img_key: str,
    sub_key: str,
    wts: Optional[int] = None,
) -> Dict[str, str]:
    """Sign query parameters using Bilibili WBI algorithm."""
    mixin_key = get_mixin_key(img_key + sub_key)
    curr_time = int(time.time()) if wts is None else int(wts)
    cleaned: Dict[str, str] = {}
    for k, v in params.items():
        if v is None:
            continue
        val_str = "".join(ch for ch in str(v) if ch not in "!'()*")
        cleaned[str(k)] = val_str
    cleaned["wts"] = str(curr_time)
    sorted_items = sorted(cleaned.items())
    query = urllib.parse.urlencode(sorted_items, quote_via=urllib.parse.quote)
    w_rid = hashlib.md5((query + mixin_key).encode("utf-8")).hexdigest()
    cleaned["w_rid"] = w_rid
    return cleaned


def extract_wbi_key_from_url(url: str) -> str:
    """Extract stem key from a Bilibili WBI image URL."""
    filename = url.rsplit("/", 1)[-1]
    return filename.split(".", 1)[0]


@dataclass
class AuthStatus:
    mode: str  # "anonymous" | "cookie_file" | "browser"
    has_sessdata: bool
    note: str = ""


class BilibiliClient:
    """Lightweight stdlib HTTP client for Bilibili public & optional authenticated APIs."""

    def __init__(
        self,
        cookies_file: Optional[str] = None,
        cookies_from_browser: Optional[str] = None,
        min_interval: float = 0.65,
        timeout: int = 20,
    ) -> None:
        self.timeout = timeout
        self.min_interval = max(0.0, float(min_interval))
        self._last_req_ts = 0.0
        self._wbi_keys: Optional[Tuple[str, str]] = None
        self._bootstrapped = False
        self.cookie_jar = http.cookiejar.MozillaCookieJar()
        self.auth_status = AuthStatus(mode="anonymous", has_sessdata=False)

        if cookies_file:
            self._load_cookie_file(cookies_file)
        elif cookies_from_browser:
            self._load_cookies_from_browser(cookies_from_browser)

        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar)
        )

    def _has_cookie(self, name: str) -> bool:
        return any(c.name == name and bool(c.value) for c in self.cookie_jar)

    def _load_cookie_file(self, path: str) -> None:
        cookie_path = Path(path).expanduser()
        if not cookie_path.is_file():
            raise FileNotFoundError(f"Cookie file not found: {cookie_path}")
        jar = http.cookiejar.MozillaCookieJar(str(cookie_path))
        jar.load(ignore_discard=True, ignore_expires=True)
        for cookie in jar:
            self.cookie_jar.set_cookie(cookie)
        has_sess = self._has_cookie("SESSDATA")
        self.auth_status = AuthStatus(
            mode="cookie_file",
            has_sessdata=has_sess,
            note="Loaded local Netscape cookie file." if has_sess else "Cookie file loaded without SESSDATA.",
        )

    def _load_cookies_from_browser(self, browser: str) -> None:
        """Use yt-dlp to export cookies to a temporary file, load into memory, and immediately delete."""
        tmp_dir = tempfile.mkdtemp(prefix="bili_ck_")
        tmp_cookie = Path(tmp_dir) / "cookies.txt"
        try:
            cmd = [
                "yt-dlp",
                "--skip-download",
                "--cookies-from-browser",
                browser,
                "--cookies",
                str(tmp_cookie),
                "https://www.bilibili.com/",
            ]
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if tmp_cookie.is_file() and tmp_cookie.stat().st_size > 0:
                self._load_cookie_file(str(tmp_cookie))
                self.auth_status.mode = "browser"
                self.auth_status.note = f"Loaded cookies from browser ({browser})."
            else:
                self.auth_status = AuthStatus(
                    mode="anonymous",
                    has_sessdata=False,
                    note=f"Browser cookie export ({browser}) unavailable; fell back to anonymous mode.",
                )
        finally:
            try:
                if tmp_cookie.exists():
                    tmp_cookie.unlink()
                os.rmdir(tmp_dir)
            except OSError:
                pass

    def _throttle(self) -> None:
        if self.min_interval <= 0:
            return
        elapsed = time.monotonic() - self._last_req_ts
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_req_ts = time.monotonic()

    def _build_headers(self, referer: str = "https://www.bilibili.com/") -> Dict[str, str]:
        return {
            "User-Agent": DEFAULT_UA,
            "Referer": referer,
            "Origin": "https://www.bilibili.com",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip",
        }

    def get_raw(self, url: str, referer: str = "https://www.bilibili.com/") -> bytes:
        self._throttle()
        req = urllib.request.Request(url, headers=self._build_headers(referer=referer))
        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                with self.opener.open(req, timeout=self.timeout) as resp:
                    data = resp.read()
                    if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                        data = gzip.decompress(data)
                    return data
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_err = exc
                if attempt < 2:
                    time.sleep(1.0 * (attempt + 1))
        raise RuntimeError(f"HTTP request failed for {url.split('?')[0]}: {last_err}")

    def get_json(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        use_wbi: bool = False,
        referer: str = "https://www.bilibili.com/",
    ) -> Dict[str, Any]:
        if not self._bootstrapped:
            self.bootstrap()
        query_params: Dict[str, Any] = dict(params or {})
        if use_wbi:
            img_key, sub_key = self.get_wbi_keys()
            query_params = sign_wbi_params(query_params, img_key, sub_key)
        full_url = url
        if query_params:
            full_url = f"{url}?{urllib.parse.urlencode(query_params, quote_via=urllib.parse.quote)}"
        raw = self.get_raw(full_url, referer=referer)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise RuntimeError(f"Invalid JSON from {url}: {exc}")

    def bootstrap(self) -> None:
        """Obtain anonymous buvid3 / b_nut cookies if not already present."""
        self._bootstrapped = True
        if not self._has_cookie("buvid3"):
            try:
                self.get_raw("https://www.bilibili.com/", referer="https://www.bilibili.com/")
            except Exception:
                pass
        if not self._has_cookie("buvid3"):
            try:
                data = json.loads(
                    self.get_raw(
                        "https://api.bilibili.com/x/frontend/finger/spi",
                        referer="https://www.bilibili.com/",
                    ).decode("utf-8")
                )
                b3 = (data.get("data") or {}).get("b_3")
                b4 = (data.get("data") or {}).get("b_4")
                for name, val in (("buvid3", b3), ("buvid4", b4)):
                    if val:
                        cookie = http.cookiejar.Cookie(
                            version=0, name=name, value=val, port=None, port_specified=False,
                            domain=".bilibili.com", domain_specified=True, domain_initial_dot=True,
                            path="/", path_specified=True, secure=False, expires=None,
                            discard=True, comment=None, comment_url=None, rest={}, rfc2109=False,
                        )
                        self.cookie_jar.set_cookie(cookie)
            except Exception:
                pass

    def get_wbi_keys(self) -> Tuple[str, str]:
        if self._wbi_keys is not None:
            return self._wbi_keys
        nav = self.get_json("https://api.bilibili.com/x/web-interface/nav", use_wbi=False)
        wbi_img = ((nav.get("data") or {}).get("wbi_img")) or {}
        img_url = wbi_img.get("img_url", "")
        sub_url = wbi_img.get("sub_url", "")
        if not img_url or not sub_url:
            raise RuntimeError("Failed to obtain Bilibili WBI keys from nav endpoint.")
        self._wbi_keys = (
            extract_wbi_key_from_url(img_url),
            extract_wbi_key_from_url(sub_url),
        )
        return self._wbi_keys
