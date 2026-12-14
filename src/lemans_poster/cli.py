"""Ligne de commande : `lemans-poster fetch` puis `lemans-poster build`."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from .data import fetch, load
from .flags import fetch_flags
from .voitures import fetch_cars, reference_sheets
from .tuiles import tile_a4
from . import render, render_frise


def main() -> None:
    p = argparse.ArgumentParser(prog="lemans-poster")
    p.add_argument("--data", type=Path, default=Path("data"), help="dossier de données")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch", help="télécharger les CSV bruts")
    v = sub.add_parser("voitures", help="télécharger les photos des voitures victorieuses (Wikimedia Commons)")
    v.add_argument("annees", nargs="*", type=int, help="années à traiter (toutes par défaut)")
    v.add_argument("--force", action="store_true", help="re-télécharger les images")
    t = sub.add_parser("tuiles-a4", help="découper le PDF A2 en 4 pages A4 (impression d'essai)")
    t.add_argument("--layout", choices=["colonnes", "frise"], default="frise")
    r = sub.add_parser("voitures-ref", help="planches de référence pour dessiner les icônes")
    r.add_argument("annees", nargs="*", type=int)
    b = sub.add_parser("build", help="générer l'affiche (SVG, PDF, aperçu PNG)")
    b.add_argument("--no-pdf", action="store_true")
    b.add_argument("--layout", choices=["colonnes", "frise"], default="frise")
    b.add_argument("--dpi", type=int, default=72, help="résolution de l'aperçu PNG")
    a = p.parse_args()

    raw = a.data / "raw"
    if a.cmd == "fetch":
        fetch(raw)
        codes = {c for r in load(raw) for e in r.entries for _, c in e.drivers if c}
        fetch_flags(codes, a.data / "flags")
        return

    if a.cmd == "voitures":
        fetch_cars(load(raw), a.data / "voitures", set(a.annees) or None, a.force)
        return

    if a.cmd == "voitures-ref":
        reference_sheets(a.data / "voitures", set(a.annees) or None)
        return

    out = a.data / "out"
    if a.cmd == "tuiles-a4":
        pdf, a4 = out / f"affiche-{a.layout}.pdf", out / f"affiche-{a.layout}-a4.pdf"
        tile_a4(pdf, a4)
        print(f"→ {a4}")
        return

    out.mkdir(parents=True, exist_ok=True)
    mod = render_frise if a.layout == "frise" else render
    svg, warnings = mod.render(load(raw), a.data / "flags")
    stem = f"affiche-{a.layout}"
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
