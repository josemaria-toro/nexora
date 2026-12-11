from nexora.errors import ArgumentError, BaseError


def test_it_has_its_fixed_code_and_the_message() -> None:
    error = ArgumentError("bad argument")

    assert error.code == "argument"
    assert error.message == "bad argument"
    assert isinstance(error, BaseError)
