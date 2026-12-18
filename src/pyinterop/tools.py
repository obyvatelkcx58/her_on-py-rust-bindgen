"""The tools pyinterop runs, in the versions of pins.py: uv, the CPython of the generator and
pyo3_bindgen, each installed on first use; and the Python packages of the bindings."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from functools import cached_property
from pathlib import Path

from pyinterop import pins
from pyinterop.workspace import PyinteropError, Workspace, write_file

LOCK_FILE = "requirements.lock"
LOCK_HEADER = """\
# The versions of the Python packages of all bindings, written by pyinterop: the bindings are
# generated from these and tested with them. To upgrade them, delete this file and run
# `pyinterop generate`; `pyinterop new` changes only what its package needs.
"""
# In a folder of installed packages: the hash of what they are installed from, and for which Python.
_STAMP = ".stamp"


def tests_python() -> str:
    """The Python of cargo test and cargo run, the one pyo3 is built for: PYTHON, else PYO3_PYTHON,
    else python3."""
    return os.environ.get("PYTHON") or os.environ.get("PYO3_PYTHON") or "python3"


class Tools:
    """The tools of a workspace: uv and pyo3_bindgen are in its .tools, the CPython of the generator
    is where uv keeps its Pythons."""

    def __init__(self, workspace: Workspace) -> None:
        self._workspace = workspace
        self._dir = workspace.root / ".tools"

    @cached_property
    def uv(self) -> Path:
        target = self._dir / "uv"
        uv = target / "bin" / "uv"
        if uv.is_file() and _output([uv, "--version"]).split()[1] == pins.UV:
            return uv
        print(f"Installing uv {pins.UV} into {target} ...", flush=True)
        shutil.rmtree(target, ignore_errors=True)
        pip = [tests_python(), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
        _run(
            [*pip, "--no-warn-script-location", "--target", target, f"uv=={pins.UV}"],
            env={"PIP_CONFIG_FILE": os.devnull},
        )
        return uv

    @cached_property
    def python(self) -> Path:
        """The CPython of the generator: one of uv, not of the machine."""
        version = self._workspace.python_version
        # --no-bin: it stays off the PATH of the user.
        _run([self.uv, "python", "install", "--quiet", "--no-bin", version])
        return Path(_output([self.uv, "python", "find", "--managed-python", "--system", version]))

    @cached_property
    def pyo3_bindgen(self) -> Path:
        """It is linked with the libpython of the generator: a folder per minor version of it."""
        abi = "cp" + "".join(self._workspace.python_version.split(".")[:2])
        target = self._dir / f"pyo3_bindgen-{pins.PYO3_BINDGEN}-{abi}"
        binary = target / "bin" / "pyo3_bindgen"
        if not binary.is_file():
            print(f"Building pyo3_bindgen {pins.PYO3_BINDGEN} into {target} ...", flush=True)
            crate = ["--version", pins.PYO3_BINDGEN, "pyo3_bindgen_cli"]
            _run(
                ["cargo", "install", "--locked", "--root", target, *crate],
                env={"PYO3_PYTHON": str(self.python)},
                cwd=self._workspace.root,
            )
        return binary

    @property
    def tests_packages(self) -> Path:
        """The Python packages of cargo test and cargo run (`pyinterop env`)."""
        return self._workspace.root / ".python"

    @property
    def _generator_packages(self) -> Path:
        return self._workspace.root / "target" / "pyinterop" / ".python"

    def run_pyo3_bindgen(self, args: Sequence[str | Path], log: Path | None = None) -> None:
        """Runs the generator with the packages of the bindings, its messages to log."""
        packages = self._generator_packages
        self.install_packages(str(self.python), packages)
        libdir = "import sysconfig; print(sysconfig.get_config_var('LIBDIR'))"
        library_path = [_output([self.python, "-I", "-c", libdir])]
        if inherited := os.environ.get("LD_LIBRARY_PATH"):
            library_path.append(inherited)
        env = {
            "LD_LIBRARY_PATH": os.pathsep.join(library_path),
            "PYTHONPATH": str(packages),
            # Nothing of the machine in the output: no packages of the user, sets in one order.
            "PYTHONHASHSEED": "0",
            "PYTHONNOUSERSITE": "1",
        }
        _run([self.pyo3_bindgen, *args], env=env, log=log)

    def lock(self) -> None:
        """Writes requirements.lock: the packages each requirements.txt needs, keeping the versions
        it has already."""
        root = self._workspace.root
        minor = ".".join(self._workspace.python_version.split(".")[:2])
        # --universal: for any platform, and for that Python or a newer one (the tests may run it).
        resolve = ["pip", "compile", "--quiet", "--universal", "--python-version", minor]
        output = ["--no-header", "--output-file", LOCK_FILE]
        _run([self.uv, *resolve, *output, *self._requirements()], cwd=root)
        path = root / LOCK_FILE
        write_file(path, LOCK_HEADER + path.read_text(encoding="utf-8"))

    def install_packages(self, python: str, target: Path) -> None:
        """Installs the packages of requirements.lock for python into target, unless target has
        them already. A virtual environment would not do: an embedded Python ignores it."""
        root = self._workspace.root
        if not (root / LOCK_FILE).is_file():
            self.lock()
        # The requirements.txt files too: uv stops when the lock pins another version of a package
        # than one of them requires.
        files = [*self._requirements(), LOCK_FILE]
        digest = hashlib.sha256(_output([python, "-VV"]).encode())
        for file in files:
            digest.update((root / file).read_bytes())
        stamp = target / _STAMP
        if stamp.is_file() and stamp.read_text(encoding="utf-8") == digest.hexdigest():
            return
        print(f"Installing the Python packages of the bindings into {target} ...", flush=True)
        shutil.rmtree(target, ignore_errors=True)
        requirements = [arg for file in files for arg in ("--requirement", file)]
        install = ["pip", "install", "--quiet", "--python", python, "--target", str(target)]
        # In the root: the relative paths of requirements, such as a local wheel, start there.
        _run([self.uv, *install, *requirements], cwd=root)
        stamp.write_text(digest.hexdigest(), encoding="utf-8")

    def forget_packages(self) -> None:
        """Makes the next install_packages install, also into a folder that has the packages."""
        for packages in (self._generator_packages, self.tests_packages):
            (packages / _STAMP).unlink(missing_ok=True)

    def _requirements(self) -> list[str]:
        libs = self._workspace.bindings()
        if not libs:
            raise PyinteropError(f"no bindings in {self._workspace.crates_dir}")
        return [f"{self._workspace.crate_dir(lib)}/requirements.txt" for lib in libs]


def _run(
    command: Sequence[str | Path],
    *,
    env: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    log: Path | None = None,
) -> None:
    """Runs a command, its output to the terminal and, with log, its messages to that file."""
    args = [str(arg) for arg in command]
    environment = {**os.environ, **(env or {})}
    try:
        if log is None:
            status = subprocess.run(args, env=environment, cwd=cwd, check=False).returncode
        else:
            with log.open("wb") as messages:
                status = subprocess.run(
                    args, env=environment, cwd=cwd, stderr=messages, check=False
                ).returncode
    except FileNotFoundError:
        raise PyinteropError(f"{args[0]} not found") from None
    if status != 0:
        name = " ".join([Path(args[0]).name, *args[1:2]])
        raise PyinteropError(f"{name} failed (exit code {status})")


def _output(command: Sequence[str | Path]) -> str:
    args = [str(arg) for arg in command]
    try:
        return subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()
    except FileNotFoundError:
        raise PyinteropError(f"{args[0]} not found") from None
    except subprocess.CalledProcessError as error:
        raise PyinteropError(f"{' '.join(args)} failed: {error.stderr.strip()}") from None
