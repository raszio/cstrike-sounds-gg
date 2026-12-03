# 05: AGENTS.md and README.md

**What to build:** After this ticket, an AI agent with no earlier context can read the repo and
correctly apply `dist/` to a CS 1.6 server running AQS, and the user can follow the README to go
from an untrimmed file to a built sound. `AGENTS.md` covers:

- What each output goes where: `sound/gg/` into the game's sound content (on fun-gru1: the assets
  bucket under the `cs16` prefix, served through `cstrike_downloads` and FastDL); `AQS.ini` into the
  AMX Mod X configs folder.
- Why the rules exist: precaching, client caching (the reason for hashed names, and why old files
  can be removed only once no config uses them), SPK playing WAV only, and the 64-character path
  limit.
- Which AQS version the template targets.
- The repo's own conventions: never commit untrimmed audio; edit the mapping and catalog, never
  `dist/` by hand; run `make check` before committing.

`README.md` covers the human workflow: Audacity to find timestamps, then cut, map, build, check,
and commit.

**Blocked by:** 02, 03, 04

**Status:** resolved

- [x] `AGENTS.md` describes the apply steps without needing the server repo, and points to the fun-gru1 specifics as one example
- [x] Every Makefile target is documented with an example
- [x] The mapping's fields (trigger, who hears it, clips, message) are explained, with the random-pick and one-clip-per-killstreak-level rules
- [x] The docs follow the writing-for-agents guidance (short, imperative, no duplicated spec)

## Comments

Resolved on 2026-12-03: implemented on branch `custom-sounds` and merged into `main`; code-review fixes in 024cd27.
