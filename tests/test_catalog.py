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


if __name__ == "__main__":
    unittest.main()
