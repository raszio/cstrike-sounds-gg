import difflib
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from ggsounds import build, project

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEADSHOT_CLIPS = ["aqs_headshot", "aqs_headshot2", "aqs_headshot3", "aqs_headshot4"]

CATALOG = "".join(
    f'[clip.{cid}]\nfile = "stock/aqs/{cid[4:]}.wav"\nsource = "upstream"\n\n'
    for cid in HEADSHOT_CLIPS
)
MAPPING = """
[[event]]
name = "HEADSHOT"
kind = "kill"
trigger = "a kill with a shot to the head"
hears = "only the killer"
sound_key = "HEADSHOT SOUNDS"
clips = ["aqs_headshot", "aqs_headshot2", "aqs_headshot3", "aqs_headshot4"]
"""


def make_project(tmp, catalog=CATALOG, mapping=MAPPING):
    """A minimal project in `tmp`: the real template and stock WAVs, a HEADSHOT-only mapping."""
    root = pathlib.Path(tmp)
    (root / "template").mkdir()
    shutil.copy(ROOT / "template/AQS.ini", root / "template/AQS.ini")
    (root / "stock/aqs").mkdir(parents=True)
    for cid in HEADSHOT_CLIPS:
        shutil.copy(ROOT / f"stock/aqs/{cid[4:]}.wav", root / "stock/aqs")
    (root / "catalog.toml").write_text(catalog)
    (root / "mapping.toml").write_text(mapping)
    return project.Project(root)


def tree(path):
    return {p.relative_to(path).as_posix(): p.read_bytes()
            for p in sorted(path.rglob("*")) if p.is_file()}


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = make_project(self.tmp.name)
        build.build(self.project)
        self.dist = self.project.dist
        self.wavs = sorted((self.dist / "sound/gg").iterdir())

    def tearDown(self):
        self.tmp.cleanup()

    def test_each_clip_becomes_a_wav_named_by_id_and_hash_of_its_audio(self):
        self.assertEqual(len(self.wavs), 4)
        for wav in self.wavs:
            m = re.fullmatch(r"(aqs_headshot\d?)_([0-9a-f]{6})\.wav", wav.name)
            self.assertIsNotNone(m, wav.name)
            self.assertEqual(m.group(2), hashlib.sha256(wav.read_bytes()).hexdigest()[:6])
        self.assertEqual(sorted(w.name.rsplit("_", 1)[0] for w in self.wavs), HEADSHOT_CLIPS)

    def test_ini_differs_from_template_only_in_the_headshot_sound_line(self):
        template = (self.project.template).read_text(encoding="utf-8").splitlines(keepends=True)
        ini = (self.dist / "addons/amxmodx/configs/AQS.ini").read_text(encoding="utf-8")
        changed = [line for line in difflib.ndiff(template, ini.splitlines(keepends=True))
                   if line[:2] in ("- ", "+ ")]
        self.assertEqual(len(changed), 2, changed)
        self.assertTrue(changed[0].startswith("- HEADSHOT SOUNDS =       quake_sounds/headshot.wav"))
        names = {w.name.rsplit("_", 1)[0]: w.name for w in self.wavs}
        expected = " , ".join(f"gg/{names[cid]}" for cid in HEADSHOT_CLIPS)
        self.assertEqual(changed[1], f"+ HEADSHOT SOUNDS =       {expected}\n")

    def test_building_again_gives_byte_identical_output(self):
        first = tree(self.dist)
        build.build(self.project)
        self.assertEqual(tree(self.dist), first)

    def test_leftover_wavs_from_an_earlier_build_are_removed(self):
        stale = self.dist / "sound/gg/old_abcdef.wav"
        stale.write_bytes(b"x")
        build.build(self.project)
        self.assertFalse(stale.exists())
        self.assertEqual(sorted((self.dist / "sound/gg").iterdir()), self.wavs)

    def test_a_clip_used_by_two_events_is_rendered_once(self):
        project = make_project(tempfile.mkdtemp(dir=self.tmp.name),
                               mapping=MAPPING + MAPPING.replace("HEADSHOT SOUNDS", "KNIFE SOUNDS"))
        build.build(project)
        self.assertEqual(len(list((project.dist / "sound/gg").iterdir())), 4)


class RenderClipCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clip = pathlib.Path(self.tmp.name) / "clip.wav"
        shutil.copy(ROOT / "stock/aqs/headshot.wav", self.clip)
        self.calls = []
        real = build.audio.render
        self.addCleanup(setattr, build.audio, "render", real)
        build.audio.render = lambda path, gain_db: self.calls.append(gain_db) or real(path, gain_db)

    def tearDown(self):
        self.tmp.cleanup()

    def test_unchanged_file_renders_once(self):
        first = build.render_clip(self.clip, 0.0)
        self.assertEqual(build.render_clip(self.clip, 0.0), first)
        self.assertEqual(self.calls, [0.0])

    def test_new_gain_or_rewritten_file_renders_again(self):
        build.render_clip(self.clip, 0.0)
        build.render_clip(self.clip, -3.0)
        st = self.clip.stat()
        shutil.copy(ROOT / "stock/aqs/headshot2.wav", self.clip)
        os.utime(self.clip, ns=(st.st_atime_ns, st.st_mtime_ns + 1))
        build.render_clip(self.clip, 0.0)
        self.assertEqual(self.calls, [0.0, -3.0, 0.0])


class CliTest(unittest.TestCase):
    def test_missing_ffmpeg_exits_nonzero_with_a_clear_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_project(tmp)
            env = dict(os.environ, PATH="/nonexistent", PYTHONPATH=str(ROOT))
            result = subprocess.run([sys.executable, "-m", "ggsounds", "build", "--root", tmp],
                                    capture_output=True, text=True, env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ffmpeg not found", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
