"""catalog.toml: every clip the build can use, keyed by clip ID."""

import dataclasses
import pathlib
import tomllib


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
    """Read catalog.toml into {clip ID: Clip}."""
    with open(path, "rb") as f:
        data = tomllib.load(f)
    return {cid: parse(cid, entry) for cid, entry in data.get("clip", {}).items()}


def parse(cid, entry):
    return Clip(
        id=cid,
        file=pathlib.PurePosixPath(entry["file"]),
        source=entry.get("source", ""),
        start=entry.get("start"),
        end=entry.get("end"),
        gain=float(entry.get("gain", 0.0)),
        note=entry.get("note", ""),
    )
