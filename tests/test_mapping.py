"""mapping.toml entries: required fields and their types fail with a MappingError naming the event."""

import unittest

from ggsounds import mapping

PLAIN = {"name": "HEADSHOT", "kind": "kill", "sound_key": "HEADSHOT SOUNDS", "clips": ["a"]}
STREAK = {"name": "TRIPLE KILL", "kind": "kill", "kills": 3, "clips": ["a"]}


def without(entry, field):
    return {k: v for k, v in entry.items() if k != field}


class KindTest(unittest.TestCase):
    def test_kind_is_read(self):
        self.assertEqual(mapping.parse(dict(PLAIN, kind="round")).kind, "round")

    def test_an_entry_without_kind_fails(self):
        with self.assertRaisesRegex(mapping.MappingError, "HEADSHOT.*kind"):
            mapping.parse(without(PLAIN, "kind"))

    def test_kind_must_be_kill_or_round(self):
        with self.assertRaisesRegex(mapping.MappingError, "HEADSHOT.*kill, round.*'bonus'"):
            mapping.parse(dict(PLAIN, kind="bonus"))


if __name__ == "__main__":
    unittest.main()
