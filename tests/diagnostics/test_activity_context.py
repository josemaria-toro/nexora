import dataclasses
import logging

import pytest

from nexora.diagnostics import ActivityContext, ActivityTraceFlags
from nexora.errors import TraceContextError

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
SPAN_ID = "00f067aa0ba902b7"
HEADER = f"00-{TRACE_ID}-{SPAN_ID}-01"

INVALID_HEADERS = [
    "",
    "garbage",
    f"ff-{TRACE_ID}-{SPAN_ID}-01",
    f"00-{TRACE_ID}-{SPAN_ID}-01-extra",
    f"00-{TRACE_ID}-{SPAN_ID}-01-",
    f"00-{TRACE_ID.upper()}-{SPAN_ID}-01",
    f"00-{TRACE_ID}-{SPAN_ID.upper()}-01",
    f"00-{'0' * 32}-{SPAN_ID}-01",
    f"00-{TRACE_ID}-{'0' * 16}-01",
    f"00-{TRACE_ID[:-1]}-{SPAN_ID}-01",
    f"00-{TRACE_ID}-{SPAN_ID}-1",
    f"00-{TRACE_ID}-{SPAN_ID}-0g",
    f" {HEADER}",
    f"{HEADER} ",
    f"{HEADER}\n",
    f"01-{TRACE_ID}-{SPAN_ID}-01extra",
    f"00_{TRACE_ID}_{SPAN_ID}_01",
]


def test_a_valid_context_holds_its_values_and_is_immutable() -> None:
    context = ActivityContext(TRACE_ID, SPAN_ID)

    assert context.trace_id == TRACE_ID
    assert context.span_id == SPAN_ID
    assert context.trace_flags == ActivityTraceFlags.RECORDED
    assert context.trace_state is None
    with pytest.raises(dataclasses.FrozenInstanceError):
        context.span_id = SPAN_ID  # type: ignore[misc]


@pytest.mark.parametrize(
    ("trace_id", "span_id"),
    [
        (TRACE_ID.upper(), SPAN_ID),
        (TRACE_ID[:-1], SPAN_ID),
        (TRACE_ID + "0", SPAN_ID),
        ("g" * 32, SPAN_ID),
        ("0" * 32, SPAN_ID),
        (TRACE_ID, SPAN_ID.upper()),
        (TRACE_ID, SPAN_ID[:-1]),
        (TRACE_ID, "g" * 16),
        (TRACE_ID, "0" * 16),
        (TRACE_ID, ""),
    ],
)
def test_invalid_identifiers_are_rejected(trace_id: str, span_id: str) -> None:
    with pytest.raises(TraceContextError):
        ActivityContext(trace_id, span_id)


def test_the_standard_example_is_parsed() -> None:
    context = ActivityContext.parse(HEADER)

    assert context.trace_id == TRACE_ID
    assert context.span_id == SPAN_ID
    assert context.trace_flags == ActivityTraceFlags.RECORDED
    assert context.trace_state is None


def test_a_header_without_the_recorded_flag() -> None:
    context = ActivityContext.parse(f"00-{TRACE_ID}-{SPAN_ID}-00")

    assert context.trace_flags == ActivityTraceFlags.NONE


def test_only_the_recorded_bit_of_the_flags_is_kept() -> None:
    assert (
        ActivityContext.parse(f"00-{TRACE_ID}-{SPAN_ID}-03").trace_flags
        == ActivityTraceFlags.RECORDED
    )
    assert (
        ActivityContext.parse(f"00-{TRACE_ID}-{SPAN_ID}-02").trace_flags
        == ActivityTraceFlags.NONE
    )


def test_a_later_version_is_read_from_its_first_four_fields() -> None:
    context = ActivityContext.parse(f"01-{TRACE_ID}-{SPAN_ID}-01-more-fields")

    assert context.trace_id == TRACE_ID
    assert context.span_id == SPAN_ID
    assert ActivityContext.parse(f"fe-{TRACE_ID}-{SPAN_ID}-01").span_id == SPAN_ID


def test_the_context_is_written_with_version_00() -> None:
    assert ActivityContext(TRACE_ID, SPAN_ID).to_traceparent() == HEADER
    assert (
        ActivityContext(TRACE_ID, SPAN_ID, ActivityTraceFlags.NONE).to_traceparent()
        == f"00-{TRACE_ID}-{SPAN_ID}-00"
    )


def test_a_later_version_is_written_back_as_version_00() -> None:
    context = ActivityContext.parse(f"01-{TRACE_ID}-{SPAN_ID}-01-more")

    assert context.to_traceparent() == HEADER


def test_the_trace_state_is_carried_unchanged() -> None:
    context = ActivityContext.parse(HEADER, "vendor=opaque,other=1")

    assert context.trace_state == "vendor=opaque,other=1"


@pytest.mark.parametrize("state", [None, ""])
def test_a_missing_or_empty_trace_state_is_none(state: str | None) -> None:
    assert ActivityContext.parse(HEADER, state).trace_state is None


def test_a_trace_state_over_the_limit_is_discarded() -> None:
    members = [f"k{i}=" + "v" * 167 for i in range(3)]
    state = ",".join(members)
    assert len(state) == 512
    assert ActivityContext.parse(HEADER, state).trace_state == state
    assert ActivityContext.parse(HEADER, state + "v").trace_state is None


@pytest.mark.parametrize(
    "state",
    [
        "tenant@system=v1 , other=2",
        "a=1,\tb=2\t",
        "k=a b",
        "k=" + "v" * 256,
        "k" + "a" * 255 + "=1",
        "t" * 241 + "@" + "s" * 14 + "=1",
        "0tenant@system=1",
        ",".join(f"k{i}=v" for i in range(32)),
        "a_b-c*d/e=x",
    ],
)
def test_a_trace_state_following_the_grammar_is_carried(state: str) -> None:
    assert ActivityContext.parse(HEADER, state).trace_state == state


@pytest.mark.parametrize(
    "state",
    [
        "vendor=ok\r\nInjected: 1",
        "vendor=ok\nx=1",
        "vendor=\x00",
        "vendor=\x7f",
        "vendor=caf\u00e9",
        "ven\u00e9=1",
        "vendor",
        "vendor=",
        "vendor=a=b",
        "Vendor=1",
        "1vendor=1",
        "=1",
        "a=1,,b=2",
        "a=1,",
        ",a=1",
        "a=1;b=2",
        "k" + "a" * 256 + "=1",
        "k=" + "v" * 257,
        "tenant@" + "s" * 15 + "=1",
        "t" * 242 + "@system=1",
        "tenant@1system=1",
        "a@b@c=1",
        ",".join(f"k{i}=v" for i in range(33)),
    ],
)
def test_a_trace_state_breaking_the_grammar_is_discarded(state: str) -> None:
    assert ActivityContext.parse(HEADER, state).trace_state is None


def test_discarding_the_trace_state_does_not_log_its_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level("WARNING"):
        ActivityContext.parse(HEADER, "secret\r\nvalue")

    assert "secret" not in caplog.text


@pytest.mark.parametrize("header", INVALID_HEADERS)
def test_invalid_headers_raise_without_the_text(header: str) -> None:
    with pytest.raises(TraceContextError) as caught:
        ActivityContext.parse(header)

    assert caught.value.code == "trace_context"
    assert caught.value.__cause__ is None
    if header.strip():
        assert header not in str(caught.value)


@pytest.mark.parametrize("header", INVALID_HEADERS)
def test_try_parse_returns_nothing_for_invalid_headers(header: str) -> None:
    assert ActivityContext.try_parse(header) is None


def test_try_parse_returns_the_context_for_valid_headers() -> None:
    assert ActivityContext.try_parse(HEADER, "a=1") == ActivityContext(
        TRACE_ID, SPAN_ID, ActivityTraceFlags.RECORDED, "a=1"
    )


def test_invalid_headers_are_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    header = "recognisable-header-text"

    with caplog.at_level(logging.DEBUG):
        assert ActivityContext.try_parse(header) is None

    assert header not in caplog.text
    assert [r.levelno for r in caplog.records] == [logging.WARNING]


def test_a_round_trip_keeps_the_context() -> None:
    context = ActivityContext(TRACE_ID, SPAN_ID, ActivityTraceFlags.NONE)

    assert ActivityContext.parse(context.to_traceparent()) == context


def test_a_parsed_header_is_traced_at_debug(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        ActivityContext.parse(HEADER)

    assert [r.levelno for r in caplog.records] == [logging.DEBUG]
    assert TRACE_ID in caplog.text
