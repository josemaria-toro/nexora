from nexora.diagnostics import ActivityTraceFlags


def test_the_flags_have_the_values_of_the_standard() -> None:
    assert int(ActivityTraceFlags.NONE) == 0
    assert int(ActivityTraceFlags.RECORDED) == 1


def test_the_flags_can_be_combined_and_tested() -> None:
    flags = ActivityTraceFlags.NONE | ActivityTraceFlags.RECORDED

    assert ActivityTraceFlags.RECORDED in flags
    assert ActivityTraceFlags.RECORDED not in ActivityTraceFlags.NONE
