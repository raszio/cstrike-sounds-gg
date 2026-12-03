import pathlib
import subprocess
import tempfile
import unittest

from ggsounds import audio, catalog, cut, project

# Formats found in the user's source folder, with the codec ffmpeg writes them with.
FORMATS = {
    "mp3": ["-c:a", "libmp3lame", "-ar", "44100"],
    "opus": ["-c:a", "libopus", "-ar", "48000"],
    "aac": ["-c:a", "aac", "-ar", "44100", "-f", "adts"],
    "ogg": ["-c:a", "libopus", "-ar", "48000", "-f", "ogg"],
}


def make_source(directory, ext, seconds=3.0):
    """A synthetic untrimmed source: a tone of `seconds` in the given container."""
    path = pathlib.Path(directory) / f"untrimmed source.{ext}"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                    "-i", f"sine=frequency=440:duration={seconds}", *FORMATS[ext], str(path)],
                   check=True)
    return path


def probe(path, entry):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0",
                          "-show_entries", entry, "-of", "default=noprint_wrappers=1:nokey=1",
                          str(path)], capture_output=True, text=True, check=True)
    return out.stdout.strip()


HEADER = "# my catalog\n\n[clip.aqs_x]\nfile = \"stock/aqs/x.wav\"\n"


class CutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.sources = base / "Downloads"
        self.sources.mkdir()
        (base / "repo").mkdir()
        (base / "repo/catalog.toml").write_text(HEADER)
        self.project = project.Project(base / "repo")

    def tearDown(self):
        self.tmp.cleanup()

    def clips(self):
        return catalog.load(self.project.catalog)

    def test_cutting_each_source_format_writes_a_flac_at_the_source_rate_and_a_catalog_entry(self):
        for ext in FORMATS:
            with self.subTest(ext=ext):
                src = make_source(self.sources, ext)
                cid = f"tone_{ext}"
                cut.cut(self.project, src, cid, start=0.5, end=1.75)
                flac = self.project.root / f"clips/{cid}.flac"
                self.assertEqual(probe(flac, "stream=codec_name"), "flac")
                self.assertEqual(probe(flac, "stream=sample_rate"),
                                 probe(src, "stream=sample_rate"))
                self.assertAlmostEqual(audio.duration(flac), 1.25, delta=0.03)
                self.assertEqual(self.clips()[cid], catalog.Clip(
                    id=cid, file=pathlib.PurePosixPath(f"clips/{cid}.flac"),
                    source=src.name, start=0.5, end=1.75))
        self.assertTrue(self.project.catalog.read_text().startswith(HEADER))

    def test_only_the_trimmed_flac_and_the_catalog_land_in_the_repo(self):
        src = make_source(self.sources, "mp3")
        cut.cut(self.project, src, "tone", start=0.0, end=1.0)
        files = sorted(p.relative_to(self.project.root).as_posix()
                       for p in self.project.root.rglob("*") if p.is_file())
        self.assertEqual(files, ["catalog.toml", "clips/tone.flac"])

    def test_ids_that_are_not_lowercase_ascii_snake_case_are_rejected(self):
        src = make_source(self.sources, "mp3")
        for bad in ["Faaah", "faaah-2", "faaah 2", "_faaah", "faaah_", "faa__ah", "2faaah",
                    "fááh", "", "../evil"]:
            with self.subTest(id=bad), self.assertRaises(cut.CutError):
                cut.cut(self.project, src, bad, start=0, end=1)
        self.assertFalse((self.project.root / "clips").exists())
        cut.cut(self.project, src, "faaah_2x", start=0, end=1)

    def test_cut_points_must_lie_inside_the_source_in_order(self):
        src = make_source(self.sources, "mp3", seconds=2)
        for start, end in [(1, 1), (1.5, 0.5), (-1, 1), (0.5, 5)]:
            with self.subTest(start=start, end=end), self.assertRaises(cut.CutError):
                cut.cut(self.project, src, "tone", start=start, end=end)

    def test_a_missing_source_is_an_error(self):
        with self.assertRaises(cut.CutError):
            cut.cut(self.project, self.sources / "nope.mp3", "tone", start=0, end=1)

    def test_recutting_an_existing_id_needs_confirmation_or_force(self):
        src = make_source(self.sources, "mp3")
        cut.cut(self.project, src, "tone", start=0.0, end=1.0)
        flac = self.project.root / "clips/tone.flac"
        first = flac.read_bytes()

        with self.assertRaises(cut.ClipExists):
            cut.cut(self.project, src, "tone", start=1.0, end=2.5)
        with self.assertRaises(cut.ClipExists):
            cut.cut(self.project, src, "tone", start=1.0, end=2.5, confirm=lambda msg: False)
        self.assertEqual(flac.read_bytes(), first)
        self.assertEqual(self.clips()["tone"].end, 1.0)

        asked = []
        cut.cut(self.project, src, "tone", start=1.0, end=2.5,
                confirm=lambda msg: asked.append(msg) or True)
        self.assertIn("tone", asked[0])
        self.assertAlmostEqual(audio.duration(flac), 1.5, delta=0.03)

        cut.cut(self.project, src, "tone", start=0.0, end=0.5, force=True)
        self.assertEqual(self.clips()["tone"].end, 0.5)
        self.assertEqual(self.project.catalog.read_text().count("[clip.tone]"), 1)

    def test_recutting_keeps_the_hand_set_gain_and_note(self):
        src = make_source(self.sources, "mp3")
        cut.cut(self.project, src, "tone", start=0.0, end=1.0)
        text = self.project.catalog.read_text().replace(
            "end = 1.0\n", 'end = 1.0\ngain = -3.0\nnote = "too loud"\n')
        self.project.catalog.write_text(text)
        cut.cut(self.project, src, "tone", start=0.5, end=1.0, force=True)
        clip = self.clips()["tone"]
        self.assertEqual((clip.start, clip.gain, clip.note), (0.5, -3.0, "too loud"))

    def test_an_id_already_used_by_a_stock_clip_is_not_overwritten(self):
        src = make_source(self.sources, "mp3")
        with self.assertRaises(cut.ClipExists):
            cut.cut(self.project, src, "aqs_x", start=0, end=1)


class RegisterTest(unittest.TestCase):
    """A FLAC exported from Audacity straight into clips/ gets an entry with no cut points."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        (root / "catalog.toml").write_text(HEADER)
        (root / "clips").mkdir()
        self.project = project.Project(root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_an_exported_flac_is_added_to_the_catalog_without_cut_points(self):
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                        "sine=duration=1", str(self.project.root / "clips/export.flac")],
                       check=True)
        cut.register(self.project, "export", source="export.aup3")
        clip = catalog.load(self.project.catalog)["export"]
        self.assertEqual(clip, catalog.Clip(id="export",
                                            file=pathlib.PurePosixPath("clips/export.flac"),
                                            source="export.aup3"))

    def test_registering_without_the_flac_is_an_error(self):
        with self.assertRaises(cut.CutError):
            cut.register(self.project, "export")


if __name__ == "__main__":
    unittest.main()
