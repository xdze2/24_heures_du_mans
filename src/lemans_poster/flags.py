"""Drapeaux (projet flag-icons, licence MIT) intégrés comme <symbol> SVG."""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path

FLAG_URL = "https://raw.githubusercontent.com/lipis/flag-icons/main/flags/4x3/{}.svg"

ISO3_TO_2 = {
    "ARG": "ar", "AUS": "au", "AUT": "at", "BEL": "be", "BRA": "br", "CAN": "ca", "CHE": "ch",
    "CHN": "cn", "CZE": "cz", "DEU": "de", "DNK": "dk", "ESP": "es", "FIN": "fi", "FRA": "fr",
    "GBR": "gb", "IRL": "ie", "ITA": "it", "JPN": "jp", "MCO": "mc", "MEX": "mx", "NLD": "nl",
    "NZL": "nz", "POL": "pl", "PRT": "pt", "SWE": "se", "USA": "us", "ZAF": "za",
}


def fetch_flags(codes: set[str], flag_dir: Path) -> None:
    flag_dir.mkdir(parents=True, exist_ok=True)
    for c3 in sorted(codes):
        c2 = ISO3_TO_2.get(c3)
        if not c2 or (flag_dir / f"{c2}.svg").exists():
            continue
        print(f"↓ drapeau {c2}")
        with urllib.request.urlopen(FLAG_URL.format(c2)) as resp:
            (flag_dir / f"{c2}.svg").write_bytes(resp.read())


def flag_symbols(flag_dir: Path) -> tuple[str, set[str]]:
    """Renvoie le bloc <defs> et l'ensemble des codes ISO3 disponibles."""
    defs, available = [], set()
    for c3, c2 in ISO3_TO_2.items():
        p = flag_dir / f"{c2}.svg"
        if not p.exists():
            continue
        src = p.read_text(encoding="utf-8")
        if re.search(r"<script|<image|\son\w+\s*=", src, re.I):
            continue  # fichier téléchargé : on refuse tout contenu actif
        m = re.search(r"<svg[^>]*viewBox=\"([^\"]+)\"[^>]*>(.*)</svg>", src, re.S)
        if not m:
            continue
        defs.append(f'<symbol id="flag-{c3}" viewBox="{m.group(1)}">{m.group(2)}</symbol>')
        available.add(c3)
    return "<defs>" + "".join(defs) + "</defs>", available
