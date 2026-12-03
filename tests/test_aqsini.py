import unittest

from ggsounds import aqsini

TEMPLATE = (
    "# HEADSHOT.\n"
    "HEADSHOT EVENT =        1\n"
    "HEADSHOT SOUNDS =       quake_sounds/headshot.wav , quake_sounds/headshot2.wav\n"
    "HEADSHOT HUDMSG =       \n"
    "\n"
    "SUICIDE SOUNDS =    quake_sounds/yourefunny.wav\n"
)


class SetValueTest(unittest.TestCase):
    def test_replaces_only_the_value_of_the_named_key_keeping_its_padding(self):
        out = aqsini.set_value(TEMPLATE, "HEADSHOT SOUNDS", "gg/a_123456.wav , gg/b_abcdef.wav")
        self.assertEqual(
            out,
            "# HEADSHOT.\n"
            "HEADSHOT EVENT =        1\n"
            "HEADSHOT SOUNDS =       gg/a_123456.wav , gg/b_abcdef.wav\n"
            "HEADSHOT HUDMSG =       \n"
            "\n"
            "SUICIDE SOUNDS =    quake_sounds/yourefunny.wav\n",
        )

    def test_empty_value_keeps_the_key(self):
        out = aqsini.set_value(TEMPLATE, "SUICIDE SOUNDS", "")
        self.assertTrue(out.endswith("SUICIDE SOUNDS =    \n"))

    def test_preserves_crlf_line_endings(self):
        crlf = TEMPLATE.replace("\n", "\r\n")
        out = aqsini.set_value(crlf, "SUICIDE SOUNDS", "gg/x_000000.wav")
        self.assertTrue(out.endswith("SUICIDE SOUNDS =    gg/x_000000.wav\r\n"))

    def test_does_not_touch_commented_lines(self):
        text = "#HEADSHOT SOUNDS = old\nHEADSHOT SOUNDS = old\n"
        out = aqsini.set_value(text, "HEADSHOT SOUNDS", "new")
        self.assertEqual(out, "#HEADSHOT SOUNDS = old\nHEADSHOT SOUNDS = new\n")

    def test_unknown_key_is_an_error(self):
        with self.assertRaisesRegex(KeyError, "NOPE SOUNDS"):
            aqsini.set_value(TEMPLATE, "NOPE SOUNDS", "x")

    def test_key_present_twice_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "HEADSHOT SOUNDS"):
            aqsini.set_value(TEMPLATE + "HEADSHOT SOUNDS = again\n", "HEADSHOT SOUNDS", "x")


class SoundListTest(unittest.TestCase):
    def test_joins_paths_the_way_the_template_does(self):
        self.assertEqual(aqsini.sound_list(["gg/a.wav", "gg/b.wav"]), "gg/a.wav , gg/b.wav")

    def test_no_paths_gives_empty_value(self):
        self.assertEqual(aqsini.sound_list([]), "")


if __name__ == "__main__":
    unittest.main()
