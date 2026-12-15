"""Mise en page « frise » : une ligne par année, toutes les voitures sur une échelle de km commune."""

from __future__ import annotations

import math
from bisect import bisect
import subprocess
from functools import lru_cache
from collections import Counter
from pathlib import Path
from dataclasses import dataclass
from xml.sax.saxutils import escape

from PIL import ImageFont

from .data import Entry, Race, marque_of, surname
from . import circuit
from .faits import auto_tags, curated, extras
from .flags import flag_symbols
from .icons import GENERIC, GOLD, LEGEND, OF_LABEL, half_width, icon, icon_symbols
from .fonts import cap_ratio, font_face, ref_font
from .render import INK, SANS, Svg, nb, on_color, tw

# --- Palette inspirée de l'affiche de 1956 (Geo Ham) -----------------------------
BG = "#ffffff"
BAND = "#f3f0ea"             # une ligne sur deux
INK2 = "#66625b"
RULE = "#d6d2ca"
RED = "#d8262d"              # le « 24 » et la date de l'affiche

# --- Polices : titre / chiffres, script ------------------------------------------
DISPLAY, SCRIPT = "Alfa Slab One", "Pacifico"


def disp(svg: Svg, x: float, y: float, s: str, cap: float, fill: str = INK,
         anchor: str = "start", width: float | None = None,
         thin: tuple[str, float] | None = None) -> float:
    """Texte en police d'affichage, dimensionné par sa hauteur de capitales (mm).
    Avec width, l'espacement des lettres est élargi pour que le texte fasse exactement
    cette largeur (justification). thin = (couleur du fond, mm) amincit les traits d'autant,
    par un contour de la couleur du fond (la police n'a qu'une graisse). Renvoie la largeur."""
    size = cap / cap_ratio(DISPLAY)
    w = tw(s, size, family=DISPLAY)
    spacing = 0.0
    if width is not None and len(s) > 1 and width > w:
        spacing = round((width - w) / (len(s) - 1), 3)
        w = width
    svg.text(x, y, s, size, family=DISPLAY, fill=fill, anchor=anchor, spacing=spacing,
             thin=thin)
    return w

# --- Format & grille (mm) -------------------------------------------------
W, H = 420.0, 594.0
M = 10.0
HEADER = 29.0
FOOTER = 7.0
MIN_FONT = 2.12              # 6 pt : plus petite taille de texte
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.",
        "nov.", "déc."]

# Une seule colonne pour l'année, alignée à droite sur YEAR_X : en gros pour les années
# repères (tous les 5 ans), tenant dans sa ligne ; sinon en petit,
# avec dessous le mois quand la course n'a pas eu lieu en juin (pour une grande année, le
# mois passe juste après la ligne de départ, à condition qu'aucune voiture n'y soit).
BIG_CAP = 4.2                # tient dans une ligne (voir draw_row)
BIG_W = max(tw(str(y), BIG_CAP / cap_ratio(DISPLAY), family=DISPLAY)
            for y in range(1920, 2030, 5))
YEAR_X = M + BIG_W
YEAR_THIN = 0.12             # les petites années sont amincies d'autant (mm)
CH_X0 = YEAR_X + 2.5                     # graphique : 0 km
CH_X1 = W - M - 80.0
KM_MAX = 5600.0
FACT_END = W - M             # le texte d'une ligne s'arrête là
FACT_LINES = 1               # les faits tiennent sur la 2e ligne de la course
START_W = 0.4                # épaisseur de la ligne de départ (0 km) et de la hampe
FLAG_UP = 1.8                # le drapeau dépasse d'autant le haut de « départ »
CHECK = BIG_CAP / 3          # côté d'une case du drapeau à damier (0 km) : 3 cases de haut,
                             # la hauteur de « départ »

# Tout découle du pas vertical des voitures (le même pour toutes les courses) : une ligne
# contient exactement STACK_H voitures, ou STACK_LOW pour les premières courses (peu de
# voitures, texte sur une seule ligne) ; les textes sont dimensionnés d'après une ligne pleine.
STACK_H = 3                  # au plus STACK_H voitures par colonne
STACK_LOW = 2                # premières courses : STACK_LOW voitures par colonne
LOW_SHIFT = 6.0              # décalage maximal d'une voiture dans une ligne basse (mm)
CAR_RATIO = 1.25             # largeur / hauteur d'une voiture
CHIP_GAP = 0.1               # jour entre deux voitures voisines
ROW_PAD = 0.2                # marge en haut et en bas d'une ligne
GAP_H = 2.4                  # ligne « pas de course »
CAR = (2.4, 1.35)            # voiture de la légende

ACCENT = RED
OTHER = "#c5bcaa"

# Couleur par constructeur, pour toutes les voitures (les autres en gris)
COLORS = {
    "Porsche": "#1d1d1b",
    "Ferrari": "#d52b1e",
    "Audi": "#5f7387",
    "Toyota": "#e0702a",
    "Jaguar": "#4f8f45",
    "Bentley": "#17472f",
    "Aston Martin": "#7fb8a4",
    "Ford": "#2a5caa",
    "Alfa Romeo": "#8b1e2d",
    "Matra": "#4aa3d8",
    "Peugeot": "#4a3f8f",
    "Oreca": "#e8b100",
    "Lorraine-Dietrich": "#b38b2d",
    "Bugatti": "#2b7a8e",
}

# Code de 1 à 3 lettres inscrit dans chaque disque
CODES = {
    "Porsche": "P", "Ferrari": "F", "Oreca": "O", "Aston Martin": "AM", "Lola": "L",
    "Chevrolet": "CH", "Ford": "FO", "Jaguar": "J", "BMW": "BMW", "Alpine": "A",
    "Alfa Romeo": "AR", "Toyota": "T", "Audi": "AU", "Courage": "CO", "Ligier": "LI",
    "Chrysler": "CR", "Talbot-Lago": "TL", "Lotus": "LO", "Rondeau": "RO", "Peugeot": "PE",
    "Spice": "SP", "MG": "MG", "Nissan": "N", "Bentley": "B", "Simca": "SI", "Bugatti": "BU",
    "Delahaye": "DE", "Lancia": "LA", "Chevron": "CV", "Renault-Alpine": "RA", "Mazda": "MZ",
    "Riley": "RI", "McLaren": "MC", "Gordini": "GO", "WM": "WM", "Panoz": "PA",
    "Singer": "SG", "DB": "DB", "D.B.": "DB", "Maserati": "MA", "Matra": "M",
    "Lorraine-Dietrich": "LD", "Chenard & Walcker": "CW", "Mercedes-Benz": "ME",
    "Sauber-Mercedes": "SM", "Lagonda": "LG", "Mirage": "MI", "Cadillac": "CA",
    "Corvette": "CV", "Dodge": "DO", "Saleen": "SA", "Pescarolo": "PS", "Zytek": "Z",
    "Dallara": "DA", "Glickenhaus": "GL", "Vanwall": "V", "Ginetta": "GI", "Morgan": "MO",
    "Triumph": "TR", "Austin-Healey": "AH", "Cunningham": "CU", "Healey": "HE",
    "Isotta-Fraschini": "IF", "Stutz": "ST", "Salmson": "SL", "Amilcar": "AC",
}

CANCELLED = {
    1936: "Pas de course : grèves de 1936",
    1940: "Pas de course de 1940 à 1948 : guerre, puis reconstruction du circuit",
}


def code(marque: str) -> str:
    """Code de la marque ; quand il reprend le début du nom (Ford → Fo, Peugeot → Pe),
    les lettres après la première sont en minuscules, plus lisibles en tout petit. Les
    sigles (AM, AR, BMW, MG…) restent en capitales."""
    if marque in CODES:
        c = CODES[marque]
    else:
        c = "".join([ch for ch in marque if ch.isalnum()][:2]).upper()
    if (len(c) > 1 and not marque.isupper() and "." not in marque
            and marque.replace(" ", "").upper().startswith(c)):
        return c[0] + c[1:].lower()
    return c


def color(marque: str) -> str:
    return COLORS.get(marque, OTHER)


def car_km(e: Entry) -> float | None:
    return e.distance


# --- Marques : une voiture = un rectangle avec le code constructeur ---------------
def kind(e: Entry) -> str:
    if e.status == "CL":
        return "cl"
    if e.status == "NC":
        return "nc"
    if e.status == "DSQ":
        return "dsq"
    if e.cause == "accident":
        return "fatal" if "fatal" in e.reason.lower() else "acc"
    return "dnf"


def ink_on_light(c: str) -> str:
    return INK2 if c == OTHER else c


BADGE = 1.19                 # taille des icônes (bord droit de la voiture), en mm
WIN_BADGE = 2.0              # le trophée du vainqueur, en multiple d'une icône
WIN_RING = 0.26              # liseré or de sa pastille (1 px à 96 dpi), en mm
WIN_EDGE = 0.26              # filet noir autour du liseré or (1 px à 96 dpi), en mm
WIN_TILT = 15                # inclinaison du trophée, en degrés
BADGE_IN = 0.4               # l'icône rentre d'autant dans sa voiture (mm)
BADGE_EDGE = 0.12            # contour blanc de l'icône, qui suit sa silhouette (mm)


def icon_of(e: Entry, winner: bool = False) -> str | None:
    """Icône d'une voiture : trophée, issue grave, ou famille de la cause d'abandon."""
    if winner:
        return "win"
    k = kind(e)
    if k in ("fatal", "dsq", "acc", "nc"):
        return k
    if k == "dnf":
        return OF_LABEL.get(raison(e), "dnf")
    return None


def badge(svg: Svg, x: float, y: float, key: str | None,
          size: tuple[float, float] = CAR, row: tuple[float, float] | None = None) -> None:
    """Icône « notification » sur le bord droit d'une voiture, un peu au-dessus du milieu.
    Le trophée du vainqueur, WIN_BADGE fois plus grand, est posé juste à droite de la
    voiture, centré sur elle sans sortir de la ligne row = (haut, bas)."""
    if not key:
        return
    w, h = size
    s = badge_size(size)
    if key == "win" and row:
        tx, ty, s = trophy_at(x, y, size, row)
        # pastille blanche cerclée d'or puis d'un filet noir, trophée penché
        svg.add(f'<circle cx="{tx:.2f}" cy="{ty:.2f}" r="{s * 0.58 + (WIN_RING + WIN_EDGE) / 2:.2f}" '
                f'fill="none" stroke="{INK}" stroke-width="{WIN_EDGE:.2f}"/>')
        svg.add(f'<circle cx="{tx:.2f}" cy="{ty:.2f}" r="{s * 0.58:.2f}" fill="#ffffff" '
                f'stroke="{GOLD}" stroke-width="{WIN_RING:.2f}"/>')
        svg.add(f'<g transform="rotate({WIN_TILT} {tx:.2f} {ty:.2f})">'
                + icon(key, tx, ty, s) + "</g>")
        return
    svg.add(icon(key, x + w / 2 - BADGE_IN, y - h / 4, s, edge=BADGE_EDGE))


def trophy_at(x: float, y: float, size: tuple[float, float],
              row: tuple[float, float]) -> tuple[float, float, float]:
    """Centre et côté du trophée du vainqueur : à droite de sa voiture, centré sur elle
    sans sortir de la ligne row = (haut, bas)."""
    s = badge_size(size) * WIN_BADGE
    return x + size[0] / 2 + s * 0.5, min(max(y, row[0] + s / 2), row[1] - s / 2), s


def trophy_radius(size: tuple[float, float]) -> float:
    """Rayon de la pastille du trophée, liseré et filet compris (mm)."""
    return badge_size(size) * WIN_BADGE * 0.58 + WIN_RING / 2 + WIN_EDGE


def trophy_cover(size: tuple[float, float]) -> float:
    """Largeur de la voiture du vainqueur que recouvre la pastille du trophée (mm)."""
    return trophy_radius(size) - badge_size(size) * WIN_BADGE * 0.5


def badge_reach(key: str, size: tuple[float, float]) -> float:
    """Du bord droit de la voiture au bord de l'icône, contour blanc compris (mm) ; de
    l'autre côté, l'icône avance dans la voiture de 2 × BADGE_IN de plus."""
    return half_width(key, badge_size(size)) + BADGE_EDGE - BADGE_IN


def badge_size(size: tuple[float, float] = CAR) -> float:
    return max(BADGE, BADGE * size[1] / CAR[1]) if size != CAR else BADGE


CODE_FONT = "Roboto Condensed"    # codes des voitures
CODE_WEIGHT = 700            # graisse des codes
NAME_SX = 0.85               # un nom qui ne tient nulle part est resserré jusqu'à tant
NAME_FONT = "DejaVu Sans"    # nom d'une marque à côté de sa puce, condensé : lisible en tout petit
CODE_K = 0.74                # corps des codes de 3 lettres, et corps minimal, en hauteur de voiture
CODE_CAP = 0.72              # capitales des codes de 1 ou 2 lettres, en hauteur de voiture
CODE_SX = 0.75               # code serré au plus à tant, puis son corps diminue (jusqu'à CODE_K)
CODE_UNDER = 0.4             # part de la dernière lettre d'un code qui peut passer sous l'icône
CODE_PAD = 0.05              # jour à gauche et à droite du code dans sa puce (mm)


@lru_cache
def _ref_font(pattern: str) -> ImageFont.FreeTypeFont:
    """Police (motif fontconfig) au corps 1000, pour les mesures."""
    path = subprocess.run(["fc-match", "-f", "%{file}", pattern],
                          capture_output=True, text=True).stdout.strip()
    return ImageFont.truetype(path, 1000)


def _code_font() -> ImageFont.FreeTypeFont:
    return ref_font(CODE_FONT, CODE_WEIGHT, False, False)


@lru_cache
def _code_cap() -> float:
    """Hauteur des capitales de la police des codes, en corps."""
    return -_code_font().getbbox("H", anchor="ls")[1] / 1000


def mark(svg: Svg, x: float, y: float, marque: str, k: str, size: tuple[float, float] = CAR,
         winner: bool = False, with_badge: bool = True, left: str | None = None) -> None:
    """Une voiture : rectangle arrondi, plein, au code du constructeur. Le vainqueur et
    toute voiture non classée portent une icône (voir badge) ; avec left (la clé
    de l'icône), le code est calé à gauche, et seule sa dernière lettre peut passer en
    partie sous l'icône (CODE_UNDER)."""
    c = color(marque)
    w, h = size
    x0, y0, rx = x - w / 2, y - h / 2, h * 0.28
    svg.add(f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" '
            f'rx="{rx:.2f}" fill="{c}"/>')
    txt = on_color(c)
    cd = code(marque)
    pad = CODE_PAD
    # avec icône : le texte s'arrête au contour blanc de l'icône (voir badge, icon), sauf
    # une part de la dernière lettre, jamais celle d'un code d'une seule lettre
    if left == "win":
        room = w - pad - trophy_cover(size) - 0.05
    elif left:
        room = w - pad - badge_reach(left, size) - 2 * BADGE_IN - 0.05
    else:
        room = w - 2 * pad
    # 1 ou 2 lettres : capitales à CODE_CAP de la hauteur ; trop large, le code est serré
    # jusqu'à CODE_SX puis son corps diminue, sans descendre sous celui des codes de 3
    # lettres (h × CODE_K), qui sont seulement serrés
    ln = _code_font().getlength(cd) / 1000
    if left and len(cd) > 1:     # longueur à loger à gauche de l'icône
        ln -= CODE_UNDER * _code_font().getlength(cd[-1]) / 1000
    fs = h * CODE_K
    if len(cd) <= 2:
        fs = max(fs, min(h * CODE_CAP / _code_cap(), room / (ln * CODE_SX)))
    sx = min(1.0, room / (ln * fs))
    tx, anchor = (x0 + pad, "start") if left else (x, "middle")
    svg.add(f'<text transform="translate({tx:.2f} {y + fs * _code_cap() / 2:.2f}) scale({sx:.3f} 1)" '
            f'text-anchor="{anchor}" fill="{txt}" '
            f"style=\"font-family:'{CODE_FONT}';font-size:{fs:.2f}px;"
            f"font-weight:{CODE_WEIGHT}\">{escape(cd)}</text>")
    if with_badge:
        badge(svg, x, y, "win" if winner else k if k in ("acc", "fatal", "dsq") else None, size)


# --- Cause d'abandon, en français et en bref ----------------------------------------
# (mot-clé anglais, libellé) : on retient le mot-clé qui apparaît le plus tôt (le plus
# long à égalité), donc « Engine (piston) » → moteur, mais « Piston » → piston.
_RAISONS = [
    ("insufficient distance", "distance insuffisante"), ("disqualif", "disqualifiée"),
    ("fatal accident", "accident mortel"), ("accident", "accident"), ("affident", "accident"),
    ("crash", "accident"), ("collision", "collision"), ("contact", "accrochage"),
    ("spin", "tête-à-queue"), ("off course", "sortie de piste"),
    ("out of track", "sortie de piste"), ("pit fire", "incendie au stand"),
    ("fire", "incendie"), ("engine", "moteur"), ("eingine", "moteur"), ("eigine", "moteur"),
    ("piston", "piston"), ("head gasket", "joint de culasse"), ("valve", "soupape"),
    ("connecting rod", "bielle"), ("crankshaft", "vilebrequin"), ("camshaft", "arbre à cames"),
    ("turbo", "turbo"), ("supercharger", "compresseur"), ("distribution", "distribution"),
    ("overheat", "surchauffe"), ("oil leak", "fuite d'huile"), ("oil pump", "pompe à huile"),
    ("oil pipe", "durite d'huile"), ("oil pres", "pression d'huile"), ("oil", "huile"),
    ("radiator", "radiateur"), ("water pump", "pompe à eau"), ("water leak", "fuite d'eau"),
    ("out of water", "plus d'eau"), ("water", "eau"), ("cooling", "refroidissement"),
    ("transmission", "transmission"), ("gearbox", "boîte de vitesses"),
    ("clutch", "embrayage"), ("driveshaft", "arbre de transmission"), ("cardan", "cardan"),
    ("differential", "différentiel"), ("rear axle", "pont arrière"),
    ("electric", "électricité"), ("battery", "batterie"), ("magneto", "magnéto"),
    ("ignition", "allumage"), ("starter", "démarreur"), ("dynamo", "dynamo"),
    ("alternator", "alternateur"), ("out of fuel", "panne sèche"),
    ("fuel pump", "pompe à essence"), ("fuel tank", "réservoir"), ("fuel", "alimentation"),
    ("refuelling too early", "ravitaillement trop tôt"), ("outside help", "aide extérieure"),
    ("suspension", "suspension"), ("brake", "freins"), ("steering", "direction"),
    ("puncture", "crevaison"), ("tyre", "pneu"), ("tire", "pneu"), ("wheel", "roue"),
    ("hub", "moyeu"), ("chassis", "châssis"), ("bodywork", "carrosserie"),
    ("exhaust", "échappement"), ("light", "phares"), ("withdrawn", "retirée"),
    ("mechanical", "mécanique"), ("stopped", "arrêtée"),
]


def raison(e: Entry) -> str:
    """Cause courte, en français, d'une voiture non classée ('' si inconnue)."""
    if e.status == "CL":
        return ""
    r = e.reason.lower()
    best = None
    for kw, lab in _RAISONS:
        i = r.find(kw)
        if i >= 0 and (best is None or (i, -len(kw)) < best[0]):
            best = ((i, -len(kw)), lab)
    if best:
        return best[1]
    return "disqualifiée" if e.status == "DSQ" else ""


def km_x(km: float) -> float:
    return CH_X0 + (CH_X1 - CH_X0) * km / KM_MAX


TEXT_GAP = 20.0              # écart visé entre la ligne des records et le texte (mm)
TEXT_MIN = 2.0               # écart minimal
TEXT_STIFF = 1e4             # raideur de la courbe (pénalité de courbure, cf. smooth_above)
TEXT_OUTLIERS = 2            # vainqueurs qui peuvent dépasser de la courbe (cf. aligned)
TEXT_LAG = 0.9               # part de l'avance de la ligne des records gardée d'une course à l'autre


def label_x(race: Race, g: Grid) -> float:
    """Bord droit de la puce du vainqueur et de son trophée."""
    wx = next(x for e, x, _ in stacks(race, g) if e is race.winner)
    return wx + g.car[0] / 2 + badge_size(g.car) * WIN_BADGE * 1.1 + 0.3


def _solve(m: list[list[float]], v: list[float]) -> list[float]:
    """Système linéaire (petit, dense) par élimination de Gauss."""
    n = len(v)
    m = [row[:] + [v[i]] for i, row in enumerate(m)]
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(m[i][k]))
        m[k], m[p] = m[p], m[k]
        for i in range(k + 1, n):
            r = m[i][k] / m[k][k]
            if r:
                for j in range(k, n + 1):
                    m[i][j] -= r * m[k][j]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def smooth_above(a: list[float], b: list[float], lo: float,
                 skip: frozenset[int] = frozenset()) -> tuple[list[float], dict[int, float]]:
    """Courbe f proche de la cible b, presque droite, jamais à moins de lo à droite de a
    (sauf aux points de skip) : minimise Σ (f − b)² + TEXT_STIFF · Σ (Δ²f)² sous
    f ≥ a + lo (ensemble actif : les points posés sur leur borne sont ajoutés ou retirés un
    à un). Rend aussi, pour chaque point sur sa borne, sa poussée sur la courbe."""
    n = len(a)
    A = [[float(i == j) for j in range(n)] for i in range(n)]
    for i in range(n - 2):
        c = (1, -2, 1)
        for u in range(3):
            for v in range(3):
                A[i + u][i + v] += TEXT_STIFF * c[u] * c[v]
    low = [x + lo for x in a]
    act: set[int] = set()
    for _ in range(4 * n):
        free = [i for i in range(n) if i not in act]
        rhs = [b[i] - sum(A[i][j] * low[j] for j in act) for i in free]
        f = low[:]
        for i, x in zip(free, _solve([[A[i][j] for j in free] for i in free], rhs)):
            f[i] = x
        viol = [i for i in free if i not in skip and f[i] < low[i] - 1e-9]
        if viol:
            act.add(min(viol, key=lambda i: f[i] - low[i]))
            continue
        mu = {i: sum(A[i][j] * f[j] for j in range(n)) - b[i] for i in act}
        drop = [i for i in act if mu[i] < -1e-9]
        if not drop:
            return f, mu
        act.remove(min(drop, key=lambda i: mu[i]))
    raise RuntimeError("smooth_above : pas de convergence")


def record_line(a: list[float], skip: frozenset[int] = frozenset()) -> list[float]:
    """Maximum courant de a, avec retard : un record repousse la ligne, qui revient ensuite
    vers a en gardant TEXT_LAG de son avance à chaque course. Les points de skip ne
    repoussent pas la ligne (elle passe sur eux sans en tenir compte pour la suite)."""
    m, out = float("-inf"), []
    for i, x in enumerate(a):
        line = x + TEXT_LAG * max(0.0, m - x)
        out.append(line)
        if i not in skip:
            m = line
    return out


def aligned(races: list[Race], g: Grid) -> dict[int, float]:
    """Début du texte de chaque course : une courbe continue, presque droite d'une ligne
    à l'autre, qui suit la ligne des records de distance (record_line, cible à TEXT_GAP à
    droite), jamais à moins de TEXT_MIN à droite du vainqueur.

    Les TEXT_OUTLIERS vainqueurs dont l'oubli rapproche le plus la ligne des records de
    leurs vainqueurs ne comptent pas comme records ; ils peuvent dépasser de la courbe,
    leur texte étant alors juste à droite de leur puce."""
    a = [label_x(r, g) for r in races]
    skip: frozenset[int] = frozenset()
    for _ in range(TEXT_OUTLIERS):
        best = min((i for i in range(len(a)) if i not in skip),
                   key=lambda i: sum(record_line(a, skip | {i})))
        skip |= {best}
    f, _ = smooth_above(a, [x + TEXT_GAP for x in record_line(a, skip)], TEXT_MIN, skip)
    return {r.year: max(x, y + TEXT_MIN) for r, x, y in zip(races, f, a)}


ORDER = {"cl": 0, "nc": 1, "dsq": 2, "dnf": 3, "acc": 4, "fatal": 5}


@dataclass(frozen=True)
class Grid:
    """Géométrie commune à toutes les lignes, tirée du pas vertical des voitures."""
    pitch: float                 # pas vertical (une voiture + son jour)
    low: frozenset[int] = frozenset()   # années en ligne basse (STACK_LOW, texte sur 1 ligne)

    def stack(self, year: int | None = None) -> int:
        return STACK_LOW if year in self.low else STACK_H

    def row(self, year: int | None = None) -> float:
        """Hauteur de la ligne de l'année (sans année : ligne pleine)."""
        return self.stack(year) * self.pitch + 2 * ROW_PAD

    @property
    def car(self) -> tuple[float, float]:
        h = self.pitch - CHIP_GAP
        return (h * CAR_RATIO, h)

    @property
    def col_dx(self) -> float:   # pas horizontal de la grille des colonnes
        return self.car[0] + CHIP_GAP

    @property
    def col_x(self) -> list[float]:
        n = int((CH_X1 - CH_X0) / self.col_dx) + 1
        return [CH_X0 + k * self.col_dx for k in range(n)]

    # textes : tailles proportionnelles à la ligne pleine, jamais sous 6 pt
    def size(self, k: float) -> float:
        return max(MIN_FONT, k * self.row())


def pack(xs: list[float], h: int, col_x: list[float]) -> list[int]:
    """Range des voitures (données dans l'ordre de lecture, positions idéales xs) en
    colonnes de la grille, au plus h par colonne, numéros de colonne croissants, en
    minimisant Σ|x_colonne − x_idéal|. Programmation dynamique en O(n · N_COLS · h)."""
    n, inf = len(xs), math.inf
    N_COLS = len(col_x)
    # f[k][i] : coût minimal des i premières voitures dans les colonnes 0..k
    f = [[inf] * (n + 1) for _ in range(N_COLS)]
    take = [[0] * (n + 1) for _ in range(N_COLS)]
    for k in range(N_COLS):
        for i in range(n + 1):
            best = f[k - 1][i] if k else (0.0 if i == 0 else inf)
            cost = 0.0
            for m in range(1, min(h, i) + 1):   # la colonne k prend les voitures i-m .. i-1
                cost += abs(col_x[k] - xs[i - m])
                prev = f[k - 1][i - m] if k else (0.0 if i == m else inf)
                if prev + cost < best:
                    best, take[k][i] = prev + cost, m
            f[k][i] = best
    cols, i = [0] * n, n
    for k in range(N_COLS - 1, -1, -1):
        m = take[k][i] if (k == 0 or f[k][i] < f[k - 1][i]) else 0
        for j in range(i - m, i):
            cols[j] = k
        i -= m
    return cols


def lap_len(race: Race) -> float:
    """Longueur du tour (km) : médiane des voitures de la course."""
    lap = [e.distance / e.laps for e in race.starters if e.laps]
    return sorted(lap)[len(lap) // 2]


def stacks(race: Race, g: Grid) -> list[tuple[Entry, float, float]]:
    """Voitures rangées dans l'ordre de lecture (colonne par colonne de gauche à droite,
    chaque colonne de haut en bas) du moins bon au meilleur : le vainqueur est en bas
    à droite. Chaque voiture est au plus près de sa distance (voir pack).
    Renvoie [(voiture, x, centre vertical depuis le haut de la ligne)]."""
    lap_km = lap_len(race)
    es = sorted(race.starters, key=lambda e: (e.laps or 0, e is race.winner,
                                              -(e.pos or 999), -ORDER[kind(e)]))
    col_x = g.col_x
    cols = pack([km_x((e.laps or 0) * lap_km) for e in es], g.stack(race.year), col_x)
    out, filled = [], Counter()
    for e, k in zip(es, cols):                     # haut de la ligne, puis vers le bas
        out.append((e, col_x[k], ROW_PAD + (filled[k] + 0.5) * g.pitch))
        filled[k] += 1
    return out


TAG = {"weight": 700, "fill": ACCENT}       # étiquettes calculées (1re victoire, records…)
STORY = {"italic": True}                    # anecdote rédigée
DATA = {"fill": INK2}                       # faits secondaires, s'il reste de la place


def fact_segments(items: list[tuple[str, dict]]) -> list[tuple[str, dict]]:
    """Faits séparés par des points médians (accrochés au mot précédent)."""
    return [(t + (" ·" if i < len(items) - 1 else ""), st) for i, (t, st) in enumerate(items)]


def choose_facts(fact: str | None, tags: list[str], more: list[tuple[int, str]],
                 width: float, size: float, n_lines: int = FACT_LINES) -> tuple[list[list], bool]:
    """Faits retenus pour une ligne, au cas par cas : l'anecdote et les étiquettes
    d'abord, puis les faits secondaires par priorité, tant que tout tient en
    n_lines lignes de largeur width. Renvoie (lignes, tout l'essentiel tient)."""
    def order(chosen):                       # ordre de lecture : étiquettes, anecdote, données
        return ([(t, TAG) for t in tags if t in chosen] +
                ([(fact, STORY)] if fact in chosen else []) +
                [(t, DATA) for _, t in sorted(more) if t in chosen])

    def lines(chosen):
        return rich_lines(fact_segments(order(chosen)), width, size) if chosen else []

    chosen = set(tags) | ({fact} if fact else set())
    ok = len(lines(chosen)) <= n_lines
    while not ok and tags:                   # trop long : on lâche les étiquettes en trop
        tags = tags[:-1]
        chosen = set(tags) | ({fact} if fact else set())
        ok = len(lines(chosen)) <= n_lines
    # les faits secondaires n'ajoutent pas de ligne : ils comblent celles qui existent
    room = max(1, len(lines(chosen)))
    for _, t in sorted(more):
        if len(lines(chosen | {t})) <= room:
            chosen.add(t)
    return lines(chosen)[:n_lines], ok


# --- Texte riche (étiquettes + anecdote), coupé sur 2 lignes -------------------
def rich_lines(segments: list[tuple[str, dict]], width: float, size: float) -> list[list]:
    words = []
    for text, st in segments:
        for w in text.split():
            words.append((w, st))
    lines, cur, cur_w = [], [], 0.0
    space = tw(" ", size)
    for w, st in words:
        ww = tw(w, size, weight=st.get("weight", 400), italic=st.get("italic", False))
        add = ww + (space if cur else 0)
        if cur and cur_w + add > width:
            lines.append(cur)
            cur, cur_w = [], 0.0
            add = ww
        cur.append((w, st))
        cur_w += add
    if cur:
        lines.append(cur)
    return lines


def draw_rich(svg: Svg, x: float, y: float, line: list, size: float,
              halo: str | None = None) -> None:
    spans = []
    for i, (w, st) in enumerate(line):
        attrs = []
        if st.get("weight"):
            attrs.append(f"font-weight:{st['weight']}")
        if st.get("italic"):
            attrs.append("font-style:italic")
        fill = st.get("fill", INK)
        sep = "\u00a0" if i else ""
        spans.append(f'<tspan fill="{fill}" style="{";".join(attrs)}">{sep}{escape(w)}</tspan>')
    svg.text(x, y, "".join(spans), size, raw=True, halo=halo)


# --- Lignes ------------------------------------------------------------------
REASON_FS = MIN_FONT


Cars = list[tuple[Entry, float, float]]
Spot = tuple[int, float, float]              # (étage, début, fin) d'une étiquette posée


def slot_of(cy: float, g: Grid) -> int:
    return round((cy - ROW_PAD) / g.pitch - 0.5)


def trophy_span(race: Race, g: Grid, cars: Cars, cy: float,
                half_h: float) -> tuple[float, float]:
    """Début et fin (mm) du trophée à la hauteur d'une étiquette cy ± half_h ; un
    intervalle vide s'il passe au-dessus ou au-dessous."""
    x, wy = next((x, c) for e, x, c in cars if e is race.winner)
    tx, ty, _ = trophy_at(x, wy, g.car, (0.1, g.row(race.year) - 0.1))
    rad = trophy_radius(g.car) + 0.2
    dy = max(0.0, abs(ty - cy) - half_h)
    if dy >= rad:
        return math.inf, -math.inf
    half = math.sqrt(rad * rad - dy * dy)
    return tx - half, tx + half


def label_spot(race: Race, g: Grid, cars: Cars, placed: list[Spot], e: Entry, x: float,
               cy: float, width: float, x_end: float, size: float) -> Spot | None:
    """Place d'une étiquette (au corps size) à droite de la voiture : avant la voiture suivante du même
    étage (ou avant l'étiquette du vainqueur, qui commence en x_end), pas sur le trophée, ni
    au-dessus ni au-dessous d'une étiquette déjà posée (le texte est plus haut qu'un étage)."""
    w = g.car[0]
    slot = slot_of(cy, g)
    x0 = x + w / 2 + (badge_reach(icon_of(e), g.car) + 0.15 if icon_of(e) else 0.35)
    nxt = [xx for _, xx, c in cars if xx > x and slot_of(c, g) == slot]
    x1 = (min(nxt) - w / 2 - 0.4) if nxt else x_end - 1.5
    x2 = x0 + width
    t0, t1 = trophy_span(race, g, cars, cy, size * 0.45)
    if x0 < t1 and t0 < x2:
        return None
    if x2 <= x1 and not any(abs(sl - slot) <= 1 and xa < x2 and x0 < xb
                            for sl, xa, xb in placed):
        return slot, x0, x2
    return None


def is_rare(marque: str) -> bool:
    """Marque sans couleur à elle (absente de la légende) : son nom est écrit une fois."""
    return marque not in COLORS


def first_names(races: list[Race], g: Grid, x_label: dict[int, float]) -> dict[int, dict[int, float]]:
    """Pour chaque marque rare, la première voiture (dans l'ordre des années) à côté de
    laquelle son nom tient, resserré (NAME_SX) s'il ne tient nulle part sinon :
    {année: {id(voiture): largeur relative}}."""
    seen: set[str] = set()
    out: dict[int, dict[int, float]] = {}
    placed: dict[int, list[Spot]] = {r.year: [] for r in races}
    for sx in (1.0, NAME_SX):
        for r in races:
            cars = stacks(r, g)
            for e, x, cy in cars:
                m = marque_of(e.chassis)
                if e is r.winner or not is_rare(m) or m in seen or m.upper() == code(m).upper():
                    continue
                spot = label_spot(r, g, cars, placed[r.year], e, x, cy, name_width(m, g) * sx,
                                  x_label[r.year], g.car[1] * CODE_K)
                if spot:
                    placed[r.year].append(spot)
                    seen.add(m)
                    out.setdefault(r.year, {})[id(e)] = sx
    return out


def draw_labels(svg: Svg, y: float, race: Race, g: Grid, cars: Cars, x_end: float,
                names: dict[int, float]) -> None:
    """Noms des marques rares (voir first_names), puis causes d'abandon là où il reste
    de la place."""
    placed: list[Spot] = []
    todo = [(e, x, cy, marque_of(e.chassis), True) for e, x, cy in cars if id(e) in names]
    todo += [(e, x, cy, raison(e), False) for e, x, cy in cars
             if raison(e) and raison(e) not in GENERIC]   # sinon rien de plus que l'icône
    for e, x, cy, text, is_name in todo:
        sx = names[id(e)] if is_name else 1.0
        fs = g.car[1] * CODE_K if is_name else REASON_FS
        width = name_width(text, g) * sx if is_name else tw(text, fs, italic=True)
        spot = label_spot(race, g, cars, placed, e, x, cy, width, x_end, fs)
        if not spot:
            continue
        placed.append(spot)
        if is_name:              # en maigre et gris
            at = f'x="{spot[1]:.2f}" y="{y + cy + fs * 0.36:.2f}"'
            if sx < 1:
                at = f'transform="translate({spot[1]:.2f} {y + cy + fs * 0.36:.2f}) scale({sx} 1)"'
            svg.add(f'<text {at} fill="{INK2}" '
                    f"style=\"font-family:'{NAME_FONT}';font-size:{fs:.2f}px;font-weight:400;"
                    f'font-stretch:condensed">{escape(text)}</text>')
        else:
            svg.text(spot[1], y + cy + REASON_FS * 0.26, text, REASON_FS, italic=True,
                     fill=INK2)


def name_width(name: str, g: Grid) -> float:
    """Largeur du nom d'une marque, écrit à droite de sa puce."""
    return _ref_font(f"{NAME_FONT}:style=Condensed").getlength(name) * g.car[1] * CODE_K / 1000


def draw_row(svg: Svg, y: float, g: Grid, race: Race, fact: str | None,
             tags: list[str], more: list[tuple[int, str]], bg: str, x0: float,
             x_end: float, big: bool, names: dict[int, float] | None = None) -> None:
    R = g.row(race.year)
    low = race.year in g.low       # ligne basse : tout le texte sur une ligne
    w = race.winner
    # tailles de texte d'après la hauteur de ligne pleine
    s_main, s_sub = text_sizes(g)
    cap = 0.70                     # hauteur de capitales / corps, à peu près
    y1, y2 = y + R * 0.25 + s_main * cap / 2, y + R * 0.75 + s_sub * cap / 2
    yc = y + R / 2 + s_main * cap / 2          # ligne unique d'une ligne basse
    m = int(race.date[5:7])
    mois = MOIS[m - 1] if m != 6 else None
    if big:
        # sous un filet, centrée dans sa ligne ; le mois éventuel à sa droite
        if BIG_CAP > R - 0.8:
            svg.warnings.append(f"grande année trop haute pour la ligne ({R:.2f} mm)")
        svg.line(M, y, W - M, y, stroke=INK, width=GRID_W)
        disp(svg, YEAR_X, y + (R + BIG_CAP) / 2, str(race.year), BIG_CAP, anchor="end")
        if mois:
            mx0, mx1 = CH_X0 + 0.8, CH_X0 + 0.8 + tw(mois, s_sub, weight=700)
            if any(x - g.car[0] / 2 < mx1 + 0.5 for _, x, _ in stacks(race, g)):
                svg.warnings.append(f"{race.year} : pas de place pour le mois")
            svg.text(mx0, y2, mois, s_sub, fill=ACCENT, weight=700, halo=bg)
    else:
        # sur la ligne du vainqueur ; dessous, le mois (ligne basse sans mois : centrée)
        disp(svg, YEAR_X, yc if low and not mois else y1, str(race.year), s_main * cap,
             anchor="end", thin=(bg, YEAR_THIN))
        if mois:
            svg.text(YEAR_X, y2, mois, s_sub, fill=ACCENT, weight=700, anchor="end")

    # voitures, colonne par colonne de haut en bas ; le vainqueur par-dessus
    cars = stacks(race, g)
    # de gauche à droite, chaque puce avec son code puis son icône : une puce passe
    # par-dessus l'icône de sa voisine de gauche ; le trophée du vainqueur en dernier
    def chip(e, x, cy):
        m = race.marque if e is w else marque_of(e.chassis)
        mark(svg, x, y + cy, m, "cl" if e is w else kind(e), size=g.car, with_badge=False,
             left=icon_of(e, e is w))
    row = (y + 0.1, y + R - 0.1)
    for e, x, cy in sorted(cars, key=lambda c: (c[1], c[2])):
        chip(e, x, cy)
        if e is not w:
            badge(svg, x, y + cy, icon_of(e), g.car)
    for e, x, cy in cars:
        if e is w:
            badge(svg, x, y + cy, "win", g.car, row=row)

    # à droite de la puce du vainqueur, sur une ligne repère de l'axe :
    # ligne 1, voiture · distance · équipage ; ligne 2, les faits (ligne basse : les faits
    # suivent l'équipage, sur la même ligne)
    draw_labels(svg, y, race, g, cars, x0, names or {})
    if low:
        y1 = yc
    car = w.chassis.replace('"', "")
    dist = f"{nb(w.distance)} km"
    svg.text(x0, y1, car, s_main, weight=700, halo=bg)
    x = x0 + tw(car, s_main, weight=700) + 1.2
    svg.text(x, y1, dist, s_sub, fill=INK2, halo=bg)
    x += tw(dist, s_sub) + 2.4
    FH = s_sub * 0.57
    FW, GAP = FH * 1.42, s_sub * 0.66
    for n, c in ((surname(n), c) for n, c in w.drivers):
        svg.text(x, y1, n, s_sub, halo=bg)
        x += tw(n, s_sub) + 0.6
        svg.flag(x, y1 - FH + 0.05, FW, FH, c)
        x += FW + GAP
    if x - GAP > x_end:
        svg.warnings.append(f"{race.year} : vainqueur trop long ({x - GAP - x_end:.0f} mm)")

    # faits : au cas par cas, selon la place qui reste jusqu'au bord droit
    fx, fy = (x - GAP + LOW_SEP, y1) if low else (x0, y2)
    lines, ok = choose_facts(fact, tags, more, x_end - fx, s_sub)
    if not ok:
        svg.warnings.append(f"{race.year} : faits trop longs pour {x_end - fx:.0f} mm")
    for ln in lines:
        draw_rich(svg, fx, fy, ln, s_sub, halo=bg)


LOW_SEP = 2.4                # ligne basse : blanc entre l'équipage et les faits (mm)


def text_sizes(g: Grid) -> tuple[float, float]:
    """Corps (année, voiture) et (mois, distance, équipage, faits)."""
    return g.size(0.40), g.size(0.36)


def winner_width(race: Race, g: Grid) -> float:
    """Largeur de « voiture distance équipage » (voir draw_row)."""
    s_main, s_sub = text_sizes(g)
    w = race.winner
    FH = s_sub * 0.57
    x = tw(w.chassis.replace('"', ""), s_main, weight=700) + 1.2
    x += tw(f"{nb(w.distance)} km", s_sub) + 2.4
    x += sum(tw(surname(n), s_sub) + 0.6 + FH * 1.42 + s_sub * 0.66 for n, _ in w.drivers)
    return x - s_sub * 0.66


def fits_low(race: Race, g: Grid, x0: float, x_end: float, fact: str | None,
             tags: list[str]) -> bool:
    """La course tient-elle en ligne basse : voitures en STACK_LOW étages sans s'écarter de
    plus de LOW_SHIFT de leur distance, vainqueur et faits essentiels sur une seule ligne ?"""
    if race.year % 5 == 0:       # grande année : plus haute qu'une ligne basse
        return False
    gl = Grid(g.pitch, g.low | {race.year})
    lap_km = lap_len(race)
    if any(abs(x - km_x((e.laps or 0) * lap_km)) > LOW_SHIFT for e, x, _ in stacks(race, gl)):
        return False
    room = x_end - x0 - winner_width(race, g) - LOW_SEP
    return room > 0 and choose_facts(fact, tags, [], room, text_sizes(g)[1])[1]


# --- En-tête & pied ----------------------------------------------------------
CIRC_CLEAR = 5.0             # le texte des lignes s'arrête à tant du bord gauche du tracé
CIRC_H = 70.0                # hauteur du tracé du circuit : déborde de l'en-tête
LEG_FS = 2.2                 # corps du texte de la légende
LEG_GAP = 3.0                # entre deux colonnes de la légende
LEG_SIDE = 4.0               # blanc entre la légende et le circuit
SUB_GAP = 6.0                # blanc minimal de part et d'autre du sous-titre (centré)
SUB_YEAR_GAP = 3.5           # entre les années du sous-titre et leurs phrases


def circuit_box(circ: circuit.Circuit) -> tuple[float, float, float, float]:
    """Emplacement du tracé du circuit, en haut à droite : (x0, y0, x1, y1)."""
    bx, by, bw, bh = circ.bbox
    w = bw * CIRC_H / bh
    return (W - M - 1.0 - w, M + 0.5, W - M - 1.0, M + 0.5 + CIRC_H)


def circuit_left(circ: circuit.Circuit, y: float) -> float:
    """Bord gauche du tracé du circuit (axe, sans le liseré) à la hauteur y : le plus à
    gauche des points où le tracé coupe l'horizontale y ; W s'il ne la coupe pas."""
    x0, y0, x1, y1 = circuit_box(circ)
    bx, by, bw, bh = circ.bbox
    k = (y1 - y0) / bh
    pts = [(x0 + (px - bx) * k, y0 + (py - by) * k) for px, py in circ.track]
    return min(crossings(pts, y), default=W)


def crossings(pts: list[tuple[float, float]], y: float) -> list[float]:
    """Abscisses où la polyligne fermée pts coupe l'horizontale y."""
    return [ax + (bx - ax) * (y - ay) / (by - ay)
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1])
            if by != ay and min(ay, by) <= y <= max(ay, by)]


def legend_columns(races: list[Race]) -> list[tuple[str, list[tuple[str, object]]]]:
    """Légende en quatre colonnes : issues (7 + 6), constructeurs (7 + 7). Chaque colonne
    porte un intertitre ('' pour la suite de la précédente)."""
    held = [r for r in races if not r.cancelled]
    wins = Counter(r.marque for r in held)
    issues = [("car", ("Ferrari", "classée"))] + [("icon", kl) for kl in LEGEND]
    makers = [("car", (m, m + (f" · {wins[m]}" if wins.get(m) else "")))
              for m in sorted(COLORS, key=lambda m: -wins.get(m, 0))]
    return [("FIN DE COURSE", issues[:7]), ("", issues[7:]),
            ("CONSTRUCTEURS · VICTOIRES", makers[:7]), ("", makers[7:])]


LEG_TITLE = 0.85             # corps des intertitres de la légende (× LEG_FS)


def legend_boxes(races: list[Race], h: float) -> tuple[list[tuple[float, float]], float]:
    """Encombrement de chaque ligne de la légende haute de h : (x de fin, y de base),
    x compté depuis le bord gauche de la légende, y depuis son haut ; plus la largeur
    totale en dernier élément."""
    cols = legend_columns(races)
    lh = h / 8                                    # intertitre + 7 lignes
    out, x = [], 0.0
    for title, items in cols:
        cw = max(3.2 + tw(d[1], LEG_FS) for _, d in items)
        if title:
            out.append((x + tw(title, LEG_FS * LEG_TITLE, weight=700)
                        + 0.25 * len(title), lh * 0.7))
        out += [(x + 3.2 + tw(d[1], LEG_FS), (i + 1.75) * lh) for i, (_, d) in enumerate(items)]
        x += cw + LEG_GAP
    return out, x - LEG_GAP


def draw_legend(svg: Svg, races: list[Race], x: float, y0: float, h: float) -> None:
    """Légende en grille, à partir de x, sur la hauteur h depuis y0."""
    cols = legend_columns(races)
    lh = h / 8                                    # intertitre + 7 lignes
    for title, items in cols:
        cw = max(3.2 + tw(d[1], LEG_FS) for _, d in items)
        if title:
            svg.text(x, y0 + lh * 0.7, title, LEG_FS * LEG_TITLE, weight=700, spacing=0.25)
        for i, (kind_, data) in enumerate(items):
            cy = y0 + (i + 1.75) * lh
            if kind_ == "car":
                m, lab = data
                mark(svg, x + 1.2, cy - 0.75, m, "cl", size=CAR)
            else:
                k, lab = data
                svg.add(icon(k, x + 1.2, cy - 0.8, 2.3))
            svg.text(x + 3.2, cy, lab, LEG_FS)
        x += cw + LEG_GAP


def draw_header(svg: Svg, races: list[Race], lines: list[tuple[str, str]],
                circ: circuit.Circuit) -> None:
    """Titre à gauche, sous-titre à sa droite (calé sur ses deux lignes), légende,
    puis la place du circuit (dessiné par-dessus tout, à la fin)."""
    y0 = M
    # « 24 » rouge + HEURES / DU MANS, comme sur l'affiche de 1956
    big = 23.0
    w24 = disp(svg, M - 0.5, y0 + big, "24", big, fill=RED)
    x = M + w24 + 2.5
    hc = (big - 2.6) / 2
    w1 = disp(svg, x, y0 + hc, "HEURES", hc)
    w2 = disp(svg, x, y0 + big, "DU MANS", hc)
    # sous-titre sur les deux lignes du titre : « 1923  toutes les courses » /
    # « 2026  toutes les voitures », années à la hauteur de HEURES ; les deux années et les
    # deux phrases sont justifiées (même largeur, en espaçant les lettres de la plus courte)
    # légende : la plus à droite possible sans toucher la ligne droite du circuit (en
    # biais : la dernière colonne, courte, passe au-dessus), à LEG_SIDE de lui ; reach =
    # place entre le bord gauche de la légende et le circuit, au plus juste
    ly, lh = y0 - 0.5, big + 1.5
    boxes, _ = legend_boxes(races, lh)
    reach = min(circuit_left(circ, ly + by) - bx for bx, by in boxes)
    lx = reach - LEG_SIDE
    # sous-titre centré entre le titre et la légende : autant de blanc de part et d'autre,
    # au moins SUB_GAP
    t_end = x + max(w1, w2)
    yw = max(tw(yr, hc / cap_ratio(DISPLAY), family=DISPLAY) for yr, _ in lines)
    pw = max(tw(t, 1.0, family=DISPLAY) for _, t in lines)       # largeur pour 1 mm de corps
    pcap = min(hc, (lx - t_end - 2 * SUB_GAP - yw - SUB_YEAR_GAP) / pw * cap_ratio(DISPLAY))
    sub_w = yw + SUB_YEAR_GAP + pw * pcap / cap_ratio(DISPLAY)
    sx = t_end + (lx - t_end - sub_w) / 2
    tx = sx + yw + SUB_YEAR_GAP
    sub_end = sx + sub_w
    for (yr, t), base in zip(lines, (y0 + hc, y0 + big)):
        disp(svg, sx, base, yr, hc, fill=RED, width=yw)
        disp(svg, tx, base, t, pcap, width=sub_end - tx)
    draw_legend(svg, races, lx, ly, lh)
    if pcap < hc * 0.5:
        svg.warnings.append(f"sous-titre écrasé : capitales de {pcap:.1f} mm")


CIRC_FS = 2.6                # corps des noms des virages, posés lettre à lettre le long du tracé
CIRC_GAP = 1.0               # entre l'axe du tracé et le pied (ou le haut) des lettres
CIRC_STEP = 0.2              # pas du tracé rééchantillonné, en mm
CIRC_SMOOTH = 4.0            # demi-largeur du lissage du tracé sous les noms, en mm


def resample(pts: list[tuple[float, float]], step: float) -> list[tuple[float, float]]:
    """Polyligne fermée rééchantillonnée à pas constant (le dernier point rejoint le premier)."""
    out, carry = [pts[0]], 0.0
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        d = math.hypot(bx - ax, by - ay)
        t = step - carry
        while t <= d:
            out.append((ax + (bx - ax) * t / d, ay + (by - ay) * t / d))
            t += step
        carry = d - (t - step)
    return out


def smoothed(pts: list[tuple[float, float]], r: int) -> list[tuple[float, float]]:
    """Moyenne glissante (sur 2r + 1 points) d'une polyligne fermée."""
    n = len(pts)
    return [(sum(pts[(i + j) % n][0] for j in range(-r, r + 1)) / (2 * r + 1),
             sum(pts[(i + j) % n][1] for j in range(-r, r + 1)) / (2 * r + 1)) for i in range(n)]


def curved_text(svg: Svg, loop: list[tuple[float, float]], near: tuple[float, float],
                name: str, side: int, halo: bool) -> None:
    """Nom posé lettre à lettre le long de la polyligne fermée loop, centré sur son point le
    plus proche de near, lu de gauche à droite ; side = +1 à l'extérieur de la boucle, -1 à
    l'intérieur. Avec halo, seul le contour couleur du fond (dessiné avant toutes les
    lettres)."""
    n = len(loop)
    i0 = min(range(n), key=lambda i: math.dist(loop[i], near))
    # boucle dans le sens des aiguilles d'une montre (y vers le bas) : l'extérieur est à
    # gauche du sens de parcours
    cw = sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1])) > 0
    flip = loop[(i0 + 1) % n][0] < loop[i0 - 1][0]       # sens de lecture : vers la droite
    if flip:
        loop, i0 = loop[::-1], n - 1 - i0
    up = (side > 0) == (cw != flip)                      # le nom au-dessus du tracé ?
    cap = CIRC_FS * cap_ratio(SANS)
    off = CIRC_GAP if up else -(CIRC_GAP + cap)          # ligne de base, vers le haut
    widths = [tw(c, CIRC_FS, italic=True) for c in name]
    m = round((sum(widths) + 4 * CIRC_SMOOTH) / CIRC_STEP)
    # ligne de base : le tracé décalé de off vers le haut (gauche du sens de lecture)
    base, ang = [], []
    for j in range(-m, m + 1):
        (ax, ay), (bx, by) = loop[(i0 + j - 1) % n], loop[(i0 + j + 1) % n]
        d = math.hypot(bx - ax, by - ay)
        tx, ty = (bx - ax) / d, (by - ay) / d
        px, py = loop[(i0 + j) % n]
        base.append((px + ty * off, py - tx * off))
        ang.append(math.degrees(math.atan2(ty, tx)))
    cum = [0.0]
    for a, b in zip(base, base[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    pos = cum[m] - sum(widths) / 2
    for c, w in zip(name, widths):
        s_ = pos + w / 2
        j = min(max(bisect(cum, s_), 1), len(cum) - 1)        # s_ entre cum[j-1] et cum[j]
        t = (s_ - cum[j - 1]) / ((cum[j] - cum[j - 1]) or 1)
        x = base[j - 1][0] + t * (base[j][0] - base[j - 1][0])
        y = base[j - 1][1] + t * (base[j][1] - base[j - 1][1])
        a = ang[j - 1] + t * (ang[j] - ang[j - 1])
        style = (f"font-family:'{SANS}';font-size:{CIRC_FS:.2f}px;font-style:italic;"
                 "font-stretch:condensed")
        paint = (f'fill="{BG}" stroke="{BG}" stroke-width="{CIRC_FS * 0.22:.2f}" '
                 'stroke-linejoin="round"' if halo else f'fill="{INK2}"')
        svg.add(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="middle" {paint} style="{style}" '
                f'transform="rotate({a:.1f} {x:.2f} {y:.2f})">{escape(c)}</text>')
        pos += w


CIRC_W = 1.0                 # épaisseur du tracé
CIRC_HALO = 4.0              # épaisseur de son liseré couleur du fond (l'intérieur de la
                             # boucle est aussi couleur du fond)
CIRC_CHECK = 0.4             # côté d'une case de la ligne de départ (damier 4 × 2)
CIRC_ARROW = (3.0, 5.0, 1.6)  # flèche du sens de la course : début et longueur le long du
                             # tracé après le départ, écart au tracé (côté intérieur), en mm
CIRC_LINE = 0.3              # épaisseur des flèches et de l'échelle
CIRC_INFO_DY = 11.0          # nord et échelle : sous la longueur du circuit, de tant (mm)
CIRC_NORTH = 5.0             # longueur de la flèche du nord (mm)
CIRC_INFO_FS = 2.2           # corps du « N » et de « 1 km »


def polyline(pts: list[tuple[float, float]], closed: bool = False) -> str:
    """Attribut d d'un chemin SVG passant par pts."""
    d = "M" + " L".join(f"{px:.2f} {py:.2f}" for px, py in pts)
    return d + " Z" if closed else d


def arrow_head(x: float, y: float, a: float, size: float, col: str) -> str:
    """Pointe de flèche pleine en (x, y), tournée de a degrés (0 : vers la droite)."""
    return (f'<path d="M0 0 L{-size:.2f} {-size / 2:.2f} L{-size:.2f} {size / 2:.2f} Z" '
            f'fill="{col}" transform="translate({x:.2f} {y:.2f}) rotate({a:.1f})"/>')


def draw_circuit_info(svg: Svg, circ: circuit.Circuit, track: list[tuple[float, float]],
                      cx: float, cy: float, k: float) -> None:
    """Sens de la course (flèche le long du tracé, côté intérieur, juste après le départ),
    flèche du nord (le tracé est tourné de circuit.ROTATION) et échelle de 1 km, centrées
    en (cx, cy) ; k : mm par mètre."""
    # sens de la course : le tracé, rééchantillonné, part du départ dans le sens de la course
    a0, ln, gap = CIRC_ARROW
    pts = resample(track, CIRC_STEP)
    seg = pts[round(a0 / CIRC_STEP):round((a0 + ln) / CIRC_STEP) + 1]
    side = 1 if sum((bx - ax) * (by + ay) for (ax, ay), (bx, by)
                    in zip(track, track[1:] + track[:1])) < 0 else -1   # intérieur : droite
    off = []
    for i, (px, py) in enumerate(seg):
        (ax, ay), (bx, by) = seg[max(i - 1, 0)], seg[min(i + 1, len(seg) - 1)]
        d = math.hypot(bx - ax, by - ay)
        off.append((px - side * (by - ay) / d * gap, py + side * (bx - ax) / d * gap))
    svg.add(f'<path d="{polyline(off[:-3])}" fill="none" stroke="{INK2}" '
            f'stroke-width="{CIRC_LINE}"/>')
    (ax, ay), (bx, by) = off[-3], off[-1]
    svg.add(arrow_head(bx, by, math.degrees(math.atan2(by - ay, bx - ax)), 1.0, INK2))
    # nord : (0, -1) avant rotation (y vers le bas)
    r = math.radians(circuit.ROTATION)
    nx, ny = math.sin(r), -math.cos(r)
    n2 = CIRC_NORTH / 2
    x0, y0, x1, y1 = cx - nx * n2, cy - ny * n2, cx + nx * n2, cy + ny * n2
    svg.line(x0, y0, x1 - nx * 0.8, y1 - ny * 0.8, stroke=INK2, width=CIRC_LINE)
    svg.add(arrow_head(x1, y1, math.degrees(math.atan2(ny, nx)), 1.0, INK2))
    fs = CIRC_INFO_FS
    svg.text(x1 + nx * 1.6, y1 + ny * 1.6 + fs * cap_ratio(SANS) / 2, "N", fs, fill=INK2,
             weight=700, anchor="middle")
    # échelle : 1 km, sous le nord, avec ses deux bouts relevés
    L = 1000 * k
    sx, sy = cx - L / 2, cy + n2 + 2.5
    svg.add(f'<path d="M{sx:.2f} {sy - 0.6:.2f} V{sy:.2f} H{sx + L:.2f} V{sy - 0.6:.2f}" '
            f'fill="none" stroke="{INK2}" stroke-width="{CIRC_LINE}"/>')
    svg.text(cx, sy - 0.8, "1 km", fs, fill=INK2, anchor="middle")


def draw_circuit(svg: Svg, circ: circuit.Circuit, x: float, y: float, h: float) -> float:
    """Tracé actuel du circuit de la Sarthe (OpenStreetMap), haut de h mm, par-dessus le
    reste (un liseré couleur du fond le détache des lignes du tableau), avec la ligne de
    départ en damier et les noms des virages. Renvoie sa largeur. (À cette échelle, 1 mm
    ≈ 70 m : la voie des stands et les bâtiments de circ ne se verraient pas.)"""
    bx, by, bw, bh = circ.bbox
    k = h / bh
    w = bw * k

    def at(p: tuple[float, float]) -> tuple[float, float]:
        return x + (p[0] - bx) * k, y + (p[1] - by) * k

    track = [at(p) for p in circ.track]
    svg.add(f'<path d="{polyline(track, True)}" fill="{BG}" stroke="{BG}" '
            f'stroke-width="{CIRC_HALO}" stroke-linejoin="round"/>')
    svg.add(f'<path d="{polyline(track, True)}" fill="none" stroke="{INK}" '
            f'stroke-width="{CIRC_W}" stroke-linejoin="round"/>')
    # ligne de départ : damier en travers du tracé, au point du tracé le plus proche
    n = len(track)
    i = min(range(n), key=lambda j: math.dist(track[j], at(circ.start)))
    (ax, ay), (cx_, cy_) = track[i - 1], track[(i + 1) % n]
    a = math.degrees(math.atan2(cy_ - ay, cx_ - ax))
    sx, sy = track[i]
    c = CIRC_CHECK
    cells = "".join(f'<rect x="{-c + jj * c:.2f}" y="{-2 * c + ii * c:.2f}" width="{c}" '
                    f'height="{c}" fill="{INK if (ii + jj) % 2 else BG}"/>'
                    for ii in range(4) for jj in range(2))
    svg.add(f'<g transform="translate({sx:.2f} {sy:.2f}) rotate({a:.1f})">{cells}</g>')
    # longueur du circuit, puis nord et échelle dessous, au milieu de la boucle là où elle
    # est la plus large (dans sa moitié haute)
    def inner(yy: float) -> tuple[float, float]:
        xs = crossings(track, yy)
        return (max(xs) - min(xs), (max(xs) + min(xs)) / 2) if len(xs) >= 2 else (0.0, x)
    ly = max((y + h * f / 100 for f in range(15, 55)), key=lambda yy: inner(yy)[0])
    lx = inner(ly)[1]
    iy = ly + CIRC_INFO_DY
    draw_circuit_info(svg, circ, track, inner(iy + 2)[1], iy, k)
    # noms : centrés sur le point du tracé le plus proche du milieu de leur voie, décalé
    smooth = smoothed(resample(track, CIRC_STEP), round(CIRC_SMOOTH / CIRC_STEP))
    marks = []
    for key, name, side, (dx, dy) in circuit.LANDMARKS:
        pts = circ.names.get(key)
        if not pts:
            svg.warnings.append(f"circuit : pas de voie « {key} » dans OSM")
            continue
        mx, my = at((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
        near = min(smooth, key=lambda p: math.dist(p, (mx, my)))
        marks.append(((near[0] + dx, near[1] + dy), name, side))
    for halo in (True, False):
        for near, name, side in marks:
            curved_text(svg, smooth, near, name, side, halo)
    cx, cy = lx, ly
    svg.text(cx, cy, f"{nb(circ.length)} m", 5.0, family=SCRIPT, fill=RED, anchor="middle", halo=BG)
    svg.text(cx, cy + 3.6, "circuit actuel", 2.4, fill=INK2, anchor="middle", halo=BG)
    return w


AXIS_DY = 1.0                # ligne de base des étiquettes, au-dessus de l'axe
                             # (laisse passer le jambage du p de « départ »)
AXIS_W = 0.3                 # épaisseur de l'axe horizontal et des graduations
TICK_MAJOR = (AXIS_DY + BIG_CAP) / 2   # graduation des 1 000 km : mi-hauteur des chiffres
TICK_MINOR = 1.0             # graduation des 500 km, vers le bas (les étiquettes des
                             # 1 000 km arrivent jusqu'à elle)
GRID_W = 0.12                # filets de la grille : verticaux (tous les 1 000 km) et des grandes années
TICK_GAP = 0.8               # entre une graduation et son étiquette (alignée à gauche)


def draw_axis(svg: Svg, y_top: float, y_bot: float) -> None:
    """Axe des abscisses en haut du graphique (la grille est tracée par draw_grid) : trait
    horizontal, graduations tous les 500 km (montantes aux 1 000 km) ; aux 1 000 km,
    étiquette posée sur l'axe à droite de la graduation, borne (ou drapeau) à sa gauche."""
    svg.line(M, y_top, km_x(KM_MAX), y_top, stroke=INK, width=AXIS_W)
    for km in range(0, int(KM_MAX) + 1, 500):
        x = km_x(km)
        major = km % 1000 == 0
        if km == 0:                                # ligne de départ : trait noir épais
            svg.line(x, y_top - TICK_MAJOR, x, y_bot, stroke=INK, width=START_W)
        else:
            svg.line(x, y_top - TICK_MAJOR if major else y_top, x,
                     y_top if major else y_top + TICK_MINOR, stroke=INK, width=AXIS_W)
        if major:
            if km:
                borne(svg, x - TICK_GAP - BORNE_W / 2, y_top - AXIS_DY - BORNE_H)
                disp(svg, x + TICK_GAP, y_top - AXIS_DY, f"{nb(km)} km", BIG_CAP)
            else:                                  # à 0 km, le drapeau tient lieu de borne
                draw_flag(svg, x - TICK_GAP - 0.15, y_top)
                disp(svg, x + TICK_GAP, y_top - AXIS_DY, "départ", BIG_CAP)
    svg.text(M, y_top - AXIS_DY, "ANNÉE", 1.9, weight=700, fill=INK2, spacing=0.15)


# borne kilométrique, à gauche de la graduation des 1 000 km : de la hauteur des étiquettes
BORNE_H = BIG_CAP
BORNE_W, BORNE_CAP = BORNE_H * 0.62, BORNE_H * 0.33


def borne(svg: Svg, x: float, y0: float) -> None:
    """Borne kilométrique (sommet rouge arrondi, corps blanc), centrée sur x, son sommet
    en y0."""
    x0, x1, yb, yc = x - BORNE_W / 2, x + BORNE_W / 2, y0 + BORNE_H, y0 + BORNE_CAP
    rr = BORNE_W * 0.4

    def top(y_end: float) -> str:
        return (f"M{x0:.2f} {y_end:.2f}V{y0 + rr:.2f}Q{x0:.2f} {y0:.2f} {x0 + rr:.2f} {y0:.2f}"
                f"H{x1 - rr:.2f}Q{x1:.2f} {y0:.2f} {x1:.2f} {y0 + rr:.2f}V{y_end:.2f}Z")

    svg.add(f'<path d="{top(yb)}" fill="{BG}"/>')
    svg.add(f'<path d="{top(yc)}" fill="{RED}"/>')
    svg.add(f'<path d="{top(yb)}" fill="none" stroke="{INK}" stroke-width="0.15"/>')


GRID_CLEAR = 1.5             # blanc entre un filet de la grille et le texte d'une ligne


def draw_grid(svg: Svg, rows: list[tuple[float, float, float]]) -> None:
    """Grille verticale tous les 1 000 km, interrompue là où elle croiserait le texte :
    rows donne, pour chaque ligne, (haut, hauteur, abscisse où commence son texte)."""
    for km in range(1000, int(KM_MAX) + 1, 1000):
        x = km_x(km)
        y0 = None                              # début du tronçon en cours
        for y, h, x_text in rows + [(rows[-1][0] + rows[-1][1], 0.0, -1.0)]:
            if x < x_text - GRID_CLEAR:
                y0 = y if y0 is None else y0
            elif y0 is not None:
                svg.line(x, y0, x, y, stroke=INK, width=GRID_W)
                y0 = None


def draw_flag(svg: Svg, x: float, y: float) -> None:
    """Drapeau à damier en haut de la ligne 0 km, flottant vers la gauche (comme les bornes,
    à gauche de la graduation) : hampe en x, posée sur l'axe en y."""
    cols, rows = 5, 3
    top = y - AXIS_DY - BIG_CAP - FLAG_UP      # drapeau levé : on voit la hampe dessous
    svg.line(x, y, x, top, stroke=INK, width=0.3)
    xp = x - 0.15                              # bord du drapeau contre la hampe
    for i in range(cols):                      # i : rang de la colonne depuis la hampe
        for j in range(rows):
            # léger ondoiement : chaque colonne descend un peu, selon un sinus
            dy = 0.35 * math.sin(i / (cols - 1) * math.pi)
            svg.rect(xp - (i + 1) * CHECK, top + 0.1 + j * CHECK + dy, CHECK, CHECK,
                     INK if (i + j) % 2 == 0 else BG)
    svg.add(f'<path d="M{xp:.2f} {top + 0.1:.2f} ' + "".join(
        f"L{xp - (i + 1) * CHECK:.2f} "
        f"{top + 0.1 + 0.35 * math.sin(i / (cols - 1) * math.pi):.2f} " for i in range(cols))
        + f'V{top + 0.1 + rows * CHECK:.2f}" fill="none" stroke="{INK}" stroke-width="0.08"/>')


AUTHOR = "Réalisé par xdze2 · 2026 · CC BY-NC-SA 4.0"   # signature et licence, en bas à droite du pied de page


def draw_footer(svg: Svg) -> None:
    y = H - M - 3.5
    src = ("Sources : résultats d'après github.com/gdsotirov/lemans24 (données issues de "
           f"Wikipédia, licence CC BY-SA 3.0) ; anecdotes : Wikipédia ; drapeaux : flag-icons (MIT). "
           f"{circuit.CREDIT}. Distance d'une voiture = tours × longueur du circuit.")
    svg.text(M, y, src, MIN_FONT, fill=INK2)
    # signature sur la première ligne, calée à droite
    svg.text(W - M, y, AUTHOR, MIN_FONT, weight=700, fill=INK, anchor="end")
    if M + tw(src, MIN_FONT) + 4.0 > W - M - tw(AUTHOR, MIN_FONT, weight=700):
        svg.warnings.append("pied de page : pas de place pour la signature")
    svg.text(M, y + 3.0, "Une puce = une voiture au départ ; autres constructeurs en gris, avec leur code. "
             "Constructeur = celui du châssis ; la Dauer 962 (1994) et les TWR-Porsche "
             f"(1996-97) sont comptées comme Porsche. Les voitures se lisent colonne par colonne, "
             f"de haut en bas, dans l'ordre d'arrivée (le vainqueur en bas à droite), {STACK_H} au "
             f"plus par colonne ({STACK_LOW} sur les premières lignes), chacune au plus près de "
             "sa distance.", MIN_FONT, fill=INK2)


def rows_of(races: list[Race]) -> list[tuple[str, list[Race]]]:
    """Une ligne par course ; les années sans course consécutives sont regroupées."""
    rows: list[tuple[str, list[Race]]] = []
    for r in races:
        if r.cancelled and rows and rows[-1][0] == "gap" and rows[-1][1][-1].year == r.year - 1:
            rows[-1][1].append(r)
        else:
            rows.append(("gap" if r.cancelled else "race", [r]))
    return rows


def zigzag(x0: float, x1: float, y: float, amp: float = 0.3, period: float = 2.2) -> str:
    pts, x, up = [f"M{x0:.2f} {y:.2f}"], x0, True
    while x < x1:
        x = min(x1, x + period / 2)
        pts.append(f"L{x:.2f} {y - amp if up else y + amp:.2f}")
        up = not up
    return "".join(pts)


def draw_gap(svg: Svg, y: float, h: float, years: list[Race]) -> None:
    """Années sans course : ligne brisée (rupture d'axe) sur toute la largeur."""
    mid = y + h / 2
    a, b = years[0].year, years[-1].year
    lab = str(a) if a == b else f"{a}–{b % 100:02d}"
    zx = max(CH_X0 - 2, YEAR_X + 0.8)
    svg.add(f'<path d="{zigzag(zx, W - M, mid)}" fill="none" stroke="{RED}" '
            f'stroke-width="0.25" stroke-linejoin="round"/>')
    svg.text(YEAR_X, mid + 0.75, lab, 2.2, weight=700, fill=RED, anchor="end")
    txt = CANCELLED.get(a, years[0].cancel_reason or "Pas de course")
    tx = CH_X0 + 3
    svg.rect(tx - 1.2, mid - 1.6, tw(txt, MIN_FONT, italic=True) + 2.4, 3.0, BG)
    svg.text(tx, mid + 0.75, txt, MIN_FONT, italic=True, fill=RED)


def render(races: list[Race], flag_dir: Path) -> tuple[str, list[str]]:
    svg = Svg()
    defs, svg.flags = flag_symbols(flag_dir)
    svg.add(defs)
    svg.add(icon_symbols())
    # polices d'affichage intégrées (elles ne sont pas installées partout)
    svg.add(f"<style>{font_face(DISPLAY)}\n{font_face(SCRIPT)}\n{font_face(CODE_FONT)}</style>")
    svg.rect(0, 0, W, H, BG)
    held = [r for r in races if not r.cancelled]
    # le tracé du circuit (OSM) est lu dans raw/, à côté du dossier des drapeaux
    circ = circuit.load(flag_dir.parent / "raw")
    draw_header(svg, races, [(str(held[0].year), "toutes les courses"),
                             (str(held[-1].year), "toutes les voitures")], circ)

    top = M + HEADER + 3.5 + 2.5           # place pour les étiquettes de l'axe
    bottom = H - M - FOOTER - 1.5
    rows = rows_of(races)
    facts = curated()
    tags = auto_tags(races)
    more = extras(races)

    # un seul pas vertical pour toutes les courses, qui remplit toute la place ; les
    # premières courses qui tiennent en ligne basse (voir fits_low) y passent, ce qui
    # agrandit le pas : on recommence jusqu'à ce que l'ensemble des lignes basses soit stable
    n_race = sum(1 for k, _ in rows if k == "race")
    n_gap = len(rows) - n_race
    free = bottom - top - n_gap * GAP_H - n_race * 2 * ROW_PAD
    # le circuit déborde de l'en-tête sur les premières lignes : leur texte s'arrête avant
    box = circuit_box(circ)

    def grid(low: frozenset[int]) -> Grid:
        return Grid(free / (STACK_LOW * len(low) + STACK_H * (n_race - len(low))), low)

    def layout(g: Grid) -> list[tuple[float, float]]:
        ys, y = [], top
        for k, rs in rows:
            h = GAP_H if k == "gap" else g.row(rs[0].year)
            ys.append((y, h))
            y += h
        return ys

    def x_end(y: float, h: float) -> float:
        return box[0] - CIRC_CLEAR if y < box[3] + 1.0 and y + h > box[1] - 1.0 else FACT_END

    low: frozenset[int] = frozenset()
    seen = {low}
    while True:
        g = grid(low)
        x_label = aligned(held, g)
        new = set()
        for (k, rs), (y, h) in zip(rows, layout(g)):
            r = rs[0]
            if k == "gap":
                continue
            if fits_low(r, g, x_label[r.year], x_end(y, h),
                        facts.get(r.year, {}).get("texte"), tags.get(r.year, [])):
                new.add(r.year)
            elif r.year % 5:     # la première course qui ne tient pas clôt les lignes basses
                break
        new = frozenset(new)
        if new == low or new in seen:     # stable (ou cycle : on garde le dernier essai)
            low = new if new == low else low & new
            break
        seen.add(new)
        low = new
    g = grid(low)
    ys = layout(g)
    for i, ((k, _), (y, h)) in enumerate(zip(rows, ys)):
        if k == "race" and sum(1 for kk, _ in rows[:i] if kk == "race") % 2:
            svg.rect(M, y, W - 2 * M, h, BAND)
    draw_axis(svg, top, bottom)
    x_label = aligned(held, g)
    draw_grid(svg, [(y, h, x_label[rs[0].year] if k == "race" else W)
                    for (k, rs), (y, h) in zip(rows, ys)])
    names = first_names(held, g, x_label)
    gaps = [x_label[r.year] - label_x(r, g) for r in held]

    n = 0
    for (k, rs), (y, h) in zip(rows, ys):
        if k == "gap":
            draw_gap(svg, y, h, rs)
            continue
        r = rs[0]
        f = facts.get(r.year, {}).get("texte")
        draw_row(svg, y, g, r, f, tags.get(r.year, []), more.get(r.year, []),
                 BAND if n % 2 else BG, x_label[r.year], x_end(y, h),
                 big=r.year % 5 == 0, names=names.get(r.year))
        n += 1
    draw_circuit(svg, circ, box[0], box[1], CIRC_H)
    draw_footer(svg)
    shift = max(abs(x - km_x((e.laps or 0) * lap_len(r)))
                for k, rs in rows if k == "race" for r in rs for e, x, _ in stacks(r, g))
    svg.warnings.insert(0, f"lignes {g.row():.2f} mm, basses {g.row(min(low, default=0)):.2f} mm "
                           f"({len(low)} : {min(low, default='')}–{max(low, default='')}), voiture {g.car[0]:.2f} × {g.car[1]:.2f} mm, "
                           f"texte {g.size(0.40):.2f} / {g.size(0.36):.2f} mm, "
                           f"décalage max {shift:.1f} mm, texte à {sum(gaps) / len(gaps):.1f} mm "
                           f"du vainqueur en moyenne (min {min(gaps):.1f})")
    return svg.render(), svg.warnings
