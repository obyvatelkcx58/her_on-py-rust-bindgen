/// The Python class of a generated type, for Python APIs that take a class as an argument.
pub fn py_class<T: PyTypeMarker>(
    py: pyo3::Python<'_>,
) -> pyo3::PyResult<pyo3::Bound<'_, pyo3::types::PyType>> {
    Ok(__pyo3_bindgen_resolve_py_type(py, T::PY_CLASS)?.cast_into()?)
}
