"""Petites icônes vectorielles pleines (façon émoji), dessinées dans un carré de 24 unités
centré sur l'origine (−12 … 12), et intégrées une fois comme <symbol>."""

from __future__ import annotations

import math

WHITE = "#ffffff"
INK = "#1d1d1b"
RED = "#d8262d"
GOLD = "#e3a812"
FIRE = "#f0641e"
WATER = "#2f86c8"
FUEL = "#c98f00"
VOLT = "#8a55c8"
GREY = "#55514a"
LIGHT = "#8d877d"


def _poly(pts) -> str:
    return "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in pts) + "Z"


def _circle(r: float, cx: float = 0, cy: float = 0) -> str:
    return (f"M{cx - r:.2f} {cy:.2f}a{r:.2f} {r:.2f} 0 1 0 {2 * r:.2f} 0"
            f"a{r:.2f} {r:.2f} 0 1 0 {-2 * r:.2f} 0Z")


def _gear(teeth: int = 8, r_out: float = 11.5, r_in: float = 8.6, hole: float = 3.6) -> str:
    pts = []
    for i in range(teeth):
        a0, da = 2 * math.pi * i / teeth, 2 * math.pi / teeth
        for frac, r in ((0.0, r_in), (0.12, r_out), (0.42, r_out), (0.54, r_in)):
            a = a0 + frac * da
            pts.append((r * math.cos(a), r * math.sin(a)))
    return _poly(pts) + _circle(hole)


def _star(n: int = 7, r: float = 12, k: float = 0.48) -> str:
    pts = []
    for i in range(2 * n):
        a = math.pi * i / n - math.pi / 2
        rr = r if i % 2 == 0 else r * k
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    return _poly(pts)


DROP = "M0 -12C4 -6 8.5 -1.5 8.5 3.5A8.5 8.5 0 0 1 -8.5 3.5C-8.5 -1.5 -4 -6 0 -12Z"
FLAME = ("M1 -12C2 -6 9 -3 8.5 4C8 9 4.5 12 0 12C-4.5 12 -8.5 9 -8.5 3.5C-8.5 -1 -5.5 -3 "
         "-4.5 -7C-3 -4 -2 -3 -1 -2.5C-0.5 -6 -1 -9 1 -12Z")
FLAME_CORE = "M0.5 0C1.5 3 4.5 4.5 4 7.5C3.5 10 2 11 0 11C-2.5 11 -4 9.5 -4 7.5C-4 5 -1 4 0.5 0Z"
BOLT = "M4 -12L-7.5 2H-0.5L-4 12L7.5 -2.5H0.5Z"
TROPHY = ("M-7.5 -11H7.5C7.5 -2 4 1.5 1.6 2.5V6.5L5.5 7.5V11H-5.5V7.5L-1.6 6.5V2.5"
          "C-4 1.5 -7.5 -2 -7.5 -11Z")
HANDLES = "M7 -9C12.5 -9 12 -1 3.5 0.5M-7 -9C-12.5 -9 -12 -1 -3.5 0.5"
HOURGLASS = "M-8.5 -12H8.5V-9.5L2 0L8.5 9.5V12H-8.5V9.5L-2 0L-8.5 -9.5Z"
SAND = "M-4.5 10L0 4L4.5 10Z M-4 -8H4L0 -3Z"
QUESTION = ("M-4.6 -4.2C-4.6 -7.6 -2.4 -9.3 0.3 -9.3C3.2 -9.3 5 -7.5 5 -5C5 -1.6 1.5 -1.4 "
            "1.5 1.8V3H-1.6V1.4C-1.6 -2.6 1.9 -2.8 1.9 -5C1.9 -6.1 1.2 -6.8 0.1 -6.8C-1 -6.8 "
            "-1.7 -6 -1.7 -4.2Z" + _circle(1.9, 0, 6.8))

# clé → [(tracé, remplissage, contour)]
ICONS: dict[str, list[tuple[str, str, str | None]]] = {
    "win": [(TROPHY, GOLD, None), (HANDLES, "none", GOLD)],
    "nc": [(HOURGLASS, LIGHT, None), (SAND, WHITE, None)],
    "dnf": [(_circle(11.5), LIGHT, None), (QUESTION, WHITE, None)],
    "acc": [(_star(), RED, None)],
    "fatal": [(_circle(11.5), INK, None), ("M-1.6 -8H1.6V-3.5H6V-0.3H1.6V8.5H-1.6V-0.3H-6"
                                           "V-3.5H-1.6Z", WHITE, None)],
    "dsq": [(_circle(11.5), RED, None), ("M-7.5 -2.2H7.5V2.2H-7.5Z", WHITE, None)],
    "meca": [(_gear(), GREY, None)],
    "feu": [(FLAME, FIRE, None), (FLAME_CORE, GOLD, None)],
    "eau": [(DROP, WATER, None)],
    "huile": [(DROP, INK, None)],
    "essence": [(DROP, FUEL, None)],
    "elec": [(BOLT, VOLT, None)],
    "roue": [(_circle(11.5) + _circle(7.2) + _circle(3.2), INK, None)],
}

# Libellé de cause (voir render_frise.raison) → icône
CATEGORIES = {
    "meca": ["moteur", "piston", "joint de culasse", "soupape", "bielle", "vilebrequin",
             "arbre à cames", "turbo", "compresseur", "distribution", "transmission",
             "boîte de vitesses", "embrayage", "arbre de transmission", "cardan",
             "différentiel", "pont arrière", "mécanique"],
    "eau": ["surchauffe", "radiateur", "pompe à eau", "fuite d'eau", "plus d'eau", "eau",
            "refroidissement"],
    "huile": ["fuite d'huile", "pompe à huile", "durite d'huile", "pression d'huile", "huile"],
    "essence": ["panne sèche", "pompe à essence", "réservoir", "alimentation",
                "ravitaillement trop tôt"],
    "elec": ["électricité", "batterie", "magnéto", "allumage", "démarreur", "dynamo",
             "alternateur", "phares"],
    "roue": ["suspension", "freins", "direction", "crevaison", "pneu", "roue", "moyeu",
             "châssis"],
    "feu": ["incendie", "incendie au stand"],
    "acc": ["accident", "collision", "accrochage", "tête-à-queue", "sortie de piste"],
}
# Libellés qui n'apprennent rien de plus que l'icône (ou que la puce pâle) : pas de texte
GENERIC = {"accident", "moteur", "transmission", "mécanique", "électricité", "incendie",
           "eau", "refroidissement", "huile", "alimentation", "roue", "disqualifiée",
           "distance insuffisante"}
OF_LABEL = {lab: k for k, labs in CATEGORIES.items() for lab in labs}

LEGEND = [("win", "vainqueur"), ("nc", "non classée"), ("dnf", "abandon"),
          ("acc", "accident"), ("fatal", "mortel"),
          ("meca", "moteur, boîte"), ("feu", "incendie"), ("eau", "refroidissement"),
          ("huile", "huile"), ("essence", "carburant"), ("elec", "électricité"),
          ("roue", "train roulant"), ("dsq", "disqualifiée")]

BOX = 26                     # côté du cadre d'une icône, en unités
# Demi-largeur des icônes plus étroites que les rondes (11.5), en unités
HALF_W = {"nc": 8.5, "feu": 8.5, "eau": 8.5, "huile": 8.5, "essence": 8.5, "elec": 7.5}


def half_width(key: str, size: float) -> float:
    """Demi-largeur du dessin (sans contour) de l'icône `key`, de `size` mm de côté."""
    return HALF_W.get(key, 11.5) * size / BOX


def icon_symbols() -> str:
    """<defs> avec un <symbol id="ic-clé"> par icône."""
    out = ["<defs>"]
    for key, parts in ICONS.items():
        body = "".join(
            f'<path d="{d}" fill="{fill}" fill-rule="evenodd"'
            + (f' stroke="{stroke}" stroke-width="3" stroke-linecap="round"' if stroke else "")
            + "/>" for d, fill, stroke in parts)
        out.append(f'<symbol id="ic-{key}" viewBox="-13 -13 26 26">{body}</symbol>')
    out.append("</defs>")
    return "".join(out)


def icon(key: str, x: float, y: float, size: float, edge: float = 0.0) -> str:
    """Icône `key` centrée en (x, y), de `size` mm de côté ; avec `edge`, entourée d'un
    contour blanc de `edge` mm qui suit sa silhouette et la détache de ce qu'elle recouvre
    (les trous de l'icône sont blancs aussi)."""
    s = size
    bg = ""
    if edge:
        k = s / BOX
        outline = ICONS[key][0][0].split("Z")[0] + "Z"      # premier tracé, sans ses trous
        bg = (f'<path transform="translate({x:.2f} {y:.2f}) scale({k:.4f})" d="{outline}" '
              f'fill="{WHITE}" stroke="{WHITE}" stroke-width="{2 * edge / k:.2f}" '
              'stroke-linejoin="round"/>')
    return (bg + f'<use xlink:href="#ic-{key}" x="{x - s / 2:.2f}" y="{y - s / 2:.2f}" '
            f'width="{s:.2f}" height="{s:.2f}"/>')
