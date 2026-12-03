"""The docs' checkable claims: every Makefile target has an example, the AQS commit matches."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def makefile_targets():
    phony = re.search(r"^\.PHONY:(.*)$", (ROOT / "Makefile").read_text(), re.M)
    return phony.group(1).split()


class DocsTest(unittest.TestCase):
    def test_every_makefile_target_has_an_example_in_the_readme(self):
        readme = (ROOT / "README.md").read_text()
        targets = makefile_targets()
        self.assertTrue(targets)
        for target in targets:
            with self.subTest(target=target):
                self.assertRegex(readme, rf"(?m)^\s*make {target}\b")

    def test_agents_md_names_the_aqs_commit_of_the_template(self):
        commit = re.search(r"commit\s+([0-9a-f]{40})\b", (ROOT / "template" / "SOURCE.txt").read_text(), re.I).group(1)
        self.assertIn(commit, (ROOT / "AGENTS.md").read_text())


if __name__ == "__main__":
    unittest.main()
