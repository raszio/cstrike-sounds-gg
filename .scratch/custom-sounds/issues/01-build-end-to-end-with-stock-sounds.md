# 01: Build working end to end with stock sounds

**What to build:** After this ticket, running `make build` in a fresh clone turns the HEADSHOT
event's stock AQS sounds into normalised CS 1.6 WAVs under `dist/sound/gg/`, and writes a complete
`AQS.ini` into `dist/` in which only the `HEADSHOT SOUNDS` line has changed (it now points at the new
`gg/...` files). Every other part of the build later tickets need is in place from here on: the
stock sounds copied from the pinned AQS commit, the server's `AQS.ini` kept as a template, a
`catalog.toml` and `mapping.toml` that cover just this one event, the `.gitignore` safety net, and
the Makefile. See `../SPEC.md` for formats, paths and numbers.

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] The stock AQS WAVs from the server's pinned commit are in the repo, each listed in the catalog with a stock ID
- [x] The server's current `AQS.ini` is copied in as the template, with a note recording where it came from
- [x] `.gitignore` blocks audio files outside the clip and stock folders
- [x] `make build` produces 16-bit mono 22050 Hz WAVs, normalised to −16 LUFS / −1 dBTP with a short fade-out, named `<id>_<hash6>.wav`
- [x] Running the build twice gives byte-identical output (same names, same bytes)
- [x] The generated `AQS.ini` differs from the template only in the HEADSHOT sound line
- [x] Python standard library only; a missing ffmpeg gives a clear error
- [x] Committed locally on `main`, including `dist/`

## Comments

Resolved on 2026-12-03: implemented on branch `custom-sounds` and merged into `main`; code-review fixes in 024cd27.
