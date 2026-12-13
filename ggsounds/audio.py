"""Turn one clip file into a CS 1.6 WAV with ffmpeg.

Output: PCM 16-bit, mono, 22050 Hz, normalised to TARGET_LUFS with a TARGET_TP true-peak
ceiling (two passes: measure with ebur128, then one linear volume change), then a short
fade-out. The output carries no encoder metadata, so the same input and ffmpeg version
always give the same bytes.
"""

import pathlib
import re
import shutil
import subprocess
import tempfile

SAMPLE_RATE = 22050
TARGET_LUFS = -16.0
TARGET_TP = -1.0
SILENCE_LUFS = -69.0  # ebur128 reports -70 when a clip is too short or quiet to gate
FADE_OUT_SECONDS = 0.05


class ToolMissing(RuntimeError):
    """ffmpeg or ffprobe is not installed (not on PATH)."""


class RenderError(RuntimeError):
    """ffmpeg failed on a clip."""


def require(tool):
    """Return the path to `tool` on PATH, or raise ToolMissing with an install hint."""
    path = shutil.which(tool)
    if path is None:
        raise ToolMissing(
            f"{tool} not found on PATH. Install ffmpeg (it provides ffmpeg and ffprobe), "
            f"for example: sudo apt install ffmpeg"
        )
    return path


def duration(src):
    """Length of an audio file in seconds, via ffprobe."""
    out = run([require("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(src)], src)
    return float(out.stdout.strip())


def render(src, gain_db=0.0):
    """Render audio file `src` to normalised CS 1.6 WAV bytes.

    The gain is linear (one volume change for the whole clip): enough to reach TARGET_LUFS,
    plus `gain_db`, but never more than keeps the true peak at or under TARGET_TP. A clip
    with loud peaks can therefore end up quieter than TARGET_LUFS; `gain_db` cannot push
    it past the ceiling. A clip too short or quiet for its loudness to be measured is
    brought to the ceiling instead, then `gain_db` applies (so only a cut takes effect).
    """
    ffmpeg = require("ffmpeg")
    src = pathlib.Path(src)
    loudness, peak = _measure(ffmpeg, src)
    # Digital silence has no peak and nothing to normalise: keep it at 0 dB.
    ceiling = 0.0 if peak == float("-inf") else TARGET_TP - peak
    if loudness > SILENCE_LUFS:
        gain = min(TARGET_LUFS - loudness + gain_db, ceiling)
    else:
        gain = min(ceiling + gain_db, ceiling)
    filters = ",".join(_PREPARE + [
        f"volume={gain:.2f}dB",
        # Fade-out without knowing the length: reverse, fade in, reverse back.
        "areverse", f"afade=t=in:d={FADE_OUT_SECONDS}", "areverse",
    ])
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "out.wav"
        run([ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", str(src),
              "-af", filters, "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le",
              "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
              "-f", "wav", str(out)], src)
        return out.read_bytes()


# Downmix and resample first, so the measurement sees exactly what the volume change acts on.
_PREPARE = ["aformat=channel_layouts=mono", f"aresample={SAMPLE_RATE}"]


def _measure(ffmpeg, src):
    """Integrated loudness (LUFS) and true peak (dBTP) of the prepared clip, via ebur128."""
    result = run([ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-i", str(src),
                   "-af", ",".join(_PREPARE + ["ebur128=peak=true:framelog=quiet"]),
                   "-f", "null", "-"], src)
    summary = result.stderr[result.stderr.rindex("Summary:"):]
    loudness = float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summary).group(1))
    peak = float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary).group(1))
    return loudness, peak


def run(cmd, src, binary=False):
    """Run an ffmpeg/ffprobe command line; raise RenderError naming `src` if it fails.

    Output is text, or bytes (stdout) if `binary`; stderr is always text."""
    result = subprocess.run(cmd, capture_output=True, text=not binary)
    if result.returncode != 0:
        stderr = result.stderr if not binary else result.stderr.decode("utf-8", "replace")
        raise RenderError(f"{pathlib.Path(cmd[0]).name} failed on {src}:\n{stderr.strip()}")
    return result
