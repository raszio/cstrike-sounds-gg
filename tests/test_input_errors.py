"""Mistakes in catalog.toml, mapping.toml or the template end `make build` with `error: ...`
and exit 1, not a traceback."""

import contextlib
import io
import tempfile
import unittest

from ggsounds import __main__ as cli
from tests.test_build import CATALOG, MAPPING, make_project


class InputErrorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, catalog=CATALOG, mapping=MAPPING, template=None):
        """Run `build` on a fresh project; return (exit code, stderr)."""
        project = make_project(tempfile.mkdtemp(dir=self.tmp.name), catalog=catalog,
                               mapping=mapping)
        if template is not None:
            project.template.write_text(template(project.template.read_text()))
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = cli.main(["build", "--root", str(project.root)])
        self.assertFalse(project.dist.exists())
        return code, err.getvalue()

    def assertCleanError(self, result, *fragments):
        code, err = result
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("error: "), err)
        for fragment in fragments:
            self.assertIn(fragment, err)

    # catalog.toml

    def test_catalog_toml_syntax_error(self):
        self.assertCleanError(self.build(catalog=CATALOG + "[clip.broken\n"), "catalog.toml")

    def test_catalog_entry_without_file(self):
        self.assertCleanError(self.build(catalog=CATALOG + '[clip.nofile]\nsource = "x"\n'),
                              "nofile", "file")

    def test_catalog_gain_that_is_not_a_number(self):
        self.assertCleanError(self.build(catalog=CATALOG.replace(
            'source = "upstream"', 'gain = "loud"', 1)), "aqs_headshot", "gain")

    # mapping.toml

    def test_mapping_toml_syntax_error(self):
        self.assertCleanError(self.build(mapping=MAPPING + "[[event]\n"), "mapping.toml")

    def test_mapping_entry_without_name(self):
        self.assertCleanError(self.build(mapping=MAPPING.replace('name = "HEADSHOT"\n', "")),
                              "name")

    def test_mapping_entry_without_clips(self):
        self.assertCleanError(self.build(mapping=MAPPING.replace("clips = [", "#clips = [")),
                              "HEADSHOT", "clips")

    def test_mapping_kills_must_be_a_positive_whole_number(self):
        streak = '\n[[event]]\nname = "TRIPLE"\nkind = "kill"\nclips = ["aqs_headshot"]\n'
        for kills in ("0", "-2", "2.5", '"3"', "true"):
            with self.subTest(kills=kills):
                self.assertCleanError(self.build(mapping=streak + f"kills = {kills}\n"),
                                      "TRIPLE", "kills")

    # template/AQS.ini

    def test_template_without_a_mapped_key(self):
        self.assertCleanError(self.build(template=lambda t: t.replace("HEADSHOT SOUNDS =", "#")),
                              "HEADSHOT SOUNDS")

    def test_template_with_a_mapped_key_twice(self):
        self.assertCleanError(self.build(template=lambda t: t + "HEADSHOT SOUNDS = x\n"),
                              "HEADSHOT SOUNDS")


if __name__ == "__main__":
    unittest.main()
