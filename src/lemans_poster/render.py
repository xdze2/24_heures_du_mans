"""Génération de l'affiche en SVG (unités = mm)."""

from __future__ import annotations

import datetime as dt
from collections import Counter
from dataclasses import dataclass
from xml.sax.saxutils import escape

from pathlib import Path

from .data import CAUSES, Race, surname
from .faits import auto_tags, curated
from .flags import flag_symbols
from .fonts import text_width

# --- Format & grille -------------------------------------------------------
W, H = 420.0, 594.0          # A2 portrait
M = 14.0                     # marge extérieure
HEADER = 85.0                # hauteur de l'en-tête
FOOTER = 12.0                # hauteur du pied de page
NCOL, GUT = 3, 10.0
CW = (W - 2 * M - (NCOL - 1) * GUT) / NCOL
GAP_H = 7.0                  # hauteur d'une ligne « pas de course »
CHART_W = 46.0               # largeur de la barre des voitures
TEXT_X = 21.0                # début du texte dans une ligne

# --- Couleurs --------------------------------------------------------------
BG = "#f4eee2"
BAND = "#ebe3d3"
INK = "#1f1c18"
INK2 = "#6e675b"
RULE = "#cfc5b2"
ACCENT = "#8a5a00"

OUTCOME_COLORS = {
    "CL": "#2b2823",
    "NC": "#bdb4a3",
    "moteur": "#f47230",
    "transmission": "#257de0",
    "autre": "#f2a600",
    "accident": "#ec4647",
    "DSQ": "#6a4ce2",
}
OUTCOME_LABELS = {
    "CL": "classée", "NC": "non classée", "moteur": "abandon moteur",
    "transmission": "abandon transmission", "autre": "autre abandon",
    "accident": "accident", "DSQ": "disqualifiée",
}
OUTCOME_ORDER = ("CL", "NC", *CAUSES, "DSQ")

MARQUE_COLORS = {
    "Porsche": "#1d1d1b",
    "Audi": "#8d96a0",
    "Ferrari": "#d52b1e",
    "Jaguar": "#4f8f45",
    "Bentley": "#17472f",
    "Toyota": "#e0702a",
    "Alfa Romeo": "#8b1e2d",
    "Ford": "#2a5caa",
    "Matra": "#4aa3d8",
    "Peugeot": "#4a3f8f",
    "Lorraine-Dietrich": "#b38b2d",
    "Bugatti": "#2b7a8e",
}
OTHER_MARQUE = "#b5ad9e"

CANCELLED = {
    1936: "Pas de course : grèves de 1936",
    1940: "Pas de course : Seconde Guerre mondiale, puis reconstruction du circuit",
}

MOIS = ["janv.", "févr.", "mars", "avril", "mai", "juin", "juil.", "août", "sept.",
        "oct.", "nov.", "déc."]

SANS = "Ubuntu Sans"
SERIF = "Arvo"


def nb(x: float, dec: int = 0) -> str:
    """Nombre au format français (espace fine insécable, virgule)."""
    s = f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")
    return s


def on_color(hex_: str) -> str:
    """Encre lisible sur un fond coloré."""
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return INK if lum > 0.45 else "#ffffff"


def dates_fr(date: str) -> str:
    d = dt.date.fromisoformat(date)
    e = d + dt.timedelta(days=1)
    if d.month == e.month:
        return f"{d.day}–{e.day} {MOIS[d.month - 1]}"
    return f"{d.day} {MOIS[d.month - 1]} – {e.day} {MOIS[e.month - 1]}"


# --- Primitives SVG --------------------------------------------------------
class Svg:
    def __init__(self) -> None:
        self.parts: list[str] = []
        self.warnings: list[str] = []

    def add(self, s: str) -> None:
        self.parts.append(s)

    def rect(self, x, y, w, h, fill, rx=0, **kw) -> None:
        extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in kw.items())
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
                 f'rx="{rx}" fill="{fill}"{extra}/>')

    def line(self, x1, y1, x2, y2, stroke=RULE, width=0.25, dash=None) -> None:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                 f'stroke="{stroke}" stroke-width="{width}"{d}/>')

    def text(self, x, y, s, size, family=SANS, weight=400, fill=INK, italic=False,
             condensed=True, anchor="start", spacing=0.0, raw=False, halo=None,
             thin=None) -> None:
        style = [f"font-family:'{family}'", f"font-size:{size:.2f}px", f"font-weight:{weight}"]
        if italic:
            style.append("font-style:italic")
        if condensed and family == SANS:
            style.append("font-stretch:condensed")
        if spacing:
            style.append(f"letter-spacing:{spacing}px")
        if halo:                 # contour de la couleur du fond, sous le texte
            style.append(f"paint-order:stroke;stroke:{halo};stroke-width:{size * 0.22:.2f}px;"
                         "stroke-linejoin:round")
        if thin:                 # contour de la couleur du fond, sur le texte : traits amincis
            style.append(f"stroke:{thin[0]};stroke-width:{thin[1]:.2f}px;stroke-linejoin:round")
        body = s if raw else escape(s)
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" fill="{fill}" '
                 f'style="{";".join(style)}">{body}</text>')

    def fit(self, text, max_w, size, min_size, **kw) -> float:
        """Taille de police la plus grande (≤ size) pour que le texte tienne dans max_w."""
        w = text_width(text, size, **kw)
        if w <= max_w:
            return size
        s = size * max_w / w
        if s < min_size:
            self.warnings.append(f"texte trop long ({w:.0f} > {max_w:.0f} mm) : {text[:60]}…")
            return min_size
        return s

    flags: set[str] = set()

    def flag(self, x, y, w, h, code) -> None:
        if code in self.flags:
            self.add(f'<use xlink:href="#flag-{code}" x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" '
                     f'height="{h:.2f}" preserveAspectRatio="none"/>')
            self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" '
                     f'stroke="{INK}" stroke-opacity="0.25" stroke-width="0.08"/>')
        else:
            self.text(x, y + h - 0.1, code, 1.6, fill=INK2)

    def render(self) -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}mm" height="{H}mm" '
            f'viewBox="0 0 {W} {H}">\n' + "\n".join(self.parts) + "\n</svg>\n"
        )


def tw(text, size, family=SANS, weight=400, italic=False, condensed=True):
    return text_width(text, size, family, weight, italic, condensed)


# --- Lignes ----------------------------------------------------------------
@dataclass
class Item:
    kind: str           # "race" ou "gap"
    race: Race | None = None
    label: str = ""
    years: str = ""


def build_items(races: list[Race]) -> list[Item]:
    items: list[Item] = []
    gap: list[int] = []
    for r in races:
        if r.cancelled:
            gap.append(r.year)
            continue
        if gap:
            items.append(_gap(gap))
            gap = []
        items.append(Item("race", r))
    return items


def _gap(years: list[int]) -> Item:
    yrs = str(years[0]) if len(years) == 1 else f"{years[0]}–{years[-1]}"
    return Item("gap", label=CANCELLED.get(years[0], "Pas de course"), years=yrs)


def split_columns(items: list[Item], body_h: float) -> tuple[list[list[Item]], float]:
    """Découpe chronologique en NCOL colonnes en maximisant la hauteur de ligne."""
    n = len(items)
    best = (0.0, None)

    def row_h(col: list[Item]) -> float:
        races = sum(1 for it in col if it.kind == "race")
        gaps = len(col) - races
        return (body_h - gaps * GAP_H) / races if races else 0.0

    for i in range(1, n - 1):
        for j in range(i + 1, n):
            cols = [items[:i], items[i:j], items[j:]]
            r = min(row_h(c) for c in cols)
            if r > best[0]:
                best = (r, cols)
    return best[1], best[0]


def draw_race(svg: Svg, x: float, y: float, R: float, race: Race, fact: str | None,
              tags: list[str], max_starters: int) -> None:
    pad = 0.5
    # fond alterné par décennie
    if (race.year // 10) % 2 == 0:
        svg.rect(x, y, CW, R, BAND)
    # bande constructeur
    svg.rect(x, y + pad, 2.4, R - 2 * pad, MARQUE_COLORS.get(race.marque, OTHER_MARQUE))
    # année + dates
    svg.text(x + 4.0, y + 6.6, str(race.year), 6.0, family=SERIF, weight=700)
    svg.text(x + 4.0, y + 9.7, dates_fr(race.date), 2.2, fill=INK2)

    tx = x + TEXT_X
    cx = x + CW - CHART_W
    w = race.winner

    # ligne 1 : voiture
    car = w.chassis.replace('"', "")
    size = svg.fit(car, cx - tx - 2, 3.0, 2.3, weight=700)
    svg.text(tx, y + 4.1, car, size, weight=700)

    # ligne 2 : pilotes + drapeaux
    text_end = cx - 2.5
    FW, FH, SEP = 2.3, 1.72, 2.6       # drapeau 4:3 et espace entre pilotes
    names = [(surname(n), c) for n, c in w.drivers]
    def drv_width(sz):
        return sum(tw(n, sz) + 0.8 + FW for n, _ in names) + SEP * (len(names) - 1)
    dsize = 2.5
    if drv_width(dsize) > text_end - tx:
        dsize = max(2.0, dsize * (text_end - tx - SEP * 2) / (drv_width(dsize) - SEP * 2))
    if drv_width(dsize) > text_end - tx + 0.1:
        svg.warnings.append(f"{race.year} : pilotes trop longs")
    dx, by = tx, y + 7.6
    for k, (n, c) in enumerate(names):
        svg.text(dx, by, n, dsize)
        dx += tw(n, dsize) + 0.8
        svg.flag(dx, by - FH + 0.05, FW, FH, c)
        dx += FW + SEP

    # graphique : un bâton par voiture au départ, hauteur = tours parcourus / tours du vainqueur
    top, base = y + 1.0, y + R - 3.3
    hmax = base - top
    win_laps = w.laps or race.laps
    rank = {k: i for i, k in enumerate(OUTCOME_ORDER)}
    cars = sorted(race.starters, key=lambda e: (-(e.laps or 0), rank[e.cause or e.status]))
    cell = CHART_W / max_starters
    svg.line(cx, base + 0.15, cx + len(cars) * cell - 0.16, base + 0.15, stroke=INK2, width=0.12)
    for i, e in enumerate(cars):
        h = max(0.35, hmax * min(1.0, (e.laps or 0) / win_laps))
        svg.rect(cx + i * cell, base - h, cell - 0.16, h, OUTCOME_COLORS[e.cause or e.status])
    stats_l = f"{nb(race.distance_km)} km · {nb(race.avg_speed, 1)} km/h"
    stats_r = f"{len(race.classified)}/{len(race.starters)} à l'arrivée"
    svg.text(cx, y + R - 0.9, stats_l, 2.0, fill=INK2)
    svg.text(x + CW, y + R - 0.9, stats_r, 2.0, fill=INK2, anchor="end")

    # étiquettes : à la suite de la voiture si la place le permet, sinon en ligne 3
    l1x = tx + tw(car, size, weight=700) + 2.5
    tsize = 1.75
    pending = []
    for t in tags[:2]:
        t = t.upper()
        t_w = tw(t, tsize, weight=700) + 0.12 * len(t)
        if l1x + t_w < text_end:
            svg.text(l1x, y + 4.0, t, tsize, weight=700, fill=ACCENT, spacing=0.12)
            l1x += t_w + 2.2
        else:
            pending.append((t, t_w))

    # lignes 3-4 : étiquettes restantes puis anecdote, sur deux lignes au plus
    lines_y = [y + 10.9, y + 13.6]
    li, lx = 0, tx
    for t, t_w in pending:
        if lx + t_w > text_end and lx > tx:
            li, lx = li + 1, tx
        svg.text(lx, lines_y[min(li, 1)], t, tsize, weight=700, fill=ACCENT, spacing=0.12)
        lx += t_w + 2.2
    if fact:
        fsize = 2.25
        lines = wrap(fact, [text_end - lx, text_end - tx], fsize)
        if li + len(lines) > 2:
            svg.warnings.append(f"{race.year} : anecdote trop longue")
        for k, ln in enumerate(lines[: 2 - li]):
            svg.text(lx if k == 0 else tx, lines_y[li + k], ln, fsize, italic=True)


def wrap(text: str, widths: list[float], size: float) -> list[str]:
    """Coupe le texte en lignes ; widths[i] = largeur de la ligne i (la dernière se répète)."""
    lines, cur = [], ""
    for word in text.split():
        cand = f"{cur} {word}".strip()
        wmax = widths[min(len(lines), len(widths) - 1)]
        if cur and tw(cand, size, italic=True) > wmax:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def draw_gap(svg: Svg, x: float, y: float, item: Item) -> None:
    h = GAP_H - 1.4
    svg.add(f'<rect x="{x:.2f}" y="{y + 0.7:.2f}" width="{CW:.2f}" height="{h:.2f}" fill="none" '
            f'stroke="{RULE}" stroke-width="0.3" stroke-dasharray="1 0.8"/>')
    svg.text(x + 4.0, y + 4.6, item.years, 3.2, family=SERIF, weight=700, fill=INK2)
    svg.text(x + TEXT_X, y + 4.4, item.label, 2.4, italic=True, fill=INK2)


# --- En-tête ---------------------------------------------------------------
def draw_header(svg: Svg, races: list[Race]) -> None:
    held = [r for r in races if not r.cancelled]
    x0, y0 = M, M

    # Titre
    title = "24 HEURES DU MANS"
    size = svg.fit(title, 205, 22, 10, family=SERIF, weight=700, condensed=False)
    svg.text(x0 - 0.8, y0 + size * 0.74, title, size, family=SERIF, weight=700)
    y = y0 + size * 0.74 + 9
    sub = f"Toutes les courses, de {held[0].year} à {held[-1].year}"
    svg.text(x0, y, sub, 7.0, weight=500, condensed=False)

    # Chiffres clés
    starters = sum(len(r.starters) for r in held)
    finishers = sum(len(r.classified) for r in held)
    dwins = Counter(n for r in held for n, _ in r.winner.drivers)
    top_driver, top_n = dwins.most_common(1)[0]
    rec = max(held, key=lambda r: r.distance_km)
    stats = [
        (nb(len(held)), "éditions"),
        (nb(starters), "voitures au départ"),
        (f"{round(100 * finishers / starters)} %", "ont vu l'arrivée"),
        (str(top_n), f"victoires pour {surname(top_driver)}"),
        (nb(rec.distance_km), f"km, record ({rec.year})"),
    ]
    sy = y + 17
    sx = x0
    for big, lab in stats:
        svg.text(sx, sy, big, 10, family=SERIF, weight=700)
        svg.text(sx, sy + 5, lab, 2.9, fill=INK2)
        sx += max(tw(big, 10, SERIF, 700, condensed=False), tw(lab, 2.9)) + 9

    # Mode d'emploi
    ly = sy + 16
    svg.line(x0, ly - 6, x0 + 205, ly - 6, stroke=RULE, width=0.3)
    svg.text(x0, ly, "COMMENT LIRE UNE LIGNE", 2.6, weight=700, spacing=0.3)
    ly += 5
    svg.text(x0, ly, "Bande de gauche : couleur du constructeur vainqueur. "
             "Puis la voiture et l'équipage gagnants, avec leur drapeau.", 2.8)
    ly += 4.5
    svg.text(x0, ly, "À droite, un bâton par voiture au départ : sa hauteur est la distance parcourue "
             "(le vainqueur = 100 %), triées de la plus longue à la plus courte.", 2.8)
    ly += 4.8
    lx = x0
    for k in OUTCOME_ORDER:
        svg.rect(lx, ly - 2.4, 2.2, 2.8, OUTCOME_COLORS[k], rx=0.2)
        lab = OUTCOME_LABELS[k]
        svg.text(lx + 3.2, ly, lab, 2.8)
        lx += 3.2 + tw(lab, 2.8) + 5
    ly += 4.8
    svg.text(x0, ly, "Sous le graphique : distance et vitesse moyenne du vainqueur, voitures "
             "classées / au départ.", 2.8)

    # Victoires par constructeur
    bx = M + 222
    bw = W - M - bx
    svg.text(bx, y0 + 4, "VICTOIRES PAR CONSTRUCTEUR", 2.6, weight=700, spacing=0.3)
    wins = Counter(r.marque for r in held)
    multi = [(m, n) for m, n in wins.most_common() if n > 1]
    single = sorted(m for m, n in wins.items() if n == 1)
    label_w = 30
    unit = (bw - label_w - 8) / multi[0][1]
    rh = 4.6
    yy = y0 + 9
    for m, n in multi:
        svg.text(bx + label_w - 1.5, yy + 3.0, m, 3.0, anchor="end", weight=500)
        svg.rect(bx + label_w, yy, n * unit, 3.6, MARQUE_COLORS.get(m, OTHER_MARQUE), rx=0.4)
        years = [r.year for r in held if r.marque == m]
        svg.text(bx + label_w + n * unit + 1.5, yy + 3.0, str(n), 3.0, weight=700)
        # années, en petit dans la barre si la place le permet
        ys = " ".join(f"{y % 100:02d}" for y in years)
        if tw(ys, 1.7) < n * unit - 2:
            svg.text(bx + label_w + 1.0, yy + 2.45, ys, 1.7, fill=on_color(MARQUE_COLORS[m]))
        yy += rh
    yy += 2
    svg.text(bx, yy + 2, f"1 victoire : {', '.join(single[:7])},", 2.6, fill=INK2)
    svg.text(bx, yy + 5.6, f"{', '.join(single[7:])}.", 2.6, fill=INK2)

    svg.line(M, M + HEADER - 3, W - M, M + HEADER - 3, stroke=INK, width=0.5)


def draw_footer(svg: Svg) -> None:
    y = H - M - FOOTER + 6
    svg.line(M, y - 5, W - M, y - 5, stroke=INK, width=0.5)
    svg.text(M, y, "Sources : résultats complets d'après github.com/gdsotirov/lemans24 "
             "(données issues de Wikipédia, licence CC BY-SA 3.0) ; anecdotes : Wikipédia ; drapeaux : flag-icons (MIT).", 2.4, fill=INK2)
    svg.text(M, y + 3.6, "Le constructeur vainqueur est celui du châssis ; la Dauer 962 (1994) "
             "et les TWR-Porsche (1996-97) sont comptées comme Porsche. "
             "Vitesse moyenne = distance / 24 h.", 2.4, fill=INK2)


# --- Assemblage ------------------------------------------------------------
def render(races: list[Race], flag_dir: Path) -> tuple[str, list[str]]:
    svg = Svg()
    defs, svg.flags = flag_symbols(flag_dir)
    svg.add(defs)
    svg.rect(0, 0, W, H, BG)
    draw_header(svg, races)
    draw_footer(svg)

    facts = curated()
    tags = auto_tags(races)
    items = build_items(races)
    body_top = M + HEADER + 2
    body_h = H - M - FOOTER - body_top
    cols, R = split_columns(items, body_h)
    max_starters = max(len(r.starters) for r in races if not r.cancelled)

    for ci, col in enumerate(cols):
        x = M + ci * (CW + GUT)
        y = body_top
        for it in col:
            if it.kind == "gap":
                draw_gap(svg, x, y, it)
                y += GAP_H
            else:
                f = facts.get(it.race.year, {}).get("texte")
                draw_race(svg, x, y, R, it.race, f, tags.get(it.race.year, []), max_starters)
                y += R
    svg.warnings.insert(0, f"hauteur de ligne : {R:.2f} mm")
    return svg.render(), svg.warnings
