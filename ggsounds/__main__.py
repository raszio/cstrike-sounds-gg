"""Command line: python3 -m ggsounds <command> [--root DIR]."""

import argparse
import pathlib
import sys

from . import audio, build, catalog, cut, listen, ui

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=pathlib.Path, default=DEFAULT_ROOT,
                        help="project root (default: this repo)")
    parser = argparse.ArgumentParser(prog="ggsounds")
    sub = parser.add_subparsers(dest="command", required=True)
    # Each module's add_command(sub, common) adds its commands; a command's func may return
    # an exit code (None means 0).
    build.add_command(sub, common)
    cut.add_command(sub, common)
    listen.add_command(sub, common)
    ui.add_command(sub, common)
    args = parser.parse_args(argv)
    try:
        return args.func(args) or 0
    except (audio.ToolMissing, audio.RenderError, build.BuildError, catalog.CatalogError,
            cut.CutError, listen.ListenError, ui.UiError) as e:
        for line in str(e).splitlines():
            print(f"error: {line}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
