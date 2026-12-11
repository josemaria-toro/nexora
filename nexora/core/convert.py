import json
import logging
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, ClassVar, cast, get_args, get_origin, overload

from nexora.errors import TypeCastError

logger = logging.getLogger(__name__)


class Convert:
    """Converts loosely typed values to the type a component expects.

    Supported types are ``str``, ``int``, ``float``, ``bool``, ``Decimal``, ``Enum``
    and a ``list`` of any of them. The class has no state: every method is static.

    Every failure raises ``TypeCastError``. Neither the error messages nor the log
    records contain the value, so secrets are not leaked.
    """

    _FALSE_TEXTS: ClassVar[frozenset[str]] = frozenset({"false", "0", "no", "off"})
    _TRUE_TEXTS: ClassVar[frozenset[str]] = frozenset({"true", "1", "yes", "on"})

    @staticmethod
    def to[T](value: object, target: type[T]) -> T:
        """Convert a value to the requested type.

        Args:
            value: The value to convert (text, number, boolean or list).
            target: The requested type, for example ``int`` or ``list[str]``.

        Returns:
            The converted value.

        Raises:
            TypeCastError: If the value cannot be converted or the requested type is
                not supported.
        """
        logger.debug("Converting value: target=%s", target)
        converted: Any
        if target is list or get_origin(target) is list:
            arguments = get_args(target)
            converted = Convert.to_list(value, arguments[0] if arguments else str)
        elif target is bool:
            converted = Convert.to_boolean(value)
        elif target is int:
            converted = Convert.to_integer(value)
        elif target is float:
            converted = Convert.to_float(value)
        elif target is Decimal:
            converted = Convert.to_decimal(value)
        elif target is str:
            converted = Convert.to_string(value)
        elif isinstance(target, type) and issubclass(target, Enum):
            converted = Convert.to_enum(value, target)
        else:
            raise Convert._error(f"Unsupported type: {target}")
        return cast(T, converted)

    @staticmethod
    def to_boolean(value: object) -> bool:
        """Convert a value to a boolean.

        Booleans and the integers 0 and 1 are accepted. Text is true for ``true``,
        ``1``, ``yes`` and ``on``, and false for ``false``, ``0``, ``no`` and
        ``off``, ignoring case and surrounding spaces.

        Args:
            value: The value to convert.

        Returns:
            The boolean.

        Raises:
            TypeCastError: If the value is not a boolean.
        """
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        if isinstance(value, str):
            text = value.strip().lower()
            if text in Convert._TRUE_TEXTS:
                return True
            if text in Convert._FALSE_TEXTS:
                return False
        raise Convert._error("Value is not a boolean")

    @staticmethod
    def to_decimal(value: object) -> Decimal:
        """Convert a value to a decimal.

        Real numbers are taken through their textual form so that no binary noise is
        added.

        Args:
            value: The value to convert (text, integer or real number).

        Returns:
            The decimal.

        Raises:
            TypeCastError: If the value is not a decimal.
        """
        if isinstance(value, bool):
            raise Convert._error("Value is not a decimal")
        try:
            if isinstance(value, str):
                return Decimal(value.strip())
            if isinstance(value, int | float):
                return Decimal(str(value))
        except InvalidOperation:
            raise Convert._error("Value is not a decimal") from None
        raise Convert._error("Value is not a decimal")

    @staticmethod
    def to_enum[E: Enum](value: object, target: type[E]) -> E:
        """Convert a value to a member of an enumeration.

        The member is found by its name or by its value as text, ignoring
        surrounding spaces.

        Args:
            value: The value to convert.
            target: The enumeration.

        Returns:
            The member of the enumeration.

        Raises:
            TypeCastError: If there is no such member.
        """
        text = str(value).strip()
        for member in target:
            if member.name == text or str(member.value) == text:
                return member
        raise Convert._error("Value is not a member of the enumeration")

    @staticmethod
    def to_float(value: object) -> float:
        """Convert a value to a real number.

        Args:
            value: The value to convert (text, integer or real number).

        Returns:
            The real number.

        Raises:
            TypeCastError: If the value is not a number.
        """
        if isinstance(value, bool):
            raise Convert._error("Value is not a number")
        if isinstance(value, int | float):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value.strip())
            except ValueError:
                raise Convert._error("Value is not a number") from None
        raise Convert._error("Value is not a number")

    @staticmethod
    def to_integer(value: object) -> int:
        """Convert a value to an integer.

        Args:
            value: The value to convert (integer, real number with no fractional
                part, or text).

        Returns:
            The integer.

        Raises:
            TypeCastError: If the value is not an integer.
        """
        if isinstance(value, bool):
            raise Convert._error("Value is not an integer")
        if isinstance(value, int):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
        if isinstance(value, str):
            try:
                return int(value.strip())
            except ValueError:
                raise Convert._error("Value is not an integer") from None
        raise Convert._error("Value is not an integer")

    @overload
    @staticmethod
    def to_list(value: object) -> list[str]: ...

    @overload
    @staticmethod
    def to_list[T](value: object, item_type: type[T]) -> list[T]: ...

    @staticmethod
    def to_list(value: object, item_type: Any = str) -> list[Any]:
        """Convert a value to a list.

        A list, a text with a JSON list and a text with comma-separated items are
        accepted. An empty text is an empty list.

        Args:
            value: The value to convert.
            item_type: The type every item is converted to; text by default. Nested
                lists are not supported.

        Returns:
            The list with every item converted.

        Raises:
            TypeCastError: If the value is not a list, the JSON is not valid, an
                item cannot be converted or a nested list is requested.
        """
        if item_type is list or get_origin(item_type) is list:
            raise Convert._error("Nested lists are not supported")
        return [Convert.to(item, item_type) for item in Convert._items(value)]

    @staticmethod
    def to_string(value: object) -> str:
        """Convert a value to text.

        Booleans become ``true`` or ``false``.

        Args:
            value: The value to convert (text, integer, real number, decimal or
                boolean).

        Returns:
            The text.

        Raises:
            TypeCastError: If the value is not text-like.
        """
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, str | int | float | Decimal):
            return str(value)
        raise Convert._error("Value is not text")

    @staticmethod
    def _error(reason: str) -> TypeCastError:
        logger.warning("Conversion failed: reason=%s", reason)
        return TypeCastError(reason)

    @staticmethod
    def _items(value: object) -> list[object]:
        if isinstance(value, list):
            return list(value)
        if not isinstance(value, str):
            raise Convert._error("Value is not a list")
        text = value.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                raise Convert._error("Value is not a valid JSON list") from None
            return list(parsed)
        return [item.strip() for item in text.split(",")]
