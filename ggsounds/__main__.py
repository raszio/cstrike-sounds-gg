"""Command line: python3 -m ggsounds <command> [--root DIR]."""

import argparse
import pathlib
import sys

from . import audio, build, cut, listen

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent


def cmd_build(args):
    files = build.build(build.Project(args.root))
    wavs = sum(1 for rel in files if rel.endswith(".wav"))
    print(f"built {wavs} WAVs and {build.INI_PATH} into {build.Project(args.root).dist}")


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=pathlib.Path, default=DEFAULT_ROOT,
                        help="project root (default: this repo)")
    parser = argparse.ArgumentParser(prog="ggsounds")
    sub = parser.add_subparsers(dest="command", required=True)
    # Each command: sub.add_parser(name, parents=[common], ...).set_defaults(func=cmd_<name>)
    sub.add_parser("build", parents=[common],
                   help="build dist/ from catalog.toml and mapping.toml").set_defaults(func=cmd_build)
    cut.add_command(sub, common)
    listen.add_command(sub, common)
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except (audio.ToolMissing, audio.RenderError, cut.CutError, listen.ListenError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
