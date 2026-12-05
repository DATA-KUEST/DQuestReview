"""Server administration from the command line.

    python -m dquest.admin create-admin USERNAME     create the administrator account (asks for a password)
    python -m dquest.admin make-admin USERNAME       give an existing account admin rights
    python -m dquest.admin set-password USERNAME     reset someone's password (signs them out everywhere)
    python -m dquest.admin invite [NOTE]             print a new invite code
    python -m dquest.admin users                     list accounts
    python -m dquest.admin has-admin                 exit code 0 if an admin account exists
    python -m dquest.admin backup [FOLDER] [KEEP]    copy the database safely (default: DATA/backups, keep 14)

Set DQUEST_DATA (and DQUEST_DB, if used) the same way as for the server.
"""
import datetime as dt
import getpass
import sqlite3
import sys
from pathlib import Path

from fastapi import HTTPException

from . import db
from . import main as M


def _password(prompt="Password: "):
    while True:
        pw = getpass.getpass(prompt)
        if len(pw) < 8:
            print("Use at least 8 characters.")
            continue
        if getpass.getpass("Repeat password: ") != pw:
            print("The passwords do not match.")
            continue
        return pw


def _user(username):
    u = db.row("SELECT * FROM users WHERE username=?", (username.strip().lower(),))
    if not u:
        sys.exit(f"No account called {username!r}.")
    return u


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, rest = a[0], a[1:]
    if cmd == "create-admin":
        name = rest[0] if rest else input("Admin username: ").strip()
        try:
            uid = M.create_user(name, _password(), name, admin=True)
        except HTTPException as e:
            sys.exit(e.detail)
        print(f"Admin account {name.lower()!r} created (id {uid}). Sign in on the website with it.")
    elif cmd == "make-admin":
        u = _user(rest[0])
        db.execute("UPDATE users SET is_admin=1 WHERE id=?", (u["id"],))
        print(f"{u['username']} is now an admin.")
    elif cmd == "set-password":
        u = _user(rest[0])
        db.execute("UPDATE users SET pw_hash=? WHERE id=?", (M._hash_pw(_password("New password: ")), u["id"]))
        db.execute("DELETE FROM sessions WHERE user_id=?", (u["id"],))
        print(f"Password changed for {u['username']}.")
    elif cmd == "invite":
        admin = db.row("SELECT id FROM users WHERE is_admin=1 ORDER BY id") or db.row("SELECT MIN(id) AS id FROM users")
        code = M.secrets.token_urlsafe(9)
        db.execute("INSERT INTO invites(code, note, created_by, expires_at) VALUES (?,?,?,datetime('now', ?))",
                   (code, " ".join(rest)[:200], admin["id"] if admin else None, f"+{M.INVITE_DAYS} days"))
        print(f"Invite code: {code}  (single use, valid {M.INVITE_DAYS} days)")
        print("The person opens the website, clicks 'Create an account' and enters this code.")
    elif cmd == "users":
        for u in db.rows("SELECT id, username, display_name, created_at FROM users ORDER BY id"):
            flag = "  [admin]" if M.is_admin(u["id"]) else ""
            print(f"{u['id']:>4}  {u['username']:<24} {u['display_name']:<28} {u['created_at']}{flag}")
    elif cmd == "has-admin":
        return 0 if db.row("SELECT 1 FROM users WHERE is_admin=1") else 1
    elif cmd == "backup":
        folder = Path(rest[0]) if rest else db.db_path().parent / "backups"
        keep = int(rest[1]) if len(rest) > 1 else 14
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / f"dquest-{dt.datetime.now():%Y%m%d-%H%M}.db"
        src = sqlite3.connect(str(db.db_path()))
        out = sqlite3.connect(str(dest))
        with out:
            src.backup(out)
        out.close()
        src.close()
        old = sorted(folder.glob("dquest-*.db"))[:-keep] if keep > 0 else []
        for f in old:
            f.unlink()
        print(f"Backed up to {dest}" + (f" (removed {len(old)} older)" if old else ""))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
