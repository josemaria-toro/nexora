import pytest

from nexora.errors import AuthenticationError, BaseError, IdentityProviderError


@pytest.mark.parametrize(
    ("error_type", "code"),
    [
        (IdentityProviderError, "identity_provider"),
        (AuthenticationError, "authentication"),
    ],
)
def test_each_error_has_its_fixed_code_and_the_message(
    error_type: type[IdentityProviderError | AuthenticationError], code: str
) -> None:
    error = error_type("a message")

    assert error.code == code
    assert error.message == "a message"
    assert isinstance(error, BaseError)


@pytest.mark.parametrize("error_type", [IdentityProviderError, AuthenticationError])
def test_each_error_is_caught_through_the_base_error(
    error_type: type[IdentityProviderError | AuthenticationError],
) -> None:
    with pytest.raises(BaseError) as raised:
        raise error_type("a message")

    assert type(raised.value) is error_type
