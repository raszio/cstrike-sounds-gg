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
        with self.assertRaisesRegex(aqsini.TemplateError, "NOPE SOUNDS"):
            aqsini.set_value(TEMPLATE, "NOPE SOUNDS", "x")

    def test_key_present_twice_is_an_error(self):
        with self.assertRaisesRegex(aqsini.TemplateError, "HEADSHOT SOUNDS"):
            aqsini.set_value(TEMPLATE + "HEADSHOT SOUNDS = again\n", "HEADSHOT SOUNDS", "x")


STREAKS = (
    "; SOUND = {soundnumber} REQUIREDKILLS {kills} =   {sound}\n"
    "\n"
    "SOUND = 1 REQUIREDKILLS 3 =     quake_sounds/triplekill.wav\n"
    "SOUND = 1 MESSAGE @             %s is on TRIPLE KILL!\n"
    "\n"
    "#                               quake_sounds/quadrakill.wav\n"
    "\n"
    "SOUND = 2 REQUIREDKILLS 5 =     quake_sounds/multikill.wav\n"
    "SOUND = 2 MESSAGE @             %s is on MULTI KILL!\n"
    "\n"
    "SOUND = 3 REQUIREDKILLS 6 =     quake_sounds/rampage.wav\n"
    "SOUND = 3 MESSAGE @             %s is on RAMPAGE!\n"
    "#                               quake_sounds/rampage2.wav\n"
    "\n"
    "# IF YOU WANNA ADD ANOTHER K. STREAK SOUND\n"
)


class SetStreaksTest(unittest.TestCase):
    def test_same_levels_change_only_sound_and_given_message(self):
        out = aqsini.set_streaks(STREAKS, [(3, "gg/a.wav", None), (5, "gg/b.wav", "%s x5"),
                                           (6, "gg/c.wav", None)])
        self.assertEqual(out, STREAKS
                         .replace("quake_sounds/triplekill.wav", "gg/a.wav")
                         .replace("quake_sounds/multikill.wav", "gg/b.wav")
                         .replace("%s is on MULTI KILL!", "%s x5")
                         .replace("quake_sounds/rampage.wav", "gg/c.wav"))

    def test_levels_are_numbered_without_gaps_in_order_of_kills(self):
        out = aqsini.set_streaks(STREAKS, [(6, "gg/c.wav", None), (3, "gg/a.wav", None)])
        self.assertEqual(out, (
            "; SOUND = {soundnumber} REQUIREDKILLS {kills} =   {sound}\n"
            "\n"
            "SOUND = 1 REQUIREDKILLS 3 =     gg/a.wav\n"
            "SOUND = 1 MESSAGE @             %s is on TRIPLE KILL!\n"
            "\n"
            "#                               quake_sounds/quadrakill.wav\n"
            "\n"
            "SOUND = 2 REQUIREDKILLS 6 =     gg/c.wav\n"
            "SOUND = 2 MESSAGE @             %s is on RAMPAGE!\n"
            "#                               quake_sounds/rampage2.wav\n"
            "\n"
            "# IF YOU WANNA ADD ANOTHER K. STREAK SOUND\n"
        ))

    def test_a_new_level_is_inserted_in_order_with_its_message(self):
        out = aqsini.set_streaks(STREAKS, [(3, "gg/a.wav", None), (4, "gg/q.wav", "%s QUAD"),
                                           (5, "gg/b.wav", None), (6, "gg/c.wav", None)])
        self.assertIn(
            "SOUND = 1 MESSAGE @             %s is on TRIPLE KILL!\n"
            "\n"
            "#                               quake_sounds/quadrakill.wav\n"
            "\n"
            "SOUND = 2 REQUIREDKILLS 4 =     gg/q.wav\n"
            "SOUND = 2 MESSAGE @             %s QUAD\n"
            "\n"
            "SOUND = 3 REQUIREDKILLS 5 =     gg/b.wav\n"
            "SOUND = 3 MESSAGE @             %s is on MULTI KILL!\n"
            "\n"
            "SOUND = 4 REQUIREDKILLS 6 =     gg/c.wav\n", out)

    def test_renumbering_keeps_the_value_column(self):
        text = "SOUND = 9 REQUIREDKILLS 12 =    a.wav\nSOUND = 9 MESSAGE @             m\n"
        out = aqsini.set_streaks(text, [(12, "b.wav", None), (13, "c.wav", "n"),
                                        (2, "z.wav", "y"), (3, "y.wav", "y"), (4, "x.wav", "x"),
                                        (5, "w.wav", "w"), (6, "v.wav", "v"), (7, "u.wav", "u"),
                                        (8, "t.wav", "t"), (9, "s.wav", "s")])
        self.assertIn("SOUND = 10 REQUIREDKILLS 13 =   c.wav\nSOUND = 10 MESSAGE @            n\n",
                      out)

    def test_two_levels_with_the_same_kills_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "3"):
            aqsini.set_streaks(STREAKS, [(3, "a", None), (3, "b", None)])


class SoundListTest(unittest.TestCase):
    def test_joins_paths_the_way_the_template_does(self):
        self.assertEqual(aqsini.sound_list(["gg/a.wav", "gg/b.wav"]), "gg/a.wav , gg/b.wav")

    def test_no_paths_gives_empty_value(self):
        self.assertEqual(aqsini.sound_list([]), "")


if __name__ == "__main__":
    unittest.main()
