from enum import IntFlag


class ActivityTraceFlags(IntFlag):
    """Trace flags of the W3C Trace Context standard.

    Attributes:
        NONE: No flag is set.
        RECORDED: The caller may have recorded the trace (the ``sampled`` bit).
    """

    NONE = 0
    RECORDED = 1
