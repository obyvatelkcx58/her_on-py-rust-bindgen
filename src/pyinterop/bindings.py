"""Adds and generates the binding crates of a workspace."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from pyinterop import __version__, pins
from pyinterop.submodule_imports import import_submodules
from pyinterop.tools import Tools
from pyinterop.workspace import (
    BINDING_SETTINGS_FILE,
    PyinteropError,
    Workspace,
    render,
    template,
    templates,
    write_file,
)

# The files of a binding crate that belong to the workspace: only `pyinterop new` writes them.
OWN_FILES = (BINDING_SETTINGS_FILE, "requirements.txt")


@dataclass(frozen=True)
class Binding:
    lib: str
    # The pinned Python package, the first line of requirements.txt.
    requirement: str
    # The Python modules to bind, each with its submodules.
    modules: Sequence[str]
    # The arguments of pyo3_bindgen.
    args: Sequence[str]

    @property
    def package(self) -> str:
        """The name of the Python package, also that of a local wheel or folder."""
        if self.requirement.endswith(".whl"):
            return PurePosixPath(self.requirement).name.split("-")[0]
        name = re.match(r"[A-Za-z0-9][\w.-]*(?=\s*($|[\[<>=!~;@]))", self.requirement)
        return name[0] if name else PurePosixPath(self.requirement).name


def new(
    workspace: Workspace, lib: str, requirement: str, modules: Sequence[str], args: Sequence[str]
) -> None:
    """Adds the binding of a Python package, or binds another version of it or with other arguments,
    and generates it."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", lib):
        raise PyinteropError(f"{lib!r} must match [a-z][a-z0-9_]*: it names the folder and crate")
    crate_dir = workspace.crate_dir(lib)
    path = workspace.root / crate_dir
    if path.is_dir() and any(path.iterdir()) and not (path / BINDING_SETTINGS_FILE).is_file():
        raise PyinteropError(
            f"{crate_dir} exists already and is no binding (no {BINDING_SETTINGS_FILE})"
        )
    _check_pyo3(workspace)
    for name, text in _render_templates(
        workspace, Binding(lib, requirement, modules or [lib], args)
    ):
        if name in OWN_FILES:
            write_file(path / name, text)
    tools = Tools(workspace)
    tools.lock()
    # The package may be a wheel or a folder that is not the one it was: installed again.
    tools.forget_packages()
    _generate(workspace, tools, read_binding(workspace, lib))
    print(f"""
{crate_dir} is the crate {workspace.crate(lib)}, the binding of {requirement}.
Next steps for a new binding:
  - cargo test (pyinterop env installs the Python packages it needs)
  - hand-written helpers, tests and examples go to {crate_dir}-utils: {crate_dir} is generated
  - a generate-{lib}-bindings Makefile target, a README.md row and a CHANGELOG.md entry""")


def generate(workspace: Workspace, libs: Sequence[str]) -> None:
    """Generates the given bindings again (default: all of them) from their own files."""
    bindings = workspace.bindings()
    if not bindings:
        raise PyinteropError(f"no bindings in {workspace.crates_dir}: pyinterop new adds one")
    for lib in libs:
        if lib not in bindings:
            raise PyinteropError(
                f"{lib}: no binding ({workspace.crate_dir(lib)}/{BINDING_SETTINGS_FILE}): "
                "pyinterop new adds it"
            )
    _check_pyo3(workspace)
    tools = Tools(workspace)
    for lib in libs or bindings:
        _generate(workspace, tools, read_binding(workspace, lib))


def read_binding(workspace: Workspace, lib: str) -> Binding:
    """Reads the own files of a binding: bindgen.env and requirements.txt."""
    path = workspace.root / workspace.crate_dir(lib)
    settings = path / BINDING_SETTINGS_FILE
    modules: list[str] = []
    args: list[str] = []
    for number, line in _lines(settings):
        if line.startswith("-"):
            args += line.split(maxsplit=1)
        elif line.startswith("PY_MODULES="):
            modules = line.removeprefix("PY_MODULES=").split()
        else:
            raise PyinteropError(f"{settings}:{number}: no setting and no generator argument")
    if not modules or not all(re.fullmatch(r"\w+(\.\w+)*", module) for module in modules):
        raise PyinteropError(f"{settings}: PY_MODULES= needs the names of Python modules")
    requirements = _lines(path / "requirements.txt")
    if not requirements:
        raise PyinteropError(f"{path / 'requirements.txt'} names no Python package")
    return Binding(lib, requirements[0][1], modules, args)


def argument_lines(args: Sequence[str]) -> str:
    """The generator arguments as lines of bindgen.env: an option and its value each."""
    lines: list[str] = []
    for arg in args:
        if arg.startswith("-"):
            lines.append(arg)
        elif lines and " " not in lines[-1]:
            lines[-1] += f" {arg}"
        else:
            raise PyinteropError(f"generator argument {arg!r}: no option (--<name> [<value>])")
    return "\n".join(lines)


def _generate(workspace: Workspace, tools: Tools, binding: Binding) -> None:
    crate_dir = workspace.crate_dir(binding.lib)
    path = workspace.root / crate_dir
    print(f"Generating {crate_dir}/src/bindings.rs from {binding.requirement} ...", flush=True)
    work_dir = workspace.root / "target" / "pyinterop" / binding.lib
    work_dir.mkdir(parents=True, exist_ok=True)
    raw = work_dir / "bindings.raw.rs"
    report = work_dir / "report.json"
    log = work_dir / "pyo3_bindgen.log"
    selection = ["--module-name", *binding.modules, *binding.args]
    try:
        tools.run_pyo3_bindgen([*selection, "--report", report, "--output", raw], log)
    except PyinteropError as error:
        if log.is_file():
            messages = [line for line in _read(log).splitlines() if " WARN " not in line]
            print("\n".join(messages[-20:]), flush=True)
        raise PyinteropError(f"{binding.lib}: {error}, see {work_dir}") from None

    generator = (
        f"// pyinterop {__version__}, pyo3_bindgen {pins.PYO3_BINDGEN}, "
        f"CPython {workspace.python_version}; Python modules: {' '.join(binding.modules)}\n\n"
    )
    bound = {module["name"] for module in json.loads(_read(report))["modules"]}
    code = import_submodules(_read(raw), bound)
    for name, text in _render_templates(workspace, binding, code):
        if name not in OWN_FILES:
            write_file(path / name, workspace.mark_generated(name, text, "templates/binding"))
    text = workspace.mark_generated("bindings.rs", generator + code, binding.requirement)
    status = "updated" if write_file(path / "src" / "bindings.rs", text) else "unchanged"
    lines = text.count("\n")
    warnings = _read(log).count(" WARN ")
    print(
        f"{binding.lib}: {crate_dir}/src/bindings.rs {status}, {lines} lines, "
        f"{warnings} generator warnings (target/pyinterop/{binding.lib}/{log.name})",
        flush=True,
    )


def _render_templates(
    workspace: Workspace, binding: Binding, bindings_code: str = ""
) -> list[tuple[str, str]]:
    """The files of the crate of a binding, of templates/binding; src/lib.rs is the one of the
    generated bindings_code."""
    # py_class is for the trait of the generated types, which pyo3_bindgen writes together with the
    # function py_class calls, and not for every package.
    has_type_marker = "pub trait PyTypeMarker" in bindings_code
    values = {
        "BINDGEN_ARGS": argument_lines(binding.args),
        "CRATE": workspace.crate(binding.lib),
        "CRATE_DIR": workspace.crate_dir(binding.lib),
        "LIB": binding.lib,
        "MODULE": binding.modules[0],
        "MODULES": " ".join(binding.modules),
        "PACKAGE": binding.package,
        "PY_CLASS": "\n" + template("py_class.rs") if has_type_marker else "",
        "REQUIREMENT": binding.requirement,
    }
    return [(name, render(text, values).rstrip("\n") + "\n") for name, text in templates("binding")]


def _check_pyo3(workspace: Workspace) -> None:
    """The generated code compiles with one version of pyo3 only, that of the workspace."""
    manifest = workspace.root / "Cargo.toml"
    if not manifest.is_file():
        raise PyinteropError(f"{manifest} not found: a pyinterop workspace is a Cargo workspace")
    dependencies = tomllib.loads(_read(manifest)).get("workspace", {}).get("dependencies", {})
    pyo3 = dependencies.get("pyo3")
    version = pyo3.get("version") if isinstance(pyo3, dict) else pyo3
    if version != f"={pins.PYO3}":
        raise PyinteropError(
            f'{manifest}: pyo3 of [workspace.dependencies] needs the version "={pins.PYO3}", the '
            f"one pyo3_bindgen {pins.PYO3_BINDGEN} generates code for, not {version!r}"
        )


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _lines(path: Path) -> list[tuple[int, str]]:
    """The lines of a settings file with their numbers, without comments and empty ones."""
    if not path.is_file():
        return []
    lines = ((number, line.strip()) for number, line in enumerate(_read(path).splitlines(), 1))
    return [(number, line) for number, line in lines if line and not line.startswith("#")]
