import pathlib
import tempfile
import unittest

from ggsounds import catalog

ROOT = pathlib.Path(__file__).resolve().parent.parent


class RepoCatalogTest(unittest.TestCase):
    def test_every_stock_wav_is_listed_with_a_stock_id(self):
        clips = catalog.load(ROOT / "catalog.toml")
        stock = sorted((ROOT / "stock/aqs").glob("*.wav"))
        self.assertEqual(len(stock), 74)
        for wav in stock:
            with self.subTest(wav=wav.name):
                clip = clips[f"aqs_{wav.stem}"]
                self.assertEqual(ROOT / clip.file, wav)

    def test_every_listed_file_exists(self):
        for clip in catalog.load(ROOT / "catalog.toml").values():
            with self.subTest(clip=clip.id):
                self.assertTrue((ROOT / clip.file).is_file())


class LoadTest(unittest.TestCase):
    def test_optional_fields_default_and_present_fields_are_read(self):
        with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as f:
            f.write('[clip.faaah]\nfile = "clips/faaah.flac"\nsource = "faaah.mp3"\n'
                    'start = 1.25\nend = 2.5\ngain = -3\n\n'
                    '[clip.bare]\nfile = "clips/bare.flac"\n')
        clips = catalog.load(f.name)
        pathlib.Path(f.name).unlink()
        self.assertEqual(clips["faaah"].start, 1.25)
        self.assertEqual(clips["faaah"].end, 2.5)
        self.assertEqual(clips["faaah"].gain, -3.0)
        self.assertEqual(clips["faaah"].source, "faaah.mp3")
        self.assertIsNone(clips["bare"].start)
        self.assertEqual(clips["bare"].gain, 0.0)


EXISTING = (
    "# header comment\n"
    "\n"
    "[clip.aqs_one]\n"
    'file = "stock/aqs/one.wav"\n'
    'note = "AQS stock"\n'
    "\n"
    "[clip.mine]   # hand-written comment\n"
    'file = "clips/mine.flac"\n'
    "gain = -2\n"
    "\n"
    "[clip.aqs_two]\n"
    'file = "stock/aqs/two.wav"\n'
)


def loads(text):
    with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as f:
        f.write(text)
    try:
        return catalog.load(f.name)
    finally:
        pathlib.Path(f.name).unlink()


class UpsertTest(unittest.TestCase):
    NEW = catalog.Clip(id="faaah", file=pathlib.PurePosixPath("clips/faaah.flac"),
                       source="faaah.mp3", start=0.25, end=1.5)

    def test_a_new_clip_is_appended_and_the_rest_of_the_text_is_unchanged(self):
        text = catalog.upsert(EXISTING, self.NEW)
        self.assertTrue(text.startswith(EXISTING))
        self.assertEqual(text[len(EXISTING):],
                         '\n[clip.faaah]\nfile = "clips/faaah.flac"\nsource = "faaah.mp3"\n'
                         "start = 0.25\nend = 1.5\n")
        self.assertEqual(loads(text)["faaah"], self.NEW)

    def test_appending_to_text_without_a_final_newline_still_gives_valid_toml(self):
        text = catalog.upsert(EXISTING.rstrip("\n"), self.NEW)
        self.assertEqual(set(loads(text)), {"aqs_one", "mine", "aqs_two", "faaah"})

    def test_an_existing_clip_is_replaced_in_place_leaving_other_entries_alone(self):
        clip = catalog.Clip(id="mine", file=pathlib.PurePosixPath("clips/mine.flac"),
                            source="src.opus", start=3.0, end=4.125, gain=-2.0, note='say "hi"')
        text = catalog.upsert(EXISTING, clip)
        self.assertEqual(loads(text)["mine"], clip)
        before, after = EXISTING.split("[clip.mine]")
        self.assertTrue(text.startswith(before))
        self.assertTrue(text.endswith("\n\n[clip.aqs_two]\n" + after.split("[clip.aqs_two]\n")[1]))
        self.assertEqual(text.count("[clip.mine]"), 1)

    def test_a_clip_without_cut_points_has_no_start_or_end(self):
        clip = catalog.Clip(id="export", file=pathlib.PurePosixPath("clips/export.flac"))
        text = catalog.upsert("", clip)
        self.assertEqual(text, '[clip.export]\nfile = "clips/export.flac"\n')
        self.assertIsNone(loads(text)["export"].start)


if __name__ == "__main__":
    unittest.main()
