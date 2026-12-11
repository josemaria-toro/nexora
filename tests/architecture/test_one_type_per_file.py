import ast
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "nexora"


def _defined_types(path: Path) -> list[str]:
    """Return the names of the classes defined at module level."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [node.name for node in tree.body if isinstance(node, ast.ClassDef)]


def test_every_file_defines_at_most_one_type() -> None:
    offenders = {
        str(path.relative_to(PACKAGE_ROOT.parent)): types
        for path in sorted(PACKAGE_ROOT.rglob("*.py"))
        if len(types := _defined_types(path)) > 1
    }

    assert offenders == {}


def test_every_package_directory_has_an_init_file() -> None:
    missing = [
        str(directory.relative_to(PACKAGE_ROOT.parent))
        for directory in sorted(PACKAGE_ROOT.rglob("*"))
        if directory.is_dir()
        and directory.name != "__pycache__"
        and not (directory / "__init__.py").exists()
    ]

    assert missing == []


def _derives_from_base_error(path: Path) -> list[str]:
    """Return the classes of a module that are derived from ``BaseError``."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
        and any(
            (isinstance(base, ast.Name) and base.id.endswith("Error"))
            or (isinstance(base, ast.Attribute) and base.attr.endswith("Error"))
            for base in node.bases
        )
    ]


def test_every_error_is_defined_in_the_errors_component() -> None:
    offenders = {
        str(path.relative_to(PACKAGE_ROOT.parent)): errors
        for path in sorted(PACKAGE_ROOT.rglob("*.py"))
        if "errors" not in path.relative_to(PACKAGE_ROOT).parts
        and (errors := _derives_from_base_error(path))
    }

    assert offenders == {}
