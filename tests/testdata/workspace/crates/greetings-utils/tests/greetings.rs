use e2e_greetings::{
    greetings::{self, Greeter, LoudGreeter},
    py_class,
    pyo3::{PyResult, Python, types::PyTypeMethods},
};

#[test]
fn rust_calls_python() -> PyResult<()> {
    Python::attach(|py| {
        // First, while nothing has imported greetings.words yet: the bindings import it.
        assert_eq!(greetings::words::shout(py, "go")?, "GO!");
        assert_eq!(greetings::words::LOUDEST(py)?, "!!!");
        assert_eq!(greetings::hello(py, "Rust")?, "Hello, Rust!");

        assert_eq!(Greeter::new(py, "Hi")?.greet(py, "Rust")?, "Hi, Rust!");
        assert_eq!(LoudGreeter::new(py, "Hi")?.greet(py, "Rust")?, "HI, RUST!");
        let class = py_class::<LoudGreeter>(py)?;
        assert_eq!(class.name()?.to_string(), "LoudGreeter");
        Ok(())
    })
}
