import os
import subprocess
import sys
import tempfile
import unittest

from ggsounds import build
from tests.test_build import ROOT, make_project


class CheckTest(unittest.TestCase):
    """build.check(project) lists every way the committed dist/ differs from a fresh build."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = make_project(self.tmp.name)
        build.build(self.project)
        self.dist = self.project.dist
        self.wav = sorted((self.dist / "sound/gg").iterdir())[0]

    def tearDown(self):
        self.tmp.cleanup()

    def test_fresh_build_has_no_problems(self):
        self.assertEqual(build.check(self.project), [])

    def test_changed_file_is_stale(self):
        ini = self.dist / build.INI_PATH
        ini.write_bytes(ini.read_bytes() + b"\n")
        self.assertEqual(build.check(self.project), [f"stale: dist/{build.INI_PATH}"])

    def test_deleted_file_is_missing(self):
        self.wav.unlink()
        self.assertEqual(build.check(self.project),
                         [f"missing: dist/sound/gg/{self.wav.name}"])

    def test_files_the_build_would_not_produce_are_leftovers(self):
        (self.dist / "sound/gg/old_abcdef.wav").write_bytes(b"x")
        (self.dist / "README").write_text("x")
        self.assertEqual(build.check(self.project),
                         ["leftover: dist/README", "leftover: dist/sound/gg/old_abcdef.wav"])

    def test_mapping_change_without_rebuild_is_reported(self):
        self.project.mapping.write_text(self.project.mapping.read_text().replace(
            '"aqs_headshot", ', ""))
        [dropped] = (self.dist / "sound/gg").glob("aqs_headshot_*.wav")
        self.assertEqual(build.check(self.project),
                         [f"stale: dist/{build.INI_PATH}",
                          f"leftover: dist/sound/gg/{dropped.name}"])


class CheckCliTest(unittest.TestCase):
    def run_check(self, root):
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        return subprocess.run([sys.executable, "-m", "ggsounds", "check", "--root", str(root)],
                              capture_output=True, text=True, env=env)

    def test_exits_zero_after_a_fresh_build_and_nonzero_on_a_leftover(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            build.build(project)
            self.assertEqual(self.run_check(tmp).returncode, 0)
            (project.dist / "sound/gg/old_abcdef.wav").write_bytes(b"x")
            result = self.run_check(tmp)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("leftover: dist/sound/gg/old_abcdef.wav", result.stderr)
        self.assertIn("make build", result.stderr)

    def test_a_mapping_error_exits_nonzero_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            project.mapping.write_text(project.mapping.read_text().replace(
                '"aqs_headshot",', '"nope",'))
            for command in ("build", "check"):
                with self.subTest(command):
                    env = dict(os.environ, PYTHONPATH=str(ROOT))
                    result = subprocess.run(
                        [sys.executable, "-m", "ggsounds", command, "--root", tmp],
                        capture_output=True, text=True, env=env)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("unknown clip ID 'nope'", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
