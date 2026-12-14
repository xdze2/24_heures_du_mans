"""Mise en page « frise » : une ligne par année, toutes les voitures sur une échelle de km commune."""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path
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

# --- Jeux de polices : (titre / chiffres, script) ---------------------------------
FONTSETS = {
    "blackops": ("Black Ops One", "Kaushan Script"),
    "anton": ("Anton", "Kaushan Script"),
    "bebas": ("Bebas Neue", "Pacifico"),
    "alfa": ("Alfa Slab One", "Pacifico"),
}
DISPLAY, SCRIPT = FONTSETS["alfa"]


def use_fonts(name: str) -> None:
    global DISPLAY, SCRIPT
    DISPLAY, SCRIPT = FONTSETS[name]


def disp(svg: Svg, x: float, y: float, s: str, cap: float, fill: str = INK,
         anchor: str = "start") -> float:
    """Texte en police d'affichage, dimensionné par sa hauteur de capitales (mm).
    Renvoie la largeur."""
    size = cap / cap_ratio(DISPLAY)
    svg.text(x, y, s, size, family=DISPLAY, fill=fill, anchor=anchor)
    return tw(s, size, family=DISPLAY)

# --- Format & grille (mm) -------------------------------------------------
W, H = 420.0, 594.0
M = 14.0
HEADER = 37.0
FOOTER = 11.0
MIN_FONT = 2.12              # 6 pt : plus petite taille de texte
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.",
        "nov.", "déc."]

YEAR_X = M                   # année + mois, alignés à gauche
NB_X = M + 26.5              # « départ → arrivée », aligné à droite
CH_X0 = M + 29.0             # graphique
CH_X1 = 311.0
TXT_X = 314.5                # voiture + équipage vainqueurs
KM_MAX = 5600.0
FACT_X = 351.5               # faits marquants
FACT_END = W - M

CAR = (1.9, 1.0)             # voiture : rectangle (largeur, hauteur), vu de dessus
WIN_CAR = (2.9, 1.6)         # vainqueur
X_NUDGE = 1.6                # glissement latéral max. d'une voiture dans un essaim plein (mm)
SWARM_PAD = 0.2              # débord vertical permis à l'essaim (mm)
GAP_ROW = 0.42               # hauteur relative d'une ligne « pas de course »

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
        svg.add(f'<rect x="{x0 - 0.3:.2f}" y="{y0 - 0.3:.2f}" width="{w + 0.6:.2f}" '
                f'height="{h + 0.6:.2f}" rx="{rx + 0.3:.2f}" fill="none" stroke="{INK}" '
                f'stroke-width="0.2"/>')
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


def beeswarm(xs: list[float], sizes: list[tuple[float, float]],
             half: float) -> tuple[list[tuple[float, float]], int]:
    """Essaim de rectangles : chaque voiture (dans l'ordre donné) prend le décalage vertical
    le plus proche de l'axe sans chevaucher les voitures déjà posées ; si la colonne est
    pleine, elle glisse latéralement (au plus X_NUDGE). Renvoie ([(dx, dy)], chevauchements)."""
    placed: list[tuple[float, float, float, float]] = []
    out, bad = [], 0
    step, pad = 0.05, 0.08

    def overlap(x, y, w, h, near):
        ov = 0.0
        for px, py, pw, ph in near:
            ox = (pw + w) / 2 + pad - abs(px - x)
            oy = (ph + h) / 2 + pad - abs(py - y)
            if ox > 0 and oy > 0:
                ov = max(ov, min(ox, oy))
        return ov

    for x, (w, h) in zip(xs, sizes):
        lim = max(0.0, half - h / 2)
        dys = [0.0]
        k = 1
        while k * step <= lim + 1e-9:
            dys += [k * step, -k * step]
            k += 1
        dxs = [0.0]
        k = 1
        while k * 0.1 <= X_NUDGE + 1e-9:
            dxs += [k * 0.1, -k * 0.1]
            k += 1
        near = [p for p in placed if abs(p[0] - x) < (p[2] + w) / 2 + pad + X_NUDGE]
        best, best_ov = (0.0, 0.0), 1e9
        for dx in dxs:
            for dy in dys:
                ov = overlap(x + dx, dy, w, h, near)
                if ov == 0.0:
                    best, best_ov = (dx, dy), 0.0
                    break
                if dx == 0.0 and ov < best_ov - 1e-6:
                    best, best_ov = (0.0, dy), ov
            if best_ov == 0.0:
                break
        if best_ov > 0.35 * h:
            bad += 1
        placed.append((x + best[0], best[1], w, h))
        out.append(best)
    return out, bad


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
def draw_row(svg: Svg, y: float, R: float, race: Race, fact: str | None,
             tags: list[str]) -> None:
    mid = y + R / 2
    w = race.winner
    base = mid + 1.2
    yw = disp(svg, YEAR_X, base, str(race.year), 2.4)
    m = int(race.date[5:7])
    svg.text(YEAR_X + yw + 0.8, base, MOIS[m - 1], 1.9, fill=INK2 if m == 6 else ACCENT,
             weight=400 if m == 6 else 700)
    arr = f"\u00a0→\u00a0{len(race.classified)}"
    aw = tw(arr, 2.1)
    svg.text(NB_X, base, arr, 2.1, fill=INK2, anchor="end")
    disp(svg, NB_X - aw - 0.7, base, str(len(race.starters)), 2.0, anchor="end")

    # voiture (ligne 1) + équipage (ligne 2)
    car = w.chassis.replace('"', "")
    names = [(surname(n), c) for n, c in w.drivers]
    FW, FH, GAP = 1.7, 1.2, 1.4
    avail = FACT_X - 2.5 - TXT_X
    cs = svg.fit(car, avail, 2.3, MIN_FONT, weight=700)
    svg.text(TXT_X, mid - 0.45, car, cs, weight=700)
    ns = 2.12
    crew_w = sum(tw(n, ns) + 0.6 + FW for n, _ in names) + GAP * (len(names) - 1)
    if crew_w > avail:
        svg.warnings.append(f"{race.year} : équipage trop long")
    base, x = mid + 2.0, TXT_X
    for n, c in names:
        svg.text(x, base, n, ns, fill=INK2)
        x += tw(n, ns) + 0.6
        svg.flag(x, base - FH + 0.05, FW, FH, c)
        x += FW + GAP

    # essaim : vainqueur d'abord, puis de la plus longue distance à la plus courte
    cars = [e for e in race.starters if car_km(e) is not None and e is not w]
    cars.sort(key=lambda e: -car_km(e))
    cars.insert(0, w)
    xs = [km_x(car_km(e)) for e in cars]
    sizes = [WIN_CAR] + [CAR] * (len(cars) - 1)
    offs, bad = beeswarm(xs, sizes, R / 2 + SWARM_PAD)
    if bad:
        svg.warnings.append(f"{race.year} : {bad} voiture(s) en chevauchement")
    for e, x, (dx, dy) in reversed(list(zip(cars[1:], xs[1:], offs[1:]))):
        mark(svg, x + dx, mid + dy, marque_of(e.chassis), kind(e))
    mark(svg, xs[0], mid, race.marque, "cl", size=WIN_CAR, winner=True)

    # faits : étiquettes calculées + anecdote
    segs = [(f"{nb(w.distance)} km ·", {"weight": 700})]
    segs += [(t + " ·", {"weight": 700, "fill": ACCENT}) for t in tags[:2]]
    if fact:
        segs.append((fact, {"italic": True}))
    elif segs:
        segs[-1] = (segs[-1][0].rstrip(" ·"), segs[-1][1])
    if segs:
        fs = MIN_FONT
        lines = rich_lines(segs, FACT_END - FACT_X, fs)
        if len(lines) > 3:
            svg.warnings.append(f"{race.year} : faits trop longs ({len(lines)} lignes)")
        if len(lines) == 1:
            draw_rich(svg, FACT_X, mid + 0.75, lines[0], fs)
        elif len(lines) == 2:
            draw_rich(svg, FACT_X, mid - 0.35, lines[0], fs)
            draw_rich(svg, FACT_X, mid + 1.95, lines[1], fs)
        else:
            for i, ln in enumerate(lines[:3]):
                draw_rich(svg, FACT_X, mid - 1.15 + 1.85 * i, ln, fs)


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
    script = f"{held[0].year} – {held[-1].year} · toutes les voitures de toutes les courses"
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
    for x, lab, anc in ((YEAR_X, "ANNÉE", "start"), (NB_X, "DÉP. → ARR.", "end"),
                        (TXT_X, "VAINQUEURS", "start"), (FACT_X, "DISTANCE ET FAITS MARQUANTS", "start")):
        svg.text(x, y_top - 1.2, lab, 1.9, weight=700, fill=INK2, spacing=0.15, anchor=anc)


def draw_footer(svg: Svg) -> None:
    y = H - M - 3.5
    svg.text(M, y, "Sources : résultats d'après github.com/gdsotirov/lemans24 (données issues de "
             "Wikipédia, licence CC BY-SA 3.0) ; anecdotes : Wikipédia ; drapeaux : flag-icons (MIT). "
             f"{circuit.CREDIT}. Distance d'une voiture = tours × longueur du circuit.", MIN_FONT, fill=INK2)
    svg.text(M, y + 3.0, "Constructeur = celui du châssis ; la Dauer 962 (1994) et les TWR-Porsche "
             "(1996-97) sont comptées comme Porsche. Dans les essaims trop denses, une voiture peut "
             f"être décalée latéralement d'au plus {X_NUDGE * KM_MAX / (CH_X1 - CH_X0):.0f} km "
             "pour rester lisible.", MIN_FONT, fill=INK2)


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
    svg.add(f'<path d="{zigzag(YEAR_X + 11, W - M, mid)}" fill="none" stroke="{RED}" '
            f'stroke-width="0.25" stroke-linejoin="round"/>')
    a, b = years[0].year, years[-1].year
    lab = str(a) if a == b else f"{a}–{str(b)[2:]}"
    disp(svg, YEAR_X, mid + 0.9, lab, 1.8, fill=RED)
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

    top = M + HEADER + 5
    bottom = H - M - FOOTER - 5
    rows = rows_of(races)
    units = sum(GAP_ROW if k == "gap" else 1 for k, _ in rows)
    R = (bottom - top) / units
    ys, y, n = [], top, 0
    for k, rs in rows:
        h = R * (GAP_ROW if k == "gap" else 1)
        ys.append((y, h))
        if k == "race":
            if n % 2:
                svg.rect(M, y, W - 2 * M, h, BAND)
            n += 1
        y += h
    draw_axis(svg, top, bottom)

    facts = curated()
    tags = auto_tags(races)
    for (k, rs), (y, h) in zip(rows, ys):
        if k == "gap":
            draw_gap(svg, y, h, rs)
            continue
        r = rs[0]
        f = facts.get(r.year, {}).get("texte")
        draw_row(svg, y, h, r, f, tags.get(r.year, []))
    draw_footer(svg)
    svg.warnings.insert(0, f"hauteur de ligne : {R:.2f} mm")
    return svg.render(), svg.warnings
