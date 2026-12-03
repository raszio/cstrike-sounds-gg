"""Rewrite values in an AQS.ini text while leaving every other byte alone.

AQS.ini lines look like `KEY =<padding>VALUE`. Keys may contain spaces (and, for killstreak
levels, `=`: `SOUND = 1 REQUIREDKILLS 3 =`). Lines starting with `#`, `;` or `/` are comments.
"""

import re

SEPARATOR = " , "


def sound_list(paths):
    """Format sound paths (relative to sound/) as one AQS value; AQS picks one at random."""
    return SEPARATOR.join(paths)


def set_value(text, key, value):
    """Return `text` with the value of the uncommented line `key = ...` replaced by `value`.

    The key, the `=` and the padding after it are kept, as is the line ending.
    Raises KeyError if the key is missing and ValueError if it appears more than once.
    """
    pattern = re.compile(
        r"^(" + re.escape(key) + r"[ \t]*=[ \t]*)([^\r\n]*)(\r?\n|$)", re.MULTILINE
    )
    matches = pattern.findall(text)
    if not matches:
        raise KeyError(f"AQS.ini template has no line for key {key!r}")
    if len(matches) > 1:
        raise ValueError(f"AQS.ini template has {len(matches)} lines for key {key!r}")
    return pattern.sub(lambda m: m.group(1) + value + m.group(3), text, count=1)
