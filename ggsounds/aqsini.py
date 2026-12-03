"""Rewrite values in an AQS.ini text while leaving every other byte alone.

AQS.ini lines look like `KEY =<padding>VALUE`. Keys may contain spaces (and, for killstreak
levels, `=`: `SOUND = 1 REQUIREDKILLS 3 =`). Lines starting with `#`, `;` or `/` are comments.
"""

import re

SEPARATOR = " , "


class TemplateError(ValueError):
    """The template lacks a line the mapping needs, or has it more than once."""


def sound_list(paths):
    """Format sound paths (relative to sound/) as one AQS value; AQS picks one at random."""
    return SEPARATOR.join(paths)


_LEVEL = re.compile(r"^SOUND = (\d+) REQUIREDKILLS (\d+)[ \t]*=[ \t]*([^\n]*)\n?", re.MULTILINE)
_MESSAGE = re.compile(r"^SOUND = (\d+) MESSAGE @[ \t]*([^\n]*)\n?", re.MULTILINE)


def set_streaks(text, levels):
    """Return `text` with its killstreak block regenerated from `levels`.

    `levels` is a list of (required kills, sound value, message or None). Levels are numbered
    1..n in order of kills. A level whose kills already appear in the template keeps that
    template level's lines (message, commented alternatives) with only its number, sound and
    (if given) message changed; a new level gets two fresh lines and, with no message, an
    empty one. Raises ValueError if two levels have the same kills.
    """
    levels = sorted(levels, key=lambda level: level[0])
    kills = [k for k, _, _ in levels]
    duplicates = sorted({k for k in kills if kills.count(k) > 1})
    if duplicates:
        raise ValueError(f"more than one killstreak level for REQUIREDKILLS {duplicates}")
    starts = list(_LEVEL.finditer(text))
    if not starts:
        raise TemplateError("AQS.ini template has no killstreak level lines")
    # Each template level is a chunk: from its REQUIREDKILLS line to the next level's, or, for
    # the last, to the first blank line after it. Trailing blank lines are not part of a chunk.
    chunks = {}
    for i, m in enumerate(starts):
        if i + 1 < len(starts):
            end = starts[i + 1].start()
        else:
            blank = text.find("\n\n", m.start())
            end = len(text) if blank < 0 else blank + 1
        chunk = text[m.start():end]
        while chunk.endswith("\n\n"):
            chunk = chunk[:-1]
        chunks[int(m.group(2))] = chunk
    block_start, block_end = starts[0].start(), starts[-1].start() + len(chunk)
    column = starts[0].start(3) - starts[0].start()

    out = []
    for number, (k, sound, message) in enumerate(levels, 1):
        chunk = chunks.get(k)
        if chunk is None:
            chunk = f"SOUND = {number} REQUIREDKILLS {k} =\nSOUND = {number} MESSAGE @\n"
            message = message or ""
        chunk = _LEVEL.sub(lambda m: _line(f"SOUND = {number} REQUIREDKILLS {k} =",
                                           m, 3, column, sound), chunk, count=1)
        chunk = _MESSAGE.sub(lambda m: _line(f"SOUND = {number} MESSAGE @", m, 2, column,
                                             m.group(2) if message is None else message),
                             chunk, count=1)
        out.append(chunk)
    return text[:block_start] + "\n".join(out) + text[block_end:]


def _line(key, m, value_group, default_column, value):
    """`key` padded so the value starts where it did in the matched line, then `value`."""
    old_column = m.start(value_group) - m.start()
    column = old_column if m.group(value_group) else max(old_column, default_column)
    return key + " " * max(1, column - len(key)) + value + "\n"


def set_value(text, key, value):
    """Return `text` with the value of the uncommented line `key = ...` replaced by `value`.

    The key, the `=` and the padding after it are kept, as is the line ending.
    Raises TemplateError if the key is missing or appears more than once.
    """
    pattern = re.compile(
        r"^(" + re.escape(key) + r"[ \t]*=[ \t]*)([^\r\n]*)(\r?\n|$)", re.MULTILINE
    )
    matches = pattern.findall(text)
    if not matches:
        raise TemplateError(f"AQS.ini template has no line for key {key!r}")
    if len(matches) > 1:
        raise TemplateError(f"AQS.ini template has {len(matches)} lines for key {key!r}")
    return pattern.sub(lambda m: m.group(1) + value + m.group(3), text, count=1)
