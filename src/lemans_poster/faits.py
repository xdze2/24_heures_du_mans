"""Faits marquants : anecdotes rédigées (faits.toml) + étiquettes calculées depuis les données."""

from __future__ import annotations

import tomllib
from collections import Counter
from importlib import resources

from .data import Race, marque_of, surname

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


# --- Faits « de remplissage » : affichés seulement s'il reste de la place -------------
# (priorité, texte) : plus la priorité est petite, plus le fait passe tôt.
def de(nom: str, article: str = "") -> str:
    """« de Porsche », « d'Alfa Romeo », « de la Jaguar », « de l'Alfa Romeo 8C »."""
    voyelle = nom[:1].upper() in "AEIOUYÉ"
    if article:
        return f"de l'{nom}" if voyelle else f"de {article} {nom}"
    return f"d'{nom}" if voyelle else f"de {nom}"


def extras(races: list[Race]) -> dict[int, list[tuple[int, str]]]:
    """Faits secondaires calculés : doublés/triplés, débuts des futurs vainqueurs
    (constructeurs et modèles), écart à l'arrivée."""
    held = [r for r in races if not r.cancelled]
    out: dict[int, list[tuple[int, str]]] = {r.year: [] for r in held}

    for r in held:
        top = [marque_of(e.chassis) for e in r.classified[:3]]
        if len(top) == 3 and len(set(top)) == 1:
            out[r.year].append((1, f"triplé {top[0]}"))
        elif len(top) >= 2 and top[0] == top[1]:
            out[r.year].append((3, f"doublé {top[0]}"))

    # débuts d'un constructeur ou d'un modèle qui gagnera plus tard
    first_m: dict[str, int] = {}
    first_c: dict[str, int] = {}
    for r in held:
        for e in r.starters:
            first_m.setdefault(marque_of(e.chassis), r.year)
            first_c.setdefault(e.chassis, r.year)
    win_m: dict[str, int] = {}
    win_c: dict[str, int] = {}
    for r in held:
        win_m.setdefault(r.marque, r.year)
        win_c.setdefault(r.winner.chassis, r.year)
    for m, y in win_m.items():
        d = first_m[m]
        if d < y and d > held[0].year:
            out[d].append((2, f"débuts {de(m)}, vainqueur en {y}"))
    for c, y in win_c.items():
        d = first_c[c]
        if y - d >= 2:           # l'année d'avant : sans intérêt
            out[d].append((2, f"débuts {de(c, 'la')}, victorieuse en {y}"))

    for r in held:
        c = r.classified
        if len(c) > 1 and c[0].laps is not None and c[1].laps is not None:
            gap = c[0].laps - c[1].laps
            if gap == 0:
                out[r.year].append((3, "le 2e finit dans le même tour"))
            elif gap >= 10:
                out[r.year].append((3, f"{gap} tours d'avance sur le 2e"))
    return out
