"""Turn one clip file into a CS 1.6 WAV with ffmpeg.

Output: PCM 16-bit, mono, 22050 Hz, normalised to TARGET_LUFS with a TARGET_TP true-peak
ceiling (measure with ebur128, then one linear volume change; a clip that would pass the
ceiling gets a peak limiter instead of staying quiet), then a short fade-out. The output carries no encoder metadata, so the same input and ffmpeg version
always give the same bytes.
"""

import pathlib
import re
import shutil
import subprocess
import tempfile

SAMPLE_RATE = 22050
TARGET_LUFS = -12.0
TARGET_TP = -1.0
SILENCE_LUFS = -69.0  # ebur128 reports -70 when a clip is too short or quiet to gate
FADE_OUT_SECONDS = 0.05
# The limiter works on sample peaks; aim under TARGET_TP so peaks between samples stay under too.
LIMITER_HEADROOM_DB = 0.5
LIMITER_PASSES = 3      # renders of a limited clip, correcting its gain against the result
MAX_LIMITING_DB = 12.0  # most gain a limited clip gets past its unlimited ceiling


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

    The gain is one volume change for the whole clip: enough to reach TARGET_LUFS, plus
    `gain_db`. A clip whose true peak stays at or under TARGET_TP with that gain gets nothing
    else. Otherwise a lookahead limiter holds its short peaks under the ceiling so the rest
    of the clip still gets loud (see _render_limited). A clip too short or quiet for its
    loudness to be measured is brought to the ceiling instead, then `gain_db` applies (so
    only a cut takes effect there).
    """
    ffmpeg = require("ffmpeg")
    src = pathlib.Path(src)
    loudness, peak = _measure(ffmpeg, src)
    # Digital silence has no peak and nothing to normalise: keep it at 0 dB.
    ceiling = 0.0 if peak == float("-inf") else TARGET_TP - peak
    if loudness <= SILENCE_LUFS:
        return _encode(ffmpeg, src, _PREPARE + [f"volume={min(ceiling + gain_db, ceiling):.2f}dB"])
    gain = TARGET_LUFS - loudness + gain_db
    if gain <= ceiling:
        return _encode(ffmpeg, src, _PREPARE + [f"volume={gain:.2f}dB"])
    return _render_limited(ffmpeg, src, TARGET_LUFS + gain_db, gain, ceiling + MAX_LIMITING_DB)


def _render_limited(ffmpeg, src, target, gain, max_gain):
    """Render `src` with `gain` dB and a peak limiter, aiming at `target` LUFS.

    Limiting lowers loudness, so the gain is corrected against the measured result (up to
    LIMITER_PASSES renders), never past `max_gain`: past that the limiter would squash the
    clip audibly, so it stays quieter instead. The limiter runs at 4x the sample rate to
    catch most peaks between samples; whatever true peak is left over TARGET_TP is trimmed
    with a final linear volume change.
    """
    gain = min(gain, max_gain)
    limit = 10 ** ((TARGET_TP - LIMITER_HEADROOM_DB) / 20)
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "limited.wav"
        for attempt in range(LIMITER_PASSES):
            out.write_bytes(_encode(ffmpeg, src, _PREPARE + [
                f"volume={gain:.2f}dB", f"aresample={SAMPLE_RATE * 4}",
                f"alimiter=limit={limit:.4f}:level=false:latency=true",
                f"aresample={SAMPLE_RATE}"]))
            loudness, peak = _measure(ffmpeg, out)
            step = min(target - loudness, max_gain - gain)
            if abs(step) < 0.1 or attempt == LIMITER_PASSES - 1:
                break
            gain += step
        if peak <= TARGET_TP:
            return out.read_bytes()
        return _encode(ffmpeg, out, [f"volume={TARGET_TP - peak - 0.05:.2f}dB"], fade=False)


def _encode(ffmpeg, src, filters, fade=True):
    """`src` through `filters` (and a short fade-out), as CS 1.6 WAV bytes."""
    if fade:  # fade-out without knowing the length: reverse, fade in, reverse back
        filters = filters + ["areverse", f"afade=t=in:d={FADE_OUT_SECONDS}", "areverse"]
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "out.wav"
        run([ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", str(src),
              "-af", ",".join(filters), "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le",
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
