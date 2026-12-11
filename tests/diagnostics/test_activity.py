import asyncio
import contextvars
import logging
import secrets
import threading
from datetime import timedelta

import pytest

from nexora.diagnostics import (
    Activity,
    ActivityContext,
    ActivityTraceFlags,
)
from tests.fakes.fake_utc_clock import FakeUtcClock

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
SPAN_ID = "00f067aa0ba902b7"
REMOTE = ActivityContext(TRACE_ID, SPAN_ID, ActivityTraceFlags.NONE, "vendor=1")


def test_a_root_activity_starts_a_new_trace() -> None:
    activity = Activity("root")

    assert len(activity.trace_id) == 32
    assert len(activity.span_id) == 16
    assert activity.parent_span_id is None
    assert activity.parent is None
    assert activity.trace_flags == ActivityTraceFlags.RECORDED
    assert activity.trace_state is None
    assert activity.operation_name == "root"


def test_identifiers_are_random_and_never_all_zeros() -> None:
    activities = [Activity("a") for _ in range(50)]

    assert len({a.trace_id for a in activities}) == 50
    assert len({a.span_id for a in activities}) == 50
    assert all(a.trace_id.strip("0") and a.span_id.strip("0") for a in activities)


def test_an_activity_continues_an_external_trace() -> None:
    activity = Activity("request", REMOTE)

    assert activity.trace_id == TRACE_ID
    assert activity.parent_span_id == SPAN_ID
    assert activity.span_id != SPAN_ID
    assert activity.trace_flags == ActivityTraceFlags.NONE
    assert activity.trace_state == "vendor=1"
    assert activity.parent is None


def test_an_activity_continues_the_trace_of_a_parsed_header() -> None:
    header = f"00-{TRACE_ID}-{SPAN_ID}-01"

    activity = Activity("request", ActivityContext.parse(header))

    assert activity.trace_id == TRACE_ID
    assert activity.parent_span_id == SPAN_ID


def test_a_child_of_the_current_activity() -> None:
    with Activity("parent", REMOTE) as parent:
        child = Activity("child")

    assert child.trace_id == parent.trace_id
    assert child.parent_span_id == parent.span_id
    assert child.span_id != parent.span_id
    assert child.parent is parent
    assert child.trace_flags == ActivityTraceFlags.NONE
    assert child.trace_state == "vendor=1"


def test_an_explicit_parent_wins_over_the_current_activity() -> None:
    with Activity("current"):
        activity = Activity("request", REMOTE)

    assert activity.trace_id == TRACE_ID
    assert activity.parent is None


def test_the_context_of_an_activity_is_ready_for_an_outgoing_header() -> None:
    activity = Activity("request", REMOTE)

    context = activity.context

    assert context.trace_id == TRACE_ID
    assert context.span_id == activity.span_id
    assert context.trace_flags == ActivityTraceFlags.NONE
    assert context.trace_state == "vendor=1"
    assert context.to_traceparent() == f"00-{TRACE_ID}-{activity.span_id}-00"


def test_the_trace_state_reaches_the_children_unchanged() -> None:
    with Activity("a", REMOTE), Activity("b"):
        c = Activity("c")

    assert c.trace_state == "vendor=1"


def test_the_activity_is_current_inside_the_block_only() -> None:
    assert Activity.current() is None

    with Activity("op") as activity:
        assert Activity.current() is activity

    assert Activity.current() is None


def test_times_and_duration_are_recorded() -> None:
    clock = FakeUtcClock()
    activity = Activity("op", clock=clock)
    assert activity.start_time is None
    assert activity.end_time is None
    assert activity.duration == timedelta(0)

    with activity:
        started = clock()
        assert activity.start_time == started
        assert activity.end_time is None
        assert activity.duration == timedelta(0)
        clock.advance(timedelta(seconds=2, milliseconds=500))

    assert activity.start_time == started
    assert activity.end_time == clock()
    assert activity.duration == timedelta(seconds=2, milliseconds=500)
    assert activity.start_time is not None
    assert activity.start_time.tzinfo is not None


def test_the_default_clock_gives_utc_times() -> None:
    with Activity("op") as activity:
        pass

    assert activity.start_time is not None
    assert activity.start_time.utcoffset() == timedelta(0)
    assert activity.duration >= timedelta(0)


def test_leaving_an_inner_activity_makes_the_outer_one_current() -> None:
    with Activity("outer") as outer:
        with Activity("inner") as inner:
            assert Activity.current() is inner
        assert Activity.current() is outer
    assert Activity.current() is None


def test_an_error_in_the_block_restores_the_previous_activity_and_propagates() -> None:
    with Activity("outer") as outer:
        with pytest.raises(ValueError, match="boom"), Activity("inner"):
            raise ValueError("boom")

        assert Activity.current() is outer


def test_an_activity_can_only_be_started_once() -> None:
    activity = Activity("op")
    with activity:
        pass

    with pytest.raises(RuntimeError, match="already been started"), activity:
        pass


def test_starting_and_stopping_are_logged_at_debug_with_the_identifiers(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG), Activity("op") as activity:
        pass

    assert [r.levelno for r in caplog.records] == [logging.DEBUG, logging.DEBUG]
    assert all(activity.trace_id in r.getMessage() for r in caplog.records)


async def test_concurrent_tasks_see_only_their_own_activity() -> None:
    seen: dict[str, Activity | None] = {}
    gate = asyncio.Event()

    async def request(name: str) -> None:
        with Activity(name) as activity:
            await gate.wait()
            await asyncio.sleep(0)
            seen[name] = Activity.current()
            assert Activity.current() is activity

    tasks = [asyncio.create_task(request(f"request-{i}")) for i in range(5)]
    await asyncio.sleep(0)
    gate.set()
    await asyncio.gather(*tasks)

    assert {name: a.operation_name for name, a in seen.items() if a} == {
        f"request-{i}": f"request-{i}" for i in range(5)
    }
    assert len({a.trace_id for a in seen.values() if a}) == 5
    assert Activity.current() is None


async def test_a_task_sees_the_activity_that_created_it() -> None:
    async def child() -> Activity:
        with Activity("child") as activity:
            assert activity.parent is parent
            return activity

    with Activity("parent") as parent:
        seen_inside = await asyncio.create_task(_current_in_task())
        child_activity = await asyncio.create_task(child())

    assert seen_inside is parent
    assert child_activity.trace_id == parent.trace_id
    assert child_activity.parent_span_id == parent.span_id


async def _current_in_task() -> Activity | None:
    return Activity.current()


async def test_activities_of_a_task_do_not_leak_to_its_creator() -> None:
    async def inner() -> None:
        with Activity("inner"):
            await asyncio.sleep(0)

    await asyncio.create_task(inner())

    assert Activity.current() is None


def test_a_new_thread_starts_without_a_current_activity() -> None:
    result: list[Activity | None] = []

    with Activity("main"):
        thread = threading.Thread(target=lambda: result.append(Activity.current()))
        thread.start()
        thread.join()

    assert result == [None]


def test_threads_do_not_see_the_activities_of_each_other() -> None:
    results: dict[str, tuple[str, str | None]] = {}
    barrier = threading.Barrier(2)

    def work(name: str) -> None:
        with Activity(name) as activity:
            barrier.wait()
            current = Activity.current()
            results[name] = (
                activity.trace_id,
                None if current is None else current.operation_name,
            )
            barrier.wait()

    threads = [threading.Thread(target=work, args=(n,)) for n in ("a", "b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results["a"][1] == "a"
    assert results["b"][1] == "b"
    assert results["a"][0] != results["b"][0]


def test_a_thread_can_continue_an_activity_with_a_copied_context() -> None:
    result: list[Activity | None] = []

    with Activity("main") as main:
        context = contextvars.copy_context()
        thread = threading.Thread(
            target=context.run, args=(lambda: result.append(Activity.current()),)
        )
        thread.start()
        thread.join()

    assert result == [main]


def test_leaving_an_activity_that_was_not_started_is_an_error() -> None:
    with pytest.raises(RuntimeError, match="has not been started"):
        Activity("op").__exit__(None, None, None)


def test_an_all_zero_identifier_is_generated_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values = iter(["0" * 32, "1" * 32, "0" * 16, "2" * 16])
    monkeypatch.setattr(secrets, "token_hex", lambda _: next(values))

    activity = Activity("op")

    assert activity.trace_id == "1" * 32
    assert activity.span_id == "2" * 16
