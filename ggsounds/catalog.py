"""catalog.toml: every clip the build can use, keyed by clip ID."""

import dataclasses
import json
import pathlib
import re
import tomllib


class CatalogError(ValueError):
    """catalog.toml cannot be read: bad TOML or a malformed entry."""


@dataclasses.dataclass(frozen=True)
class Clip:
    id: str
    file: pathlib.PurePosixPath  # relative to the project root
    source: str = ""
    start: float | None = None  # cut points in the source, seconds
    end: float | None = None
    gain: float = 0.0  # dB, applied after loudness normalisation
    note: str = ""


def load(path):
    """Read catalog.toml into {clip ID: Clip}. Raises CatalogError on a mistake in it."""
    with open(path, "rb") as f:
        try:
            data = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise CatalogError(f"{pathlib.Path(path).name}: {e}") from e
    return {cid: parse(cid, entry) for cid, entry in data.get("clip", {}).items()}


def parse(cid, entry):
    if not isinstance(entry.get("file"), str):
        raise CatalogError(f"clip {cid}: missing required field file (a path such as "
                           f"\"clips/{cid}.flac\")")
    gain = entry.get("gain", 0.0)
    if isinstance(gain, bool) or not isinstance(gain, (int, float)):
        raise CatalogError(f"clip {cid}: gain must be a number of dB, got {gain!r}")
    return Clip(
        id=cid,
        file=pathlib.PurePosixPath(entry["file"]),
        source=entry.get("source", ""),
        start=entry.get("start"),
        end=entry.get("end"),
        gain=float(gain),
        note=entry.get("note", ""),
    )


def upsert(text, clip):
    """Return catalog.toml `text` with `clip`'s table added or replaced.

    Text only (no TOML writer): a new clip is appended at the end; an existing
    `[clip.<id>]` table is replaced up to the next table header, so every other line,
    comment and blank line stays as it was.
    """
    entry = format_entry(clip)
    header = re.compile(rf"^\[clip\.{re.escape(clip.id)}\][ \t]*(#.*)?$", re.M)
    match = header.search(text)
    if match is None:
        if not text:
            return entry
        return text + ("\n" if text.endswith("\n") else "\n\n") + entry
    following = re.compile(r"^\[", re.M).search(text, match.end())
    end = following.start() if following else len(text)
    old = text[match.start():end]
    trailing = old[len(old.rstrip("\n")) + 1:]  # blank lines before the next table
    return text[:match.start()] + entry + trailing + text[end:]


def format_entry(clip):
    """One `[clip.<id>]` table, with optional fields left out when unset."""
    lines = [f"[clip.{clip.id}]", f"file = {_string(str(clip.file))}"]
    if clip.source:
        lines.append(f"source = {_string(clip.source)}")
    if clip.start is not None:
        lines.append(f"start = {_number(clip.start)}")
    if clip.end is not None:
        lines.append(f"end = {_number(clip.end)}")
    if clip.gain:
        lines.append(f"gain = {_number(clip.gain)}")
    if clip.note:
        lines.append(f"note = {_string(clip.note)}")
    return "\n".join(lines) + "\n"


def _string(value):
    # A JSON string is a valid TOML basic string.
    return json.dumps(value, ensure_ascii=False)


def _number(value):
    return repr(float(value))
