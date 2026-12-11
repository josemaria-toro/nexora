from nexora.errors.base_error import BaseError


class TraceContextError(BaseError):
    """Error raised when a trace context or a trace header is not valid.

    Its code is ``trace_context``. The message never contains the text of the
    header, because it is controlled by the client.

    Args:
        message: The technical description of the error.
    """

    def __init__(self, message: str) -> None:
        super().__init__("trace_context", message)
