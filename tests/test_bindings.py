import tempfile
import unittest
from pathlib import Path

from pyinterop import __version__, bindings, pins
from pyinterop.bindings import Binding, argument_lines, read_binding
from pyinterop.workspace import PyinteropError, Workspace

ROOT = Path(__file__).resolve().parent.parent


class BindingsTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.workspace = Workspace(
            self.root, "crates", "my_py_", "my-py-", header="Copyright 2026 Example."
        )

    def write(self, path: str, text: str) -> None:
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def test_package(self) -> None:
        for requirement, package in {
            "mylib==1.2.3": "mylib",
            "my-lib[all, cli] >= 1.2 ; python_version >= '3.11'": "my-lib",
            "mylib": "mylib",
            "mylib @ https://example.com/mylib-1.0.0.tar.gz": "mylib",
            "wheels/my_lib-1.0.0-py3-none-any.whl": "my_lib",
            "./greetings": "greetings",
        }.items():
            self.assertEqual(Binding("lib", requirement, ["lib"], []).package, package)

    def test_argument_lines(self) -> None:
        args = ["--blocklist-name", "tests", "--include-private", "--root=a.b", "--root", "c"]
        self.assertEqual(
            argument_lines(args), "--blocklist-name tests\n--include-private\n--root=a.b\n--root c"
        )
        self.assertEqual(argument_lines([]), "")
        for wrong in (["tests"], ["--blocklist-name", "tests", "test"]):
            with self.assertRaisesRegex(PyinteropError, "no option"):
                argument_lines(wrong)

    def test_own_files_of_a_binding(self) -> None:
        """What `pyinterop new` writes is what `pyinterop generate` reads."""
        args = ["--blocklist-name", "tests", "--include-private"]
        binding = Binding("alpha", "alpha-lib[all]==1.2.3", ["alpha", "alpha_extras"], args)
        files = dict(bindings._render_templates(self.workspace, binding))
        for name in bindings.OWN_FILES:
            self.write(f"crates/my-py-alpha/{name}", files[name])
        self.assertEqual(read_binding(self.workspace, "alpha"), binding)

    def test_read_binding_errors(self) -> None:
        self.write("crates/my-py-alpha/bindgen.env", "PY_MODULES=alpha\nblocklist-name tests\n")
        self.write("crates/my-py-alpha/requirements.txt", "alpha==1.0.0\n")
        with self.assertRaisesRegex(PyinteropError, r"bindgen\.env:2: no setting"):
            read_binding(self.workspace, "alpha")

        self.write("crates/my-py-alpha/bindgen.env", "# no modules\n--include-private\n")
        with self.assertRaisesRegex(PyinteropError, "PY_MODULES= needs"):
            read_binding(self.workspace, "alpha")

        self.write("crates/my-py-alpha/bindgen.env", "PY_MODULES=alpha\n")
        self.write("crates/my-py-alpha/requirements.txt", "# nothing\n")
        with self.assertRaisesRegex(PyinteropError, "names no Python package"):
            read_binding(self.workspace, "alpha")

    def test_generated_files_of_a_binding(self) -> None:
        binding = Binding("alpha", "alpha-lib==1.2.3", ["alpha_mod"], [])
        files = dict(bindings._render_templates(self.workspace, binding))
        self.assertIn('name = "my_py_alpha"', files["Cargo.toml"])
        self.assertIn("Python package alpha-lib", files["Cargo.toml"])
        self.assertIn("`alpha_mod.a.b.c` is `alpha_mod::a::b::c`", files["src/lib.rs"])
        self.assertIn("`crates/my-py-alpha-utils`", files["src/lib.rs"])
        self.assertIn('py.import("alpha_mod")', files["tests/smoke.rs"])
        self.assertIn("use my_py_alpha::{alpha_mod, pyo3::Python};", files["README.md"])
        self.assertEqual(files["requirements.txt"], "alpha-lib==1.2.3\n")
        for name, text in files.items():
            self.assertNotIn("{{", text.replace("::{{", "::{"), name)

    def test_py_class_needs_the_type_marker_of_the_bindings(self) -> None:
        binding = Binding("alpha", "alpha-lib==1.2.3", ["alpha_mod"], [])
        without = dict(bindings._render_templates(self.workspace, binding, "pub mod alpha_mod {}"))
        self.assertTrue(without["src/lib.rs"].endswith('\ninclude!("bindings.rs");\n'))

        code = "pub trait PyTypeMarker: PyObjectBase {}\npub mod alpha_mod {}"
        with_marker = dict(bindings._render_templates(self.workspace, binding, code))
        self.assertIn(
            'include!("bindings.rs");\n\n/// The Python class of a generated type,',
            with_marker["src/lib.rs"],
        )
        self.assertTrue(with_marker["src/lib.rs"].endswith("?.cast_into()?)\n}\n"))

    def test_new_refuses(self) -> None:
        for lib in ("Alpha", "my-lib", "1lib", ""):
            with self.assertRaisesRegex(PyinteropError, "must match"):
                bindings.new(self.workspace, lib, "alpha==1.0.0", [], [])

        self.write("crates/my-py-alpha/Cargo.toml", "[package]\n")
        with self.assertRaisesRegex(PyinteropError, "is no binding"):
            bindings.new(self.workspace, "alpha", "alpha==1.0.0", [], [])

    def test_generate_refuses(self) -> None:
        with self.assertRaisesRegex(PyinteropError, "no bindings in crates"):
            bindings.generate(self.workspace, [])
        self.write("crates/my-py-alpha/bindgen.env", "PY_MODULES=alpha\n")
        with self.assertRaisesRegex(PyinteropError, "beta: no binding"):
            bindings.generate(self.workspace, ["beta"])

    def test_check_pyo3(self) -> None:
        with self.assertRaisesRegex(PyinteropError, "is a Cargo workspace"):
            bindings._check_pyo3(self.workspace)

        dependencies = "[workspace]\nmembers = []\n\n[workspace.dependencies]\n"
        for pyo3 in (f'pyo3 = "={pins.PYO3}"', f'pyo3 = {{ version = "={pins.PYO3}" }}'):
            self.write("Cargo.toml", f"{dependencies}{pyo3}\n")
            bindings._check_pyo3(self.workspace)
        for pyo3 in ("", 'pyo3 = "0.30"', 'pyo3 = { version = "=0.29.3" }'):
            self.write("Cargo.toml", f"{dependencies}{pyo3}\n")
            with self.assertRaisesRegex(PyinteropError, f'needs the version "={pins.PYO3}"'):
                bindings._check_pyo3(self.workspace)


class RepositoryTest(unittest.TestCase):
    """What a release takes for granted."""

    def test_the_readme_names_the_pinned_versions(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for pinned in (
            f'pyo3 = {{ version = "={pins.PYO3}"',
            f"pyo3_bindgen {pins.PYO3_BINDGEN}",
            f"CPython {pins.PYTHON}",
            f"uv {pins.UV}",
        ):
            self.assertIn(pinned, readme)

    def test_the_workspace_of_make_e2e_has_the_pinned_pyo3(self) -> None:
        bindings._check_pyo3(Workspace.open(ROOT / "tests" / "testdata" / "workspace"))

    def test_the_changelog_has_the_version(self) -> None:
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"\n## [{__version__}] - ", changelog)
        self.assertIn(f"\n[{__version__}]: https://", changelog)


if __name__ == "__main__":
    unittest.main()
