# The generator

pyo3_bindgen imports the Python modules of a binding and writes Rust for what it finds there: modules, classes,
functions and variables. What it finds depends on the Python that imports them and on the versions of the packages.
pyinterop fixes both.

```mermaid
flowchart LR
    subgraph pins["pinned by pyinterop (pins.py)"]
        uv["uv"]
        cpy["CPython of the generator"]
        pb["pyo3_bindgen"]
    end
    subgraph ws["the workspace"]
        req["requirements.txt<br/>of each binding"]
        lock["requirements.lock"]
    end
    req -->|"uv pip compile"| lock
    uv -->|"installs"| cpy
    cpy -->|"cargo install, linked with its libpython"| pb
    lock -->|"uv pip install"| genenv["target/pyinterop/.python"]
    genenv & pb --> out["bindings.raw.rs"]
```

## The tools

pyinterop installs each tool the first time it needs it, and again when the pinned version changes.

| Tool | Where | How |
| --- | --- | --- |
| uv | `.tools/uv` of the workspace | `pip install --target` |
| the CPython of the generator | where uv keeps its Pythons | `uv python install` |
| pyo3_bindgen | `.tools/pyo3_bindgen-<version>-cp<minor>` of the workspace | `cargo install`, with `PYO3_PYTHON` set to that CPython |

pyo3_bindgen is linked with the libpython of the CPython of the generator. That is why its folder names the minor
version of it, and why pyinterop runs it with the `LD_LIBRARY_PATH` of that CPython.

## Two Pythons, one lock

```mermaid
flowchart TD
    lock["requirements.lock"]
    lock -->|"pyinterop generate"| gen["target/pyinterop/.python<br/>for the CPython of the generator"]
    lock -->|"pyinterop env"| tests[".python<br/>for the Python of pyo3: PYTHON, PYO3_PYTHON or python3"]
    gen --> bindgen["pyo3_bindgen imports the modules"]
    tests --> cargo["cargo test, cargo run:<br/>the embedded interpreter imports them"]
```

The generator runs the pinned CPython, so that the bindings are the same on every machine. A program runs the
Python that pyo3 is built for, which may be a newer one. Both get the packages of the same lock. The lock is made
for that CPython and for every newer one (`uv pip compile --universal`).

Both folders have a stamp: the hash of the Python version, of each `requirements.txt` and of the lock. pyinterop
installs the packages again only when it changes.

## From a Python module to Rust

```mermaid
flowchart TD
    py["mylib/client.py<br/>def connect(url: str) -> Client"]
    py --> raw["pyo3_bindgen: pub mod mylib { pub mod client {<br/>pub fn connect(py, p_url: &str) -> PyResult#lt;Client#gt;"]
    raw --> lookup["getattr(py.import(#quot;mylib#quot;), #quot;client#quot;)"]
    lookup -->|"mylib.client is a bound module"| fixed["py.import(#quot;mylib.client#quot;)"]
    lookup -->|"client is another attribute of mylib"| kept["stays as generated"]
```

pyo3_bindgen 0.6 reaches a function of `mylib.client` through the attribute `client` of `mylib`. Python sets that
attribute only once `mylib.client` has been imported. pyinterop rewrites the lookup into an import of the submodule,
for the modules that `report.json` lists as bound.
