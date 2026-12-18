"""The versions pyinterop generates with. Its output depends on them and on the requirements.lock of
the workspace alone, not on the machine: a change of one is a release of pyinterop."""

# The CPython that imports the packages and generates their bindings: another minor version gives
# other bindings (signatures, docstrings). PYINTEROP_PYTHON_VERSION of a workspace overrides it.
PYTHON = "3.12.13"

# Installs that CPython and the Python packages.
UV = "0.13.13"

# The generator, and the pyo3 its code is for: both change together.
PYO3_BINDGEN = "0.6.0"
PYO3 = "0.30.1"
