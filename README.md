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
uv run lemans-poster fetch            # CSV bruts dans data/raw/, drapeaux dans data/flags/
uv run lemans-poster build            # data/out/affiche-frise.svg, .pdf, apercu-frise.png
uv run lemans-poster tuiles-a4        # l'affiche en 4 pages A4 (impression d'essai)
uv run lemans-poster voitures         # photos des voitures victorieuses (Wikimedia Commons)
uv run lemans-poster voitures-ref     # planches de référence pour dessiner les icônes
```

`build --layout colonnes` produit l'ancienne mise en page (v0). `build` affiche aussi des
avertissements (texte trop long, place manquante) et la géométrie retenue.

Nécessite Inkscape (export PDF/PNG) et les polices Arvo, Ubuntu Sans et DejaVu Sans.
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
- Le texte du vainqueur commence à 2 cm à droite du record de distance établi jusque-là
  (`aligned`) : la ligne des textes raconte les records, et finit verticale. Les deux
  vainqueurs hors norme qui la repousseraient le plus (1967, 1971) n'y comptent pas :
  leur texte est à 2 cm de leur propre puce.

## Sources

- Résultats : [gdsotirov/lemans24](https://github.com/gdsotirov/lemans24) (`races.csv`, `circuits.csv`, `results_in.csv`).
- Anecdotes : `src/lemans_poster/faits.toml`, rédigées à partir de Wikipédia, à vérifier (`verifie = false`).
- Étiquettes automatiques (1re victoire, records, 1er vainqueur d'un pays) : calculées dans `faits.py`.
- Faits secondaires (doublés/triplés, débuts des futurs vainqueurs, écart au 2e, partants/classés) : `faits.extras`, affichés seulement s'il reste de la place sur la ligne.
- Tracé du circuit : Will Pittenger, Wikimedia Commons (CC BY-SA 3.0), dans `circuit.py`.
- Photos des voitures : Wikimedia Commons, licences libres (choix forcés dans `voitures.toml`).

## Organisation

- `cli.py` : la commande `lemans-poster`.
- `data.py` : chargement, classement des causes d'abandon, constructeur vainqueur.
- `faits.py` / `faits.toml` : faits marquants.
- `render_frise.py` : mise en page « frise » (par défaut), SVG en mm.
- `render.py` : ancienne mise en page en colonnes (v0).
- `fonts.py` : mesure des textes avec les vraies polices.
- `icons.py` : icônes vectorielles (issue de chaque voiture, vainqueur).
- `flags.py` : drapeaux des pilotes.
- `circuit.py` : tracé du circuit de la Sarthe.
- `tuiles.py` : découpe A2 → 4 × A4.
- `voitures.py` / `voitures.toml` / `icones_voitures/` : photos et icônes des voitures victorieuses.
