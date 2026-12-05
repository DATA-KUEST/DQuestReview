"""Share the desktop app online for testing through a Cloudflare quick tunnel.

A quick tunnel gives this computer a temporary public https://….trycloudflare.com address, with
no account and no router changes. It is meant for testing: the address changes each time and
works only while DQuestReview runs. While it is on, sign-up is invite-only (main.registration_mode)
and requests that arrive through it are never treated as "the person at this computer"
(api2._is_local), so remote visitors must sign in.
"""
import atexit
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import threading
import urllib.request
from collections import deque
from pathlib import Path

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
BASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/"

_lock = threading.Lock()
_state = {"status": "off", "url": "", "error": "", "progress": 0}
_proc = None
_log = deque(maxlen=30)


def state() -> dict:
    return dict(_state)


def active() -> bool:
    return _state["status"] in ("downloading", "starting", "on")


def _asset():
    sysname, machine = platform.system(), platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sysname == "Windows":
        return "cloudflared-windows-amd64.exe"          # also runs on Windows on ARM (emulated)
    if sysname == "Linux":
        return "cloudflared-linux-arm64" if arm else "cloudflared-linux-amd64"
    return None                                         # macOS: install with Homebrew


def binary(tools_dir: Path):
    """Path to cloudflared: one already installed, or the copy we downloaded earlier."""
    found = shutil.which("cloudflared")
    if found:
        return Path(found)
    name = "cloudflared.exe" if platform.system() == "Windows" else "cloudflared"
    p = tools_dir / name
    return p if p.exists() else None


def _download(tools_dir: Path) -> Path:
    asset = _asset()
    if not asset:
        raise RuntimeError("Automatic download is not available on this system. Install cloudflared "
                           "(on a Mac: brew install cloudflared) and try again.")
    tools_dir.mkdir(parents=True, exist_ok=True)
    dest = tools_dir / ("cloudflared.exe" if asset.endswith(".exe") else "cloudflared")
    part = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(BASE + asset, headers={"User-Agent": "DQuestReview"})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as out:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total:
                _state["progress"] = int(done * 100 / total)
    if done < 1_000_000:
        part.unlink(missing_ok=True)
        raise RuntimeError("The tunnel program did not download completely. Check the internet connection.")
    part.replace(dest)
    if os.name != "nt":
        dest.chmod(dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return dest


def _run(port: int, tools_dir: Path):
    global _proc
    try:
        exe = binary(tools_dir)
        if exe is None:
            _state.update(status="downloading", progress=0)
            exe = _download(tools_dir)
        if _state["status"] == "off":      # stopped while downloading
            return
        _state.update(status="starting")
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        p = subprocess.Popen([str(exe), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             text=True, errors="replace", creationflags=flags)
        with _lock:
            _proc = p
        for line in p.stdout:
            _log.append(line.rstrip())
            m = URL_RE.search(line)
            if m and not _state["url"]:
                _state.update(status="on", url=m.group(0))
        code = p.wait()
        if _state["status"] != "off":
            tail = " ".join(_log)[-300:]
            _state.update(status="error", url="", error=f"The tunnel stopped (code {code}). {tail}".strip())
    except Exception as e:  # noqa: BLE001 - shown to the user
        _state.update(status="error", url="", error=str(e))
    finally:
        with _lock:
            _proc = None


def start(port: int, tools_dir: Path) -> dict:
    with _lock:
        if active():
            return state()
        _log.clear()
        _state.update(status="starting", url="", error="", progress=0)
    threading.Thread(target=_run, args=(port, tools_dir), daemon=True).start()
    return state()


def stop() -> dict:
    with _lock:
        _state.update(status="off", url="", error="", progress=0)
        p = _proc
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
    return state()


atexit.register(stop)
