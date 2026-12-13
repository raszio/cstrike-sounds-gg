# cstrike-sounds-gg

Custom Advanced Quake Sounds (AQS) for a Counter-Strike 1.6 server: which clip plays on which
kill or round event. `make build` writes `dist/`, ready to copy onto the server; `AGENTS.md`
says where each file goes.

Needs Python 3.11+, ffmpeg/ffprobe, and an audio player for `make listen` (ffplay, mpv, paplay
or aplay).

## Add a sound in the browser

```sh
make ui
```

This opens a page on your computer (http://127.0.0.1:8765, stop it with Ctrl+C). It lists the
untrimmed files in `~/Downloads/gg_cs` (another folder: `make ui SOURCES=<folder>`).

1. **Cut a clip** tab: pick a file, drag over the waveform to select the part you want, and press
   Space to hear it. Drag the orange edges or use the −/+ buttons to fine-tune; scroll to zoom.
2. Name the clip, tick the events it should play on, and press **Save clip and build**. The page
   cuts the clip, adds it to those events in `mapping.toml` and runs `make build`.
3. **Events** tab: every event with its clips. ▶ plays the built sound, ✕ takes a clip off an
   event, and "+ add clip" puts any existing clip on it. Each change rebuilds.
4. Commit in the terminal when you're happy (step 6 below).

The page does the same as the steps below; use whichever you prefer.

## Add a sound from the terminal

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
- Killstreak levels (`kills = n`) take **one** clip each, or `[]` for a silent level. Add or remove levels freely;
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

Loudness: each clip is brought to −12 LUFS plus its `gain`, with a −1 dBTP ceiling. A clip whose
sharp peaks would pass the ceiling gets a limiter that holds them down, so it still reaches its
loudness (up to 12 dB of limiting; past that it stays quieter rather than distort).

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
| `make ui [SOURCES=<folder>] [PORT=<n>]` | open the page to cut, assign and preview clips |
