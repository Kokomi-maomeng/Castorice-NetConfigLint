"""Real QFont fallback stacks shared by QML and every native control."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, Slot
from PySide6.QtGui import QFont, QFontDatabase


@lru_cache(maxsize=1)
def load_fonts() -> None:
    for path in (Path(__file__).parents[1] / "resources" / "fonts").glob("*.ttf"):
        if QFontDatabase.addApplicationFont(str(path)) < 0:
            raise RuntimeError(f"Could not load bundled font: {path.name}")


def make_font(size: int, weight: int = 400) -> QFont:
    font = QFont()
    candidates = ["Noto Sans SC", "Roboto", "Segoe UI", "sans-serif"]
    available = set(QFontDatabase.families())
    families = [name for name in candidates if name in available]
    font.setFamilies(families)
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(weight))
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return font


class FontPalette(QObject):
    def _get_fonts(self) -> dict[str, Any]:
        fonts = {
            "display": make_font(34, 600),
            "title": make_font(22, 600),
            "subtitle": make_font(17, 600),
            "body": make_font(15),
            "label": make_font(15, 600),
            "caption": make_font(13),
            "code": make_font(15),
        }
        return fonts

    fonts = Property("QVariantMap", _get_fonts, constant=True)  # type: ignore[arg-type]

    @Slot(int, result=QFont)
    def editorFont(self, size: int) -> QFont:
        return make_font(size)
