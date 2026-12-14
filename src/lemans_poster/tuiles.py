"""Découpe de l'affiche A2 en 4 pages A4 (impression d'essai sur imprimante de bureau).

A2 = 2 × 2 A4 exactement. Chaque quart est légèrement réduit pour tenir dans la zone
imprimable (marges non imprimables des imprimantes A4) ; des traits de coupe marquent
le bord du quart, à découper avant d'assembler les 4 feuilles.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

A4_W, A4_H = 595.28, 841.89
MARGE = 17.0  # pt (~6 mm) : hors de la zone non imprimable des imprimantes courantes
TRAIT = 12.0  # longueur des traits de coupe (pt)

NOMS = ["haut gauche", "haut droite", "bas gauche", "bas droite"]


def _postscript(i: int, n: int) -> str:
    col, ligne = i % 2, i // 2
    s = (A4_W - 2 * MARGE) / A4_W
    ox, oy = (A4_W - s * A4_W) / 2, (A4_H - s * A4_H) / 2
    dx, dy = col * A4_W, (1 - ligne) * A4_H  # origine du quart dans l'A2
    x0, y0, x1, y1 = ox, oy, A4_W - ox, A4_H - oy  # bord du quart sur la feuille A4
    g = 2  # écart entre le trait et le bord
    traits = []
    for x in (x0, x1):
        for y in (y0, y1):
            sx = -1 if x == x0 else 1
            sy = -1 if y == y0 else 1
            traits.append(f"{x + sx * g} {y} moveto {sx * TRAIT} 0 rlineto")
            traits.append(f"{x} {y + sy * g} moveto 0 {sy * TRAIT} rlineto")
    label = f"({i + 1}/{n}  {NOMS[i]})"
    return (
        "<< /BeginPage { pop "
        f"{ox} {oy} translate {s} {s} scale {-dx} {-dy} translate "
        f"{dx} {dy} {A4_W} {A4_H} rectclip }} bind "
        "/EndPage { exch pop 2 ne { "
        f"initgraphics newpath 0.3 setlinewidth 0 setgray {' '.join(traits)} stroke "
        f"/Helvetica findfont 6 scalefont setfont {x0 + 2 * TRAIT} {y0 - 8} moveto {label} show "
        "true } { false } ifelse } bind >> setpagedevice"
    )


def tile_a4(pdf: Path, out: Path) -> None:
    """Écrit `out` : 4 pages A4 (haut gauche, haut droite, bas gauche, bas droite)."""
    args = ["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite",
            "-sPAPERSIZE=a4", "-dFIXEDMEDIA", f"-sOutputFile={out}"]
    for i in range(4):
        args += ["-c", _postscript(i, 4), "-f", str(pdf)]
    subprocess.run(args, check=True, capture_output=True)
