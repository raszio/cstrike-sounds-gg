"""Play a clip (its source FLAC/WAV, or the built WAV in dist/) with a local player."""

import pathlib
import shutil
import subprocess

from . import build, catalog

# (program, arguments before the file, plays only WAV). First one installed wins.
PLAYERS = [
    ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "error"], False),
    ("mpv", ["--no-video", "--really-quiet"], False),
    ("paplay", [], False),
    ("aplay", ["-q"], True),
]


class ListenError(RuntimeError):
    """The clip to play cannot be found."""


class NoPlayer(ListenError):
    """No usable audio player is installed."""


def find(project, clip_id, built=False):
    """Path of the clip's file from the catalog, or of its built WAV in dist/ if `built`."""
    if built:
        matches = sorted((project.dist / "sound" / build.SOUND_SUBDIR).glob(f"{clip_id}_*.wav"))
        matches = [p for p in matches if p.stem.rsplit("_", 1)[0] == clip_id]
        if not matches:
            raise ListenError(f"no built WAV for {clip_id!r} in {project.dist}; is it mapped "
                              f"to an event? Run make build first")
        return matches[0]
    clips = catalog.load(project.catalog)
    if clip_id not in clips:
        raise ListenError(f"clip {clip_id!r} is not in {project.catalog.name}")
    path = project.root / clips[clip_id].file
    if not path.is_file():
        raise ListenError(f"{path} does not exist")
    return path


def play(path, which=None, run=None):
    """Play `path` with the first installed player that can handle it; wait until done.

    `which` and `run` default to shutil.which and subprocess.run (tests pass fakes)."""
    which = which or shutil.which
    run = run or subprocess.run
    path = pathlib.Path(path)
    for name, args, wav_only in PLAYERS:
        if wav_only and path.suffix.lower() != ".wav":
            continue
        program = which(name)
        if program:
            run([program, *args, str(path)], check=True)
            return
    names = ", ".join(name for name, _, _ in PLAYERS)
    raise NoPlayer(f"no audio player found to play {path.name} (tried {names}). "
                   f"Install ffmpeg, which provides ffplay: sudo apt install ffmpeg")


def add_command(sub, common):
    """`listen`: the command behind make listen."""
    p = sub.add_parser("listen", parents=[common], help="play a clip")
    p.add_argument("--id", required=True, help="clip ID from catalog.toml")
    p.add_argument("--built", action="store_true", help="play the built WAV from dist/ instead")
    p.set_defaults(func=_command)


def _command(args):
    path = find(build.Project(args.root), args.id, built=args.built)
    print(f"playing {path}")
    try:
        play(path)
    except subprocess.CalledProcessError as e:
        raise ListenError(f"player failed on {path} (exit {e.returncode})") from e
