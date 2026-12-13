import dataclasses
import difflib
import pathlib
import re
import unittest

from ggsounds import build, catalog, mapping

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = (ROOT / "template/AQS.ini").read_text(encoding="utf-8")


def events(toml):
    return mapping.loads(toml)


def paths(*clip_ids):
    return {cid: f"gg/{cid}_000000.wav" for cid in clip_ids}


def changed_lines(before, after):
    """The lines removed and added, in ndiff's "- "/"+ " form, grouped per changed block."""
    matcher = difflib.SequenceMatcher(a=before.splitlines(), b=after.splitlines(), autojunk=False)
    out = []
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op != "equal":
            out += ["- " + line for line in matcher.a[i1:i2]]
            out += ["+ " + line for line in matcher.b[j1:j2]]
    return out


HEADSHOT = """
[[event]]
name = "HEADSHOT"
kind = "kill"
sound_key = "HEADSHOT SOUNDS"
message_keys = ["HEADSHOT HUDMSG"]
clips = ["a"]
"""


class MessageTest(unittest.TestCase):
    def test_message_replaces_the_events_hud_message_line(self):
        ini = build.render_ini(TEMPLATE, events(HEADSHOT + 'message = "%s POPPED %s"\n'), paths("a"))
        self.assertEqual(changed_lines(TEMPLATE, ini), [
            "- HEADSHOT SOUNDS =       quake_sounds/headshot.wav , quake_sounds/headshot2.wav"
            " , quake_sounds/headshot3.wav , quake_sounds/headshot4.wav",
            "- HEADSHOT HUDMSG =       ",
            "+ HEADSHOT SOUNDS =       gg/a_000000.wav",
            "+ HEADSHOT HUDMSG =       %s POPPED %s",
        ])

    def test_without_message_the_template_text_is_kept(self):
        ini = build.render_ini(TEMPLATE, events(HEADSHOT), paths("a"))
        self.assertEqual(len(changed_lines(TEMPLATE, ini)), 2)
        self.assertIn("\nHEADSHOT HUDMSG =       \n", ini)

    def test_an_event_with_two_message_lines_takes_a_table_and_keeps_lines_left_out(self):
        revenge = """
[[event]]
name = "REVENGE"
kind = "kill"
sound_key = "REVENGE SOUNDS"
message_keys = ["REVENGE KILLER MESSAGE", "REVENGE VICTIM MESSAGE"]
clips = ["a", "b"]
message = { "REVENGE VICTIM MESSAGE" = "%s GOT YOU BACK" }
"""
        ini = build.render_ini(TEMPLATE, events(revenge), paths("a", "b"))
        self.assertEqual(changed_lines(TEMPLATE, ini), [
            "- REVENGE SOUNDS =            quake_sounds/payback.wav , quake_sounds/vengeance.wav"
            " , quake_sounds/retribution.wav",
            "+ REVENGE SOUNDS =            gg/a_000000.wav , gg/b_000000.wav",
            "- REVENGE VICTIM MESSAGE =    %s HAS JUST PAID YOU BACK!",
            "+ REVENGE VICTIM MESSAGE =    %s GOT YOU BACK",
        ])

    def test_a_plain_string_message_needs_exactly_one_message_key(self):
        bad = HEADSHOT.replace('["HEADSHOT HUDMSG"]', '["A", "B"]') + 'message = "x"\n'
        with self.assertRaisesRegex(mapping.MappingError, "HEADSHOT"):
            events(bad)

    def test_an_entry_is_either_a_plain_event_or_a_killstreak_level(self):
        with self.assertRaisesRegex(mapping.MappingError, "sound_key or kills"):
            events(HEADSHOT + "kills = 3\n")


class SoundsTest(unittest.TestCase):
    def test_an_empty_clip_list_gives_an_empty_value(self):
        ini = build.render_ini(TEMPLATE, events(HEADSHOT.replace('["a"]', "[]")), {})
        self.assertIn("\nHEADSHOT SOUNDS =       \n", ini)


class StreakTest(unittest.TestCase):
    def test_streak_entries_replace_the_whole_numbered_block(self):
        streaks = """
[[event]]
name = "TRIPLE KILL"
kind = "kill"
kills = 3
clips = ["a"]

[[event]]
name = "GODLIKE"
kind = "kill"
kills = 30
clips = ["b"]
message = "%s IS A GOD"
"""
        ini = build.render_ini(TEMPLATE, events(streaks), paths("a", "b"))
        numbered = [line for line in ini.splitlines() if line.startswith("SOUND = ")]
        self.assertEqual(numbered, [
            "SOUND = 1 REQUIREDKILLS 3 =     gg/a_000000.wav",
            "SOUND = 1 MESSAGE @             %s is on TRIPLE KILL!",
            "SOUND = 2 REQUIREDKILLS 30 =    gg/b_000000.wav",
            "SOUND = 2 MESSAGE @             %s IS A GOD",
        ])


class StockMappingTest(unittest.TestCase):
    """The repo's own mapping.toml, catalog.toml and template."""

    def setUp(self):
        self.events = mapping.load(ROOT / "mapping.toml")
        self.clips = catalog.load(ROOT / "catalog.toml")
        # Stock clips get their server path back; custom clips a gg/ path.
        self.paths = {cid: f"quake_sounds/{clip.file.name}" if clip.file.parts[0] == "stock"
                      else f"gg/{cid}_000000.wav" for cid, clip in self.clips.items()}

    def test_stock_entries_reproduce_the_server_ini_apart_from_sound_paths(self):
        # With an all-stock mapping the output is the template itself; entries that already
        # use custom clips or messages may change only their own lines.
        custom = [e for e in self.events
                  if e.message or any(self.clips[c].file.parts[0] != "stock" for c in e.clips)]
        owned = tuple(key for e in custom
                      for key in (("SOUND = ",) if e.is_streak else (e.sound_key, *e.message_keys)))
        diff = changed_lines(TEMPLATE, build.render_ini(TEMPLATE, self.events, self.paths))
        self.assertEqual([line for line in diff if not line[2:].startswith(owned)], [])

    def test_every_sound_and_message_key_in_the_template_is_mapped(self):
        keys = re.findall(r"^([A-Z][A-Z ]*?(?:SOUNDS|HUDMSG[A-Z ]*|MESSAGE))[ \t]*=",
                          TEMPLATE, re.MULTILINE)
        mapped = {e.sound_key for e in self.events} | {k for e in self.events for k in e.message_keys}
        self.assertEqual(len(keys), 12 + 15)  # SOUNDS keys + on-screen message keys
        self.assertEqual(sorted({k.rstrip() for k in keys} - mapped), [])
        template_kills = [int(k) for k in re.findall(r"^SOUND = \d+ REQUIREDKILLS (\d+)", TEMPLATE,
                                                     re.MULTILINE)]
        self.assertEqual([e.kills for e in self.events if e.is_streak], template_kills)

    def test_every_entry_says_when_it_plays_who_hears_it_and_its_kind(self):
        for e in self.events:
            with self.subTest(e.name):
                self.assertTrue(e.trigger)
                self.assertTrue(e.hears)
                self.assertIn(e.kind, mapping.KINDS)
                if e.is_streak:
                    self.assertLessEqual(len(e.clips), 1)  # [] = a silent level
                else:
                    self.assertTrue(e.clips)

    def test_changing_one_entry_changes_only_its_lines(self):
        paths = dict(self.paths, x="gg/x_000000.wav")
        before = build.render_ini(TEMPLATE, self.events, paths)
        for i, e in enumerate(self.events):
            with self.subTest(e.name):
                message = "NEW TEXT" if e.is_streak else {k: "NEW TEXT" for k in e.message_keys}
                changed = dataclasses.replace(e, clips=("x",), message=message)
                ini = build.render_ini(TEMPLATE, self.events[:i] + [changed] + self.events[i + 1:],
                                       paths)
                expected_lines = 1 + (1 if e.is_streak else len(e.message_keys))
                diff = changed_lines(before, ini)
                self.assertEqual(len(diff), 2 * expected_lines, diff)
                self.assertTrue(all("NEW TEXT" in line or "gg/x_000000.wav" in line
                                    for line in diff if line.startswith("+")), diff)


if __name__ == "__main__":
    unittest.main()
