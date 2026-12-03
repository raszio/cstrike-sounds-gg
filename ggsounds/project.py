"""Where a project's inputs and output live. All paths derive from the root."""

import dataclasses
import pathlib

SOUND_SUBDIR = "gg"  # under sound/; also the prefix of every path written into AQS.ini


@dataclasses.dataclass(frozen=True)
class Project:
    root: pathlib.Path

    def __post_init__(self):
        object.__setattr__(self, "root", pathlib.Path(self.root))

    @property
    def catalog(self):
        return self.root / "catalog.toml"

    @property
    def mapping(self):
        return self.root / "mapping.toml"

    @property
    def template(self):
        return self.root / "template/AQS.ini"

    @property
    def dist(self):
        return self.root / "dist"

    @property
    def sound_dir(self):
        """dist/sound/gg/: the built WAVs, and nothing else."""
        return self.dist / "sound" / SOUND_SUBDIR
