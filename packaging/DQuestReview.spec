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

# Publisher and version details shown in the file's Properties → Details. Programs without them
# look more suspicious to antivirus heuristics. CI sets DQUEST_VERSION (e.g. "1.0.0-beta.2").
import os
import re
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                 VarFileInfo, VarStruct, VSVersionInfo)

VERSION = os.environ.get("DQUEST_VERSION", "1.0.0")
nums = [int(n) for n in re.findall(r"\d+", VERSION)][:4]
nums += [0] * (4 - len(nums))
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=tuple(nums), prodvers=tuple(nums), mask=0x3F, flags=0x0, OS=0x40004,
                      fileType=0x1, subtype=0x0, date=(0, 0)),
    kids=[StringFileInfo([StringTable("040904B0", [
        StringStruct("CompanyName", "Data Quest Consults Ltd"),
        StringStruct("FileDescription", "DQuestReview - evidence synthesis and systematic review software"),
        StringStruct("FileVersion", VERSION),
        StringStruct("InternalName", "DQuestReview"),
        StringStruct("LegalCopyright", "Copyright (c) 2026 Data Quest Consults Ltd. All rights reserved."),
        StringStruct("OriginalFilename", "DQuestReview.exe"),
        StringStruct("ProductName", "DQuestReview"),
        StringStruct("ProductVersion", VERSION),
    ])]), VarFileInfo([VarStruct("Translation", [0x0409, 1200])])],
)

exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DQuestReview",
          console=False, icon=str(ROOT / "dquest" / "static" / "dquest.ico"),
          version=version_info, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="DQuestReview")
