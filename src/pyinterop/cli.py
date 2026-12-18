"""The command line of pyinterop."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import NoReturn

from pyinterop import __version__, bindings, pins
from pyinterop.tools import Tools, tests_python
from pyinterop.workspace import PyinteropError, Workspace

USAGE = """\
pyinterop generates Rust bindings of Python packages into a pyinterop workspace (README.md).

Usage:
  pyinterop [-C <workspace>] generate [<lib>...]
        generate the bindings again (all of them, or the given ones)
  pyinterop [-C <workspace>] new [--module <module>]... <lib> <requirement> [<argument>...]
        add the binding <lib> of a Python package, or bind another version of it, e.g.
        pyinterop new mylib 'mylib[extra]==1.2.3' --blocklist-name tests
        --module <module>: a Python module to bind, with its submodules (default: <lib>)
        <argument>: an argument of the generator, kept in bindgen.env of the binding
  pyinterop [-C <workspace>] env
        install the Python packages of the bindings into .python, for cargo test and cargo run
  pyinterop [-C <workspace>] bindgen <generator argument>...
        run the generator alone (pyinterop bindgen --help lists its arguments)
  pyinterop version

-C <workspace> is the root of the workspace, the folder of its pyinterop.env (default: .).
"""


class _Parser(argparse.ArgumentParser):
    def format_help(self) -> str:
        return USAGE


def main() -> NoReturn:
    sys.exit(run(sys.argv[1:]))


def run(argv: list[str]) -> int:
    parser = _Parser(prog="pyinterop")
    parser.add_argument("-C", dest="root", type=Path, default=Path(), metavar="<workspace>")
    parser.add_argument("command", choices=("generate", "new", "env", "bindgen", "version"))
    parser.add_argument("args", nargs=argparse.REMAINDER)
    options = parser.parse_args(argv)
    try:
        _run_command(options.command, options.root, options.args)
    except PyinteropError as error:
        print(f"pyinterop: {error}", file=sys.stderr)
        return 1
    return 0


def _run_command(command: str, root: Path, args: list[str]) -> None:
    parser = _Parser(prog=f"pyinterop {command}")
    match command:
        case "generate":
            parser.add_argument("libs", nargs="*", metavar="<lib>")
            options = parser.parse_args(args)
            bindings.generate(Workspace.open(root), options.libs)
        case "new":
            parser.add_argument("--module", action="append", default=[], metavar="<module>")
            parser.add_argument("lib", metavar="<lib>")
            parser.add_argument("requirement", metavar="<requirement>")
            parser.add_argument("args", nargs=argparse.REMAINDER, metavar="<generator argument>")
            options = parser.parse_args(args)
            workspace = Workspace.open(root)
            bindings.new(workspace, options.lib, options.requirement, options.module, options.args)
        case "env":
            parser.parse_args(args)
            tools = Tools(Workspace.open(root))
            tools.install_packages(tests_python(), tools.tests_packages)
        case "bindgen":
            Tools(Workspace.open(root)).run_pyo3_bindgen(args)
        case "version":
            parser.parse_args(args)
            generator = f"pyo3_bindgen {pins.PYO3_BINDGEN}, CPython {pins.PYTHON}"
            print(f"pyinterop {__version__} ({generator})")
