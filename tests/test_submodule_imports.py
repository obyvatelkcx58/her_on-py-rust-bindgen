import unittest

from pyinterop.submodule_imports import import_submodules

# As pyo3_bindgen 0.6.0 writes them, with its line breaks.
FUNCTION = """\
                        &::pyo3::types::PyAnyMethods::call_method1(
                            ::pyo3::types::PyAnyMethods::getattr(
                                    py.import(::pyo3::intern!(py, "pkg.api"))?.as_any(),
                                    ::pyo3::intern!(py, "app"),
                                )?
                                .as_any(),
                            ::pyo3::intern!(py, "create_app"),
"""
VARIABLE_OF_A_NESTED_MODULE = """\
                        &::pyo3::types::PyAnyMethods::getattr(
                            ::pyo3::types::PyAnyMethods::getattr(
                                    ::pyo3::types::PyAnyMethods::getattr(
                                            py.import(::pyo3::intern!(py, "pkg"))?.as_any(),
                                            ::pyo3::intern!(py, "api"),
                                        )?
                                        .as_any(),
                                    ::pyo3::intern!(py, "app"),
                                )?
                                .as_any(),
                            ::pyo3::intern!(py, "DEBUG"),
                        )?,
"""


class ImportSubmodulesTest(unittest.TestCase):
    def test_function_of_a_submodule(self) -> None:
        self.assertEqual(
            import_submodules(FUNCTION, {"pkg", "pkg.api", "pkg.api.app"}),
            """\
                        &::pyo3::types::PyAnyMethods::call_method1(
                            py.import(::pyo3::intern!(py, "pkg.api.app"))?
                                .as_any(),
                            ::pyo3::intern!(py, "create_app"),
""",
        )

    def test_nested_submodules(self) -> None:
        self.assertEqual(
            import_submodules(VARIABLE_OF_A_NESTED_MODULE, {"pkg", "pkg.api", "pkg.api.app"}),
            """\
                        &::pyo3::types::PyAnyMethods::getattr(
                            py.import(::pyo3::intern!(py, "pkg.api.app"))?
                                .as_any(),
                            ::pyo3::intern!(py, "DEBUG"),
                        )?,
""",
        )

    def test_an_attribute_that_is_no_bound_module_stays(self) -> None:
        self.assertEqual(import_submodules(FUNCTION, {"pkg", "pkg.api"}), FUNCTION)
        # pkg.api is one, pkg.api.app is not: only the first lookup is an import.
        self.assertEqual(
            import_submodules(VARIABLE_OF_A_NESTED_MODULE, {"pkg", "pkg.api"}).count("getattr"), 2
        )


if __name__ == "__main__":
    unittest.main()
