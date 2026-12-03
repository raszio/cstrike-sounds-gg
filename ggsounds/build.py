"""Build dist/ from catalog.toml, mapping.toml and the AQS.ini template.

`render(project)` computes the whole output in memory as {path relative to dist/: bytes};
`write(project, files)` puts it on disk. `build(project)` does both.
"""

import dataclasses
import hashlib
import pathlib

from . import aqsini, audio, catalog, mapping

SOUND_SUBDIR = "gg"  # under sound/; also the prefix of every path written into AQS.ini
INI_PATH = "addons/amxmodx/configs/AQS.ini"
HASH_LENGTH = 6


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


def render(project):
    """Return the complete dist/ contents as {posix path relative to dist/: bytes}."""
    clips = catalog.load(project.catalog)
    events = mapping.load(project.mapping)
    template = project.template.read_bytes().decode("utf-8")
    files = {}
    sound_paths = {}  # clip ID -> path relative to sound/
    for event in events:
        for cid in event.clips:
            if cid not in sound_paths:
                clip = clips[cid]
                wav = audio.render(project.root / clip.file, gain_db=clip.gain)
                sound_paths[cid] = f"{SOUND_SUBDIR}/{wav_name(cid, wav)}"
                files[f"sound/{sound_paths[cid]}"] = wav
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


def build(project):
    files = render(project)
    write(project, files)
    return files
