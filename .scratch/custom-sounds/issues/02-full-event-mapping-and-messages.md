# 02: Every event in the mapping, plus on-screen text

**What to build:** After this ticket, `mapping.toml` lists every AQS event the server uses and all
27 killstreak levels, in the order they happen in a round. Each entry has a plain-English trigger
("FIRST BLOOD: first kill of the round"), says who hears it, and starts with its stock clips. Each
entry can also take an optional `message` that replaces the on-screen text. When `message` is left
out, the server's current text stays. With the stock mapping, the generated `AQS.ini` matches the
server's current one apart from the `gg/` paths and hashed file names.

**Blocked by:** 01

**Status:** resolved

- [x] Every sound-bearing key in the template is covered: per-event SOUNDS lists and every killstreak `SOUND = n REQUIREDKILLS k` line
- [x] Each entry has a trigger description and who hears it (taken from AQS's own config comments and its other settings, such as "only killer")
- [x] An event with several clips produces a comma-separated list; an event with an empty list produces an empty value
- [x] Killstreak levels are generated numbered without gaps, in order of required kills
- [x] An optional `message` replaces the matching HUD message line; when it's left out, the template's text is kept
- [x] Changing one entry's clips or message changes only that entry's lines in the generated `AQS.ini`

## Comments

Resolved on 2026-12-03: implemented on branch `custom-sounds` and merged into `main`; code-review fixes in 024cd27.
