# AGENTS.md

Read [README.md](README.md) first, its Development section above all.

Human-first approach: code readability, easy to maintain in the future.

- Never `git commit`, `git push` or open a pull request without being asked: the developers commit and push their
  own work, after they have reviewed the changes.
- Never run commands that change remote state (`gh`, pipelines, ...) without explicit approval.
- Python standard library only: never add a dependency without asking for approval.
- Keep it generic: nothing of a particular workspace or Python package (names, paths, headers) in the code, the
  templates or the docs; a workspace sets what is its own in its `pyinterop.env` and its generator arguments.
- Never introduce a breaking change of the generated crates or of the commands without asking for approval; when one
  is approved, it goes to [CHANGELOG.md](CHANGELOG.md).
- The output stays deterministic: generating again without changes writes no file, on any machine. A version it
  depends on is pinned in `src/pyinterop/pins.py`, or locked in the `requirements.lock` of the workspace.
- A change of the generated code bumps `__version__` of `src/pyinterop/__init__.py`. `make test` and `make lint`
  pass before a change is ready, and `make e2e` after a change of a pinned version, of the generator or of a
  template.
- Comments only where the code cannot tell the intent itself.
- No copyright header in the files of this repository, nor in the templates: a workspace gives the generated files
  its own (`PYINTEROP_HEADER`).
- A change of a mechanism (the tools, the lock of the Python packages, what a generation writes) updates its page of
  [docs/](docs/README.md): Mermaid diagrams, few sentences.
