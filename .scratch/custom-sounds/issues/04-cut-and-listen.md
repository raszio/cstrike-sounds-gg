# 04: make cut and make listen for your own clips

**What to build:** After this ticket, a timestamp the user found in Audacity becomes a committed
clip with one command. `make cut SRC=<untrimmed file outside the repo> START=<s> END=<s> ID=<id>`
writes a lossless FLAC clip, at the source's sample rate, into the clip folder, and adds or updates
the clip's catalog entry with its source file name and cut points. `make listen ID=<id>` plays a
clip (FLAC or the built WAV) so the user can check it. A FLAC exported from Audacity straight into
the clip folder also works, with a catalog entry that has no cut points. Demo: cut a clip from
`~/Downloads/gg_cs/faaah.mp3`, assign it to an event in the mapping, build, and the new WAV appears
in `dist/`.

**Blocked by:** 01

**Status:** resolved

- [x] Cutting works for every format in the source folder (mp3, opus, aac)
- [x] An ID that isn't lowercase ASCII snake_case is rejected
- [x] Re-cutting an existing ID asks for confirmation (or needs an explicit force flag) instead of silently overwriting
- [x] The untrimmed source is never copied into the repo
- [x] `make listen` works with whatever player is installed locally (ffplay at least), with a clear error if none is found

## Comments

Resolved on 2026-12-03: implemented on branch `custom-sounds` and merged into `main`; code-review fixes in 024cd27.
