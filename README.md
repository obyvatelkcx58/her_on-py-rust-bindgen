# pyinterop: Rust bindings of Python packages

pyinterop generates Rust bindings of Python packages, for a Rust program that calls Python code (Rust is the host).
The bindings are those of [pyo3_bindgen](https://github.com/AndrejOrsula/pyo3_bindgen), on
[PyO3](https://pyo3.rs); pyinterop makes a crate per Python package of them, and the same ones on every machine. It
is one command, `pyinterop`, written in Python with its standard library only:

- `src/pyinterop/`, the command: it installs the tools it runs in the versions it pins (below), locks the Python
  packages of the bindings, runs the generator and writes the crates;
- `src/pyinterop/templates/binding/`, the crate of one binding.

The templates are part of the command. The bindings live in a **workspace**, a Cargo workspace of their own, which
commits what pyinterop generated for it and builds without pyinterop. [docs/](docs/README.md) shows how it all works,
in diagrams.

What pyinterop generates with, in `src/pyinterop/pins.py`:

| Tool | What for |
| --- | --- |
| pyo3_bindgen 0.6.0 | the generator; its code is for pyo3 0.30.1 alone, the `pyo3` of the workspace |
| CPython 3.12.13 | imports the Python packages for the generator: another minor version gives other bindings |
| uv 0.13.13 | installs that CPython and the Python packages |

## Install

```bash
uv tool install git+https://github.com/obyvatelkcx58/her_on-py-rust-bindgen
```

Each [release](https://github.com/obyvatelkcx58/her_on-py-rust-bindgen/releases) also has the command as one file,
`pyinterop`, which Python 3.11+ runs on any OS. From a checkout of this repository:

```bash
make build     # bin/pyinterop
make dist      # bin/dist/pyinterop: to hand out prebuilt
```

A workspace can build it from a checkout of this repository instead, as in
[A workspace Makefile](#a-workspace-makefile). To generate, pyinterop needs Python 3.11+ with pip, cargo and the
network: it installs the rest on first use, uv and pyo3_bindgen into `.tools/` of the workspace, the CPython where uv
keeps its Pythons.

## A workspace

The files a workspace writes itself:

| File | What |
| --- | --- |
| `pyinterop.env` | its settings, `KEY=value` lines (make can include it), see below |
| `Cargo.toml` | `[workspace]` with the members (`crates/*`), `[workspace.package]` (`version`, `edition`, `license`, `rust-version`, `authors`: the generated crates inherit them), `[workspace.lints]` and `[workspace.dependencies]` with `pyo3 = { version = "=0.30.1", features = ["auto-initialize"] }` and the bindings other crates depend on |
| `.cargo/config.toml` | `[env]` with `PYTHONPATH = { value = ".python", relative = true }`: the Python packages of its tests, see [Runtime environment](#runtime-environment) |
| `<crates dir>/<lib>/bindgen.env` | the settings of a binding: its Python modules and generator arguments (`pyinterop new` writes it) |
| `<crates dir>/<lib>/requirements.txt` | the Python package of a binding, with its version (`pyinterop new` writes it) |
| `requirements.lock` | the versions of the Python packages of all bindings, and of what they require (pyinterop writes it) |
| `<crates dir>/<lib>-utils/` | hand-written Rust code on top of a binding: helpers, tests, examples |

```bash
# pyinterop.env
# <crates dir>/<lib> is a binding, the crate <prefix><lib>.
PYINTEROP_CRATES_DIR=crates
PYINTEROP_CRATE_PREFIX=my_py_
# Optional: <crates dir>/<dir prefix><lib> is a binding instead.
PYINTEROP_CRATE_DIR_PREFIX=my-py-
# Optional: the first line, as a comment, of the generated Rust files. A copyright notice, for one.
PYINTEROP_HEADER=Copyright 2026 Example.
# Optional: another CPython for the generator than the pinned one.
PYINTEROP_PYTHON_VERSION=3.12.13
```

With `PYINTEROP_CRATE_DIR_PREFIX` the folder of a binding is named as its crate: `<crates dir>/<dir prefix><lib>/`,
and `<crates dir>/<dir prefix><lib>-utils/` the hand-written code on top of it. `pyinterop generate` refuses a
binding folder without the prefix (one of before the setting) and names the folder it moves to.

What pyinterop generates there, which is never edited by hand:

- `<crates dir>/<lib>/`, the crate of a binding (but for `bindgen.env` and `requirements.txt`): `src/bindings.rs`
  from the generator, the rest from `templates/binding`;
- `requirements.lock`.

`.gitignore` of a workspace has `.python/`, `.tools/` and `target/`.

## Commands

They run in the root of the workspace (the folder of its `pyinterop.env`), or with `-C <workspace>`:

```bash
pyinterop new [--module <module>]... <lib> <requirement> [<generator argument>...]
pyinterop generate [<lib>...]
pyinterop env
pyinterop bindgen <generator argument>...      # the generator alone: pyinterop bindgen --help
pyinterop version
```

`pyinterop new` adds a binding, or binds another version of its package or with other arguments: it writes
`requirements.txt` and `bindgen.env` of `<crates dir>/<lib>/`, locks the Python packages and generates the binding.
`<lib>` names the folder and the crate (after their prefixes). `<requirement>` is what pip takes: a package with its
version and extras, or a wheel or a folder of the workspace (its path from the root). The Python module to bind is
`<lib>`, or each `--module`, with its submodules. The generator arguments go to its `bindgen.env`:

```bash
pyinterop new --module sunspec2 pysunspec2 'pysunspec2==1.3.7' --blocklist-name tests --include-private
```

```bash
# bindgen.env
PY_MODULES=sunspec2

# The arguments of the generator, an option and its value per line (`pyinterop bindgen --help`).
--blocklist-name tests
--include-private
```

`pyinterop generate` writes the bindings (all of them, or the given ones) again from their `bindgen.env` and
`requirements.txt`, after a change of pyinterop; it writes only the files that change.
`target/pyinterop/<lib>/report.json` lists what the generator bound, `pyo3_bindgen.log` what it warned about.

`pyinterop env` installs the Python packages of `requirements.lock` into `.python/` of the workspace, for its
`cargo test` and `cargo run`: see [Runtime environment](#runtime-environment).

### The Python packages

`requirements.lock` has the version of every Python package the bindings need. The generator imports these, and the
tests run with them: the output does not depend on the day a package it requires is released. `pyinterop new` adds to
the lock what its package needs and keeps the versions that are there. To upgrade them all, delete the file and run
`pyinterop generate`.

uv installs them, from PyPI; it does not read `pip.conf`. A private index goes into `~/.config/uv/uv.toml`, with its
credentials in `UV_INDEX_<NAME>_USERNAME` and `UV_INDEX_<NAME>_PASSWORD`:

```toml
[[index]]
name = "my-index"
url = "https://example.com/pypi/simple/"
```

### A workspace Makefile

A target per binding keeps its arguments: it generates the binding again, for the next version of the package. The
CLI can come from a checkout of this repository, or from a release:

```make
include pyinterop.env

PYTHON ?= python3
PYINTEROP_ENGINE ?= ../pyinterop
PYINTEROP := $(PYTHON) target/bin/pyinterop
MYLIB_VERSION ?= 1.2.3
export PYTHON

pyinterop:
	$(MAKE) -s -C $(PYINTEROP_ENGINE) build BIN=$(abspath target/bin/pyinterop)

python-env: pyinterop
	$(PYINTEROP) env

bindings: pyinterop
	$(PYINTEROP) generate $(LIB)

generate-mylib-bindings: pyinterop
	$(PYINTEROP) new mylib 'mylib[extra]==$(MYLIB_VERSION)' --blocklist-name tests
```

## Using the bindings

A program depends on the crate of a binding, and uses the pyo3 it re-exports:

```toml
[dependencies]
my_py_mylib = "..."
```

```rust
use my_py_mylib::{mylib, pyo3::{PyResult, Python}};

fn main() -> PyResult<()> {
    Python::attach(|py| {
        // mylib.client.connect(url) in Python
        let client = mylib::client::connect(py, "https://example.com")?;
        Ok(())
    })
}
```

The module tree mirrors the Python one: `mylib.a.b.c` is `mylib::a::b::c`, and every call takes the `py` token. The
README of [pyo3_bindgen](https://github.com/AndrejOrsula/pyo3_bindgen) has what Python becomes in Rust. Besides:

- `py_class::<T>(py)` of a binding crate is the Python class of a generated type, for a Python API that takes a class
  as an argument;
- a function or a variable of a Python module is there in a fresh interpreter too: pyinterop makes the bindings
  import the submodule they use (pyo3_bindgen 0.6 looks `pkg.sub` up as the attribute `sub` of `pkg`, which Python
  sets only once `pkg.sub` has been imported).

## Runtime environment

The bindings call an embedded Python interpreter: the one pyo3 is built for (`PYO3_PYTHON`, else `python3`), with a
shared libpython. It need not be the CPython of the generator, but one of its minor version (3.12) or newer:
`requirements.lock` is for those. The process must find:

- the Python packages of the bindings, on `PYTHONPATH`. `pyinterop env` installs them for that Python (`PYTHON`, else
  `PYO3_PYTHON`, else `python3`) into `.python/` of the workspace, where the `[env]` of its `.cargo/config.toml` puts
  them for `cargo test` and `cargo run`. A virtual environment alone does not do: an embedded interpreter ignores it;
- the libpython of that Python, when it is none of the system (uv, pyenv):
  `export LD_LIBRARY_PATH=$(python3 -c 'import sysconfig; print(sysconfig.get_config_var("LIBDIR"))')`.

## The generator

`pyinterop bindgen --help` lists the arguments of pyo3_bindgen. Those a binding takes most:

| Argument | What |
| --- | --- |
| `--blocklist-name <name>` | a Python name to leave out everywhere; the first one replaces the names left out by default (`builtins`, `testing`, `tests`, `test`) |
| `--include-private` | bind the `_private` modules and attributes too: for a package that keeps its code there |
| `--no-traverse-submodules` | bind the modules alone, without their submodules |
| `--root <path>` | bind only this function, class or module (`mylib.client.connect`), and the types it uses |

pyinterop itself passes `--module-name` (the `PY_MODULES` of `bindgen.env`), `--output` and `--report`.

## Development

```bash
make test        # the tests of the CLI: they need Python alone
make e2e         # generate the binding of tests/testdata/workspace/greetings and run its Rust tests
make fmt         # format the Python code
make lint        # the formatting, the lints of Ruff and mypy
```

- Python standard library only: the CLI has no dependencies. `make fmt` and `make lint` run Ruff and mypy with uvx.
- The output is deterministic: generating again without changes writes no file, on any machine. Whatever it depends
  on is pinned, in `src/pyinterop/pins.py` or in the `requirements.lock` of the workspace.
- A change of the generated code bumps `__version__` of `src/pyinterop/__init__.py`, written into every generated
  `bindings.rs`.
- pyo3_bindgen and the pyo3 its code is for change together, in `src/pyinterop/pins.py`, in this README and in the
  `Cargo.toml` of `tests/testdata/workspace` (a test checks them).
- `make e2e` is the test of a change of a pinned version, of the generator or of a template: `make test` runs neither
  uv nor pyo3_bindgen.
- [docs/](docs/README.md) describes how it works in Mermaid diagrams: a change of a mechanism changes its page.
- A release is a tag `vX.Y.Z` (its section of this CHANGELOG.md, `__version__`): the release workflow tests, builds
  `make dist` and attaches the command to a GitHub release.

## Author

Klaudiusz Czapla <klaudiusz.czapla.88@gmail.com>

## License

[Apache License 2.0](LICENSE)
