PYTHON ?= python3

.PHONY: build check test cut listen ui

## build: render clips into dist/sound/gg/ and write dist/addons/amxmodx/configs/AQS.ini
build:
	$(PYTHON) -m ggsounds build

## check: fail if the committed dist/ differs from what build would produce (stale, missing or leftover files)
check:
	$(PYTHON) -m ggsounds check

## test: run the unit and end-to-end tests
test:
	$(PYTHON) -m unittest discover -s tests -t . -v

## cut: make cut SRC=<untrimmed file> START=<s> END=<s> ID=<id> [FORCE=1]
##      writes clips/<ID>.flac and its catalog.toml entry; without SRC, START and END it
##      registers a FLAC already exported into clips/<ID>.flac (no cut points)
cut:
	$(PYTHON) -m ggsounds cut --id "$(ID)" $(if $(SRC),--src "$(SRC)") $(if $(START),--start $(START)) $(if $(END),--end $(END)) $(if $(FORCE),--force)

## listen: make listen ID=<id> [BUILT=1]  plays the clip file, or with BUILT=1 its built WAV in dist/
listen:
	$(PYTHON) -m ggsounds listen --id "$(ID)" $(if $(BUILT),--built)

## ui: make ui [SOURCES=<folder>] [PORT=<n>]  opens a page to cut clips by ear, assign them to
##     events and preview every event's clips; it builds dist/ after each change (commit by hand)
ui:
	$(PYTHON) -m ggsounds ui $(if $(SOURCES),--sources "$(SOURCES)") $(if $(PORT),--port $(PORT))
