import secrets
import threading
import time
from typing import ClassVar
from uuid import UUID


class IdentifierGenerator:
    """Creates the unique identifiers that the application assigns to its data.

    The identifiers are UUID version 7 of RFC 9562: 48 bits of Unix time in
    milliseconds, the version, a 12-bit counter, the variant and random bits. The
    class has no instance and needs no configuration: every method is static.

    Identifiers created by the same process are unique and strictly increasing, also
    within the same millisecond, across threads and when the system clock goes
    backwards, so sorting them gives the order of creation. The order between
    processes is only guaranteed to the millisecond.
    """

    _COUNTER_LIMIT: ClassVar[int] = 1 << 12
    _lock: ClassVar[threading.Lock] = threading.Lock()
    _last_counter: ClassVar[int] = 0
    _last_milliseconds: ClassVar[int] = 0

    @staticmethod
    def uuid7() -> UUID:
        """Create a UUID version 7.

        Returns:
            A new identifier, greater than every one created before by this process.
        """
        milliseconds, counter = IdentifierGenerator._next_position()
        value = (
            (milliseconds << 80)
            | (0x7 << 76)
            | (counter << 64)
            | (0b10 << 62)
            | secrets.randbits(62)
        )
        return UUID(int=value)

    @staticmethod
    def _next_position() -> tuple[int, int]:
        now = time.time_ns() // 1_000_000
        with IdentifierGenerator._lock:
            if now > IdentifierGenerator._last_milliseconds:
                IdentifierGenerator._last_milliseconds = now
                # Start below half of the range, to leave room to count.
                IdentifierGenerator._last_counter = secrets.randbelow(
                    IdentifierGenerator._COUNTER_LIMIT // 2
                )
            else:
                IdentifierGenerator._last_counter += 1
                if (
                    IdentifierGenerator._last_counter
                    >= IdentifierGenerator._COUNTER_LIMIT
                ):
                    IdentifierGenerator._last_milliseconds += 1
                    IdentifierGenerator._last_counter = 0
            return (
                IdentifierGenerator._last_milliseconds,
                IdentifierGenerator._last_counter,
            )
