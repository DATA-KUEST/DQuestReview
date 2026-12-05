"""The desktop app's automatic sign-in must never be reachable through a tunnel or proxy."""
import sys
import time
from types import SimpleNamespace

import pytest

from tests.test_app import client  # noqa: F401  (fixture re-export)


def req(peer="127.0.0.1", **headers):
    h = {k.replace("_", "-").lower(): v for k, v in headers.items()}
    return SimpleNamespace(client=SimpleNamespace(host=peer), headers=h)


def test_is_local_rejects_proxied_requests():
    from dquest.api2 import _is_local
    assert _is_local(req(host="127.0.0.1:8765"))
    assert _is_local(req(host="localhost:8765"))
    assert _is_local(req(peer="::1", host="[::1]:8765"))
    # another computer on the network
    assert not _is_local(req(peer="192.168.1.20", host="192.168.1.5:8765"))
    # a tunnel connects from loopback but carries the public host name and/or forwarding headers
    assert not _is_local(req(host="abc-def.trycloudflare.com"))
    assert not _is_local(req(host="127.0.0.1:8765", cf_connecting_ip="203.0.113.9"))
    assert not _is_local(req(host="127.0.0.1:8765", x_forwarded_for="203.0.113.9"))
    assert not _is_local(req(host="localhost", forwarded="for=203.0.113.9"))
    # DNS rebinding: an outside page that resolves its own name to 127.0.0.1
    assert not _is_local(req(host="evil.example:8765"))
    assert not _is_local(SimpleNamespace(client=None, headers={}))


def test_tunnel_forces_invite_only_and_needs_local(client, monkeypatch):
    from dquest import tunnel
    monkeypatch.setenv("DQUEST_DESKTOP", "1")
    monkeypatch.delenv("DQUEST_REGISTRATION", raising=False)
    assert client.get("/api/registration").json()["mode"] == "open"
    monkeypatch.setitem(tunnel._state, "status", "on")
    assert client.get("/api/registration").json()["mode"] == "invite"
    assert client.post("/api/register", json={"username": "stranger", "password": "secret123"}).status_code == 403
    # remote callers can neither control the tunnel nor see machine details
    assert client.get("/api/desktop/tunnel").status_code == 403
    assert client.delete("/api/desktop/tunnel").status_code in (401, 403)
    assert client.get("/api/desktop").json() == {"desktop": True, "local": False}
    assert client.post("/api/local-session").status_code == 404
    monkeypatch.setitem(tunnel._state, "status", "off")


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell-script stand-in for cloudflared")
def test_tunnel_start_parses_url_and_stops(tmp_path, monkeypatch):
    from dquest import tunnel
    fake = tmp_path / "cloudflared"
    fake.write_text("#!/bin/sh\necho 'INF Requesting new quick Tunnel'\n"
                    "echo '|  https://quiet-river-1234.trycloudflare.com  |'\nexec sleep 30\n")
    fake.chmod(0o755)
    monkeypatch.setattr(tunnel.shutil, "which", lambda name: str(fake))
    tunnel.start(8765, tmp_path)
    for _ in range(100):
        if tunnel.state()["status"] == "on":
            break
        time.sleep(0.05)
    st = tunnel.state()
    assert st["status"] == "on" and st["url"] == "https://quiet-river-1234.trycloudflare.com"
    assert tunnel.active()
    tunnel.stop()
    assert tunnel.state()["status"] == "off" and not tunnel.active()


def test_tunnel_reports_a_failed_start(tmp_path, monkeypatch):
    from dquest import tunnel
    monkeypatch.setattr(tunnel.shutil, "which", lambda name: None)
    monkeypatch.setattr(tunnel, "_asset", lambda: None)   # e.g. macOS without cloudflared installed
    tunnel.start(8765, tmp_path)
    for _ in range(100):
        if tunnel.state()["status"] == "error":
            break
        time.sleep(0.05)
    assert tunnel.state()["status"] == "error" and "cloudflared" in tunnel.state()["error"]
    tunnel.stop()
