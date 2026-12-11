"""Tests of the package distribution data."""

from importlib import resources
from importlib.metadata import metadata, version

import nexora


def test_py_typed_marker_is_shipped() -> None:
    """The package contains the ``py.typed`` marker."""
    assert resources.files("nexora").joinpath("py.typed").is_file()


def test_version_matches_distribution() -> None:
    """``__version__`` equals the installed distribution version."""
    assert nexora.__version__ == version("nexora")


def test_metadata_declares_typing_and_urls() -> None:
    """The distribution metadata declares typing, licence and URLs."""
    data = metadata("nexora")
    classifiers = data.get_all("Classifier") or []
    assert "Typing :: Typed" in classifiers
    assert "License :: OSI Approved :: MIT License" in classifiers
    assert data.get_all("Project-URL")
