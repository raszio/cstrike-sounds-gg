"""Command line: python3 -m ggsounds <command> [--root DIR]."""

import argparse
import pathlib
import sys

from . import audio, build, catalog, cut, listen

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent


def cmd_build(args):
    files = build.build(build.Project(args.root))
    wavs = sum(1 for rel in files if rel.endswith(".wav"))
    print(f"built {wavs} WAVs and {build.INI_PATH} into {build.Project(args.root).dist}")


def cmd_check(args):
    problems = build.check(build.Project(args.root))
    if not problems:
        print("dist/ is up to date")
        return 0
    for problem in problems:
        print(problem, file=sys.stderr)
    print("dist/ does not match catalog.toml and mapping.toml: run `make build` and commit dist/"
          " (`make build` only clears dist/sound/gg/; delete other leftovers by hand)",
          file=sys.stderr)
    return 1


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=pathlib.Path, default=DEFAULT_ROOT,
                        help="project root (default: this repo)")
    parser = argparse.ArgumentParser(prog="ggsounds")
    sub = parser.add_subparsers(dest="command", required=True)
    # Each command: sub.add_parser(name, parents=[common], ...).set_defaults(func=cmd_<name>)
    # A command may return an exit code; None means 0.
    sub.add_parser("build", parents=[common],
                   help="build dist/ from catalog.toml and mapping.toml").set_defaults(func=cmd_build)
    sub.add_parser("check", parents=[common],
                   help="fail if dist/ differs from what build would produce").set_defaults(func=cmd_check)
    cut.add_command(sub, common)
    listen.add_command(sub, common)
    args = parser.parse_args(argv)
    try:
        return args.func(args) or 0
    except (audio.ToolMissing, audio.RenderError, build.BuildError, catalog.CatalogError,
            cut.CutError, listen.ListenError) as e:
        for line in str(e).splitlines():
            print(f"error: {line}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
