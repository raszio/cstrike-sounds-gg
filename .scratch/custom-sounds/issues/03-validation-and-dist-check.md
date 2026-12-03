# 03: Validation and a dist/ freshness check

**What to build:** After this ticket, a mapping mistake is caught at build time, not on the
server. `make build` fails with a clear message on a clip ID that doesn't exist, more than one clip
on a killstreak level, or a sound path over GoldSrc's 64-character limit. It warns, without
failing, when a clip is too long for its event: over 2.5 s for kill events, over 6 s for round
events (round start, flawless victory, hat-trick, last man standing). `make check` fails when the
committed `dist/` no longer matches what the catalog and mapping would build, including WAVs left
over from an earlier build.

**Blocked by:** 01

**Status:** resolved

- [x] A clip ID that doesn't exist fails the build and names the event and the ID
- [x] More than one clip on a killstreak level fails the build
- [x] A sound path (relative to `sound/`) over 64 characters fails the build
- [x] Too-long clips give a warning showing the event, the clip and its duration
- [x] Each event is labelled kill or round once, in the mapping or in the build's event list, not decided ad hoc
- [x] `make check` exits non-zero on a stale, missing or leftover file in `dist/`, and zero after a fresh build

## Comments

Resolved on 2026-12-03: implemented on branch `custom-sounds` and merged into `main`; code-review fixes in 024cd27.
