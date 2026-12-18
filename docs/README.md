# How pyinterop works

Diagrams of what pyinterop generates, and of what it runs to do so. The [README](../README.md) documents the
commands and the settings.

| Page | What |
| --- | --- |
| [Overview](overview.md) | the templates, the workspace and the crates: who writes what |
| [The generator](generator.md) | a Python package in, Rust bindings out: the tools, the two Pythons and the lock |

Two rules hold everywhere:

- **The output depends on pinned versions alone.** pyinterop pins the generator, the CPython that imports the
  packages and uv. The workspace locks the Python packages. Nothing comes from the machine.
- **Only generating needs pyinterop.** The generated crates are committed, and they build with cargo and Python.
