from typing import Any


def _rebuild_error(error_type: type["BaseError"], args: tuple[Any, ...]) -> "BaseError":
    """Create an error without calling its constructor.

    Used to copy and unpickle errors, whose constructors may take a different
    set of arguments than the base error.
    """
    error = error_type.__new__(error_type)
    Exception.__init__(error, *args)
    return error


class BaseError(Exception):
    """Root of all the errors raised by the framework.

    The code is a stable, machine-readable text, by convention in lowercase with
    the words separated by ``_`` (for example ``configuration_not_found``). The
    message is a technical text in English. Neither of them must contain secrets
    or sensitive values.

    Args:
        code: The stable code that identifies the kind of error.
        message: The technical description of the error.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(code, message)
        self._code = code
        self._message = message

    def __reduce__(self) -> tuple[Any, ...]:
        return (_rebuild_error, (type(self), self.args), self.__dict__)

    def __str__(self) -> str:
        return self._message

    @property
    def code(self) -> str:
        """The stable code that identifies the kind of error."""
        return self._code

    @property
    def message(self) -> str:
        """The technical description of the error."""
        return self._message
