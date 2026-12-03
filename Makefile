PYTHON ?= python3

.PHONY: build check test

## build: render clips into dist/sound/gg/ and write dist/addons/amxmodx/configs/AQS.ini
build:
	$(PYTHON) -m ggsounds build

## check: fail if the committed dist/ differs from what build would produce (stale, missing or leftover files)
check:
	$(PYTHON) -m ggsounds check

## test: run the unit and end-to-end tests
test:
	$(PYTHON) -m unittest discover -s tests -t . -v
