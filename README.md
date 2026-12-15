# Affiche des 24 Heures du Mans

Affiche A2 (portrait) : toutes les éditions de 1923 à aujourd'hui, une ligne par course.
Chaque voiture est une puce placée sur une échelle de distance commune (km parcourus),
colorée par constructeur, avec une icône pour son issue (abandon, accident, etc.).
Le vainqueur est en bas à droite de sa course, suivi de sa voiture, de la distance, de
l'équipage et des faits marquants de l'édition.

![Aperçu de la frise](images/apercu.png)

`images/apercu_v0.png` est la première version (mise en page en 3 colonnes), conservée
pour mémoire. [history.md](history.md) montre l'aperçu de l'affiche à chaque commit.

## Utilisation

```sh
uv sync
make            # data/out/affiche-frise.svg et apercu-frise.png (sans PDF, ~15 s)
make pdf        # + data/out/affiche-frise.pdf (A2, textes vectorisés)
make a4         # + data/out/affiche-frise-a4.pdf : l'affiche en 4 pages A4 (impression d'essai)
make readme     # copie l'aperçu dans images/apercu.png
make fetch      # retélécharge les CSV et le circuit OSM (data/raw/), les drapeaux (data/flags/)
```

Le Makefile refait chaque fichier quand le code, `faits.toml` ou les données ont changé :
`make a4` régénère d'abord le PDF A2 s'il est périmé (`tuiles-a4` seul découpe le PDF
existant, qui n'est pas refait par `build --no-pdf`). Les commandes sous-jacentes :

```sh
uv run lemans-poster fetch            # CSV bruts et circuit OSM dans data/raw/, drapeaux dans data/flags/
uv run lemans-poster build [--no-pdf] # SVG, aperçu PNG et PDF dans data/out/
uv run lemans-poster tuiles-a4        # découpe data/out/affiche-frise.pdf en 4 × A4
```

`build --layout colonnes` produit l'ancienne mise en page (v0). `build` affiche aussi des
avertissements (texte trop long, place manquante) et la géométrie retenue.

Nécessite Inkscape (export PDF/PNG), Ghostscript (`make a4`) et fontconfig (`fc-match`).
Les polices sont dans le dépôt (`src/lemans_poster/polices/`) : rien à installer, et celles
du système sont ignorées. Titre et années en Alfa Slab One, codes des puces en Roboto Condensed,
textes en Ubuntu Sans, noms des marques en DejaVu Sans Condensed, longueur du circuit en
Pacifico ; Arvo ne sert qu'à l'ancienne mise en page.
Le dossier `data/` n'est pas versionné.

## Mise en page de la frise

- Une seule taille de voiture pour toutes les courses, calculée pour remplir la page ;
  tailles des textes en découlent (jamais sous 6 pt).
- Les voitures sont empilées par 3 au plus, dans l'ordre d'arrivée, au plus près de leur
  distance réelle (programmation dynamique, `pack`). Les premières courses qui le
  permettent (`fits_low` : voitures à moins de 6 mm de leur distance, texte sur une seule
  ligne) sont en lignes basses, à 2 voitures par colonne ; les grandes années restent
  pleines. Comme cela agrandit les voitures, le choix est refait jusqu'à ce qu'il ne change
  plus.
- Le texte du vainqueur commence sur une courbe lisse (`aligned`) qui suit la ligne des
  records de distance : un record la repousse, puis elle revient vers les vainqueurs en
  gardant 90 % de son avance à chaque course (`record_line`, `TEXT_LAG`). La courbe vise
  2 cm à droite de cette ligne, en pénalisant sa courbure (moindres carrés,
  `smooth_above`, `TEXT_STIFF`), sans jamais passer à moins de 2 mm de la puce du
  vainqueur. Les deux records hors norme qui la repousseraient le plus (1967, 1971) n'y
  comptent pas : leur texte peut dépasser de la courbe.
- Code des puces : capitales à 72 % de la hauteur de la puce pour 1 ou 2 lettres
  (`CODE_CAP`), serrées au plus à 75 % puis réduites (jamais sous `CODE_K`) quand une
  icône prend la place ; 3 lettres au corps `CODE_K`.
- Icônes d'issue (1,6 mm) : un contour blanc suit leur silhouette (`BADGE_EDGE`). Une icône
  peut couvrir 40 % de la dernière lettre du code (`CODE_UNDER`), jamais un code d'une seule
  lettre ; chaque puce passe par-dessus l'icône de sa voisine de gauche.
- Noms des marques rares : écrits une fois, à côté de la première voiture où ils tiennent,
  sans toucher le trophée ; resserrés à 85 % (`NAME_SX`) s'ils ne tiennent nulle part.
- Circuit en haut à droite, nord en haut, 70 mm de haut (`CIRC_H`), sur fond uni (le
  texte des premières lignes s'arrête avant, `CIRC_CLEAR`) : tracé OSM dans le sens de la
  course depuis la ligne de départ, noms des virages le long du tracé (`LANDMARKS` dans
  `circuit.py` : extérieur ou intérieur de la boucle, décalage en mm), longueur, flèche
  du nord et échelle de 1 km là où la boucle est la plus large. La légende se cale à
  gauche du tracé.

## Sources

- Résultats : [gdsotirov/lemans24](https://github.com/gdsotirov/lemans24) (`races.csv`, `circuits.csv`, `results_in.csv`).
- Anecdotes : `src/lemans_poster/faits.toml`, rédigées à partir de Wikipédia, à vérifier (`verifie = false`).
- Étiquettes automatiques (1re victoire, records, 1er vainqueur d'un pays) : calculées dans `faits.py`.
- Faits secondaires (doublés/triplés, débuts des futurs vainqueurs, écart au 2e, partants/classés) : `faits.extras`, affichés seulement s'il reste de la place sur la ligne.
- Tracé du circuit : OpenStreetMap (relation 2126739, © contributeurs OpenStreetMap, ODbL), téléchargé par `fetch` dans `data/raw/osm-*.json`, lu par `circuit.py`.

## Organisation

- `cli.py` : la commande `lemans-poster`.
- `data.py` : chargement, classement des causes d'abandon, constructeur vainqueur.
- `faits.py` / `faits.toml` : faits marquants.
- `render_frise.py` : mise en page « frise » (par défaut), SVG en mm.
- `render.py` : ancienne mise en page en colonnes (v0).
- `fonts.py` : mesure des textes avec les vraies polices (`polices/`).
- `icons.py` : icônes vectorielles (issue de chaque voiture, vainqueur).
- `flags.py` : drapeaux des pilotes.
- `circuit.py` : tracé du circuit de la Sarthe d'après OpenStreetMap (`fetch`, `load`).
- `tuiles.py` : découpe A2 → 4 × A4.

## Licence

- Code : MIT (`LICENSE`).
- Polices : licences libres de chaque police (OFL, Ubuntu Font Licence, DejaVu), dans
  `src/lemans_poster/polices/licences/`.
- Affiche : CC BY-NC-SA 4.0, sauf les éléments repris (tracé du circuit : données
  © contributeurs OpenStreetMap, ODbL ; drapeaux en MIT) : voir `LICENSE-affiche.md`.
