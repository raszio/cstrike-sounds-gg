"""Cut a clip out of an untrimmed source into clips/<id>.flac and record it in catalog.toml.

The source stays where it is (outside the repo); only the trimmed FLAC is written.
"""

import dataclasses
import os
import pathlib
import re

from . import audio, catalog
from .project import Project

CLIP_DIR = "clips"
ID_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")


class CutError(ValueError):
    """The cut cannot be made as asked (bad ID, cut points, missing file)."""


class ClipExists(CutError):
    """The clip ID is taken, and overwriting it was neither confirmed nor forced."""


def check_id(clip_id):
    if not ID_PATTERN.fullmatch(clip_id):
        raise CutError(f"clip ID {clip_id!r} must be lowercase ASCII snake_case, "
                       f"for example faaah or risada_lele_2")


def clip_path(project, clip_id):
    return project.root / CLIP_DIR / f"{clip_id}.flac"


def cut(project, src, clip_id, start, end, force=False, confirm=None):
    """Write `src` from `start` to `end` seconds as a lossless FLAC at the source's sample
    rate, and add or update its catalog entry (keeping any hand-set gain and note).

    If the ID is already in the catalog or clips/, overwrite only when `force` is true or
    `confirm(question)` returns true; otherwise raise ClipExists.
    """
    check_id(clip_id)
    src = pathlib.Path(src).expanduser()
    if not src.is_file():
        raise CutError(f"source {src} does not exist")
    start, end = float(start), float(end)
    length = audio.duration(src)
    if not 0 <= start < end <= length + 0.001:
        raise CutError(f"cut points must satisfy 0 <= START < END <= {length:.3f} "
                       f"(the length of {src.name}); got START={start:g} END={end:g}")
    existing = _check_overwrite(project, clip_id, force, confirm)

    out = clip_path(project, clip_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{clip_id}.tmp.flac")
    try:
        audio.run([audio.require("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-y",
                    "-i", str(src), "-ss", f"{start}", "-to", f"{end}",
                    "-map", "0:a:0", "-c:a", "flac", "-sample_fmt", "s16",
                    "-map_metadata", "-1", str(tmp)], src)
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)

    _record(project, existing, clip_id, source=src.name, start=start, end=end)
    return out


def register(project, clip_id, source=""):
    """Add a catalog entry, without cut points, for a FLAC already in clips/ (for example
    exported from Audacity). An existing entry keeps its gain and note."""
    check_id(clip_id)
    path = clip_path(project, clip_id)
    if not path.is_file():
        raise CutError(f"{path} does not exist; export the clip there first, "
                       f"or give SRC, START and END to cut it")
    existing = _load(project).get(clip_id)
    _record(project, existing, clip_id, source=source or (existing.source if existing else ""),
            start=None, end=None)


def _load(project):
    return catalog.load(project.catalog) if project.catalog.exists() else {}


def _check_overwrite(project, clip_id, force, confirm):
    existing = _load(project).get(clip_id)
    taken = existing is not None or clip_path(project, clip_id).exists()
    if taken and not force:
        question = f"clip {clip_id!r} already exists ({existing.file if existing else CLIP_DIR}). Overwrite?"
        if confirm is None or not confirm(question):
            raise ClipExists(f"clip {clip_id!r} already exists; re-run with FORCE=1 "
                             f"(--force) to overwrite it")
    return existing


def _record(project, existing, clip_id, **fields):
    """Save clip_id's catalog entry pointing at clips/<id>.flac with `fields` set; an
    `existing` entry keeps every other field (its hand-set gain and note)."""
    base = existing or catalog.Clip(id=clip_id, file=None)
    _save(project, dataclasses.replace(
        base, file=pathlib.PurePosixPath(CLIP_DIR, clip_path(project, clip_id).name), **fields))


def _save(project, clip):
    path = project.catalog
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    path.write_text(catalog.upsert(text, clip), encoding="utf-8")


def add_command(sub, common):
    """`cut`: the command behind make cut."""
    p = sub.add_parser("cut", parents=[common],
                       help="cut a clip from an untrimmed source into clips/<id>.flac")
    p.add_argument("--id", required=True, help="clip ID, lowercase ASCII snake_case")
    p.add_argument("--src", help="untrimmed source file (left where it is); leave out to "
                                 "register a FLAC already exported into clips/<id>.flac")
    p.add_argument("--start", type=float, help="cut start in seconds")
    p.add_argument("--end", type=float, help="cut end in seconds")
    p.add_argument("--force", action="store_true", help="overwrite an existing clip without asking")
    p.set_defaults(func=_command)


def _command(args):
    project = Project(args.root)
    if args.src is None:
        if args.start is not None or args.end is not None:
            raise CutError("START and END need a SRC to cut from")
        register(project, args.id)
        print(f"added {args.id} ({CLIP_DIR}/{args.id}.flac, no cut points) to {project.catalog.name}")
        return
    if args.start is None or args.end is None:
        raise CutError("give both START and END (seconds) to cut SRC; "
                       "the untrimmed source is never copied into the repo whole")
    out = cut(project, args.src, args.id, args.start, args.end, force=args.force,
              confirm=_ask if _interactive() else None)
    print(f"wrote {out.relative_to(project.root).as_posix()} "
          f"({args.end - args.start:.3f} s) and updated {project.catalog.name}")


def _interactive():
    import sys
    return sys.stdin.isatty()


def _ask(question):
    return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
