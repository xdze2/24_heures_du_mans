"""Chargement des données brutes (dépôt gdsotirov/lemans24) et modèle des courses."""

from __future__ import annotations

import csv
import re
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

RAW_URL = "https://raw.githubusercontent.com/gdsotirov/lemans24/main/db/data/{}"
RAW_FILES = ("races.csv", "circuits.csv", "results_in.csv")

# Statuts de résultat présents dans results_in.csv
STARTED = {"CL", "NC", "DSQ", "DNF"}  # voitures ayant pris le départ

# Catégories d'abandon (ordre = ordre d'affichage dans la barre)
CAUSES = ("moteur", "transmission", "autre", "accident")

_CAUSE_KEYWORDS = [
    # (mot-clé, catégorie) — on retient le mot-clé qui apparaît le plus tôt
    ("fatal accident", "accident"), ("accident", "accident"), ("crash", "accident"),
    ("collision", "accident"), ("contact", "accident"), ("spin", "accident"),
    ("off course", "accident"), ("incident", "accident"), ("out of track", "accident"),
    ("affident", "accident"),
    ("transmis", "transmission"), ("transsmis", "transmission"), ("gearbox", "transmission"),
    ("bearbox", "transmission"), ("clutch", "transmission"), ("driveshaft", "transmission"),
    ("drivetrain", "transmission"), ("differential", "transmission"), ("gear", "transmission"),
    ("rear axle", "transmission"), ("cardan", "transmission"), ("crown wheel", "transmission"),
    ("input shaft", "transmission"), ("shift", "transmission"), ("propshaft", "transmission"),
    ("engine", "moteur"), ("eingine", "moteur"), ("eigine", "moteur"), ("piston", "moteur"),
    ("valve", "moteur"), ("head gasket", "moteur"), ("cylinder", "moteur"),
    ("crankshaft", "moteur"), ("connecting rod", "moteur"), ("camshaft", "moteur"),
    ("turbo", "moteur"), ("supercharger", "moteur"), ("distribution", "moteur"),
    ("distributtion", "moteur"), ("disribution", "moteur"), ("overheat", "moteur"),
    ("misfire", "moteur"), ("oil", "moteur"), ("radiator", "moteur"), ("water", "moteur"),
    ("cooling", "moteur"), ("powertrain", "moteur"), ("compression", "moteur"),
    ("lack of oil", "moteur"), ("fan", "moteur"),
]


def classify_cause(reason: str) -> str:
    r = reason.lower()
    best = None
    for kw, cat in _CAUSE_KEYWORDS:
        i = r.find(kw)
        if i >= 0 and (best is None or i < best[0]):
            best = (i, cat)
    return best[1] if best else "autre"


# Constructeur crédité de la victoire, à partir du nom du châssis
_MARQUES = [
    ("Chenard", "Chenard & Walcker"), ("Bentley", "Bentley"), ("Lorraine", "Lorraine-Dietrich"),
    ("Alfa Romeo", "Alfa Romeo"), ("Lagonda", "Lagonda"), ("Bugatti", "Bugatti"),
    ("Delahaye", "Delahaye"), ("Ferrari", "Ferrari"), ("Talbot", "Talbot-Lago"),
    ("Jaguar", "Jaguar"), ("Mercedes", "Mercedes-Benz"), ("Aston Martin", "Aston Martin"),
    ("Ford", "Ford"), ("Porsche", "Porsche"), ("TWR Porsche", "Porsche"), ("Dauer", "Porsche"),
    ("Matra", "Matra"), ("Mirage", "Mirage"), ("Renault", "Renault-Alpine"),
    ("Rondeau", "Rondeau"), ("Sauber", "Sauber-Mercedes"), ("Mazda", "Mazda"),
    ("Peugeot", "Peugeot"), ("McLaren", "McLaren"), ("BMW", "BMW"), ("Audi", "Audi"),
    ("Toyota", "Toyota"), ("De Cadenet", "De Cadenet"), ("De Tomaso", "De Tomaso"),
    ("Du Pont", "Du Pont"), ("BR Engineering", "BR Engineering"),
]


def marque_of(chassis: str) -> str:
    for prefix, name in _MARQUES:
        if chassis.startswith(prefix):
            return name
    return chassis.split()[0]


_SURNAME_OVERRIDES = {
    '"JJ Lehto" Jyrki Juhani Järvilehto': "JJ Lehto",
    '"John Winter" (Louis Krages)': "« John Winter »",
    "Alessandro Pier Guidi": "Pier Guidi",
}
_PARTICLES = {"de", "da", "di", "van", "von", "der", "le", "la", "del", "dos", "du"}


def surname(full: str) -> str:
    """'Jacky Ickx' -> 'Ickx', 'Nyck de Vries' -> 'de Vries', 'Curzon, Earl Howe' -> 'Earl Howe'."""
    if full in _SURNAME_OVERRIDES:
        return _SURNAME_OVERRIDES[full]
    name = re.sub(r'\s*["“(][^"”)]*["”)]', "", full).strip()
    if "," in name:
        return name.split(",", 1)[1].strip()
    words = name.split()
    i = len(words) - 1
    while i > 1 and words[i - 1].lower() in _PARTICLES:
        i -= 1
    return " ".join(words[i:]) if len(words) > 1 else name


@dataclass
class Entry:
    status: str  # CL, NC, DSQ, DNF, DNS, ...
    pos: int | None
    cls: str
    number: str
    team: str
    drivers: list[tuple[str, str]]  # (nom, pays ISO3)
    chassis: str
    engine: str
    tyres: str
    laps: int | None
    distance: float | None
    reason: str

    @property
    def cause(self) -> str | None:
        if self.status == "DNF":
            return classify_cause(self.reason)
        return None


@dataclass
class Race:
    year: int
    date: str
    cancelled: bool
    cancel_reason: str
    distance_km: float
    laps: int
    circuit_km: float
    entries: list[Entry] = field(default_factory=list)

    @property
    def starters(self) -> list[Entry]:
        return [e for e in self.entries if e.status in STARTED]

    @property
    def classified(self) -> list[Entry]:
        return sorted((e for e in self.entries if e.status == "CL"), key=lambda e: e.pos)

    @property
    def winner(self) -> Entry:
        return self.classified[0]

    @property
    def marque(self) -> str:
        return marque_of(self.winner.chassis)

    @property
    def avg_speed(self) -> float:
        return self.distance_km / 24

    def breakdown(self) -> Counter:
        """Nombre de voitures par issue : CL, NC, DSQ, puis causes d'abandon."""
        c = Counter()
        for e in self.starters:
            c[e.cause or e.status] += 1
        return c


def fetch(raw_dir: Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name in RAW_FILES:
        url = RAW_URL.format(name)
        print(f"↓ {url}")
        with urllib.request.urlopen(url) as resp:
            (raw_dir / name).write_bytes(resp.read())


def _int(s: str) -> int | None:
    try:
        return int(s)
    except ValueError:
        return None


def _float(s: str) -> float | None:
    try:
        return float(s)
    except ValueError:
        return None


def load(raw_dir: Path) -> list[Race]:
    with open(raw_dir / "circuits.csv", encoding="utf-8") as f:
        circuits = [float(r["Length_km"]) for r in csv.DictReader(f)]

    races: dict[int, Race] = {}
    with open(raw_dir / "races.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            y = int(r["Id"])
            races[y] = Race(
                year=y,
                date=r["Event_date"],
                cancelled=r["Cancelled"] == "1",
                cancel_reason=r["Cancellation_reason"],
                distance_km=float(r["Distance_km"] or 0),
                laps=int(r["Laps"] or 0),
                circuit_km=circuits[int(r["Circuit_Id"]) - 1],
            )

    with open(raw_dir / "results_in.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=";"):
            pos = _int(r["Pos"])
            names = r["Drivers"].split("|")
            ctrys = r["DrCtry"].split("|")
            ctrys += [""] * (len(names) - len(ctrys))
            races[int(r["Year"])].entries.append(Entry(
                status="CL" if pos is not None else r["Pos"],
                pos=pos,
                cls=r["Class"],
                number=r["No"],
                team=r["Team"],
                drivers=list(zip(names, ctrys)),
                chassis=r["Chassis"],
                engine=r["Engine"],
                tyres=r["Tyres"],
                laps=_int(r["Laps"]),
                distance=_float(r["Distance"]),
                reason=r["Reason"],
            ))
    return [races[y] for y in sorted(races)]
