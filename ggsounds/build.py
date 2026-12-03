"""Build dist/ from catalog.toml, mapping.toml and the AQS.ini template.

`render(project)` computes the whole output in memory as {path relative to dist/: bytes};
`write(project, files)` puts it on disk. `build(project)` does both.
"""

import dataclasses
import hashlib
import io
import pathlib
import sys
import wave

from . import aqsini, audio, catalog, mapping

SOUND_SUBDIR = "gg"  # under sound/; also the prefix of every path written into AQS.ini
INI_PATH = "addons/amxmodx/configs/AQS.ini"
HASH_LENGTH = 6
MAX_SOUND_PATH = 64  # GoldSrc limit, counted relative to sound/

# Every event is a kill event except these round events (round start, flawless victory,
# hat-trick, last man standing), named by their AQS.ini sound key. A mapping entry may set
# `kind = "kill"` or `kind = "round"` to override.
ROUND_EVENT_KEYS = frozenset({
    "ROUNDSTART SOUNDS", "FLAWLESS SOUNDS", "HATTRICK SOUNDS", "TLMSTANDING SOUNDS"})
MAX_SECONDS = {"kill": 2.5, "round": 6.0}  # longer clips get a warning


class BuildError(Exception):
    """The catalog or mapping is wrong; the message lists every problem found."""


@dataclasses.dataclass(frozen=True)
class Project:
    """Where a project's inputs and output live. All paths derive from the root."""

    root: pathlib.Path

    def __post_init__(self):
        object.__setattr__(self, "root", pathlib.Path(self.root))

    @property
    def catalog(self):
        return self.root / "catalog.toml"

    @property
    def mapping(self):
        return self.root / "mapping.toml"

    @property
    def template(self):
        return self.root / "template/AQS.ini"

    @property
    def dist(self):
        return self.root / "dist"


def wav_name(clip_id, wav_bytes):
    """Output file name: the clip ID plus a hash of the audio, so new audio gets a new name."""
    return f"{clip_id}_{hashlib.sha256(wav_bytes).hexdigest()[:HASH_LENGTH]}.wav"


def sound_path_length(clip_id):
    """Length of a clip's path relative to sound/; known before rendering, the hash is fixed-size."""
    return len(f"{SOUND_SUBDIR}/{clip_id}_{'0' * HASH_LENGTH}.wav")


def event_kind(event):
    """'kill' or 'round': an explicit `kind` in the mapping wins, else ROUND_EVENT_KEYS decides."""
    if event.kind:
        return event.kind
    return "round" if event.sound_key in ROUND_EVENT_KEYS else "kill"


def wav_seconds(wav_bytes):
    with wave.open(io.BytesIO(wav_bytes)) as w:
        return w.getnframes() / w.getframerate()


def warn_to_stderr(message):
    print(f"warning: {message}", file=sys.stderr)


def render(project, warn=warn_to_stderr):
    """Return the complete dist/ contents as {posix path relative to dist/: bytes}.

    Raises BuildError on mapping mistakes, before any audio is rendered. Calls `warn` with
    one message per clip that is too long for its event.
    """
    clips = catalog.load(project.catalog)
    try:
        events = mapping.load(project.mapping)
    except mapping.MappingError as e:
        raise BuildError(str(e)) from e
    problems = validate(events, clips)
    if problems:
        raise BuildError("\n".join(problems))
    template = project.template.read_bytes().decode("utf-8")
    files = {}
    sound_paths = {}  # clip ID -> path relative to sound/
    seconds = {}  # clip ID -> rendered duration
    for event in events:
        for cid in event.clips:
            if cid not in sound_paths:
                clip = clips[cid]
                wav = audio.render(project.root / clip.file, gain_db=clip.gain)
                sound_paths[cid] = f"{SOUND_SUBDIR}/{wav_name(cid, wav)}"
                files[f"sound/{sound_paths[cid]}"] = wav
                seconds[cid] = wav_seconds(wav)
            limit = MAX_SECONDS[event_kind(event)]
            if seconds[cid] > limit:
                warn(f"event {event.name}: clip {cid} is {seconds[cid]:.2f} s, "
                     f"over {limit:g} s for a {event_kind(event)} event")
    files[INI_PATH] = render_ini(template, events, sound_paths).encode("utf-8")
    return files


def render_ini(template, events, sound_paths):
    """Return the AQS.ini text: `template` with every mapped event's sound and message lines set.

    `sound_paths` maps each clip ID to its path relative to sound/.
    """
    ini = template
    streaks = []
    for event in events:
        value = aqsini.sound_list([sound_paths[cid] for cid in event.clips])
        if event.is_streak:
            streaks.append((event.kills, value, event.message))
            continue
        ini = aqsini.set_value(ini, event.sound_key, value)
        for key, text in (event.message or {}).items():
            ini = aqsini.set_value(ini, key, text)
    if streaks:
        ini = aqsini.set_streaks(ini, streaks)
    return ini


def validate(events, clips):
    """Return one message per mapping mistake that would break the server config."""
    problems = []
    streak_kills = [event.kills for event in events if event.is_streak]
    for event in events:
        for cid in event.clips:
            if cid not in clips:
                problems.append(f"event {event.name}: unknown clip ID {cid!r}")
            elif sound_path_length(cid) > MAX_SOUND_PATH:
                problems.append(f"event {event.name}: clip {cid!r} gives a sound path of "
                                f"{sound_path_length(cid)} characters, over GoldSrc's "
                                f"{MAX_SOUND_PATH}; use a shorter clip ID")
        if event.is_streak and len(event.clips) > 1:
            problems.append(f"event {event.name}: a killstreak level takes one clip, "
                            f"got {len(event.clips)}")
        if event.is_streak and streak_kills.count(event.kills) > 1:
            problems.append(f"event {event.name}: another killstreak level also has "
                            f"kills = {event.kills}")
        if event.kind and event.kind not in MAX_SECONDS:
            problems.append(f"event {event.name}: kind must be one of "
                            f"{', '.join(MAX_SECONDS)}, got {event.kind!r}")
    return problems


def write(project, files):
    """Write `files` into dist/, removing any other file in dist/sound/gg/."""
    sound_dir = project.dist / "sound" / SOUND_SUBDIR
    if sound_dir.is_dir():
        keep = {project.dist / rel for rel in files}
        for old in sound_dir.iterdir():
            if old not in keep:
                old.unlink()
    for rel, data in files.items():
        path = project.dist / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_bytes() != data:
            path.write_bytes(data)


def build(project, warn=warn_to_stderr):
    files = render(project, warn=warn)
    write(project, files)
    return files


def check(project):
    """Compare dist/ on disk with a fresh render, without writing anything.

    Returns sorted messages "stale: dist/<path>" (contents differ), "missing: dist/<path>"
    and "leftover: dist/<path>" (a file the build would not produce); empty when up to date.
    """
    expected = render(project, warn=lambda message: None)
    actual = {p.relative_to(project.dist).as_posix(): p
              for p in project.dist.rglob("*") if p.is_file()} if project.dist.is_dir() else {}
    problems = []
    for rel in sorted(expected.keys() | actual.keys()):
        if rel not in actual:
            problems.append(f"missing: dist/{rel}")
        elif rel not in expected:
            problems.append(f"leftover: dist/{rel}")
        elif actual[rel].read_bytes() != expected[rel]:
            problems.append(f"stale: dist/{rel}")
    return problems
