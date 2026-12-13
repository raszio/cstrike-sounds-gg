# Custom sounds for the fun-gru1 CS 1.6 server: agreed spec

Decided in a grilling session on 2026-12-03. Every ticket in `issues/` builds against this spec.

## Goal

A private repo that holds the server's custom Advanced Quake Sounds (AQS) audio and the mapping of
which sound plays on which in-game event. It builds a ready-to-apply output. Applying that output to
the server is out of scope: the server repo (`~/repos/cs16-server/servers/fun-gru1/apps/cs16`) is
read-only reference.

## Reference facts

- AQS upstream: https://github.com/ClaudiuHKS/AdvancedQuakeSounds. The server pins AQS commit
  `6e9d36a01469150c94bd68ccebe6d5ca6f0b9292` (see the server's Dockerfile).
- The server's current config is the server repo's `addons/amxmodx/configs/AQS.ini`. It points at
  `quake_sounds/*.wav`.
- Sounds are not in the server image. They are App content: the assets bucket under prefix `cs16`
  mirrors the `cstrike/` dir, is mounted as `cstrike_downloads`, and players fetch it from FastDL
  (`sv_downloadurl`).
- AQS plays sounds with the client command `SPK`, which plays **WAV only**.
- Sound keys take a comma-separated list, and AQS picks one at random. A killstreak level
  (`SOUND = n REQUIREDKILLS k = file`) takes exactly **one** sound, and levels must be numbered
  without gaps. An empty value keeps the event and its message, with no sound.
- Disabled events are not precached. File names are case-sensitive on Linux.
- A GoldSrc sound path is limited to 64 characters, counted relative to `sound/`.
- A client caches a downloaded file by its path and never downloads it again.

## Decisions

- **Untrimmed source audio never enters the repo.** It lives outside the repo (currently
  `~/Downloads/gg_cs`, already renamed to ASCII snake_case). `.gitignore` blocks audio files
  everywhere except the trimmed-clip and stock folders.
- **Trimmed clips** are committed as lossless FLAC (`clips/<id>.flac`) at the source's sample rate.
  One source file can give several clips. Clip IDs are lowercase ASCII snake_case and are chosen
  when cutting.
- **Stock sounds**: the AQS stock WAVs, taken from the pinned commit, are kept in the repo, so every
  event starts out with a sound. They are replaced with custom clips a few at a time.
- **`catalog.toml`**: every clip (custom and stock), with ID, file, source file name, cut
  start and end (if known), optional `gain`, and a free-text note.
- **`mapping.toml`**: every AQS event in the order it happens in a round, each with a plain-English
  trigger, who hears it, a list of clip IDs, and an optional `message` (the on-screen text) that
  falls back to the server's current text. Killstreak levels take one clip each.
- **Build output** (`dist/`, committed, mirrors the server layout):
  - `dist/sound/gg/<id>_<hash6>.wav`: PCM 16-bit, mono, 22050 Hz, normalised per clip to −16 LUFS
    with a −1 dBTP ceiling (`loudnorm`), plus a short fade-out. The hash comes from the output
    audio, so changed audio gets a new name and clients download it again.
  - `dist/addons/amxmodx/configs/AQS.ini`: a **complete** file, generated from a template copied
    from the server's `AQS.ini`. Only the sound and message lines are replaced, and every other
    setting is unchanged.
- Normalisation and conversion run in the build every time, so there's no need to wait until all
  the audio is gathered. Outliers are fixed with `gain`.
- **Validation**:
  - Errors: a clip ID that doesn't exist, more than one clip on a killstreak level, or a sound path
    over 64 characters.
  - Warnings: kill-event clips over 2.5 s, round-event clips over 6 s.
  - `make check`: verifies that the committed `dist/` matches what the build would produce.
- **Tooling**: Python (standard library only, `tomllib`), ffmpeg/ffprobe, and a Makefile with the
  targets `build`, `check`, `cut`, `listen`.
- **Trimming workflow**: find the timestamps by ear in Audacity, then run
  `make cut SRC=... START=... END=... ID=...`. Exporting a FLAC from Audacity straight into the clip
  folder is also allowed, with no cut points recorded.
- **Docs**: `AGENTS.md` (how an AI applies `dist/` to a CS 1.6 server running AQS) and `README.md`
  (the human workflow).
- **Git**: commit locally on `main`. The user decides when to create the **private** GitHub remote.

## Out of scope

Deploying to the server or assets bucket, and editing the server repo. (A local page for trimming,
assigning and auditioning, `make ui`, was added after this spec, on 2026-12-03.)
