# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-18

The first release.

### Added

- `pyinterop`, one command with the templates built in: `pyinterop new` adds a binding to a workspace,
  `pyinterop generate` writes its bindings again, `pyinterop env` installs their Python packages for the tests of the
  workspace, `pyinterop bindgen` runs the generator alone, `pyinterop version`.
- Rust bindings of Python packages from pyo3_bindgen 0.6.0 (pyo3 0.30.1), one generated crate per Python package:
  `src/bindings.rs` from the generator, the rest from the binding template; `py_class::<T>(py)`, the Python class of
  a generated type.
- Workspaces of their own, set up by `pyinterop.env`: the folder and crate prefix of the bindings, and
  `PYINTEROP_HEADER`, a first line of every generated Rust file (a copyright notice).
- The generator runs a CPython of its own, 3.12.13 (`PYINTEROP_PYTHON_VERSION` for another), not the `python3` of
  the machine: the bindings differ between minor versions of Python.
- `requirements.lock` of a workspace: the versions of the Python packages of all bindings and of what they require,
  which the generator imports and the tests run with.
- The bindings import the Python submodule of a function or variable they use: it is there in a fresh interpreter,
  where pyo3_bindgen 0.6 expects `import pkg` to have set `pkg.sub`.
- `make dist`: the CLI as one file, a Python zip application, into `bin/dist`.
- `docs/`: how pyinterop works, in Mermaid diagrams.

[0.1.0]: https://github.com/obyvatelkcx58/her_on-py-rust-bindgen/releases/tag/v0.1.0
