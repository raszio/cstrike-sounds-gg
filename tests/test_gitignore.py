import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def ignored(path):
    result = subprocess.run(["git", "check-ignore", "--no-index", "-q", path], cwd=ROOT)
    return result.returncode == 0


class GitignoreTest(unittest.TestCase):
    def test_untrimmed_audio_is_blocked_everywhere_else(self):
        for path in ["faaah.mp3", "song.opus", "x.aac", "x.m4a", "x.ogg", "x.wav", "x.flac",
                     "clips/raw/x.mp3", "clips/x.mp3", "clips/x.wav", "stock/x.mp3",
                     "stock/aqs/x.mp3", "dist/sound/gg/x.mp3", "tmp/sub/x.FLAC", "x.WAV"]:
            with self.subTest(path=path):
                self.assertTrue(ignored(path))

    def test_clips_stock_and_built_wavs_are_allowed(self):
        for path in ["clips/my_clip.flac", "stock/aqs/headshot.wav", "dist/sound/gg/x_abcdef.wav"]:
            with self.subTest(path=path):
                self.assertFalse(ignored(path))


if __name__ == "__main__":
    unittest.main()
