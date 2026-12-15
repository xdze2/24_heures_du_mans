"""Mesure de la largeur des textes avec les vraies polices (via Pillow).

Les polices sont dans `polices/` ; fontconfig (donc fc-match et Inkscape) ne voit qu'elles."""

from __future__ import annotations

import os
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

# hérité par les sous-processus : fc-match, inkscape
os.environ["FONTCONFIG_FILE"] = str(Path(__file__).resolve().parent / "polices" / "fonts.conf")

_REF = 1000  # taille de référence pour la mesure


@lru_cache
def _path(pattern: str) -> str:
    out = subprocess.run(["fc-match", "-f", "%{file}", pattern], capture_output=True, text=True)
    return out.stdout.strip()


@lru_cache
def ref_font(family: str, weight: int, italic: bool, condensed: bool) -> ImageFont.FreeTypeFont:
    style = "Italic" if italic else ""
    if family == "Arvo":
        style = ("Bold " if weight >= 600 else "") + style
        f = ImageFont.truetype(_path(f"Arvo:style={style.strip() or 'Regular'}"), _REF)
        return f
    f = ImageFont.truetype(_path(f"{family}:italic={int(italic)}"), _REF)
    try:
        axes = f.get_variation_axes()
        vals = []
        for ax in axes:
            name = ax["name"].lower() if isinstance(ax["name"], str) else ax["name"].decode().lower()
            if name.startswith("w") and "width" in name:
                vals.append(75 if condensed else 100)
            elif "weight" in name:
                vals.append(weight)
            else:
                vals.append(ax["default"])
        f.set_variation_by_axes(vals)
    except OSError:
        pass
    return f


def text_width(text: str, size: float, family: str = "Ubuntu Sans", weight: int = 400,
               italic: bool = False, condensed: bool = True) -> float:
    """Largeur en unités du document (mm) pour une taille de police `size` (mm)."""
    return ref_font(family, weight, italic, condensed).getlength(text) * size / _REF


@lru_cache
def cap_ratio(family: str, weight: int = 400) -> float:
    """Hauteur des capitales / taille de police (pour aligner des tailles différentes)."""
    f = ref_font(family, weight, False, False)
    top, bottom = f.getbbox("H")[1], f.getbbox("H")[3]
    return (bottom - top) / _REF


def font_face(family: str) -> str:
    """Règle @font-face avec la police intégrée (base64) : le SVG s'affiche partout,
    même là où la police n'est pas installée."""
    import base64
    data = base64.b64encode(open(_path(family), "rb").read()).decode()
    return (f"@font-face {{ font-family: '{family}'; "
            f"src: url(data:font/ttf;base64,{data}) format('truetype'); }}")
