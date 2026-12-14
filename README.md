# Affiche des 24 Heures du Mans

Affiche A2 (portrait, 3 colonnes) : une ligne par édition, de 1923 à aujourd'hui.

## Utilisation

```sh
uv sync
uv run lemans-poster fetch    # télécharge les CSV bruts dans data/raw/
uv run lemans-poster build    # génère data/out/affiche.svg, affiche.pdf, apercu.png
```

Nécessite Inkscape (export PDF/PNG) et les polices Arvo, Ubuntu Sans et DejaVu Sans.
Le dossier `data/` n'est pas versionné.

## Sources

- Résultats : [gdsotirov/lemans24](https://github.com/gdsotirov/lemans24) (`races.csv`, `circuits.csv`, `results_in.csv`).
- Anecdotes : `src/lemans_poster/faits.toml`, rédigées à partir de Wikipédia, à vérifier (`verifie = false`).
- Étiquettes automatiques (1re victoire, records, 1er vainqueur d'un pays) : calculées dans `faits.py`.
- Faits secondaires (doublés/triplés, débuts des futurs vainqueurs, écart au 2e, partants/classés) : `faits.extras`, affichés seulement s'il reste de la place sur la ligne.

## Organisation

- `data.py` : chargement, classement des causes d'abandon, constructeur vainqueur.
- `faits.py` / `faits.toml` : faits marquants.
- `render.py` : mise en page SVG (unités en mm).
- `fonts.py` : mesure des textes avec les vraies polices.
- `icons.py` : icônes vectorielles (issue de chaque voiture, vainqueur).
