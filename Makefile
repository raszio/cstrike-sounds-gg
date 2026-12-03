PYTHON ?= python3

.PHONY: build test

## build: render clips into dist/sound/gg/ and write dist/addons/amxmodx/configs/AQS.ini
build:
	$(PYTHON) -m ggsounds build

## test: run the unit and end-to-end tests
test:
	$(PYTHON) -m unittest discover -s tests -t . -v
