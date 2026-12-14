"""Faits marquants : anecdotes rédigées (faits.toml) + étiquettes calculées depuis les données."""

from __future__ import annotations

import tomllib
from collections import Counter
from importlib import resources

from .data import Race, surname

PAYS = {
    "ARG": "argentin", "AUS": "australien", "AUT": "autrichien", "BEL": "belge",
    "CAN": "canadien", "CHE": "suisse", "CHN": "chinois", "DEU": "allemand",
    "DNK": "danois", "ESP": "espagnol", "FIN": "finlandais", "FRA": "français",
    "GBR": "britannique", "ITA": "italien", "JPN": "japonais", "MCO": "monégasque",
    "MEX": "mexicain", "NLD": "néerlandais", "NZL": "néo-zélandais", "POL": "polonais",
    "SWE": "suédois", "USA": "américain",
}


def curated() -> dict[int, dict]:
    text = resources.files(__package__).joinpath("faits.toml").read_text(encoding="utf-8")
    return {int(k): v for k, v in tomllib.loads(text).items()}


def ordinal(n: int) -> str:
    return "1re" if n == 1 else f"{n}e"


def auto_tags(races: list[Race]) -> dict[int, list[str]]:
    """Étiquettes courtes par année, calculées depuis les résultats."""
    held = [r for r in races if not r.cancelled]
    tags: dict[int, list[str]] = {r.year: [] for r in held}

    # 1re victoire d'un constructeur (s'il en a gagné plusieurs : sinon c'est évident)
    marque_wins = Counter(r.marque for r in held)
    seen: set[str] = set()
    for r in held:
        if r.marque not in seen:
            seen.add(r.marque)
            if marque_wins[r.marque] > 1:
                tags[r.year].append(f"1re victoire {r.marque}")

    # Record de victoires pour un pilote (à partir de 3)
    wins: Counter = Counter()
    record = 0
    for r in held:
        for name, _ in r.winner.drivers:
            wins[name] += 1
            if wins[name] > record:
                record = wins[name]
                if record >= 3:
                    tags[r.year].append(f"{surname(name)} : {ordinal(record)} victoire, record")

    # 1er vainqueur d'une nationalité (à partir de 1930 : avant, tout est « premier »)
    seen_c: set[str] = set()
    for r in held:
        new = []
        for _, c in r.winner.drivers:
            if c and c not in seen_c:
                seen_c.add(c)
                new.append(c)
        if r.year >= 1930:
            for c in new:
                tags[r.year].append(f"1er vainqueur {PAYS.get(c, c)}")

    # Record de distance tenu au moins 10 ans
    best = 0.0
    recs = []
    for r in held:
        if r.distance_km > best:
            best = r.distance_km
            recs.append(r.year)
    for i, y in enumerate(recs):
        until = recs[i + 1] if i + 1 < len(recs) else None
        if until is None:
            tags[y].append("record de distance")
        elif until - y >= 10:
            tags[y].append(f"record de distance, tenu jusqu'en {until}")

    return tags
