"""Mise en page « frise » : une ligne par année, toutes les voitures sur une échelle de km commune."""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path
from dataclasses import dataclass
from xml.sax.saxutils import escape

from .data import Entry, Race, marque_of, surname
from . import circuit
from .faits import auto_tags, curated
from .flags import flag_symbols
from .fonts import cap_ratio, font_face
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
         anchor: str = "start") -> float:
    """Texte en police d'affichage, dimensionné par sa hauteur de capitales (mm).
    Renvoie la largeur."""
    size = cap / cap_ratio(DISPLAY)
    svg.text(x, y, s, size, family=DISPLAY, fill=fill, anchor=anchor)
    return tw(s, size, family=DISPLAY)

# --- Format & grille (mm) -------------------------------------------------
W, H = 420.0, 594.0
M = 10.0
HEADER = 35.0
FOOTER = 7.0
MIN_FONT = 2.12              # 6 pt : plus petite taille de texte
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.",
        "nov.", "déc."]

BIG_X = M                    # année repère (tous les 5 ans), en gros
BIG_CAP = 7.0               # déborde volontairement sur les lignes voisines
YEAR_X = M + 25.5            # année + mois, en petit, à chaque ligne
NB_X = M + 41.5              # « départ → arrivée », aligné à droite
CH_X0 = M + 44.0             # graphique
CH_X1 = W - M - 95.0
TXT_X = W - M - 91.5         # voiture + équipage vainqueurs
KM_MAX = 5600.0
FACT_X = W - M - 54.5        # distance et faits marquants
FACT_END = W - M

# Tout découle de la hauteur d'une ligne (la même pour toutes les courses) : elle contient
# exactement STACK_H voitures, et les textes sont dimensionnés d'après elle.
STACK_H = 4                  # au plus STACK_H voitures par colonne
CAR_RATIO = 1.6              # largeur / hauteur d'une voiture
CHIP_GAP = 0.1               # jour entre deux voitures voisines
ROW_PAD = 0.2                # marge en haut et en bas d'une ligne (place du cadre du vainqueur)
WIN_FRAME = 0.2              # cadre du vainqueur, autour de sa voiture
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
    if marque in CODES:
        return CODES[marque]
    letters = [ch for ch in marque if ch.isalnum()]
    return "".join(letters[:2]).upper()


def color(marque: str) -> str:
    return COLORS.get(marque, OTHER)


def car_km(e: Entry) -> float | None:
    return e.distance


# --- Marques : une voiture = un rectangle avec le code constructeur ---------------
FATAL = INK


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


def burst(x: float, y: float, w: float, h: float, n: int = 10) -> str:
    """Rectangle « froissé » : contour en étoile inscrit dans w × h."""
    pts = []
    for i in range(2 * n):
        a = math.pi * i / n
        k = 1.0 if i % 2 == 0 else 0.72
        c, s = math.cos(a), math.sin(a)
        ex = math.copysign(abs(c) ** 0.4, c)   # superellipse : presque un rectangle
        ey = math.copysign(abs(s) ** 0.4, s)
        pts.append(f"{x + k * ex * w * 0.62:.2f} {y + k * ey * h * 0.72:.2f}")
    return "M" + "L".join(pts) + "Z"


def mark(svg: Svg, x: float, y: float, marque: str, k: str, size: tuple[float, float] = CAR,
         winner: bool = False) -> None:
    c = color(marque)
    w, h = size
    x0, y0, rx = x - w / 2, y - h / 2, h * 0.28
    box = f'x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx:.2f}"'
    txt = on_color(c)
    if k == "cl":
        svg.add(f'<rect {box} fill="{c}"/>')
    elif k == "nc":
        svg.add(f'<rect {box} fill="{c}" fill-opacity="0.38"/>')
        txt = INK
    elif k in ("dnf", "dsq"):
        sw = 0.17
        dash = ' stroke-dasharray="0.35 0.25"' if k == "dsq" else ""
        svg.add(f'<rect x="{x0 + sw / 2:.2f}" y="{y0 + sw / 2:.2f}" width="{w - sw:.2f}" '
                f'height="{h - sw:.2f}" rx="{rx:.2f}" fill="{BG}" stroke="{ink_on_light(c)}" '
                f'stroke-width="{sw}"{dash}/>')
        txt = ink_on_light(c)
    elif k == "acc":
        svg.add(f'<path d="{burst(x, y, w, h)}" fill="{c}"/>')
    elif k == "fatal":  # contour noir et croix, sans code
        svg.add(f'<path d="{burst(x, y, w, h)}" fill="{BG}" stroke="{FATAL}" stroke-width="0.17" '
                f'stroke-linejoin="round"/>')
        a = h * 0.36
        svg.add(f'<path d="M{x:.2f} {y - a:.2f}V{y + a:.2f}M{x - a * 0.6:.2f} {y - a * 0.3:.2f}'
                f'H{x + a * 0.6:.2f}" stroke="{FATAL}" stroke-width="0.2"/>')
        return
    if winner:
        f = WIN_FRAME
        svg.add(f'<rect x="{x0 - f:.2f}" y="{y0 - f:.2f}" width="{w + 2 * f:.2f}" '
                f'height="{h + 2 * f:.2f}" rx="{rx + f:.2f}" fill="none" stroke="{INK}" '
                f'stroke-width="0.24"/>')
    cd = code(marque)
    fs = h * 0.78
    tw_ = tw(cd, fs, weight=700)
    if tw_ > w - 0.35:
        fs *= (w - 0.35) / tw_
    svg.add(f'<text x="{x:.2f}" y="{y + fs * 0.36:.2f}" text-anchor="middle" fill="{txt}" '
            f"style=\"font-family:'{SANS}';font-size:{fs:.2f}px;font-weight:700;"
            f'font-stretch:condensed">{escape(cd)}</text>')


def km_x(km: float) -> float:
    return CH_X0 + (CH_X1 - CH_X0) * km / KM_MAX


ORDER = {"cl": 0, "nc": 1, "dsq": 2, "dnf": 3, "acc": 4, "fatal": 5}


@dataclass(frozen=True)
class Grid:
    """Géométrie commune à toutes les lignes, tirée de la hauteur de ligne."""
    row: float                   # hauteur d'une ligne

    @property
    def pitch(self) -> float:    # pas vertical (une voiture + son jour)
        return (self.row - 2 * ROW_PAD) / STACK_H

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

    # textes : tailles proportionnelles à la ligne, jamais sous 6 pt
    def size(self, k: float) -> float:
        return max(MIN_FONT, k * self.row)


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
    cols = pack([km_x((e.laps or 0) * lap_km) for e in es], STACK_H, col_x)
    out, filled = [], Counter()
    for e, k in zip(es, cols):                     # haut de la ligne, puis vers le bas
        out.append((e, col_x[k], ROW_PAD + (filled[k] + 0.5) * g.pitch))
        filled[k] += 1
    return out


def fact_segments(race: Race, fact: str | None, tags: list[str]) -> list[tuple[str, dict]]:
    segs = [(f"{nb(race.winner.distance)} km ·", {"weight": 700})]
    segs += [(t + " ·", {"weight": 700, "fill": ACCENT}) for t in tags[:2]]
    if fact:
        segs.append((fact, {"italic": True}))
    else:
        segs[-1] = (segs[-1][0].rstrip(" ·"), segs[-1][1])
    return segs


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


def draw_rich(svg: Svg, x: float, y: float, line: list, size: float) -> None:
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
    svg.text(x, y, "".join(spans), size, raw=True)


# --- Lignes ------------------------------------------------------------------
def draw_row(svg: Svg, y: float, g: Grid, race: Race, fact: str | None,
             tags: list[str]) -> None:
    R = g.row
    mid = y + R / 2
    w = race.winner
    # tailles de texte d'après la hauteur de ligne
    s_main = g.size(0.40)          # année, départ → arrivée, voiture
    s_sub = g.size(0.36)           # mois, équipage
    cap = 0.70                     # hauteur de capitales / corps, à peu près
    base = mid + s_main * cap / 2
    if race.year % 5 == 0:
        # calée en haut de sa ligne, sous un filet, et débordant vers le bas
        svg.line(M, y, W - M, y, stroke=INK, width=0.12)
        disp(svg, BIG_X, y + 0.9 + BIG_CAP, str(race.year), BIG_CAP)
    yw = tw(str(race.year), s_main, weight=700)
    svg.text(YEAR_X, base, str(race.year), s_main, weight=700)
    m = int(race.date[5:7])
    svg.text(YEAR_X + yw + 0.6, base, MOIS[m - 1], s_sub, fill=INK2 if m == 6 else ACCENT,
             weight=400 if m == 6 else 700)
    arr = f"\u00a0→\u00a0{len(race.classified)}"
    aw = tw(arr, s_main)
    svg.text(NB_X, base, arr, s_main, fill=INK2, anchor="end")
    svg.text(NB_X - aw - 0.5, base, str(len(race.starters)), s_main, weight=700, anchor="end")

    # voiture (ligne 1) + équipage (ligne 2), chacun dans une demi-ligne
    car = w.chassis.replace('"', "")
    names = [(surname(n), c) for n, c in w.drivers]
    FH = s_sub * 0.57
    FW, GAP = FH * 1.42, s_sub * 0.66
    avail = FACT_X - 2.5 - TXT_X
    cs = svg.fit(car, avail, s_main, MIN_FONT, weight=700)
    svg.text(TXT_X, y + R * 0.25 + cs * cap / 2, car, cs, weight=700)
    crew_w = sum(tw(n, s_sub) + 0.6 + FW for n, _ in names) + GAP * (len(names) - 1)
    if crew_w > avail:
        svg.warnings.append(f"{race.year} : équipage trop long")
    base, x = y + R * 0.75 + s_sub * cap / 2, TXT_X
    for n, c in names:
        svg.text(x, base, n, s_sub, fill=INK2)
        x += tw(n, s_sub) + 0.6
        svg.flag(x, base - FH + 0.05, FW, FH, c)
        x += FW + GAP

    # voitures, colonne par colonne de haut en bas ; le vainqueur par-dessus
    for e, x, cy in stacks(race, g):
        if e is w:
            mark(svg, x, y + cy, race.marque, "cl", size=g.car, winner=True)
        else:
            mark(svg, x, y + cy, marque_of(e.chassis), kind(e), size=g.car)

    # faits : étiquettes calculées + anecdote, sur 3 lignes au plus, centrées
    segs = fact_segments(race, fact, tags)
    fs = g.size(0.36)
    lines = rich_lines(segs, FACT_END - FACT_X, fs)
    if len(lines) > 3:
        svg.warnings.append(f"{race.year} : faits trop longs ({len(lines)} lignes)")
    lines = lines[:3]
    # interligne = un corps, resserré seulement si trois lignes ne tiennent pas sinon
    lh = min(fs, (R - fs * cap - 2 * ROW_PAD) / max(1, len(lines) - 1))
    first = mid - lh * (len(lines) - 1) / 2 + fs * cap / 2
    for i, ln in enumerate(lines):
        draw_rich(svg, FACT_X, first + i * lh, ln, fs)


# --- En-tête & pied ----------------------------------------------------------
def draw_header(svg: Svg, races: list[Race]) -> None:
    held = [r for r in races if not r.cancelled]
    y0 = M
    # « 24 » rouge + HEURES / DU MANS, comme sur l'affiche de 1956
    big = 23.0
    w24 = disp(svg, M - 0.5, y0 + big, "24", big, fill=RED)
    x = M + w24 + 2.5
    hc = (big - 2.6) / 2
    w1 = disp(svg, x, y0 + hc, "HEURES", hc)
    w2 = disp(svg, x, y0 + big, "DU MANS", hc)
    script = f"{held[0].year} – {held[-1].year} · Toutes les courses, toutes les voitures"
    ss = 4.4
    svg.text(M + 1, y0 + big + 7.0, script, ss, family=SCRIPT, fill=RED)
    cx = max(x + max(w1, w2), M + 1 + tw(script, ss, family=SCRIPT)) + 8
    cw = draw_circuit(svg, cx, y0 + 1.0, 26.0)
    x_mid = cx + cw + 9

    # principe, coupé à la largeur disponible
    width = 246 - x_mid
    text = ("Le vainqueur est la voiture qui a parcouru la plus grande distance en 24 heures. "
            "Chaque rectangle est une voiture au départ, placée selon la distance qu'elle a "
            "parcourue : les abandons restent à gauche, les arrivants se regroupent derrière le "
            "vainqueur (encadré). En un siècle, la distance parcourue a plus que doublé, sur un "
            "circuit tracé en grande partie sur des routes ouvertes le reste de l'année.")
    y = y0 + 2.2
    for ln in rich_lines([(text, {})], width, 2.5):
        draw_rich(svg, x_mid, y, ln, 2.5)
        y += 3.2

    # légende : issues
    lx, ly = 252.0, M + 2.2
    svg.text(lx, ly, "LÉGENDE", 2.4, weight=700, spacing=0.3)
    ly += 4.8
    demo = [
        ("cl", "classée"), ("nc", "non classée"), ("dnf", "abandon (panne)"),
        ("acc", "accident"), ("fatal", "accident mortel"), ("dsq", "disqualifiée"),
    ]
    x = lx
    for k, lab in demo:
        mark(svg, x + 1.2, ly - 0.8, "Ferrari", k, size=(2.4, 1.35))
        svg.text(x + 3.0, ly, lab, 2.4)
        x += 5.6 + tw(lab, 2.4)

    # constructeurs : couleur + code
    ly += 4.8
    wins = Counter(r.marque for r in held)
    cols = 5
    entries = sorted(COLORS, key=lambda m: -wins.get(m, 0))
    for i, m in enumerate(entries):
        cx = lx + (i % cols) * 31
        cy = ly + (i // cols) * 3.6
        mark(svg, cx + 1.2, cy - 0.8, m, "cl", size=(2.4, 1.35))
        n = wins.get(m, 0)
        svg.text(cx + 3.0, cy, m + (f" · {n}" if n else ""), 2.4)
    ly += ((len(entries) - 1) // cols + 1) * 3.6
    svg.text(lx, ly, "Autres constructeurs en gris, avec leur code. Nombre = victoires.",
             2.2, fill=INK2, italic=True)

    svg.line(M, M + HEADER - 2, W - M, M + HEADER - 2, stroke=INK, width=0.5)


def draw_circuit(svg: Svg, x: float, y: float, h: float) -> float:
    """Tracé actuel du circuit de la Sarthe, haut de h mm. Renvoie sa largeur."""
    bx, by, bw, bh = circuit.BBOX
    k = h / bh
    w = bw * k

    def at(fx, fy):
        return x + fx * w, y + fy * h

    svg.add(f'<path d="{circuit.D}" transform="translate({x - bx * k:.3f} {y - by * k:.3f}) '
            f'scale({k:.5f})" fill="none" stroke="{INK}" stroke-width="{1.0 / k:.2f}" '
            f'stroke-linejoin="round"/>')
    # ligne de départ, en damier
    sx, sy = at(*circuit.START)
    for i in range(4):
        for j in range(2):
            svg.rect(sx - 0.4 + j * 0.4, sy - 0.8 + i * 0.4, 0.4, 0.4,
                     INK if (i + j) % 2 else BG)
    (ax, ay), (bx2, by2) = (at(*p) for p in circuit.STRAIGHT)
    ang = math.degrees(math.atan2(by2 - ay, bx2 - ax))
    for name, fx, fy, anchor, dx, dy, along in circuit.LANDMARKS:
        px, py = at(fx, fy)
        px, py = px + dx, py + dy
        if along:
            svg.add(f'<g transform="rotate({ang:.2f} {px:.2f} {py:.2f})">')
        svg.text(px, py, name, 2.0, italic=True, fill=INK2, anchor=anchor)
        if along:
            svg.add("</g>")
    cx, cy = at(0.72, 0.36)
    svg.text(cx, cy, "13,626 km", 3.2, family=SCRIPT, fill=RED, anchor="middle")
    svg.text(cx, cy + 3.0, "circuit actuel", 2.0, fill=INK2, anchor="middle")
    return w


def draw_axis(svg: Svg, y_top: float, y_bot: float) -> None:
    for km in range(0, int(KM_MAX) + 1, 500):
        x = km_x(km)
        major = km % 1000 == 0
        svg.line(x, y_top, x, y_bot, stroke=RULE, width=0.25 if major else 0.12,
                 dash=None if major else "0.6 0.8")
        if major:
            lab = f"{nb(km)} km" if km else "0 km"
            for yy in (y_top - 1.2, y_bot + 3.0):
                svg.text(x, yy, lab, MIN_FONT, fill=INK2, anchor="middle")
    for x, lab, anc in ((BIG_X, "ANNÉE", "start"), (NB_X, "DÉP. → ARR.", "end"),
                        (TXT_X, "VAINQUEURS", "start"), (FACT_X, "DISTANCE ET FAITS MARQUANTS", "start")):
        svg.text(x, y_top - 1.2, lab, 1.9, weight=700, fill=INK2, spacing=0.15, anchor=anc)


def draw_footer(svg: Svg) -> None:
    y = H - M - 3.5
    svg.text(M, y, "Sources : résultats d'après github.com/gdsotirov/lemans24 (données issues de "
             "Wikipédia, licence CC BY-SA 3.0) ; anecdotes : Wikipédia ; drapeaux : flag-icons (MIT). "
             f"{circuit.CREDIT}. Distance d'une voiture = tours × longueur du circuit.", MIN_FONT, fill=INK2)
    svg.text(M, y + 3.0, "Constructeur = celui du châssis ; la Dauer 962 (1994) et les TWR-Porsche "
             f"(1996-97) sont comptées comme Porsche. Les voitures se lisent colonne par colonne, "
             f"de haut en bas, dans l'ordre d'arrivée (le vainqueur en bas à droite), {STACK_H} au "
             "plus par colonne, chacune au plus près de sa distance.", MIN_FONT, fill=INK2)


def rows_of(races: list[Race]) -> list[tuple[str, list[Race]]]:
    """Une ligne par course ; les années sans course consécutives sont regroupées."""
    rows: list[tuple[str, list[Race]]] = []
    for r in races:
        if r.cancelled and rows and rows[-1][0] == "gap" and rows[-1][1][-1].year == r.year - 1:
            rows[-1][1].append(r)
        else:
            rows.append(("gap" if r.cancelled else "race", [r]))
    return rows


def zigzag(x0: float, x1: float, y: float, amp: float = 0.55, period: float = 2.2) -> str:
    pts, x, up = [f"M{x0:.2f} {y:.2f}"], x0, True
    while x < x1:
        x = min(x1, x + period / 2)
        pts.append(f"L{x:.2f} {y - amp if up else y + amp:.2f}")
        up = not up
    return "".join(pts)


def draw_gap(svg: Svg, y: float, h: float, years: list[Race]) -> None:
    """Années sans course : ligne brisée (rupture d'axe) sur toute la largeur."""
    mid = y + h / 2
    svg.add(f'<path d="{zigzag(NB_X + 1, W - M, mid)}" fill="none" stroke="{RED}" '
            f'stroke-width="0.25" stroke-linejoin="round"/>')
    a, b = years[0].year, years[-1].year
    lab = str(a) if a == b else f"{a}–{str(b)[2:]}"
    svg.text(YEAR_X, mid + 0.75, lab, 2.2, weight=700, fill=RED)
    txt = CANCELLED.get(a, years[0].cancel_reason or "Pas de course")
    tx = CH_X0 + 3
    svg.rect(tx - 1.2, mid - 1.6, tw(txt, MIN_FONT, italic=True) + 2.4, 3.0, BG)
    svg.text(tx, mid + 0.75, txt, MIN_FONT, italic=True, fill=RED)


def render(races: list[Race], flag_dir: Path) -> tuple[str, list[str]]:
    svg = Svg()
    defs, svg.flags = flag_symbols(flag_dir)
    svg.add(defs)
    # polices d'affichage intégrées (elles ne sont pas installées partout)
    svg.add(f"<style>{font_face(DISPLAY)}\n{font_face(SCRIPT)}</style>")
    svg.rect(0, 0, W, H, BG)
    draw_header(svg, races)

    top = M + HEADER + 3.5
    bottom = H - M - FOOTER - 4
    rows = rows_of(races)
    facts = curated()
    tags = auto_tags(races)

    # une seule hauteur de ligne pour toutes les courses : toute la place disponible
    n_race = sum(1 for k, _ in rows if k == "race")
    n_gap = len(rows) - n_race
    g = Grid((bottom - top - n_gap * GAP_H) / n_race)
    ys, y, n = [], top, 0
    for k, rs in rows:
        h = GAP_H if k == "gap" else g.row
        ys.append((y, h))
        if k == "race":
            if n % 2:
                svg.rect(M, y, W - 2 * M, h, BAND)
            n += 1
        y += h
    draw_axis(svg, top, bottom)

    for (k, rs), (y, h) in zip(rows, ys):
        if k == "gap":
            draw_gap(svg, y, h, rs)
            continue
        r = rs[0]
        f = facts.get(r.year, {}).get("texte")
        draw_row(svg, y, g, r, f, tags.get(r.year, []))
    draw_footer(svg)
    shift = max(abs(x - km_x((e.laps or 0) * lap_len(r)))
                for k, rs in rows if k == "race" for r in rs for e, x, _ in stacks(r, g))
    svg.warnings.insert(0, f"ligne {g.row:.2f} mm, voiture {g.car[0]:.2f} × {g.car[1]:.2f} mm, "
                           f"texte {g.size(0.40):.2f} / {g.size(0.36):.2f} mm, "
                           f"décalage max {shift:.1f} mm")
    return svg.render(), svg.warnings
