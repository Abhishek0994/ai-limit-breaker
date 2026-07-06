"""Generate assets/ailimitbreaker.ico from the in-app logo drawing."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtGui import QGuiApplication  # noqa: E402

from clickpilot.theme import logo_pixmap  # noqa: E402


def main() -> int:
    app = QGuiApplication(sys.argv)
    assets = Path(__file__).resolve().parents[1] / "assets"
    assets.mkdir(exist_ok=True)
    target = assets / "ailimitbreaker.ico"
    pixmap = logo_pixmap(256)
    if not pixmap.save(str(target), "ICO"):
        print("Failed to write", target)
        return 1
    print("Wrote", target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
