"""`listen` with the player injected, so no test plays audio aloud."""

import pathlib
import tempfile
import unittest

from ggsounds import listen, project


class FakeSystem:
    def __init__(self, installed):
        self.installed = installed
        self.ran = []

    def which(self, name):
        return f"/usr/bin/{name}" if name in self.installed else None

    def run(self, cmd, **kwargs):
        self.ran.append(cmd)


class PlayTest(unittest.TestCase):
    def play(self, installed, path="clips/faaah.flac"):
        system = FakeSystem(installed)
        listen.play(pathlib.Path(path), which=system.which, run=system.run)
        return system.ran

    def test_ffplay_is_preferred_and_runs_without_a_window_and_exits_at_the_end(self):
        [cmd] = self.play({"ffplay", "mpv", "paplay"})
        self.assertEqual(cmd[0], "/usr/bin/ffplay")
        self.assertIn("-nodisp", cmd)
        self.assertIn("-autoexit", cmd)
        self.assertEqual(cmd[-1], "clips/faaah.flac")

    def test_falls_back_to_another_installed_player(self):
        for player in ["mpv", "paplay"]:
            with self.subTest(player=player):
                [cmd] = self.play({player})
                self.assertEqual(cmd[0], f"/usr/bin/{player}")
                self.assertEqual(cmd[-1], "clips/faaah.flac")

    def test_aplay_plays_wavs_only(self):
        [cmd] = self.play({"aplay"}, path="dist/sound/gg/faaah_abc123.wav")
        self.assertEqual(cmd[0], "/usr/bin/aplay")
        with self.assertRaises(listen.NoPlayer):
            self.play({"aplay"}, path="clips/faaah.flac")

    def test_no_player_gives_a_clear_error_naming_what_to_install(self):
        with self.assertRaises(listen.NoPlayer) as ctx:
            self.play(set())
        self.assertIn("ffplay", str(ctx.exception))


class FindTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        (root / "catalog.toml").write_text(
            '[clip.faaah]\nfile = "clips/faaah.flac"\n\n'
            '[clip.faaah_2]\nfile = "clips/faaah_2.flac"\n')
        (root / "clips").mkdir()
        (root / "clips/faaah.flac").write_bytes(b"flac")
        (root / "dist/sound/gg").mkdir(parents=True)
        (root / "dist/sound/gg/faaah_0a1b2c.wav").write_bytes(b"wav")
        (root / "dist/sound/gg/faaah_2_ffffff.wav").write_bytes(b"wav")
        self.project = project.Project(root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_clip_file_from_the_catalog_by_default(self):
        self.assertEqual(listen.find(self.project, "faaah"),
                         self.project.root / "clips/faaah.flac")

    def test_the_built_wav_when_asked(self):
        self.assertEqual(listen.find(self.project, "faaah", built=True),
                         self.project.root / "dist/sound/gg/faaah_0a1b2c.wav")

    def test_unknown_id_missing_file_or_unbuilt_clip_is_an_error(self):
        with self.assertRaises(listen.ListenError):
            listen.find(self.project, "nope")
        with self.assertRaises(listen.ListenError):
            listen.find(self.project, "faaah_2")
        (self.project.root / "dist/sound/gg/faaah_0a1b2c.wav").unlink()
        with self.assertRaises(listen.ListenError):
            listen.find(self.project, "faaah", built=True)


if __name__ == "__main__":
    unittest.main()
