"""mapping.toml: which clips play on which AQS event, in round order.

Two kinds of entry, both `[[event]]`:
- a plain event names its `sound_key` (e.g. "HEADSHOT SOUNDS") and its `message_keys`
  (the HUD message lines, e.g. ["HEADSHOT HUDMSG"]);
- a killstreak level gives `kills` (REQUIREDKILLS) instead; its sound and message go on the
  numbered `SOUND = n ...` lines, which the build numbers in order of kills.
"""

import dataclasses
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


def load(path):
    """Read mapping.toml into a list of Events, in file order."""
    with open(path, "rb") as f:
        return from_data(tomllib.load(f))


def loads(text):
    return from_data(tomllib.loads(text))


def from_data(data):
    return [parse(entry) for entry in data.get("event", [])]


def parse(entry):
    name = entry["name"]
    kind = entry.get("kind")
    if kind is None:
        raise MappingError(f"event {name!r}: missing required field kind")
    if kind not in KINDS:
        raise MappingError(f"event {name!r}: kind must be one of {', '.join(KINDS)}, "
                           f"got {kind!r}")
    kills = entry.get("kills")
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
        clips=tuple(entry.get("clips", [])),
        kind=kind,
        trigger=entry.get("trigger", ""),
        hears=entry.get("hears", ""),
        sound_key=sound_key,
        message_keys=message_keys,
        kills=kills,
        message=message,
    )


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
