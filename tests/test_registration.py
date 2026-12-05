import pytest

from tests.test_app import auth, client  # noqa: F401  (fixture re-export)

PW = "secret123"


def reg(client, name, invite=None):
    body = {"username": name, "password": PW}
    if invite:
        body["invite"] = invite
    return client.post("/api/register", json=body)


def test_open_mode_is_default(client, monkeypatch):
    monkeypatch.delenv("DQUEST_REGISTRATION", raising=False)
    assert client.get("/api/registration").json() == {"mode": "open"}
    assert reg(client, "alice").status_code == 200
    # the first account is the site admin; later ones are not
    assert reg(client, "bob").json()["user"]["is_admin"] is False
    a = client.post("/api/login", json={"username": "alice", "password": PW}).json()
    assert a["user"]["is_admin"] is True


def test_invite_mode(client, monkeypatch):
    from dquest import admin
    monkeypatch.setenv("DQUEST_REGISTRATION", "invite")
    # nobody can sign up without a code, not even the first person: the setup script creates the admin
    r = reg(client, "intruder")
    assert r.status_code == 403 and "invite" in r.json()["detail"]
    monkeypatch.setattr(admin, "_password", lambda *a: "adminpass1")
    assert admin.main(["create-admin", "Admin"]) == 0
    assert admin.main(["has-admin"]) == 0
    h = {"Authorization": "Bearer " + client.post("/api/login", json={"username": "admin", "password": "adminpass1"}).json()["token"]}
    assert client.get("/api/me", headers=h).json()["is_admin"] is True

    inv = client.post("/api/invites", headers=h, json={"note": "Jane"}).json()
    assert reg(client, "jane", "wrong-code").status_code == 403
    r = reg(client, "jane", inv["code"])
    assert r.status_code == 200, r.text
    jane = {"Authorization": f"Bearer {r.json()['token']}"}
    # single use
    assert reg(client, "mallory", inv["code"]).status_code == 403
    listed = client.get("/api/invites", headers=h).json()["invites"]
    assert listed[0]["used_by"] == "jane" and not listed[0]["active"]
    # only admins manage invites
    assert client.get("/api/invites", headers=jane).status_code == 403
    assert client.post("/api/invites", headers=jane, json={}).status_code == 403
    # revoke an unused code
    inv2 = client.post("/api/invites", headers=h, json={}).json()
    client.delete(f"/api/invites/{inv2['code']}", headers=h)
    assert reg(client, "late", inv2["code"]).status_code == 403
    # expired codes are refused
    from dquest import db
    inv3 = client.post("/api/invites", headers=h, json={}).json()
    db.execute("UPDATE invites SET expires_at=datetime('now','-1 day') WHERE code=?", (inv3["code"],))
    assert reg(client, "slow", inv3["code"]).status_code == 403


def test_closed_and_misspelt_modes(client, monkeypatch):
    monkeypatch.setenv("DQUEST_REGISTRATION", "closed")
    assert reg(client, "x1").status_code == 403
    monkeypatch.setenv("DQUEST_REGISTRATION", "invte")   # typo fails safe to invite-only
    assert client.get("/api/registration").json()["mode"] == "invite"
    assert reg(client, "x2").status_code == 403


def test_admin_cli_password_and_backup(client, monkeypatch, tmp_path, capsys):
    from dquest import admin, db
    monkeypatch.delenv("DQUEST_REGISTRATION", raising=False)
    auth(client, "carol")
    monkeypatch.setattr(admin, "_password", lambda *a: "newpass99")
    assert admin.main(["set-password", "carol"]) == 0
    assert client.post("/api/login", json={"username": "carol", "password": "newpass99"}).status_code == 200
    out = tmp_path / "bk"
    assert admin.main(["backup", str(out), "2"]) == 0
    assert len(list(out.glob("dquest-*.db"))) == 1
    with pytest.raises(SystemExit):
        admin.main(["set-password", "nobody"])
    assert admin.main(["invite", "for", "Dan"]) == 0
    assert "Invite code:" in capsys.readouterr().out
    assert db.row("SELECT note FROM invites")["note"] == "for Dan"
