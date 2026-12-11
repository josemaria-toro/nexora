from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "nexora"


def test_the_components_hang_directly_from_nexora() -> None:
    assert not (PACKAGE_ROOT / "accelerate").exists()


def test_every_directory_under_nexora_is_a_package() -> None:
    directories = [
        directory
        for directory in sorted(PACKAGE_ROOT.iterdir())
        if directory.is_dir() and directory.name != "__pycache__"
    ]

    assert directories
    assert [d.name for d in directories if not (d / "__init__.py").is_file()] == []
