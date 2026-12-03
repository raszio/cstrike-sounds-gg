"""mapping.toml: which clips play on which AQS event, in round order."""

import dataclasses
import tomllib


@dataclasses.dataclass(frozen=True)
class Event:
    name: str
    sound_key: str  # the AQS.ini key whose value gets the clips' sound paths
    clips: tuple[str, ...]  # clip IDs; AQS picks one at random
    trigger: str = ""
    hears: str = ""
    kind: str = ""  # "kill" or "round"; empty lets the build decide (build.ROUND_EVENT_KEYS)


def load(path):
    """Read mapping.toml into a list of Events, in file order."""
    with open(path, "rb") as f:
        data = tomllib.load(f)
    return [parse(entry) for entry in data.get("event", [])]


def parse(entry):
    return Event(
        name=entry["name"],
        sound_key=entry["sound_key"],
        clips=tuple(entry.get("clips", [])),
        trigger=entry.get("trigger", ""),
        hears=entry.get("hears", ""),
        kind=entry.get("kind", ""),
    )
