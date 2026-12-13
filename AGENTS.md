# AGENTS.md

This repo builds the custom sounds for a Counter-Strike 1.6 server running the Advanced Quake
Sounds (AQS) AMX Mod X plugin. `make build` turns the clips (`catalog.toml`) and the
event-to-clip mapping (`mapping.toml`) into `dist/`, which is ready to copy onto a server.
The human workflow (cutting, mapping, building) is in `README.md`.

## Target

AQS at commit `6e9d36a01469150c94bd68ccebe6d5ca6f0b9292` (https://github.com/ClaudiuHKS/AdvancedQuakeSounds).
`template/AQS.ini` is that version's config as the server runs it; `template/SOURCE.txt` says how to
refresh it. A server on another AQS version needs a template from that version.

## Apply `dist/` to a server

`dist/` mirrors the `cstrike/` game directory:

| Output | Goes to |
| --- | --- |
| `dist/sound/gg/*.wav` | the game's sound content: `cstrike/sound/gg/` (or any directory HLDS searches, e.g. `cstrike_downloads/sound/gg/`), and the FastDL host behind `sv_downloadurl` |
| `dist/addons/amxmodx/configs/AQS.ini` | the AMX Mod X configs folder: `cstrike/addons/amxmodx/configs/AQS.ini`, replacing the old file whole |

1. Run `make check`; apply only a `dist/` it reports up to date.
2. Upload the WAVs to the sound content and FastDL first. Add files; leave the server's existing
   `sound/gg/` files in place.
3. Replace `AQS.ini`, then restart the server or change map (AQS reads its config and precaches
   at map load).
4. Delete an old `sound/gg/` file only once no deployed `AQS.ini` names it.

Done when every path in the new `AQS.ini` exists under `sound/` on both the server and FastDL.

Example, the fun-gru1 server (repo `~/repos/cs16-server/servers/fun-gru1/apps/cs16`, read-only
from here): the WAVs go to the assets bucket under the `cs16` prefix as `cs16/sound/gg/`, which
the server mounts as `cstrike_downloads` and serves through FastDL (see that repo's `content.yml`);
`AQS.ini` goes to that repo's `addons/amxmodx/configs/AQS.ini` and ships with the image.

## Why the rules exist

- **Precaching**: AQS precaches every sound named in `AQS.ini` at map load, so a missing file breaks
  that sound for every player. Upload sounds before the config that names them.
- **Client caching**: a client downloads a path once and keeps it forever. Changed audio must get a
  new path, so the build names each WAV `<id>_<hash6>.wav` from the audio's hash. An old file stays
  on the server while any running config still names it.
- **SPK plays WAV only**: AQS plays sounds with the client command `SPK`, so the output is 16-bit
  PCM mono WAV at 22050 Hz.
- **64-character limit**: a GoldSrc sound path is at most 64 characters counted from `sound/`.
  `gg/<id>_<hash6>.wav` leaves a clip ID 50 characters; the build rejects longer paths.
- **Case-sensitive names** on Linux: copy file names exactly.

## Conventions

- Keep untrimmed source audio outside the repo; commit only trimmed clips (`clips/<id>.flac`, via
  `make cut`). `.gitignore` blocks other audio.
- Change sounds by editing `catalog.toml` and `mapping.toml` (their headers document the fields),
  then `make build`. `dist/` is build output; `make build` rewrites it.
- Run `make test` and `make check` before committing, and commit `dist/` with the change that
  produced it.

## Gotchas

- Loudness: the build measures each clip with ffmpeg `ebur128` and applies one `volume` gain toward
  −12 LUFS plus the clip's `gain` (not `loudnorm`, which mismeasures short clips). A clip whose
  peaks would pass −1 dBTP gets an `alimiter` instead (run at 4× the sample rate, gain corrected
  against the measured result, at most 12 dB of limiting); clips under the ceiling are not
  limited, so their bytes stay the same. Custom `gg_`/`meme_` clips carry `gain = 4.0`: at equal
  LUFS they sounded quieter in game than the compressed AQS announcer.
- `make check` compares bytes. Another ffmpeg version can render different bytes and report every
  WAV stale; `make build` then renames them all, which forces every client to re-download. Keep the
  ffmpeg version stable (the committed `dist/` was built with ffmpeg 6.1.1).
- `make build` prunes only `dist/sound/gg/`; delete leftovers elsewhere in `dist/` by hand.
