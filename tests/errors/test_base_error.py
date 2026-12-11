import copy
import pickle

import pytest

from nexora.errors import BaseError


class DerivedError(BaseError):
    """Error derived from the base error, defined only for the tests."""


class MessageOnlyError(BaseError):
    """Error with a fixed code and its own constructor, defined only for the tests."""

    def __init__(self, message: str) -> None:
        super().__init__("message_only", message)


def test_exposes_code_and_message() -> None:
    error = BaseError("resource_not_found", "The resource does not exist")

    assert error.code == "resource_not_found"
    assert error.message == "The resource does not exist"


def test_text_representation_is_the_message() -> None:
    error = BaseError("resource_not_found", "The resource does not exist")

    assert str(error) == "The resource does not exist"


@pytest.mark.parametrize("attribute", ["code", "message"])
def test_code_and_message_are_read_only(attribute: str) -> None:
    error = BaseError("resource_not_found", "The resource does not exist")

    with pytest.raises(AttributeError):
        setattr(error, attribute, "other")

    assert error.code == "resource_not_found"
    assert error.message == "The resource does not exist"


def test_derived_error_is_caught_through_the_base_error() -> None:
    with pytest.raises(BaseError) as caught:
        raise DerivedError("derived_failure", "A derived error")

    assert isinstance(caught.value, DerivedError)
    assert caught.value.code == "derived_failure"
    assert caught.value.message == "A derived error"


def test_base_error_is_an_ordinary_exception() -> None:
    assert issubclass(BaseError, Exception)


@pytest.mark.parametrize("error_type", [BaseError, DerivedError])
def test_copy_and_pickle_keep_type_code_and_message(
    error_type: type[BaseError],
) -> None:
    error = error_type("some_code", "Some message")

    # The pickled data is produced by this very test, so it is trusted.
    round_trip = pickle.loads(pickle.dumps(error))  # noqa: S301
    for clone in (copy.copy(error), round_trip):
        assert type(clone) is error_type
        assert clone.code == "some_code"
        assert clone.message == "Some message"


def test_copy_and_pickle_keep_an_error_with_its_own_constructor() -> None:
    error = MessageOnlyError("Some message")

    # The pickled data is produced by this very test, so it is trusted.
    round_trip = pickle.loads(pickle.dumps(error))  # noqa: S301
    for clone in (copy.copy(error), round_trip):
        assert type(clone) is MessageOnlyError
        assert clone.code == "message_only"
        assert clone.message == "Some message"
