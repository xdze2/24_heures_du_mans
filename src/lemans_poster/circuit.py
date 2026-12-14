"""Tracé du circuit des 24 Heures (configuration actuelle, 13,626 km), d'après OpenStreetMap.

`fetch` télécharge la relation du circuit (avec ses voies et la ligne de départ) et les
bâtiments autour des stands ; `load` en tire le tracé (une boucle fermée), la voie des
stands, les bâtiments et les noms des virages, en mètres, tournés de ROTATION degrés.

Données © contributeurs OpenStreetMap, licence ODbL (https://www.openstreetmap.org/copyright).
"""

from __future__ import annotations

import json
import math
import urllib.request
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

CREDIT = "tracé du circuit : © contributeurs OpenStreetMap (ODbL)"

API = "https://api.openstreetmap.org/api/0.6"
RELATION = 2126739           # relation « Circuit des 24 Heures du Mans » (route=raceway)
BUILDINGS_BBOX = (0.2000, 47.9470, 0.2140, 47.9580)   # stands et tribunes : lon0, lat0, lon1, lat1
FILES = ("osm-circuit.json", "osm-batiments.json")

ROTATION = -101.0            # degrés : la ligne droite des Hunaudières monte vers la droite
BUILDING_MIN = 300.0         # surface minimale d'un bâtiment dessiné (m²)

# Noms posés le long du tracé : (nom de la voie dans OSM, texte, côté : +1 au-dessus du
# tracé dans le sens de lecture, -1 en dessous, décalage (dx, dy) en mm sur l'affiche). Le
# nom est centré sur le point du tracé le plus proche du milieu de la voie, décalé.
LANDMARKS = [
    ("Ligne droite des Hunaudières", "Hunaudières", -1, (0, 0)),
    ("Tertre Rouge", "Tertre Rouge", 1, (7, -4)),
    ("Esses de la Forêt", "la Forêt", -1, (0, 0)),
    ("Virage de Mulsanne", "Mulsanne", -1, (-10, 0)),
    ("Virage d'Indianapolis", "Indianapolis", 1, (1, -3)),
    ("Virage d'Arnage", "Arnage", -1, (-6, 3.5)),
    ("Virage Porsche", "Porsche", 1, (0, 0)),
    ("Chicane Ford", "Ford", -1, (0, 0)),
    ("Courbe Dunlop", "Dunlop", -1, (0, 0)),
    ("Chicane Michelin", "Michelin", -1, (0, 0)),
    ("Chicane Daytona", "Daytona", -1, (0, 0)),
    ("Chicane Maison Blanche", "Maison Blanche", 1, (0, 0)),
]
STRAIGHT = "Ligne droite des Hunaudières"
# sens de la course : après le départ, on passe par la première voie avant la seconde
ORDER = ("Tertre Rouge", "Virage d'Arnage")


def fetch(raw_dir: Path) -> None:
    """Relation du circuit (complète) et bâtiments des stands, depuis l'API d'OSM."""
    lon0, lat0, lon1, lat1 = BUILDINGS_BBOX
    urls = (f"{API}/relation/{RELATION}/full.json",
            f"{API}/map.json?bbox={lon0},{lat0},{lon1},{lat1}")
    for name, url in zip(FILES, urls):
        print(f"↓ {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "lemans-poster"})
        with urllib.request.urlopen(req) as resp:
            (raw_dir / name).write_bytes(resp.read())


Pt = tuple[float, float]


@dataclass(frozen=True)
class Circuit:
    track: list[Pt]                      # boucle fermée, dans le sens de la course depuis le
                                         # départ (sans répéter le premier point)
    pits: list[list[Pt]]                 # voie des stands, par morceaux
    buildings: list[tuple[str, list[Pt]]]  # (type OSM, contour) ; « grandstand » = tribune
    names: dict[str, list[Pt]]           # voies nommées du tracé
    start: Pt                            # ligne de départ
    bbox: tuple[float, float, float, float]   # x, y, largeur, hauteur (du tracé)
    length: float                        # longueur officielle (m), étiquette distance d'OSM

    def straight(self) -> tuple[Pt, Pt]:
        """Extrémités de la ligne droite des Hunaudières, en fractions de la boîte, du
        bas vers le haut."""
        pts = self.names[STRAIGHT]
        a, b = sorted((min(pts, key=lambda p: p[1]), max(pts, key=lambda p: p[1])),
                      key=lambda p: -p[1])
        x, y, w, h = self.bbox
        return tuple(((px - x) / w, (py - y) / h) for px, py in (a, b))


def _project(lat0: float, lon0: float):
    """(lat, lon) → (x, y) en mètres, y vers le bas, tourné de ROTATION degrés."""
    kx = 111_320 * math.cos(math.radians(lat0))
    c, s = math.cos(math.radians(ROTATION)), math.sin(math.radians(ROTATION))

    def f(lat: float, lon: float) -> Pt:
        x, y = (lon - lon0) * kx, -(lat - lat0) * 110_574
        return (x * c - y * s, x * s + y * c)
    return f


def _area(p: list[Pt]) -> float:
    return abs(sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]))) / 2


def _chain(parts: list[list[Pt]]) -> list[Pt]:
    """Met bout à bout des polylignes (dans l'ordre, chacune retournée s'il le faut)."""
    out = list(parts[0])
    first = parts[1]
    if min(math.dist(out[0], first[0]), math.dist(out[0], first[-1])) < \
            min(math.dist(out[-1], first[0]), math.dist(out[-1], first[-1])):
        out.reverse()
    for p in parts[1:]:
        if math.dist(out[-1], p[-1]) < math.dist(out[-1], p[0]):
            p = p[::-1]
        out += p[1:] if math.dist(out[-1], p[0]) < 1.0 else p
    return out


@lru_cache
def load(raw_dir: Path) -> Circuit:
    rel_json, bat_json = (json.loads((raw_dir / f).read_text(encoding="utf-8")) for f in FILES)
    nodes = {e["id"]: (e["lat"], e["lon"]) for e in rel_json["elements"] if e["type"] == "node"}
    ways = {e["id"]: e for e in rel_json["elements"] if e["type"] == "way"}
    rel = next(e for e in rel_json["elements"] if e["type"] == "relation" and e["id"] == RELATION)
    lats = [la for la, _ in nodes.values()]
    lons = [lo for _, lo in nodes.values()]
    proj = _project((min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2)

    def line(w):
        return [proj(*nodes[n]) for n in w["nodes"]]

    track_parts, pits, names, start = [], [], {}, None
    for m in rel["members"]:
        if m["type"] == "node":
            start = proj(*nodes[m["ref"]])
            continue
        w = ways[m["ref"]]
        if m["role"] == "pit_lane":
            pits.append(line(w))
            continue
        track_parts.append(line(w))
        if (name := w.get("tags", {}).get("name")):
            # OSM écrit parfois « Ligne Droite » : les noms sont comparés sans la casse
            key = next((k for k, *_ in LANDMARKS if k.lower() == name.lower()), name)
            names.setdefault(key, []).extend(line(w))
    track = _chain(track_parts)
    if math.dist(track[0], track[-1]) < 1.0:
        track.pop()
    # la boucle commence à la ligne de départ et suit le sens de la course
    i0 = min(range(len(track)), key=lambda i: math.dist(track[i], start))
    track = track[i0:] + track[:i0]

    def at(key: str) -> int:
        pts = names[key]
        c = (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))
        return min(range(len(track)), key=lambda i: math.dist(track[i], c))
    if at(ORDER[0]) > at(ORDER[1]):
        track = track[:1] + track[:0:-1]
    xs, ys = [x for x, _ in track], [y for _, y in track]
    bbox = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    bnodes = {e["id"]: (e["lat"], e["lon"]) for e in bat_json["elements"] if e["type"] == "node"}
    buildings = []
    for e in bat_json["elements"]:
        kind = e.get("tags", {}).get("building")
        if e["type"] != "way" or not kind or not all(n in bnodes for n in e["nodes"]):
            continue
        poly = [proj(*bnodes[n]) for n in e["nodes"][:-1]]
        if kind == "grandstand" or _area(poly) >= BUILDING_MIN:
            buildings.append((kind, poly))
    length = float(rel["tags"]["distance"]) * 1000
    return Circuit(track, pits, buildings, names, start, bbox, length)
