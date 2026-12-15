# Affiche des 24 Heures du Mans : chaque fichier est refait quand le code, les faits ou les
# données ont changé. `make` = SVG + aperçu PNG (rapide) ; `make a4` = PDF A2 puis 4 × A4.

RUN  := uv run lemans-poster
OUT  := data/out
SRC  := $(wildcard src/lemans_poster/*.py src/lemans_poster/*.toml \
                   src/lemans_poster/polices/*) pyproject.toml
RAW  := data/raw/races.csv data/raw/osm-circuit.json data/raw/osm-batiments.json

.PHONY: all apercu pdf a4 readme fetch clean
.DELETE_ON_ERROR:

all: apercu

apercu: $(OUT)/apercu-frise.png   ## SVG + aperçu PNG, sans PDF (~15 s)
pdf: $(OUT)/affiche-frise.pdf     ## SVG + aperçu + PDF A2 (textes vectorisés)
a4: $(OUT)/affiche-frise-a4.pdf   ## PDF A2 découpé en 4 pages A4 (impression d'essai)
readme: images/apercu.png         ## aperçu du README

$(RAW) &:
	$(RUN) fetch

fetch:
	$(RUN) fetch

$(OUT)/apercu-frise.png: $(SRC) $(RAW)
	$(RUN) build --no-pdf

$(OUT)/affiche-frise.pdf: $(SRC) $(RAW)
	$(RUN) build

$(OUT)/affiche-frise-a4.pdf: $(OUT)/affiche-frise.pdf
	$(RUN) tuiles-a4

images/apercu.png: $(OUT)/apercu-frise.png
	cp $< $@

clean:
	rm -f $(OUT)/affiche-frise.svg $(OUT)/affiche-frise.pdf $(OUT)/affiche-frise-a4.pdf \
	      $(OUT)/apercu-frise.png
