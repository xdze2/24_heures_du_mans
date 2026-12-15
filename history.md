# Historique de l'affiche

Aperçu de l'affiche à chaque commit, du plus récent au plus ancien (régénéré avec
`lemans-poster build --no-pdf` sur chaque commit, avec les données actuelles de `data/`).
Cliquer sur une image pour la voir en grand. Les commits qui ne touchent que la documentation ou
les images (19, 21, 30) ne sont pas listés.

## 34 · `74b207d` · 2026-12-15

Frise : les étiquettes évitent le trophée du vainqueur (Glickenhaus passe en 2023), un nom de marque qui ne tient nulle part est resserré jusqu'à 85 % (six noms de plus)

<a href="images/historique/34-74b207d.png"><img src="images/historique/34-74b207d.png" width="420" alt="Aperçu au commit 74b207d"></a>

## 33 · `c542609` · 2026-12-15

Frise : codes des puces en Roboto Condensed gras, icônes rentrées de 0,4 mm et pouvant couvrir 40 % de la dernière lettre, chaque puce par-dessus l'icône de sa voisine de gauche, code du vainqueur dégagé du trophée ; polices dans le dépôt avec leurs licences (celles du système sont ignorées)

<a href="images/historique/33-c542609.png"><img src="images/historique/33-c542609.png" width="420" alt="Aperçu au commit c542609"></a>

## 32 · `debbaf4` · 2026-12-15

Frise : petites années dans la police des grandes (Alfa Slab One), amincies de 0,12 mm par un contour couleur du fond

<a href="images/historique/32-debbaf4.png"><img src="images/historique/32-debbaf4.png" width="420" alt="Aperçu au commit debbaf4"></a>

## 31 · `1ae13df` · 2026-12-15

Frise : icônes des voitures à 1,6 mm (au lieu de 1,27), contour blanc de 0,12 mm suivant leur silhouette au lieu d'une pastille, codes élargis à côté des icônes étroites, trophée du vainqueur inchangé

<a href="images/historique/31-1ae13df.png"><img src="images/historique/31-1ae13df.png" width="420" alt="Aperçu au commit 1ae13df"></a>

## 29 · `cae46a6` · 2026-12-14

Frise : faits sur l'évolution du règlement (capote levée en 1924, origine du départ type Le Mans en 1925, 14 h de conduite au plus par pilote en 1956, grille selon les chronos en 1963, départ lancé en 1971, Groupe C en 1982, cockpit fermé en 2014, LMGT3 en 2024), textes raccourcis pour ne chasser aucun fait calculé

<a href="images/historique/29-cae46a6.png"><img src="images/historique/29-cae46a6.png" width="420" alt="Aperçu au commit cae46a6"></a>

## 28 · `6b6b97a` · 2026-12-14

Frise : légende « abandon » au lieu de « abandon, cause inconnue »

<a href="images/historique/28-6b6b97a.png"><img src="images/historique/28-6b6b97a.png" width="420" alt="Aperçu au commit 6b6b97a"></a>

## 27 · `91f21c1` · 2026-12-14

Frise : circuit orienté nord en haut (70 mm), intérieur de la boucle couleur du fond, liseré 4 mm, noms des virages à l'extérieur ou à l'intérieur de la boucle, longueur, nord et échelle là où la boucle est la plus large, légende en 4 colonnes, « FIN DE COURSE » au lieu de « ISSUE DE LA VOITURE »

<a href="images/historique/27-91f21c1.png"><img src="images/historique/27-91f21c1.png" width="420" alt="Aperçu au commit 91f21c1"></a>

## 26 · `f6b36d9` · 2026-12-14

Frise : tracé du circuit d'après OpenStreetMap (relation 2126739, fetch dans data/raw/osm-*.json), dans le sens de la course depuis la ligne de départ en damier posée en travers, longueur « 13 626 m » tirée d'OSM, flèche du sens de la course, flèche du nord et échelle de 1 km ; crédits OSM (ODbL) dans le README et la licence, Makefile

<a href="images/historique/26-f6b36d9.png"><img src="images/historique/26-f6b36d9.png" width="420" alt="Aperçu au commit f6b36d9"></a>

## 25 · `9fb88b9` · 2026-12-14

Frise : codes des puces plus grands (capitales à 72 % de la hauteur pour 1 ou 2 lettres, serrées au plus à 75 % puis réduites jusqu'à l'ancien corps, 3 lettres inchangées), marge latérale réduite à 0,05 mm

<a href="images/historique/25-9fb88b9.png"><img src="images/historique/25-9fb88b9.png" width="420" alt="Aperçu au commit 9fb88b9"></a>

## 24 · `afe39be` · 2026-12-14

Signature « Réalisé par xdze2 · 2026 · CC BY-NC-SA 4.0 » en bas à droite de l'affiche, licences (code MIT, affiche CC BY-NC-SA 4.0 hors éléments repris), section Licence du README

<a href="images/historique/24-afe39be.png"><img src="images/historique/24-afe39be.png" width="420" alt="Aperçu au commit afe39be"></a>

## 23 · `20bae60` · 2026-12-14

Makefile (aperçu, PDF A2, 4 × A4 refaits quand le code ou les données changent), avertissement de tuiles-a4 si le PDF est plus ancien que le SVG, README, CLAUDE.md, historique et aperçu à jour (rendu de 4132006)

*Aperçu inchangé par rapport au commit précédent.*

## 22 · `4132006` · 2026-12-14

Frise : ligne des textes lissée (moindres carrés pénalisant la courbure, TEXT_STIFF 1e4) qui suit la ligne des records de distance avec retard, au moins 2 mm après la puce du vainqueur

<a href="images/historique/22-4132006.png"><img src="images/historique/22-4132006.png" width="420" alt="Aperçu au commit 4132006"></a>

## 20 · `7b28855` · 2026-12-14

Voitures victorieuses retirées de main (revert de 376a4e1, travail conservé sur la branche car_icon), README et CLAUDE.md mis à jour

*Aperçu inchangé par rapport au commit précédent.*

## 18 · `d308c81` · 2026-12-14

Frise : axe des km en haut du graphique (trait horizontal, graduations, étiquettes posées sur l'axe avec la borne à gauche), drapeau de départ plus grand flottant vers la gauche, grille des 1 000 km en filet plein interrompue au droit des textes, sans filet sous l'en-tête

<a href="images/historique/18-d308c81.png"><img src="images/historique/18-d308c81.png" width="420" alt="Aperçu au commit d308c81"></a>

## 17 · `f78e9da` · 2026-12-14

Frise : sous-titre centré entre le titre et la légende, noms des virages posés lettre à lettre le long du tracé, lignes brisées des années sans course moins hautes

<a href="images/historique/17-f78e9da.png"><img src="images/historique/17-f78e9da.png" width="420" alt="Aperçu au commit f78e9da"></a>

## 16 · `7e527d3` · 2026-12-14

Frise : ligne des textes lissée avec retard (TEXT_LAG 0.9) au lieu du maximum courant, filet noir autour du trophée du vainqueur

<a href="images/historique/16-7e527d3.png"><img src="images/historique/16-7e527d3.png" width="420" alt="Aperçu au commit 7e527d3"></a>

## 15 · `5bd253c` · 2026-12-14

Frise : lignes basses (2 voitures par colonne, texte sur une ligne) pour les premières courses, voitures agrandies

<a href="images/historique/15-5bd253c.png"><img src="images/historique/15-5bd253c.png" width="420" alt="Aperçu au commit 5bd253c"></a>

## 14 · `376a4e1` · 2026-12-14

Voitures victorieuses : photos Commons, planches de référence, premières icônes SVG

*Aperçu inchangé par rapport au commit précédent.*

## 13 · `810d4f9` · 2026-12-14

Frise : texte du vainqueur aligné sur le record de distance précédent (marge de 2 cm), sans les deux records hors norme

<a href="images/historique/13-810d4f9.png"><img src="images/historique/13-810d4f9.png" width="420" alt="Aperçu au commit 810d4f9"></a>

## 12 · `ff247f1` · 2026-12-14

Frise : en-tête justifié (années et phrases de même largeur), légende en cinq colonnes au-dessus du circuit, filet arrêté avant le circuit

<a href="images/historique/12-ff247f1.png"><img src="images/historique/12-ff247f1.png" width="420" alt="Aperçu au commit ff247f1"></a>

## 11 · `a7faf45` · 2026-12-14

Frise : texte du vainqueur sur une courbe presque droite, README et CLAUDE.md

<a href="images/historique/11-a7faf45.png"><img src="images/historique/11-a7faf45.png" width="420" alt="Aperçu au commit a7faf45"></a>

## 10 · `c50155f` · 2026-12-14

Frise : trophée cerclé d'or et penché, noms des marques dans la police des puces

<a href="images/historique/10-c50155f.png"><img src="images/historique/10-c50155f.png" width="420" alt="Aperçu au commit c50155f"></a>

## 09 · `c598fd3` · 2026-12-14

Frise : puces plus grandes (3 par colonne), codes lisibles, noms des marques rares

<a href="images/historique/09-c598fd3.png"><img src="images/historique/09-c598fd3.png" width="420" alt="Aperçu au commit c598fd3"></a>

## 08 · `a452355` · 2026-12-14

Frise : une seule colonne pour l'année, bornes kilométriques, ligne de départ

<a href="images/historique/08-a452355.png"><img src="images/historique/08-a452355.png" width="420" alt="Aperçu au commit a452355"></a>

## 07 · `adef896` · 2026-12-14

Commande tuiles-a4 : l'affiche A2 en 4 pages A4 pour l'impression d'essai

*Aperçu inchangé par rapport au commit précédent.*

## 06 · `26eccaf` · 2026-12-14

Frise : texte du vainqueur à côté de sa puce, faits au cas par cas

<a href="images/historique/06-26eccaf.png"><img src="images/historique/06-26eccaf.png" width="420" alt="Aperçu au commit 26eccaf"></a>

## 05 · `fdfaef5` · 2026-12-14

Frise : icônes d'issue sur les puces, codes plus lisibles

<a href="images/historique/05-fdfaef5.png"><img src="images/historique/05-fdfaef5.png" width="420" alt="Aperçu au commit fdfaef5"></a>

## 04 · `6be75d4` · 2026-12-14

Frise : rangement à ordre conservé, lignes de hauteur unique

<a href="images/historique/04-6be75d4.png"><img src="images/historique/04-6be75d4.png" width="420" alt="Aperçu au commit 6be75d4"></a>

## 03 · `9f193e8` · 2026-12-14

Frise : piles de 3 tours, lignes à hauteur variable, années repères

<a href="images/historique/03-9f193e8.png"><img src="images/historique/03-9f193e8.png" width="420" alt="Aperçu au commit 9f193e8"></a>

## 02 · `8733641` · 2026-12-14

Mise en page « frise » : une ligne par édition, essaim des voitures

<a href="images/historique/02-8733641.png"><img src="images/historique/02-8733641.png" width="420" alt="Aperçu au commit 8733641"></a>

## 01 · `7afb9d3` · 2026-12-14

Affiche A2 des 24 Heures du Mans : première version

<a href="images/historique/01-7afb9d3.png"><img src="images/historique/01-7afb9d3.png" width="420" alt="Aperçu au commit 7afb9d3"></a>

