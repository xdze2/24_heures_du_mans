# CLAUDE.md

Affiche A2 des 24 Heures du Mans, générée en SVG par un paquet Python (`src/lemans_poster`).
Voir README.md pour les commandes et l'organisation.

## Conventions

- Code, commentaires, docstrings, messages de commit et avertissements : en français.
- Messages de commit : « Frise : … » pour la mise en page frise, phrase courte listant les
  changements.
- Toutes les dimensions sont en mm (A2 = 420 × 594). Les constantes de mise en page sont en
  tête de `render_frise.py`, une par ligne avec un commentaire.
- Pas de dépendance au-delà de Pillow (pas de numpy) : les petits calculs (programmation
  dynamique, moindres carrés) sont écrits à la main.
- Les textes sont mesurés avec les vraies polices (`fonts.py`, `tw`) ; jamais sous 6 pt
  (`MIN_FONT`).

## Vérifier un changement

```sh
make                                  # = lemans-poster build --no-pdf (~15 s) ; lire les avertissements « · … »
```

Regarder `data/out/apercu-frise.png` (ou exporter une zone avec Inkscape,
`--export-area=x0:y0:x1:y1` en px à 96 dpi). Aucune ligne « trop long » ou « pas de place »
ne doit apparaître dans les avertissements.

## Données

- `data/` n'est pas versionné (`lemans-poster fetch` pour le recréer).
- `faits.toml` est versionné et édité à la main.
- `images/apercu.png` : aperçu actuel pour le README (copie de `data/out/apercu-frise.png`) ;
  `images/apercu_v0.png` : première version, gardée pour l'historique.
