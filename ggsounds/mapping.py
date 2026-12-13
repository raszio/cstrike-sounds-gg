"""mapping.toml: which clips play on which AQS event, in round order.

Two kinds of entry, both `[[event]]`:
- a plain event names its `sound_key` (e.g. "HEADSHOT SOUNDS") and its `message_keys`
  (the HUD message lines, e.g. ["HEADSHOT HUDMSG"]);
- a killstreak level gives `kills` (REQUIREDKILLS) instead; its sound and message go on the
  numbered `SOUND = n ...` lines, which the build numbers in order of kills.
"""

import dataclasses
import json
import pathlib
import re
import tomllib

KINDS = ("kill", "round")


class MappingError(ValueError):
    pass


@dataclasses.dataclass(frozen=True)
class Event:
    name: str
    clips: tuple[str, ...]  # clip IDs; AQS picks one at random
    kind: str  # one of KINDS; decides the clip-length warning
    trigger: str = ""
    hears: str = ""
    sound_key: str | None = None  # plain event: the AQS.ini key that gets the sound paths
    message_keys: tuple[str, ...] = ()  # plain event: its HUD message keys
    kills: int | None = None  # killstreak level: REQUIREDKILLS
    # Replacement on-screen text. Plain event: {message key: text}. Killstreak level: the text,
    # or None. Keys left out keep the template's text.
    message: dict | str | None = None

    @property
    def is_streak(self):
        return self.kills is not None


REQUIRED = ("name", "kind", "clips")


def load(path):
    """Read mapping.toml into a list of Events, in file order. Raises MappingError."""
    with open(path, "rb") as f:
        try:
            data = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise MappingError(f"{pathlib.Path(path).name}: {e}") from e
    return from_data(data)


def loads(text):
    try:
        return from_data(tomllib.loads(text))
    except tomllib.TOMLDecodeError as e:
        raise MappingError(f"mapping.toml: {e}") from e


def from_data(data):
    return [parse(entry, number) for number, entry in enumerate(data.get("event", []), 1)]


def parse(entry, number=None):
    """One [[event]] table (the `number`th in the file, for error messages) as an Event."""
    for field in REQUIRED:
        if field not in entry:
            label = f"event {entry['name']!r}" if "name" in entry else (
                f"[[event]] number {number}" if number else "an [[event]]")
            raise MappingError(f"{label}: missing required field {field}")
    name = entry["name"]
    kind = entry["kind"]
    if kind not in KINDS:
        raise MappingError(f"event {name!r}: kind must be one of {', '.join(KINDS)}, "
                           f"got {kind!r}")
    clips = entry["clips"]
    if not isinstance(clips, list) or not all(isinstance(c, str) for c in clips):
        raise MappingError(f"event {name!r}: clips must be a list of clip IDs, got {clips!r}")
    kills = entry.get("kills")
    if kills is not None and (isinstance(kills, bool) or not isinstance(kills, int)
                              or kills < 1):
        raise MappingError(f"event {name!r}: kills must be a whole number of at least 1, "
                           f"got {kills!r}")
    sound_key = entry.get("sound_key")
    if (kills is None) == (sound_key is None):
        raise MappingError(f"event {name!r}: give exactly one of sound_key or kills")
    message_keys = tuple(entry.get("message_keys", ()))
    message = entry.get("message")
    if kills is None and message is not None:
        message = _message_table(name, message, message_keys)
    elif kills is not None and message is not None and not isinstance(message, str):
        raise MappingError(f"event {name!r}: a killstreak level's message must be a string")
    return Event(
        name=name,
        clips=tuple(clips),
        kind=kind,
        trigger=entry.get("trigger", ""),
        hears=entry.get("hears", ""),
        sound_key=sound_key,
        message_keys=message_keys,
        kills=kills,
        message=message,
    )


_EVENT_HEADER = re.compile(r"^\[\[event\]\][ \t]*(#.*)?$", re.M)
_NAME_LINE = re.compile(r'^name\s*=\s*("(?:[^"\\]|\\.)*")', re.M)
_CLIPS_LINE = re.compile(r"^clips\s*=\s*\[[^\]\n]*\]", re.M)


def set_clips(text, event_name, clips):
    """Return mapping.toml `text` with `event_name`'s one-line `clips = [...]` set to `clips`.

    Text only, like catalog.upsert: every other line and comment (even one after the list on
    the same line) stays as it was. Raises MappingError if the event or its line is not found.
    """
    headers = list(_EVENT_HEADER.finditer(text))
    for i, header in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        block = text[header.end():end]
        name = _NAME_LINE.search(block)
        if name is None or json.loads(name.group(1)) != event_name:
            continue
        line = _CLIPS_LINE.search(block)
        if line is None:
            raise MappingError(f"event {event_name!r}: no one-line `clips = [...]` to edit")
        value = "clips = [" + ", ".join(json.dumps(c) for c in clips) + "]"
        start = header.end() + line.start()
        return text[:start] + value + text[header.end() + line.end():]
    raise MappingError(f"no event named {event_name!r} in mapping.toml")


def _message_table(name, message, message_keys):
    if isinstance(message, str):
        if len(message_keys) != 1:
            raise MappingError(f"event {name!r} has {len(message_keys)} message_keys; "
                               "give message as a table {{\"<key>\" = \"text\"}}")
        return {message_keys[0]: message}
    unknown = set(message) - set(message_keys)
    if unknown:
        raise MappingError(f"event {name!r}: message for {sorted(unknown)} not in message_keys")
    return dict(message)
