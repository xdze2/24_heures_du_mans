"""Ligne de commande : `lemans-poster fetch` puis `lemans-poster build`."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from .data import fetch, load
from .flags import fetch_flags
from . import render, render_frise


def main() -> None:
    p = argparse.ArgumentParser(prog="lemans-poster")
    p.add_argument("--data", type=Path, default=Path("data"), help="dossier de données")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch", help="télécharger les CSV bruts")
    b = sub.add_parser("build", help="générer l'affiche (SVG, PDF, aperçu PNG)")
    b.add_argument("--no-pdf", action="store_true")
    b.add_argument("--layout", choices=["colonnes", "frise"], default="frise")
    b.add_argument("--fonts", choices=list(render_frise.FONTSETS), default="alfa",
                   help="jeu de polices (mise en page frise)")
    b.add_argument("--dpi", type=int, default=72, help="résolution de l'aperçu PNG")
    a = p.parse_args()

    raw = a.data / "raw"
    if a.cmd == "fetch":
        fetch(raw)
        codes = {c for r in load(raw) for e in r.entries for _, c in e.drivers if c}
        fetch_flags(codes, a.data / "flags")
        return

    out = a.data / "out"
    out.mkdir(parents=True, exist_ok=True)
    mod = render_frise if a.layout == "frise" else render
    render_frise.use_fonts(a.fonts)
    svg, warnings = mod.render(load(raw), a.data / "flags")
    stem = f"affiche-{a.layout}" + (f"-{a.fonts}" if a.layout == "frise" else "")
    svg_path = out / f"{stem}.svg"
    svg_path.write_text(svg, encoding="utf-8")
    for w in warnings:
        print("·", w)
    print(f"→ {svg_path}")

    png = out / f"apercu-{stem[8:]}.png"
    subprocess.run(["inkscape", str(svg_path), "--export-type=png", f"--export-dpi={a.dpi}",
                    "-o", str(png)], check=True, capture_output=True)
    print(f"→ {png}")
    if not a.no_pdf:
        pdf = out / f"{stem}.pdf"
        subprocess.run(["inkscape", str(svg_path), "--export-type=pdf", "--export-text-to-path",
                        "-o", str(pdf)], check=True, capture_output=True)
        print(f"→ {pdf}")
