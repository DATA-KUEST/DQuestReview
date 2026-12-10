"""DQuestReview desktop launcher (Windows, also works on macOS/Linux).

Starts the local server, opens the review in the default browser and shows a small control window.
All data lives in one folder (%APPDATA%\\DQuestReview on Windows) so it can be backed up, or later
moved to a shared server: copy dquest.db and the pdfs folder.
"""
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

APP = "DQuestReview"


def data_dir() -> Path:
    if os.environ.get("DQUEST_DATA"):
        d = Path(os.environ["DQUEST_DATA"])
    elif sys.platform == "win32":
        d = Path(os.environ.get("APPDATA", Path.home())) / APP
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Application Support" / APP
    else:
        d = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP
    d.mkdir(parents=True, exist_ok=True)
    return d


def _port_free(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def _already_running(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/desktop", timeout=1.5) as r:
            return b'"desktop":true' in r.read().replace(b" ", b"")
    except Exception:
        return False


def main():
    os.environ["DQUEST_DESKTOP"] = "1"
    os.environ["DQUEST_DATA"] = str(data_dir())
    os.environ.setdefault("DQUEST_DB", str(Path(os.environ["DQUEST_DATA"]) / "dquest.db"))

    from dquest import db  # imported after env is set
    from dquest.main import app

    share = db.get_setting("share_lan", "0") == "1"
    host = "0.0.0.0" if share else "127.0.0.1"
    port = int(os.environ.get("DQUEST_PORT", "8765"))
    if _already_running(port):  # second launch: just open the browser
        webbrowser.open(f"http://127.0.0.1:{port}/")
        return
    if not _port_free(host, port):
        with socket.socket() as s:
            s.bind((host, 0))
            port = s.getsockname()[1]
    os.environ["DQUEST_PORT"] = str(port)
    url = f"http://127.0.0.1:{port}/"

    import uvicorn
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning", log_config=None))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)

    try:
        _window(url, share, port, server)
    except Exception:  # no Tk available (e.g. headless): run until Ctrl+C
        print(f"{APP} is running at {url}  (press Ctrl+C to quit)")
        try:
            while t.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
    from dquest import tunnel
    tunnel.stop()          # never leave the public tunnel running after DQuestReview closes
    server.should_exit = True
    t.join(timeout=5)


def _lan_addresses():
    out = set()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))  # no traffic is sent; picks the outbound interface
            out.add(s.getsockname()[0])
    except OSError:
        pass
    try:
        for a in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not a.startswith("127."):
                out.add(a)
    except OSError:
        pass
    return sorted(out)


def _window(url, share, port, server):
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title(APP)
    root.resizable(False, False)
    ico = Path(__file__).parent / "static" / "dquest.ico"
    if ico.exists() and sys.platform == "win32":
        try:
            root.iconbitmap(str(ico))
        except tk.TclError:
            pass
    png = Path(__file__).parent / "static" / "dquest-icon-64.png"
    logo = None
    if png.exists():
        try:
            root._icon = tk.PhotoImage(file=str(png))
            root.iconphoto(True, root._icon)
            logo = tk.PhotoImage(file=str(png.with_name("dquest-icon-40.png")))
        except tk.TclError:
            logo = None
    f = ttk.Frame(root, padding=16)
    f.grid()
    ttk.Label(f, text=("  " + APP) if logo else APP, font=("Segoe UI", 14, "bold"), image=logo or "", compound="left").grid(
        row=0, column=0, columnspan=2, sticky="w")
    root._logo = logo  # keep a reference so Tk doesn't drop the image
    ttk.Label(f, text=f"Running at {url}").grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
    if share:
        addrs = ", ".join(f"http://{a}:{port}" for a in _lan_addresses()) or "(no network address found)"
        ttk.Label(f, text=f"Shared on your network: {addrs}", wraplength=420).grid(row=2, column=0, columnspan=2, sticky="w")
    ttk.Label(f, text=f"Data folder: {os.environ['DQUEST_DATA']}", foreground="#666", wraplength=420).grid(
        row=3, column=0, columnspan=2, sticky="w", pady=(4, 10))
    ttk.Button(f, text="Open DQuestReview", command=lambda: webbrowser.open(url)).grid(row=4, column=0, sticky="w")
    ttk.Button(f, text="Open data folder", command=lambda: _open_folder(os.environ["DQUEST_DATA"])).grid(row=4, column=1, sticky="w", padx=8)
    ttk.Label(f, text="Closing this window stops DQuestReview.", foreground="#666").grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))

    def quit_():
        server.should_exit = True
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", quit_)
    ttk.Button(f, text="Quit", command=quit_).grid(row=6, column=1, sticky="e", pady=(8, 0))
    root.mainloop()


def _open_folder(p):
    if sys.platform == "win32":
        os.startfile(p)  # noqa
    elif sys.platform == "darwin":
        os.system(f'open "{p}"')
    else:
        os.system(f'xdg-open "{p}" >/dev/null 2>&1 &')


if __name__ == "__main__":
    main()
