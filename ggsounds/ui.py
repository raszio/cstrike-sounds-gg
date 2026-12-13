"""A local web page for cutting clips and choosing which event plays them (make ui).

The page (ui.html) talks to a small JSON API served from 127.0.0.1 only. Every change goes
through the same code as the command line: cut.cut for clips, mapping.set_clips for the
mapping, build.build for dist/. Nothing is committed; that stays a manual step.
"""

import http.server
import json
import pathlib
import sys
import threading
import urllib.parse
import webbrowser

from . import audio, build, catalog, cut, listen, mapping
from .project import Project

DEFAULT_SOURCES = pathlib.Path("~/Downloads/gg_cs").expanduser()
DEFAULT_PORT = 8765
AUDIO_SUFFIXES = {".mp3", ".opus", ".ogg", ".oga", ".aac", ".m4a", ".wav", ".flac", ".webm"}
PAGE = pathlib.Path(__file__).with_name("ui.html")


class UiError(ValueError):
    """A request the page made cannot be carried out; the message says why."""


def list_sources(source_dir):
    """Names of the audio files directly in `source_dir`, sorted."""
    source_dir = pathlib.Path(source_dir)
    if not source_dir.is_dir():
        return []
    return sorted((p.name for p in source_dir.iterdir()
                   if p.is_file() and p.suffix.lower() in AUDIO_SUFFIXES), key=str.lower)


def source_path(source_dir, name):
    """The file `name` in `source_dir`; refuses anything that is not one of its audio files."""
    if name not in list_sources(source_dir):
        raise UiError(f"{name!r} is not an audio file in {source_dir}")
    return pathlib.Path(source_dir) / name


def preview_wav(path):
    """`path` decoded to a mono 16-bit WAV at its own sample rate, for the browser to show
    and play. Timing matches what cut.cut sees, since both decode with ffmpeg."""
    return audio.run([audio.require("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error",
                      "-i", str(path), "-map", "0:a:0", "-ac", "1", "-c:a", "pcm_s16le",
                      "-f", "wav", "-"], path, binary=True).stdout


def state(project):
    """Everything the page shows: events in round order, catalog clips, length limits."""
    events = mapping.load(project.mapping)
    clips = catalog.load(project.catalog)
    built = {p.stem.rsplit("_", 1)[0] for p in project.sound_dir.glob("*.wav")}
    return {
        "events": [{"name": e.name, "kind": e.kind, "trigger": e.trigger, "hears": e.hears,
                    "kills": e.kills, "clips": list(e.clips)} for e in events],
        "clips": {cid: {"source": c.source, "start": c.start, "end": c.end, "note": c.note,
                        "built": cid in built} for cid, c in clips.items()},
        "limits": build.MAX_SECONDS,
    }


_lock = threading.Lock()  # one change (cut, mapping edit, build) at a time


def save_clip(project, source_dir, source, start, end, clip_id, events, force=False):
    """Cut `source` (a file in `source_dir`) into clip `clip_id`, add it to `events`, build.

    Everything that can be checked up front is, so a refusal changes nothing. Raises
    cut.ClipExists if the ID is taken and `force` is false.
    """
    cut.check_id(clip_id)
    if build.sound_path_length(clip_id) > build.MAX_SOUND_PATH:
        raise UiError(f"clip ID {clip_id!r} is too long: keep it to "
                      f"{build.MAX_SOUND_PATH - build.sound_path_length('')} characters")
    src = source_path(source_dir, source)
    with _lock:
        _assignments(mapping.load(project.mapping), events)  # unknown event names
        cut.cut(project, src, clip_id, start, end, force=force)
        return _change_mapping(project, lambda text, evs: _add(text, evs, clip_id, events),
                               clip_id)


def assign(project, clip_id, events):
    """Add an existing catalog clip to `events` and build."""
    with _lock:
        if clip_id not in catalog.load(project.catalog):
            raise UiError(f"clip {clip_id!r} is not in {project.catalog.name}")
        return _change_mapping(project, lambda text, evs: _add(text, evs, clip_id, events),
                               clip_id)


def unassign(project, event_name, clip_id):
    """Take `clip_id` off `event_name` and build."""
    def remove(text, evs):
        event = _assignments(evs, [event_name])[0]
        return mapping.set_clips(text, event_name, [c for c in event.clips if c != clip_id])
    with _lock:
        return _change_mapping(project, remove, clip_id=None)


def _assignments(events, names):
    by_name = {e.name: e for e in events}
    unknown = [n for n in names if n not in by_name]
    if unknown:
        raise UiError(f"no event named {', '.join(map(repr, unknown))} in mapping.toml")
    return [by_name[n] for n in names]


def _add(text, events, clip_id, names):
    """Put `clip_id` on each named event: appended to a plain event's list (AQS picks at
    random), replacing a killstreak level's one clip."""
    for event in _assignments(events, names):
        if event.is_streak:
            clips = [clip_id]
        elif clip_id in event.clips:
            continue
        else:
            clips = [*event.clips, clip_id]
        text = mapping.set_clips(text, event.name, clips)
    return text


def _change_mapping(project, change, clip_id):
    """Apply `change(text, events)` to mapping.toml and build. If the build refuses the new
    mapping, the old text is put back (build.render fails before writing dist/).

    Returns the build's warnings about `clip_id` only (none if None), so the page shows what
    this change caused rather than every long stock clip."""
    before = project.mapping.read_text(encoding="utf-8")
    after = change(before, mapping.loads(before))
    project.mapping.write_text(after, encoding="utf-8")
    warnings = []
    try:
        build.build(project, warn=warnings.append)
    except Exception:
        project.mapping.write_text(before, encoding="utf-8")
        raise
    mine = f": clip {clip_id} is "
    return {"warnings": [w for w in warnings if clip_id is not None and mine in w]}


ERRORS = (UiError, cut.CutError, build.BuildError, catalog.CatalogError, mapping.MappingError,
          listen.ListenError, audio.RenderError, audio.ToolMissing)


class Handler(http.server.BaseHTTPRequestHandler):
    project: Project
    source_dir: pathlib.Path

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        query = dict(urllib.parse.parse_qsl(url.query))
        routes = {
            "/": lambda: (PAGE.read_bytes(), "text/html; charset=utf-8"),
            "/api/state": lambda: self._json({**state(self.project),
                                              "sources": list_sources(self.source_dir),
                                              "source_dir": str(self.source_dir)}),
            "/api/source": lambda: (preview_wav(source_path(self.source_dir,
                                                            query.get("name", ""))),
                                    "audio/wav"),
            "/api/clip": lambda: self._clip(query.get("id", ""), query.get("built") == "1"),
        }
        self._respond(routes.get(url.path))

    def do_POST(self):
        routes = {
            "/api/save": lambda b: save_clip(self.project, self.source_dir, b.get("source", ""),
                                             float(b["start"]), float(b["end"]),
                                             b.get("id", ""), b.get("events", []),
                                             force=bool(b.get("force"))),
            "/api/assign": lambda b: assign(self.project, b.get("id", ""), b.get("events", [])),
            "/api/unassign": lambda b: unassign(self.project, b.get("event", ""),
                                                b.get("id", "")),
        }
        route = routes.get(urllib.parse.urlsplit(self.path).path)
        if route is None:
            return self._respond(None)
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._send(400, *self._json({"error": "request body is not JSON"}))
        self._respond(lambda: self._json(route(body)))

    def _clip(self, clip_id, built):
        path = listen.find(self.project, clip_id, built=built)
        if path.suffix.lower() == ".wav":
            return path.read_bytes(), "audio/wav"
        return preview_wav(path), "audio/wav"

    def _respond(self, route):
        if route is None:
            return self._send(404, *self._json({"error": "not found"}))
        try:
            body, content_type = route()
        except cut.ClipExists as e:
            return self._send(409, *self._json({"error": str(e)}))
        except ERRORS as e:
            return self._send(400, *self._json({"error": str(e)}))
        except (KeyError, TypeError, ValueError) as e:
            return self._send(400, *self._json({"error": f"bad request: {e}"}))
        self._send(200, body, content_type)

    @staticmethod
    def _json(data):
        return json.dumps(data).encode("utf-8"), "application/json"

    def _send(self, status, body, content_type):
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the page went away (reload, tab closed, audio stopped); the change still happened

    def log_message(self, format, *args):
        pass  # keep the terminal for errors only


def make_server(project, source_dir, port=DEFAULT_PORT):
    """A server on 127.0.0.1 (never other machines) for `project` and `source_dir`."""
    handler = type("BoundHandler", (Handler,), {"project": project,
                                                "source_dir": pathlib.Path(source_dir)})
    return http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)


def _warm(project):
    """Render every mapped clip once, so the first change on the page does not wait for it
    (build.render_clip keeps the results). Holds the lock: a change made meanwhile waits."""
    with _lock:
        try:
            build.render(project, warn=lambda message: None)
        except Exception:
            pass  # the first change will hit and report the same problem


def add_command(sub, common):
    """`ui`: the command behind make ui."""
    p = sub.add_parser("ui", parents=[common], help="open the cut-and-assign page in a browser")
    p.add_argument("--sources", type=pathlib.Path, default=DEFAULT_SOURCES,
                   help=f"folder of untrimmed audio (default: {DEFAULT_SOURCES})")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--no-open", action="store_true", help="don't open a browser")
    p.set_defaults(func=_command)


def _command(args):
    audio.require("ffmpeg")
    sources = args.sources.expanduser()
    if not sources.is_dir():
        raise UiError(f"source folder {sources} does not exist; pass SOURCES=<folder>")
    try:
        server = make_server(Project(args.root), sources, args.port)
    except OSError as e:
        raise UiError(f"cannot listen on port {args.port} ({e.strerror}); "
                      f"is make ui already running? Or pass PORT=<n>") from e
    threading.Thread(target=_warm, args=(server.RequestHandlerClass.project,),
                     daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"cstrike-sounds-gg page at {url}  (untrimmed audio from {sources})")
    print("press Ctrl+C to stop")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped", file=sys.stderr)
    finally:
        server.server_close()
