# PyInstaller spec for the DQuestReview desktop app.
# Build (from the repository root):  pyinstaller packaging/DQuestReview.spec --noconfirm
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent
hidden = (collect_submodules("uvicorn") + collect_submodules("dquest")
          + ["sklearn.utils._typedefs", "sklearn.utils._heap", "sklearn.utils._sorting", "sklearn.utils._vector_sentinel",
             "sklearn.neighbors._partition_nodes", "scipy.special.cython_special", "multipart", "python_multipart"])

a = Analysis(
    [str(ROOT / "run_dquest.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "dquest" / "static"), "dquest/static")],
    hiddenimports=hidden,
    excludes=["matplotlib", "pandas", "IPython", "pytest", "PyQt5", "PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DQuestReview",
          console=False, icon=str(ROOT / "dquest" / "static" / "dquest.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="DQuestReview")
