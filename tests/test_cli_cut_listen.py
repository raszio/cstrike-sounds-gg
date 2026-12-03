"""The `cut` and `listen` commands as `make cut` / `make listen` run them."""

import contextlib
import io
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from ggsounds import __main__ as cli
from ggsounds import catalog
from tests.test_cut import make_source


class FakeTerminal(io.StringIO):
    def isatty(self):
        return True


def run(*argv, stdin=None):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
            mock.patch("sys.stdin", stdin or io.StringIO()):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CutCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.root = base / "repo"
        self.root.mkdir()
        (self.root / "catalog.toml").write_text("")
        self.src = make_source(base, "mp3")

    def tearDown(self):
        self.tmp.cleanup()

    def cut(self, *extra, stdin=None):
        return run("cut", "--root", str(self.root), "--src", str(self.src),
                   "--start", "0.5", "--end", "1.5", "--id", "tone", *extra, stdin=stdin)

    def test_cut_writes_the_clip_and_says_where(self):
        code, out, _ = self.cut()
        self.assertEqual(code, 0)
        self.assertIn("clips/tone.flac", out)
        self.assertEqual(catalog.load(self.root / "catalog.toml")["tone"].end, 1.5)

    def test_recut_without_a_terminal_fails_and_points_at_force(self):
        self.cut()
        code, _, err = self.cut()
        self.assertEqual(code, 1)
        self.assertIn("FORCE=1", err)
        self.assertEqual(self.cut("--force")[0], 0)

    def test_recut_at_a_terminal_asks_first(self):
        self.cut()
        code, out, _ = self.cut(stdin=FakeTerminal("n\n"))
        self.assertEqual(code, 1)
        self.assertIn("Overwrite?", out)
        self.assertEqual(self.cut(stdin=FakeTerminal("y\n"))[0], 0)

    def test_a_bad_id_is_an_error_not_a_traceback(self):
        code, _, err = run("cut", "--root", str(self.root), "--src", str(self.src),
                           "--start", "0", "--end", "1", "--id", "Bad-Id")
        self.assertEqual(code, 1)
        self.assertIn("snake_case", err)

    def test_a_source_needs_both_cut_points(self):
        code, _, err = run("cut", "--root", str(self.root), "--src", str(self.src),
                           "--id", "tone")
        self.assertEqual(code, 1)
        self.assertIn("START", err)
        self.assertFalse((self.root / "clips").exists())

    def test_without_a_source_an_exported_flac_is_registered(self):
        (self.root / "clips").mkdir()
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                        "sine=duration=1", str(self.root / "clips/export.flac")], check=True)
        code, _, _ = run("cut", "--root", str(self.root), "--id", "export")
        self.assertEqual(code, 0)
        self.assertIsNone(catalog.load(self.root / "catalog.toml")["export"].start)


class ListenCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / "catalog.toml").write_text('[clip.tone]\nfile = "clips/tone.flac"\n')
        (self.root / "clips").mkdir()
        (self.root / "clips/tone.flac").write_bytes(b"x")

    def tearDown(self):
        self.tmp.cleanup()

    def test_listen_hands_the_clip_to_a_player(self):
        with mock.patch("ggsounds.listen.shutil.which", lambda name: f"/bin/{name}"), \
                mock.patch("ggsounds.listen.subprocess.run") as player:
            code, _, _ = run("listen", "--root", str(self.root), "--id", "tone")
        self.assertEqual(code, 0)
        self.assertEqual(player.call_args.args[0][-1], str(self.root / "clips/tone.flac"))

    def test_listen_without_a_player_is_a_clear_error(self):
        with mock.patch("ggsounds.listen.shutil.which", lambda name: None), \
                mock.patch("ggsounds.listen.subprocess.run") as player:
            code, _, err = run("listen", "--root", str(self.root), "--id", "tone")
        self.assertEqual(code, 1)
        self.assertIn("error: no audio player", err)
        player.assert_not_called()


if __name__ == "__main__":
    unittest.main()
