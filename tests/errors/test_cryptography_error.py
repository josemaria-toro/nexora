import copy
import pickle

import pytest

from nexora.errors import BaseError, CryptographyError


def test_has_a_fixed_code_and_the_given_message() -> None:
    error = CryptographyError("Some message")

    assert error.code == "cryptography"
    assert error.message == "Some message"
    assert str(error) == "Some message"


def test_is_caught_through_the_base_error() -> None:
    with pytest.raises(BaseError) as caught:
        raise CryptographyError("Some message")

    assert type(caught.value) is CryptographyError


def test_copy_and_pickle_keep_type_code_and_message() -> None:
    error = CryptographyError("Some message")

    for clone in (
        copy.copy(error),
        copy.deepcopy(error),
        pickle.loads(pickle.dumps(error)),  # noqa: S301 - data built by the test
    ):
        assert type(clone) is CryptographyError
        assert clone.code == "cryptography"
        assert clone.message == "Some message"
