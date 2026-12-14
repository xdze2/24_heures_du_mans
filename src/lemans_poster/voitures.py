"""Photos des voitures victorieuses, depuis Wikimedia Commons.

Commons range chaque voiture gagnante dans une catégorie
« Category:<année> 24 Hours of Le Mans car number <n° de course> ».
On liste ses fichiers, on garde ceux sous licence libre, on classe les candidats
(format paysage, définition) et on télécharge une vignette du meilleur.

Le choix automatique peut être forcé dans `voitures.toml` (versionné) :

    [1923]
    fichier = "File:Chenard & Walcker Sport 1923.jpg"

Sorties (non versionnées) :
    data/voitures/index.json   candidats, choix, licence et auteur (pour les crédits)
    data/voitures/brut/<année>.<ext>
"""

from __future__ import annotations

import json
import re
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .data import Race

API = "https://commons.wikimedia.org/w/api.php"
# Politique Wikimedia : un User-Agent identifiable pour les scripts
UA = "lemans-poster/0.1 (affiche personnelle; python-urllib)"
THUMB_WIDTH = 640  # px : assez pour le détourage, l’image finale fait ~1 cm
OVERRIDES = Path(__file__).with_name("voitures.toml")

# Licences acceptées (préfixes de LicenseShortName)
_LIBRES = ("CC0", "Public domain", "PD", "CC BY ", "CC BY-SA", "CC-BY", "Attribution", "GFDL")


# --- accès à l'API -----------------------------------------------------------

_last_call = 0.0


def _get(url: str, params: dict | None = None, tries: int = 6) -> bytes:
    """GET poli : une requête par seconde au plus, attente sur 429/503."""
    global _last_call
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        wait = 1.0 - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or i == tries - 1:
                raise
            delay = int(e.headers.get("Retry-After") or 0) or 5 * (i + 1)
            print(f"  (limite de débit, attente {delay} s)")
            time.sleep(delay)
    raise RuntimeError("inaccessible")


def _api(**params) -> dict:
    params.update(format="json", formatversion=2, maxlag=5)
    return json.loads(_get(API, params))


def _api_all(**params) -> list[dict]:
    """Requête avec suite (`continue`) ; fusionne les pages par titre."""
    pages: dict[str, dict] = {}
    cont: dict = {}
    while True:
        r = _api(**params, **cont)
        for p in r.get("query", {}).get("pages", []):
            cur = pages.setdefault(p["title"], p)
            if "imageinfo" in p:
                cur["imageinfo"] = p["imageinfo"]
        if "continue" not in r:
            return list(pages.values())
        cont = r["continue"]


# --- candidats ---------------------------------------------------------------

def _clean(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def _candidate(page: dict) -> dict | None:
    ii = (page.get("imageinfo") or [None])[0]
    if not ii or ii.get("mime") not in ("image/jpeg", "image/png", "image/webp", "image/tiff"):
        return None
    md = ii.get("extmetadata", {})
    val = lambda k: md.get(k, {}).get("value", "")  # noqa: E731
    return {
        "titre": page["title"],
        "largeur": ii["width"],
        "hauteur": ii["height"],
        "page": ii["descriptionurl"],
        "vignette": ii.get("thumburl") or ii["url"],
        "licence": _clean(val("LicenseShortName")),
        "licence_url": val("LicenseUrl"),
        "auteur": _clean(val("Artist"))[:120],
        "credit": _clean(val("Credit"))[:200],
        "description": _clean(val("ImageDescription"))[:300],
    }


_IMGINFO = dict(prop="imageinfo", iiprop="url|size|mime|extmetadata",
                iiurlwidth=THUMB_WIDTH, iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Credit|ImageDescription")


def category_files(category: str) -> list[dict]:
    pages = _api_all(action="query", generator="categorymembers", gcmtitle=category,
                     gcmtype="file", gcmlimit=50, **_IMGINFO)
    return [c for p in pages if (c := _candidate(p))]


def search_files(text: str, limit: int = 15) -> list[dict]:
    pages = _api_all(action="query", generator="search", gsrsearch=f"{text} filetype:bitmap",
                     gsrnamespace=6, gsrlimit=limit, **_IMGINFO)
    return [c for p in pages if (c := _candidate(p))]


def file_info(title: str) -> dict | None:
    pages = _api_all(action="query", titles=title, **_IMGINFO)
    return _candidate(pages[0]) if pages else None


def is_free(c: dict) -> bool:
    return c["licence"].startswith(_LIBRES)


def score(c: dict) -> float:
    """Plus c'est haut, mieux c'est : paysage ~3:2, bonne définition, en course."""
    ratio = c["largeur"] / c["hauteur"]
    s = -abs(ratio - 1.6) * 2                          # vue de profil / 3/4, pas de détail
    s += min(c["largeur"] * c["hauteur"], 6e6) / 2e6   # définition, plafonnée
    text = (c["titre"] + " " + c["description"]).lower()
    if "le mans" in text:
        s += 0.5
    if any(k in text for k in ("engine", "moteur", "interior", "cockpit", "dashboard",
                               "plaque", "badge", "detail", "wheel", "logo")):
        s -= 3
    return s


# --- programme ---------------------------------------------------------------

def category_name(race: Race) -> str:
    return f"Category:{race.year} 24 Hours of Le Mans car number {race.winner.number}"


def _overrides() -> dict[int, dict]:
    if not OVERRIDES.exists():
        return {}
    return {int(k): v for k, v in tomllib.loads(OVERRIDES.read_text("utf-8")).items()}


def fetch_cars(races: list[Race], out_dir: Path, years: set[int] | None = None,
               force: bool = False) -> None:
    raw = out_dir / "brut"
    raw.mkdir(parents=True, exist_ok=True)
    index_path = out_dir / "index.json"
    index: dict[str, dict] = json.loads(index_path.read_text("utf-8")) if index_path.exists() else {}
    forced = _overrides()

    for race in races:
        if race.cancelled or not race.classified or (years and race.year not in years):
            continue
        y, w = race.year, race.winner
        cat = category_name(race)
        print(f"{y}  n°{w.number} {w.chassis}")

        cands = category_files(cat)
        source = "catégorie"
        if not cands:
            # pas de catégorie dédiée : recherche plein texte, à vérifier à la main
            cands = search_files(f'"{w.chassis}" "Le Mans" {y}') or search_files(f"{w.chassis} Le Mans")
            source = "recherche"
        free = sorted((c for c in cands if is_free(c)), key=score, reverse=True)

        choice = None
        if y in forced:
            choice = file_info(forced[y]["fichier"])
            source = "forcé"
        elif free:
            choice = free[0]

        previous = index.get(str(y), {}).get("fichier")
        entry = {"categorie": cat, "source": source, "voiture": w.chassis, "numero": w.number,
                 "choix": choice, "candidats": free, "non_libres": len(cands) - len(free)}
        index[str(y)] = entry
        if not choice:
            print("   aucune image libre")
            continue
        print(f"   {source} · {len(free)} candidat(s) · {choice['titre']} · {choice['licence']}")

        ext = Path(urllib.parse.urlparse(choice["vignette"]).path).suffix.lower() or ".jpg"
        dest = raw / f"{y}{ext}"
        if force or not dest.exists() or previous != choice["titre"]:
            for old in raw.glob(f"{y}.*"):
                old.unlink()
            dest.write_bytes(_get(choice["vignette"]))
        entry["fichier"] = choice["titre"]
        entry["image"] = str(dest.relative_to(out_dir))
        index_path.write_text(json.dumps(index, indent=1, ensure_ascii=False), "utf-8")

    index_path.write_text(json.dumps(index, indent=1, ensure_ascii=False), "utf-8")
    missing = [y for y, e in index.items() if not e.get("choix")]
    to_check = [y for y, e in index.items() if e["source"] == "recherche" and e.get("choix")]
    print(f"→ {index_path}")
    if to_check:
        print("· trouvées par recherche, à vérifier :", ", ".join(to_check))
    if missing:
        print("· sans image :", ", ".join(missing))


# --- planches de référence (pour dessiner les icônes) ------------------------

def reference_sheet(src: Path, dest: Path, crop: list[float] | None = None,
                    width: int = 720, colors: int = 8) -> list[str]:
    """Photo + grille 0–100 en coordonnées d'icône, version postérisée, palette.

    `crop` = [x0, y0, x1, y1] en fractions de l'image, pour cadrer la voiture.
    Renvoie la palette (hex), du plus fréquent au plus rare.
    """
    from PIL import Image, ImageDraw, ImageFont

    im = Image.open(src).convert("RGB")
    if crop:
        W, H = im.size
        im = im.crop((int(crop[0] * W), int(crop[1] * H), int(crop[2] * W), int(crop[3] * H)))
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    w, h = im.size

    q = im.quantize(colors, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[: colors * 3]
    counts = sorted(q.getcolors(), reverse=True)
    hexes = ["#%02x%02x%02x" % tuple(pal[3 * i: 3 * i + 3]) for _, i in counts]

    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 13)
    except OSError:
        font = ImageFont.load_default()

    def grid(img: Image.Image) -> Image.Image:
        img = img.convert("RGB")
        d = ImageDraw.Draw(img, "RGBA")
        unit = w / 100  # 1 unité d'icône = 1 % de la largeur
        for k in range(0, 101, 5):
            x = k * unit
            d.line([(x, 0), (x, h)], fill=(255, 0, 255, 150 if k % 10 == 0 else 60))
            if k % 10 == 0:
                d.text((x + 2, 2), str(k), fill=(255, 0, 255), font=font)
        for k in range(0, int(h / unit) + 1, 5):
            y = k * unit
            d.line([(0, y), (w, y)], fill=(0, 200, 255, 150 if k % 10 == 0 else 60))
            if k % 10 == 0:
                d.text((2, y + 2), str(k), fill=(0, 160, 255), font=font)
        return img

    sw = 40
    sheet = Image.new("RGB", (w, 2 * h + sw + 20), "white")
    sheet.paste(grid(im), (0, 0))
    sheet.paste(grid(q), (0, h))
    d = ImageDraw.Draw(sheet)
    total = sum(n for n, _ in counts)
    cw = w // colors
    for k, ((n, _), hx) in enumerate(zip(counts, hexes)):
        x = k * cw
        d.rectangle([x, 2 * h, x + cw - 2, 2 * h + sw], fill=hx)
        d.text((x + 2, 2 * h + sw + 2), f"{hx} {100 * n // total}%", fill="black", font=font)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest)
    return hexes


def reference_sheets(out_dir: Path, years: set[int] | None = None) -> None:
    index = json.loads((out_dir / "index.json").read_text("utf-8"))
    forced = _overrides()
    for y, e in sorted(index.items()):
        if not e.get("image") or (years and int(y) not in years):
            continue
        dest = out_dir / "ref" / f"{y}.png"
        pal = reference_sheet(out_dir / e["image"], dest, forced.get(int(y), {}).get("cadre"))
        print(f"{y}  {' '.join(pal)}  → {dest}")
