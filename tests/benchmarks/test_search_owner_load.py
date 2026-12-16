"""Fixed offered work, success criteria and wire evidence without native models."""

import json

import pytest

from benchmarks.search_owner_load import PATTERNS, QUERY, classify, schedule, summarize
from benchmarks.search_owner_results import percentiles, reconcile, verify_owner


def test_equal_work_different_spacing():
    for pattern, span in zip(PATTERNS, (1.96, 3.92, 0), strict=True):
        offers = list(schedule(pattern, 50, 3, 4))
        assert offers == list(schedule(pattern, 50, 3, 4))
        assert len(offers) == 150
        for wave in range(3):
            batch = offers[wave * 50 : (wave + 1) * 50]
            assert sorted(c for _, c in batch) == list(range(50))
            assert batch[0][0] == 4 * wave
            assert batch[-1][0] == pytest.approx(4 * wave + span)


def response(payload, error=False):
    return {
        "result": {"isError": error, "content": [{"type": "text", "text": json.dumps(payload)}]}
    }


def test_only_exact_source_and_explicit_overload_count():
    hit = dict(wing="own", source_file="rates.py", text="return 17")
    assert classify(response(dict(query=QUERY, results=[hit])), hit) == "correct"
    for hits in ([], [hit, hit], [dict(hit, wing="other")], [dict(hit, text="return 18")]):
        assert classify(response(dict(query=QUERY, results=hits)), hit) == "wrong"
    refusal = dict(error_code="unavailable", error="unavailable", retryable=True)
    assert classify(response(refusal, True), hit) == "refused"
    assert classify(response(dict(refusal, retryable=False), True), hit) == "error"
    assert classify(response(refusal), hit) == "wrong"
    assert classify({"error": {}}, hit) == "invalid"


def test_drain_misses_and_retry_do_not_inflate_fixed_rate():
    def row(client, outcome, end, attempt=0):
        return dict(client=client, outcome=outcome, end=end, attempt=attempt)

    rows = [
        row(0, "correct", 1),
        row(1, "refused", 1),
        row(1, "correct", 1.5, 1),
        row(0, "correct", 5),
        row(1, "busy", 2),
    ]
    result = summarize(rows, 2, 4)
    assert result["offered"] == 4
    assert result["wins"] == [2, 0]
    assert result["fraction"] == result["jain"] == 0.5
    assert result["correct_s"] == 0.25
    assert result["drained_s"] == 0.4
    assert result["missed"] == result["refused"] == 1
    assert percentiles([]) is None
    assert percentiles([0.2, 0.1, 0.4]) == [200, 400]


def test_join_queue_and_refusals_reject_replay():
    window = dict(
        start=10,
        time=16,
        rows=[
            dict(client=0, sent=0, end=5, outcome="correct"),
            dict(client=1, sent=0, end=2, outcome="refused"),
        ],
    )
    events = [
        dict(event="forward", uid="a", pid=1, time=10),
        dict(event="forward", uid="b", pid=2, time=10),
        dict(event="enqueue", uid="a", time=11, at=11, accepted=True),
        dict(event="enqueue", uid="b", time=11, accepted=False),
        dict(event="start", uid="a", time=13, at=13),
        dict(event="finish", uid="a", time=14, code=None, embed=0.5, cpu=2),
    ]
    hit, rejected = reconcile(window, [1, 2], events)
    assert (hit["queue"], hit["service"]) == (2, 1)
    assert rejected["refusal"] == "queue_full"
    with pytest.raises(ValueError, match="unmatched"):
        list(reconcile(window, [1, 2], [*events, dict(events[0], uid="replay")]))
    with pytest.raises(ValueError, match="missing"):
        list(reconcile(window, [1, 2], events[1:]))


def test_fails_closed_on_overlap_wider_scope_or_private_models():
    events = [
        dict(event="launch", server=False, pid=1),
        dict(event="start", uid="a"),
        dict(event="predicate", store=1, where={"wing": {"$in": ["atlas0"]}}),
        dict(event="finish", uid="a"),
        dict(event="exit", models=[], pid=1),
        dict(event="shutdown", peak_admitted=1, counts=dict(model=1, db=1)),
    ]
    verify_owner(events)
    for broken in (
        [*events[:2], events[1], *events[2:]],
        [*events[:2], dict(events[2], where=None), *events[3:]],
        [*events[:4], dict(events[4], models=["fastembed"]), events[5]],
        [*events[:5], dict(events[5], counts=dict(model=2, db=1))],
    ):
        with pytest.raises(ValueError, match="overlapping|scope|model"):
            verify_owner(broken)
