#!/usr/bin/env python3
"""Cross-platform Lambda deployment packager (produces backend/dist/flatmatch_backend.zip)."""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "backend" / "src"
OUT_ZIP = ROOT / "backend" / "dist" / "flatmatch_backend.zip"


def build_package() -> Path:
    OUT_ZIP.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SRC_DIR.rglob("*")):
            if path.is_dir() or "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            arcname = path.relative_to(SRC_DIR).as_posix()
            zf.write(path, arcname)
    return OUT_ZIP


if __name__ == "__main__":
    out = build_package()
    size_kb = out.stat().st_size / 1024
    print(f"Created {out} ({size_kb:.1f} KB)")
