# cstrike-sounds-gg

Custom Advanced Quake Sounds (AQS) for a Counter-Strike 1.6 server: which clip plays on which
kill or round event. `make build` writes `dist/`, ready to copy onto the server; `AGENTS.md`
says where each file goes.

Needs Python 3.11+, ffmpeg/ffprobe, and an audio player for `make listen` (ffplay, mpv, paplay
or aplay).

## Add a sound

Keep untrimmed audio outside the repo (e.g. `~/Downloads/gg_cs/`); only trimmed clips are committed.

1. **Find the timestamps.** Open the untrimmed file in Audacity, select the part you want and note
   the selection start and end in seconds.
2. **Cut** it into a clip. Pick an ID in lowercase snake_case (at most 50 characters):

   ```sh
   make cut SRC=~/Downloads/gg_cs/faaah.mp3 START=0.15 END=1.6 ID=faaah
   ```

   This writes `clips/faaah.flac` and its `catalog.toml` entry. Re-cutting an existing ID asks
   before overwriting; add `FORCE=1` to skip the question.

   Or export a FLAC from Audacity straight to `clips/<id>.flac` and register it (no cut points):

   ```sh
   make cut ID=faaah
   ```

   On a clip that is already catalogued, this clears its recorded cut points (`start`/`end`):
   the file is assumed to be a new Audacity export that replaced the cut. Its `gain` and `note`
   stay.

3. **Listen** to the clip:

   ```sh
   make listen ID=faaah
   ```

4. **Map** it: add the ID to an event's `clips` in `mapping.toml` (see below).
5. **Build**, then listen to the built version (normalised, mono, 22050 Hz):

   ```sh
   make build
   make listen ID=faaah BUILT=1
   ```

6. **Check and commit** `clips/`, `catalog.toml`, `mapping.toml` and `dist/` together:

   ```sh
   make test
   make check
   git add clips catalog.toml mapping.toml dist
   git commit
   ```

## The mapping

`mapping.toml` lists every AQS event in the order it happens in a round. Its header documents
every field; the ones you edit:

- `trigger`: when the event plays. `hears`: who hears it. Both are notes, for reading.
- `clips`: clip IDs from `catalog.toml`. With several, AQS picks one at random each time.
  `[]` keeps the event and its on-screen text with no sound.
- Killstreak levels (`kills = n`) take exactly **one** clip each. Add or remove levels freely;
  the build renumbers them.
- `message`: optional new on-screen text; left out, the server's current text (quoted above each
  entry) stays.

`catalog.toml` lists every clip; set `gain` (dB) on a clip that sounds too quiet or loud after the
build.

## What the build checks

`make build` stops with an error, writing nothing, on a malformed `catalog.toml` or `mapping.toml`
(bad TOML, a missing required field), an unknown clip ID, more than one clip on a
killstreak level, or a sound path over 64 characters. It warns about kill-event clips over 2.5 s
and round-event clips over 6 s.

Loudness: each clip is brought toward −16 LUFS with a −1 dBTP ceiling. Clips with sharp peaks hit
the ceiling first and stay quieter.

`make check` fails when the committed `dist/` differs from what `make build` would produce. It
compares bytes, so a different ffmpeg version can make every WAV look stale.

## Commands

| Command | Does |
| --- | --- |
| `make cut SRC=<file> START=<s> END=<s> ID=<id> [FORCE=1]` | cut a clip into `clips/<id>.flac` and catalog it |
| `make listen ID=<id> [BUILT=1]` | play a clip, or its built WAV |
| `make build` | render `dist/sound/gg/` and `dist/addons/amxmodx/configs/AQS.ini` |
| `make check` | fail if `dist/` is out of date |
| `make test` | run the tests |
