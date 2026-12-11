import copy
import pickle

import pytest

from nexora.errors import BaseError, TraceContextError


def test_has_a_fixed_code_and_the_given_message() -> None:
    error = TraceContextError("Some message")

    assert error.code == "trace_context"
    assert error.message == "Some message"
    assert str(error) == "Some message"


def test_is_caught_through_the_base_error() -> None:
    with pytest.raises(BaseError) as caught:
        raise TraceContextError("Some message")

    assert type(caught.value) is TraceContextError


def test_copy_and_pickle_keep_type_code_and_message() -> None:
    error = TraceContextError("Some message")

    for clone in (
        copy.copy(error),
        copy.deepcopy(error),
        pickle.loads(pickle.dumps(error)),  # noqa: S301 - data built by the test
    ):
        assert type(clone) is TraceContextError
        assert clone.code == "trace_context"
        assert clone.message == "Some message"
