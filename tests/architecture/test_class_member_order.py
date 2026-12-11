import ast
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "nexora"

_ATTRIBUTES, _INIT, _SPECIAL, _PROPERTY, _METHOD = range(5)


def _is_special(name: str) -> bool:
    """Return whether a name is a special (dunder) method name."""
    return name.startswith("__") and name.endswith("__")


def _decorator_names(node: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    """Return the simple names of the decorators of a function."""
    names: set[str] = set()
    for decorator in node.decorator_list:
        if isinstance(decorator, ast.Name):
            names.add(decorator.id)
        elif isinstance(decorator, ast.Attribute):
            names.add(decorator.attr)
    return names


def _rank(node: ast.stmt) -> tuple[int, int, str] | None:
    """Return the sort key of a class member, or ``None`` if it is not ranked.

    The key is ``(group, non_public, name)``: the group follows the guide
    (attributes, ``__init__``, special methods, properties, methods), public
    members come before the non-public ones and names are compared ignoring
    leading underscores. Property setters and deleters, nested classes and
    docstrings are not ranked.
    """
    if isinstance(node, ast.Assign | ast.AnnAssign):
        return (_ATTRIBUTES, 0, "")
    if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        return None
    name = node.name
    if name == "__init__":
        return (_INIT, 0, name)
    if _is_special(name):
        return (_SPECIAL, 0, name)
    if {"setter", "deleter"} & _decorator_names(node):
        return None
    group = _PROPERTY if "property" in _decorator_names(node) else _METHOD
    return (group, int(name.startswith("_")), name.lstrip("_"))


def _misplaced_members(path: Path) -> list[str]:
    """Return the members that are out of order in the classes of a module."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    offenders: list[str] = []
    for cls in (node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)):
        previous: tuple[int, int, str] | None = None
        previous_name = ""
        for member in cls.body:
            key = _rank(member)
            if key is None:
                continue
            name = getattr(member, "name", "<attribute>")
            if previous is not None and key < previous:
                offenders.append(
                    f"{cls.name}.{name} should come before {previous_name}"
                )
            if previous is None or key >= previous:
                previous, previous_name = key, name
    return offenders


def test_class_members_follow_the_guide_order() -> None:
    offenders = {
        str(path.relative_to(PACKAGE_ROOT.parent)): misplaced
        for path in sorted(PACKAGE_ROOT.rglob("*.py"))
        if (misplaced := _misplaced_members(path))
    }

    assert offenders == {}


def test_every_init_file_has_a_docstring() -> None:
    missing = [
        str(path.relative_to(PACKAGE_ROOT.parent))
        for path in sorted(PACKAGE_ROOT.rglob("__init__.py"))
        if not ast.get_docstring(ast.parse(path.read_text(encoding="utf-8")))
    ]

    assert missing == []


def _declared_all(path: Path) -> list[str] | None:
    """Return the names listed in ``__all__`` or ``None`` if it is absent."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.Assign | ast.AnnAssign):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        is_all = any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets)
        if is_all and isinstance(node.value, ast.List | ast.Tuple):
            return [ast.literal_eval(element) for element in node.value.elts]
    return None


def test_every_init_file_lists_a_sorted_all() -> None:
    unsorted = [
        str(path.relative_to(PACKAGE_ROOT.parent))
        for path in sorted(PACKAGE_ROOT.rglob("__init__.py"))
        if (names := _declared_all(path)) is not None and names != sorted(names)
    ]

    assert unsorted == []


def test_init_files_that_import_names_declare_all() -> None:
    missing = [
        str(path.relative_to(PACKAGE_ROOT.parent))
        for path in sorted(PACKAGE_ROOT.rglob("__init__.py"))
        if _declared_all(path) is None
        and any(
            isinstance(node, ast.Import | ast.ImportFrom)
            for node in ast.parse(path.read_text(encoding="utf-8")).body
        )
    ]

    assert missing == []
