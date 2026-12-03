import shutil
import tempfile
import unittest

from ggsounds import build
from tests.test_build import CATALOG, ROOT, make_project


def event(name, sound_key, clips, extra="", kind="kill"):
    ids = ", ".join(f'"{c}"' for c in clips)
    return (f'\n[[event]]\nname = "{name}"\nkind = "{kind}"\nsound_key = "{sound_key}"\n'
            f'clips = [{ids}]\n{extra}')


def streak(name, kills, clips):
    ids = ", ".join(f'"{c}"' for c in clips)
    return f'\n[[event]]\nname = "{name}"\nkind = "kill"\nkills = {kills}\nclips = [{ids}]\n'


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def project(self, mapping, catalog=CATALOG):
        return make_project(tempfile.mkdtemp(dir=self.tmp.name), catalog=catalog, mapping=mapping)

    def test_unknown_clip_id_fails_naming_the_event_and_the_id(self):
        project = self.project(event("HEADSHOT", "HEADSHOT SOUNDS", ["aqs_headshot", "no_such_clip"]))
        with self.assertRaises(build.BuildError) as cm:
            build.render(project)
        self.assertIn("HEADSHOT", str(cm.exception))
        self.assertIn("no_such_clip", str(cm.exception))
        self.assertFalse(project.dist.exists())

    def test_more_than_one_clip_on_a_killstreak_level_fails(self):
        project = self.project(streak("MULTI KILL", 3, ["aqs_headshot", "aqs_headshot2"]))
        with self.assertRaises(build.BuildError) as cm:
            build.render(project)
        self.assertIn("MULTI KILL", str(cm.exception))
        self.assertIn("one clip", str(cm.exception))

    def test_one_clip_on_a_killstreak_level_builds(self):
        project = self.project(streak("MULTI KILL", 3, ["aqs_headshot"]))
        build.render(project)

    def test_two_killstreak_levels_with_the_same_kills_fail(self):
        project = self.project(streak("A", 3, ["aqs_headshot"]) + streak("B", 3, ["aqs_headshot2"]))
        with self.assertRaisesRegex(build.BuildError, "kills = 3"):
            build.render(project)

    def test_a_malformed_mapping_entry_fails_the_build_cleanly(self):
        project = self.project(event("HEADSHOT", "HEADSHOT SOUNDS", ["aqs_headshot"], "kills = 3\n"))
        with self.assertRaisesRegex(build.BuildError, "HEADSHOT"):
            build.render(project)

    def long_id_project(self, length):
        cid = "x" * length
        catalog = CATALOG + f'[clip.{cid}]\nfile = "stock/aqs/headshot.wav"\n'
        return cid, self.project(event("HEADSHOT", "HEADSHOT SOUNDS", [cid]), catalog=catalog)

    def test_sound_path_over_64_characters_fails(self):
        # gg/<50 x>_abcdef.wav is 64 characters; one more is too long
        cid, project = self.long_id_project(51)
        with self.assertRaises(build.BuildError) as cm:
            build.render(project)
        self.assertIn(cid, str(cm.exception))
        self.assertIn("64", str(cm.exception))

    def test_sound_path_of_exactly_64_characters_builds(self):
        cid, project = self.long_id_project(50)
        files = build.render(project)
        [path] = [rel for rel in files if cid in rel]
        self.assertEqual(len(path.removeprefix("sound/")), 64)


# Stock clips by length: holyshit 3.85 s (too long for a kill, fine for a round event),
# laughs2 7.75 s (too long for anything).
LONG_CATALOG = CATALOG + "".join(
    f'[clip.aqs_{stem}]\nfile = "stock/aqs/{stem}.wav"\n\n' for stem in ("holyshit", "laughs2"))


class DurationWarningTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def warnings_for(self, mapping):
        project = make_project(tempfile.mkdtemp(dir=self.tmp.name),
                               catalog=LONG_CATALOG, mapping=mapping)
        for stem in ("holyshit", "laughs2"):
            shutil.copy(ROOT / f"stock/aqs/{stem}.wav", project.root / "stock/aqs")
        warnings = []
        build.render(project, warn=warnings.append)
        return warnings

    def test_clip_over_2_5_seconds_on_a_kill_event_warns_with_event_clip_and_duration(self):
        [warning] = self.warnings_for(event("HEADSHOT", "HEADSHOT SOUNDS",
                                            ["aqs_headshot", "aqs_holyshit"]))
        self.assertIn("HEADSHOT", warning)
        self.assertIn("aqs_holyshit", warning)
        self.assertIn("3.85 s", warning)

    def test_a_round_event_allows_up_to_6_seconds(self):
        self.assertEqual(self.warnings_for(event("ROUND START", "ROUNDSTART SOUNDS",
                                                 ["aqs_holyshit"], kind="round")), [])

    def test_clip_over_6_seconds_on_a_round_event_warns(self):
        [warning] = self.warnings_for(event("ROUND START", "ROUNDSTART SOUNDS",
                                            ["aqs_holyshit", "aqs_laughs2"], kind="round"))
        self.assertIn("aqs_laughs2", warning)
        self.assertIn("7.75 s", warning)

    def test_the_mappings_kind_alone_decides_the_limit(self):
        self.assertEqual(self.warnings_for(event("CUSTOM", "KNIFE SOUNDS", ["aqs_holyshit"],
                                                 kind="round")), [])
        [warning] = self.warnings_for(event("ROUND START", "ROUNDSTART SOUNDS", ["aqs_holyshit"],
                                            kind="kill"))
        self.assertIn("aqs_holyshit", warning)

    def test_an_unknown_kind_fails_the_build(self):
        with self.assertRaises(build.BuildError):
            self.warnings_for(event("HEADSHOT", "HEADSHOT SOUNDS", ["aqs_headshot"],
                                    kind="bonus"))

    def test_the_repo_mapping_marks_exactly_the_round_events_as_round(self):
        from ggsounds import mapping
        events = mapping.load(ROOT / "mapping.toml")
        self.assertEqual(sorted(e.sound_key for e in events if e.kind == "round"),
                         ["FLAWLESS SOUNDS", "HATTRICK SOUNDS", "ROUNDSTART SOUNDS",
                          "TLMSTANDING SOUNDS"])


if __name__ == "__main__":
    unittest.main()
