# Overview

pyinterop is a single command with its templates built in. A workspace keeps a few files of its own:

- `pyinterop.env`, with its settings;
- one `bindgen.env` and one `requirements.txt` per binding, with the Python modules, the generator arguments and
  the Python package.

`pyinterop new` writes the files of a binding. Everything else is generated.

## Who writes what

```mermaid
flowchart LR
    subgraph cli["pyinterop (one command)"]
        tbind["templates/binding"]
        gen["pyo3_bindgen: the generator"]
        lock["uv: the lock"]
    end
    subgraph own["the workspace"]
        env["pyinterop.env"]
        benv["crates/lib/bindgen.env"]
        req["crates/lib/requirements.txt"]
        utils["crates/lib-utils/<br/>hand-written"]
    end
    subgraph out["generated"]
        bind["binding crate crates/lib<br/>Cargo.toml, README.md, src/lib.rs, tests/smoke.rs"]
        rs["crates/lib/src/bindings.rs"]
        rlock["requirements.lock"]
    end
    env --> tbind
    tbind --> bind
    req --> lock --> rlock
    benv & rlock --> gen --> rs
    utils -.->|"depends on"| bind
```

`pyinterop generate` writes only the files whose content changes. Running it twice writes nothing the second time.

```mermaid
flowchart TD
    start["pyinterop generate [lib...]"] --> settings["read pyinterop.env, and bindgen.env<br/>and requirements.txt of each binding"]
    settings --> pyo3["check the pyo3 of the workspace:<br/>the one the generator writes code for"]
    pyo3 --> each["for each binding"]
    each --> bg["pyo3_bindgen: bindings.raw.rs and report.json<br/>in target/pyinterop/lib"]
    bg --> fix["import the submodules the bindings use"]
    fix --> tmpl["crate files from templates/binding:<br/>src/lib.rs has py_class when the bindings have classes"]
    tmpl --> rs["src/bindings.rs, with the header of the workspace"]
    rs --> each
```

`pyinterop new <lib> <requirement>` first writes `bindgen.env` and `requirements.txt` of the binding, then locks the
Python packages of all bindings again (the versions in `requirements.lock` stay), and generates the binding.

## Crates at build time

A program depends on the crate of a binding, which re-exports the pyo3 it is generated for. The Python packages are
not part of a crate: the process finds them on its `PYTHONPATH`.

```mermaid
flowchart TD
    app["a program"] --> b1["binding crate lib1"]
    app --> b2["binding crate lib2"]
    b1 & b2 --> pyo3["pyo3, one version"]
    pyo3 --> py[("libpython:<br/>the embedded interpreter")]
    py -.->|"import, at run time"| pkgs[("the Python packages<br/>on PYTHONPATH")]
```
