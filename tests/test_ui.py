import json
import pathlib
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from ggsounds import build, catalog, cut, mapping, ui
from tests.test_build import CATALOG, make_project
from tests.test_cut import make_source

MAPPING = """# my mapping

[[event]]
name = "HEADSHOT"
kind = "kill"
sound_key = "HEADSHOT SOUNDS"
clips = ["aqs_headshot", "aqs_headshot2"]  # keep this comment

[[event]]
name = "TRIPLE KILL"
kind = "kill"
kills = 3
clips = ["aqs_headshot3"]
"""


class SetClipsTest(unittest.TestCase):
    def test_replaces_only_that_events_clips_line(self):
        text = mapping.set_clips(MAPPING, "HEADSHOT", ["aqs_headshot", "faaah"])
        self.assertEqual(text, MAPPING.replace(
            'clips = ["aqs_headshot", "aqs_headshot2"]',
            'clips = ["aqs_headshot", "faaah"]'))
        events = {e.name: e for e in mapping.loads(text)}
        self.assertEqual(events["HEADSHOT"].clips, ("aqs_headshot", "faaah"))
        self.assertEqual(events["TRIPLE KILL"].clips, ("aqs_headshot3",))

    def test_empty_list(self):
        text = mapping.set_clips(MAPPING, "TRIPLE KILL", [])
        self.assertEqual({e.name: e.clips for e in mapping.loads(text)}["TRIPLE KILL"], ())

    def test_unknown_event_is_an_error(self):
        with self.assertRaises(mapping.MappingError):
            mapping.set_clips(MAPPING, "NOPE", [])


class UiTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        (base / "repo").mkdir()
        self.project = make_project(base / "repo", catalog=CATALOG, mapping=MAPPING)
        self.sources = base / "Downloads"
        self.sources.mkdir()
        self.src = make_source(self.sources, "mp3")
        build.build(self.project)

    def tearDown(self):
        self.tmp.cleanup()

    def clips_of(self, name):
        return {e.name: e.clips for e in mapping.load(self.project.mapping)}[name]

    def built(self, clip_id):
        return sorted(p.name for p in self.project.sound_dir.glob(f"{clip_id}_*.wav"))


class SaveClipTest(UiTestCase):
    def test_cuts_assigns_and_builds(self):
        result = ui.save_clip(self.project, self.sources, self.src.name, 0.5, 1.5, "tone",
                              ["HEADSHOT", "TRIPLE KILL"])
        self.assertEqual(self.clips_of("HEADSHOT"), ("aqs_headshot", "aqs_headshot2", "tone"))
        # A killstreak level takes one clip: the new one replaces the old.
        self.assertEqual(self.clips_of("TRIPLE KILL"), ("tone",))
        self.assertEqual(catalog.load(self.project.catalog)["tone"].start, 0.5)
        self.assertEqual(len(self.built("tone")), 1)
        self.assertEqual(self.built("aqs_headshot3"), [])
        self.assertEqual(build.check(self.project), [])
        self.assertEqual(result["warnings"], [])

    def test_assigning_twice_does_not_duplicate(self):
        ui.save_clip(self.project, self.sources, self.src.name, 0, 1, "tone", ["HEADSHOT"])
        ui.save_clip(self.project, self.sources, self.src.name, 0, 1, "tone", ["HEADSHOT"],
                     force=True)
        self.assertEqual(self.clips_of("HEADSHOT").count("tone"), 1)

    def test_too_long_clip_gives_a_warning(self):
        result = ui.save_clip(self.project, self.sources, self.src.name, 0, 2.9, "tone",
                              ["HEADSHOT"])
        self.assertEqual(len(result["warnings"]), 1)
        self.assertIn("tone", result["warnings"][0])

    def test_warnings_only_about_the_changed_clip(self):
        ui.save_clip(self.project, self.sources, self.src.name, 0, 2.9, "long", ["HEADSHOT"])
        result = ui.save_clip(self.project, self.sources, self.src.name, 0, 1, "short",
                              ["HEADSHOT"])
        self.assertEqual(result["warnings"], [])
        self.assertEqual(ui.unassign(self.project, "HEADSHOT", "short")["warnings"], [])

    def test_existing_clip_needs_force(self):
        ui.save_clip(self.project, self.sources, self.src.name, 0, 1, "tone", [])
        with self.assertRaises(cut.ClipExists):
            ui.save_clip(self.project, self.sources, self.src.name, 0, 1, "tone", [])

    def test_source_must_be_a_file_in_the_source_folder(self):
        outside = make_source(pathlib.Path(self.tmp.name), "mp3")
        for name in ["../" + outside.name, str(outside), "missing.mp3", ""]:
            with self.subTest(name=name), self.assertRaises(ui.UiError):
                ui.save_clip(self.project, self.sources, name, 0, 1, "tone", [])
        self.assertFalse((self.project.root / "clips").exists())

    def test_bad_id_or_event_changes_nothing(self):
        before = self.project.mapping.read_text()
        for clip_id, events in [("Bad-ID", ["HEADSHOT"]), ("x" * 51, ["HEADSHOT"]),
                                ("tone", ["NOPE"])]:
            with self.subTest(clip_id=clip_id), self.assertRaises((ui.UiError, cut.CutError)):
                ui.save_clip(self.project, self.sources, self.src.name, 0, 1, clip_id, events)
        self.assertEqual(self.project.mapping.read_text(), before)
        self.assertFalse((self.project.root / "clips").exists())


class AssignTest(UiTestCase):
    def test_unassign_and_assign_rebuild(self):
        ui.unassign(self.project, "HEADSHOT", "aqs_headshot2")
        self.assertEqual(self.clips_of("HEADSHOT"), ("aqs_headshot",))
        self.assertEqual(self.built("aqs_headshot2"), [])
        ui.assign(self.project, "aqs_headshot2", ["HEADSHOT"])
        self.assertEqual(self.clips_of("HEADSHOT"), ("aqs_headshot", "aqs_headshot2"))
        self.assertEqual(build.check(self.project), [])

    def test_unknown_clip_is_refused_and_mapping_kept(self):
        before = self.project.mapping.read_text()
        with self.assertRaises(ui.UiError):
            ui.assign(self.project, "nope", ["HEADSHOT"])
        self.assertEqual(self.project.mapping.read_text(), before)


class StateTest(UiTestCase):
    def test_lists_events_clips_and_sources(self):
        state = ui.state(self.project)
        self.assertEqual([e["name"] for e in state["events"]], ["HEADSHOT", "TRIPLE KILL"])
        self.assertEqual(state["events"][1]["kills"], 3)
        self.assertTrue(state["clips"]["aqs_headshot"]["built"])
        self.assertEqual(state["limits"], build.MAX_SECONDS)
        self.assertEqual(ui.list_sources(self.sources), [self.src.name])

    def test_preview_is_a_wav(self):
        self.assertEqual(ui.preview_wav(self.src)[:4], b"RIFF")


class ServerTest(UiTestCase):
    def setUp(self):
        super().setUp()
        self.server = ui.make_server(self.project, self.sources, port=0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.read()

    def post(self, path, body):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_page_state_and_audio(self):
        self.assertIn(b"<html", self.get("/"))
        state = json.loads(self.get("/api/state"))
        self.assertEqual(state["sources"], [self.src.name])
        self.assertEqual(self.get("/api/source?name=" + urllib.request.quote(self.src.name))[:4],
                         b"RIFF")
        self.assertEqual(self.get("/api/clip?id=aqs_headshot&built=1")[:4], b"RIFF")

    def test_save_then_conflict_then_bad_request(self):
        body = {"source": self.src.name, "start": 0, "end": 1, "id": "tone",
                "events": ["HEADSHOT"]}
        status, result = self.post("/api/save", body)
        self.assertEqual(status, 200, result)
        self.assertEqual(self.post("/api/save", body)[0], 409)
        status, result = self.post("/api/save", {**body, "id": "Bad"})
        self.assertEqual(status, 400)
        self.assertIn("snake_case", result["error"])

    def test_unknown_route_is_404(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get("/nope")
        self.assertEqual(e.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
