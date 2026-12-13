import array
import io
import os
import pathlib
import re
import subprocess
import tempfile
import unittest
import wave

from ggsounds import audio

ROOT = pathlib.Path(__file__).resolve().parent.parent
STOCK_16BIT = ROOT / "stock/aqs/headshot.wav"
STOCK_8BIT = ROOT / "stock/aqs/headshot3.wav"


def integrated_loudness(wav_bytes):
    """Measure EBU R128 integrated loudness (LUFS) and true peak (dBTP) with ffmpeg."""
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        f.write(wav_bytes)
        f.flush()
        err = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", f.name,
             "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True, text=True, check=True,
        ).stderr
    summary = err[err.rindex("Summary:"):]
    lufs = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1))
    peak = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary).group(1))
    return lufs, peak


class RenderTest(unittest.TestCase):
    def test_output_is_16bit_mono_22050hz_pcm_wav(self):
        for src in (STOCK_16BIT, STOCK_8BIT):
            with self.subTest(src=src.name):
                with wave.open(io.BytesIO(audio.render(src))) as w:
                    self.assertEqual(w.getnchannels(), 1)
                    self.assertEqual(w.getsampwidth(), 2)
                    self.assertEqual(w.getframerate(), 22050)
                    self.assertGreater(w.getnframes(), 0)

    def test_output_is_normalised_to_target_lufs_under_minus_1_dbtp(self):
        lufs, peak = integrated_loudness(audio.render(STOCK_16BIT))
        self.assertAlmostEqual(lufs, audio.TARGET_LUFS, delta=1.0)
        self.assertLessEqual(peak, -0.5)

    def test_gain_shifts_loudness_by_that_many_db(self):
        base, _ = integrated_loudness(audio.render(STOCK_16BIT))
        quieter, _ = integrated_loudness(audio.render(STOCK_16BIT, gain_db=-6))
        self.assertAlmostEqual(base - quieter, 6.0, delta=0.3)

    def test_ends_with_a_fade_out_to_silence(self):
        with wave.open(io.BytesIO(audio.render(STOCK_16BIT))) as w:
            samples = array.array("h", w.readframes(w.getnframes()))
        self.assertLessEqual(max(abs(s) for s in samples[-20:]), 200)

    def test_same_input_gives_byte_identical_output(self):
        self.assertEqual(audio.render(STOCK_8BIT), audio.render(STOCK_8BIT))

    def test_output_has_no_encoder_metadata(self):
        self.assertNotIn(b"Lavf", audio.render(STOCK_8BIT))


class ShortClipTest(unittest.TestCase):
    """A clip too short for ebur128 to gate (it reports -70 LUFS) is peak-normalised instead."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = pathlib.Path(self.tmp.name) / "blip.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "sine=frequency=440:duration=0.2:sample_rate=22050",
                        "-af", "volume=-20dB", str(self.src)], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_peak_reaches_the_ceiling(self):
        _, peak = integrated_loudness(audio.render(self.src))
        self.assertAlmostEqual(peak, -1.0, delta=0.5)

    def test_a_negative_gain_still_applies(self):
        _, base = integrated_loudness(audio.render(self.src))
        _, quieter = integrated_loudness(audio.render(self.src, gain_db=-6))
        self.assertAlmostEqual(base - quieter, 6.0, delta=0.3)

    def test_a_positive_gain_cannot_pass_the_ceiling(self):
        _, peak = integrated_loudness(audio.render(self.src, gain_db=6))
        self.assertLessEqual(peak, -0.5)

    def test_same_input_and_gain_give_byte_identical_output(self):
        self.assertEqual(audio.render(self.src, gain_db=-3), audio.render(self.src, gain_db=-3))


class LimiterTest(unittest.TestCase):
    """A clip with one sharp peak would hit the ceiling long before the target loudness;
    the limiter holds the peak down so the clip still reaches it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = pathlib.Path(self.tmp.name) / "spiky.wav"
        # 2 s of steady tone (about -19 LUFS) with a 5 ms near-full-scale spike at 1 s: the
        # spike alone would stop a linear gain well short of TARGET_LUFS.
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "aevalsrc='0.15*sin(2*PI*440*t)+if(between(t,1,1.005),0.8*sin(2*PI*3000*t),0)'"
                        ":s=22050:d=2", str(self.src)], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reaches_the_target_under_the_ceiling(self):
        lufs, peak = integrated_loudness(audio.render(self.src))
        self.assertAlmostEqual(lufs, audio.TARGET_LUFS, delta=1.0)
        self.assertLessEqual(peak, -1.0)

    def test_a_positive_gain_makes_it_louder_under_the_ceiling(self):
        base, _ = integrated_loudness(audio.render(self.src))
        louder, peak = integrated_loudness(audio.render(self.src, gain_db=4))
        self.assertGreater(louder - base, 3.0)
        self.assertLessEqual(peak, -1.0)

    def test_same_input_and_gain_give_byte_identical_output(self):
        self.assertEqual(audio.render(self.src, gain_db=4), audio.render(self.src, gain_db=4))


class MissingFfmpegTest(unittest.TestCase):
    def test_missing_ffmpeg_raises_a_clear_error(self):
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = "/nonexistent"
        try:
            with self.assertRaisesRegex(audio.ToolMissing, "ffmpeg"):
                audio.render(STOCK_8BIT)
        finally:
            os.environ["PATH"] = old


if __name__ == "__main__":
    unittest.main()
