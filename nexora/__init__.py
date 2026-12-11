"""Nexora: framework to standardise the development of Python projects.

The framework is organised in components: each component is a subpackage of
``nexora`` with its own public API.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("nexora")
except PackageNotFoundError:  # pragma: no cover - source tree without installation
    __version__ = "0.0.0"

__all__ = ["__version__"]
