import copy
import pickle
from collections.abc import Callable

import pytest

from nexora.errors import (
    BaseError,
    ConfigurationError,
    ConflictError,
    NotFoundError,
    RateLimitError,
    TypeCastError,
)

COMMON_ERRORS = [
    (NotFoundError, "not_found"),
    (ConflictError, "conflict"),
    (TypeCastError, "type_cast"),
    (ConfigurationError, "configuration"),
    (RateLimitError, "rate_limit"),
]


@pytest.mark.parametrize(("error_type", "code"), COMMON_ERRORS)
def test_has_a_fixed_code_and_the_given_message(
    error_type: Callable[[str], BaseError], code: str
) -> None:
    error = error_type("Some message")

    assert error.code == code
    assert error.message == "Some message"
    assert str(error) == "Some message"


@pytest.mark.parametrize(("error_type", "code"), COMMON_ERRORS)
def test_is_caught_through_the_base_error(
    error_type: Callable[[str], BaseError], code: str
) -> None:
    with pytest.raises(BaseError) as caught:
        raise error_type("Some message")

    assert type(caught.value) is error_type
    assert caught.value.code == code


@pytest.mark.parametrize(("error_type", "code"), COMMON_ERRORS)
def test_copy_and_pickle_keep_type_code_and_message(
    error_type: Callable[[str], BaseError], code: str
) -> None:
    error = error_type("Some message")

    # The pickled data is produced by this very test, so it is trusted.
    round_trip = pickle.loads(pickle.dumps(error))  # noqa: S301
    for clone in (copy.copy(error), round_trip):
        assert type(clone) is error_type
        assert clone.code == code
        assert clone.message == "Some message"
