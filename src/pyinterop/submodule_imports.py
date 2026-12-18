"""Makes generated bindings import the Python submodules they use.

pyo3_bindgen 0.6 reaches the functions and variables of the module `pkg.sub` as the attribute `sub`
of `py.import("pkg")`. Python sets that attribute only once `pkg.sub` has been imported, so in a
fresh interpreter such a call fails with an AttributeError, unless `pkg/__init__.py` imports `sub`
itself.
"""

import re
from collections.abc import Container

_SUBMODULE_LOOKUP = re.compile(
    r"::pyo3::types::PyAnyMethods::getattr\(\s*"
    r'py\s*\.import\(::pyo3::intern!\(py, "(?P<package>[\w.]+)"\)\)\?\s*\.as_any\(\),\s*'
    r'::pyo3::intern!\(py, "(?P<attribute>\w+)"\),?\s*\)\?'
)


def import_submodules(code: str, modules: Container[str]) -> str:
    """Rewrites the lookup of each submodule that is one of modules, those the generator bound, into
    `py.import("pkg.sub")`. A submodule hidden by another attribute of that name in `pkg` is not
    bound as a module: its lookup stays."""

    def import_submodule(lookup: re.Match[str]) -> str:
        module = f"{lookup['package']}.{lookup['attribute']}"
        if module not in modules:
            return lookup[0]
        return f'py.import(::pyo3::intern!(py, "{module}"))?'

    # Again for nested lookups: getattr(getattr(import(a), b), c) becomes import(a.b.c).
    while (rewritten := _SUBMODULE_LOOKUP.sub(import_submodule, code)) != code:
        code = rewritten
    return code
