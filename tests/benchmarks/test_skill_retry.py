"""Independent scripted search responses. Score only after collecting the live reads."""

import json

import pytest

from benchmarks.source_eval.client import gather
from benchmarks.source_eval.development.skill import first_pass, replay
from benchmarks.source_eval.score import score

QUESTION = "When do cranes unload at night?"
ANSWER = "At night the cranes unload at midnight."
OLD = "Superseded: cranes unload at night at ten."
NOISE = "The paintings are on the second floor."


def exercise(root, query, first, second, expected):
    files = {name: text for batch in (first, second) for name, text in batch.items()}
    for name, text in files.items():
        (root / name).write_text(text)

    def search(args):
        batch = first if args["query"] == query else second
        hits = [
            dict(
                wing=root.name,
                source_file=str(root / name),
                line_range=dict(start=1, end=len(text.splitlines())),
                text=text,
                similarity=0.99,
            )
            for name, text in batch.items()
        ]
        request = {"name": "mempalace_search", "arguments": args}
        return request, json.dumps({"results": hits}), hits

    before = gather("skill", root, query, "schedule", search)
    trace = replay(root, before[0])
    hits = [hit for req, resp in trace if "name" in req for hit in json.loads(resp)["results"]]
    after = trace, hits, [resp for req, resp in trace if "read" in req]
    truth = {"expected": {path: dict(start=1, end=1) for path in expected}}
    for trace, hits, packet in (before, after):
        assert not score(hits, root, files, truth)["leak"]
        rated = score(packet, root, files, truth)
        if expected:
            assert rated["evidence"]
            assert not rated["wrong"]
        else:
            assert not packet
        assert {item["source_file"] for item in packet} >= {str(root / p) for p in expected}
    return [[req.get("read", "search") for req, _ in trace] for trace, _, _ in (before, after)]


@pytest.mark.parametrize("prefix", [{}, {"past.md": OLD}])
def test_answer_without_question_at_first_or_second_rank(tmp_path, prefix):
    first = {**prefix, "dock.md": ANSWER}
    old, new = exercise(tmp_path, QUESTION, first, first, ["dock.md"])
    assert old == ["search", "search", "dock.md"]
    assert new == ["search", "dock.md"]


@pytest.mark.parametrize(
    "first",
    [
        {"past.md": OLD, "v1.md": "Rejected: " + QUESTION},
        {"v1.md": "Not tested: " + QUESTION, "past.md": OLD},
        {"unrelated.md": NOISE},
        {},
    ],
)
def test_retry_recovers_current_source(tmp_path, first):
    second = {"dock.md": QUESTION + " " + ANSWER}
    old, new = exercise(tmp_path, QUESTION, first, second, ["dock.md"])
    assert old == new
    assert new[:3] == ["search", "search", "dock.md"]


def test_missing_second_source_requires_retry_and_both_reads(tmp_path):
    query = "When do cranes unload and ferries depart?"
    first = {"dock.md": ANSWER}
    second = {"pier.md": "Ferries depart at sunrise."}
    old, new = exercise(tmp_path, query, first, second, ["dock.md", "pier.md"])
    assert old == new == ["search", "search", "dock.md", "pier.md"]


def test_no_literal_abstains_even_with_a_confident_neighbor(tmp_path):
    first = {"near.py": "crane unload failure"}
    old, new = exercise(tmp_path, "crane_unload_failure", first, first, [])
    assert old == new == ["search", "search"]


def test_exact_question_control_keeps_the_verification_read(tmp_path):
    first = {"dock.md": QUESTION + " " + ANSWER}
    old, new = exercise(tmp_path, QUESTION, first, first, ["dock.md"])
    assert old == new == ["search", "dock.md"]


def test_competing_answers_and_examples_do_not_suppress_recovery(tmp_path):
    hit = dict(
        wing=tmp_path.name,
        source_file=str(tmp_path / "dock.md"),
        line_range=dict(start=1, end=1),
        text=ANSWER,
    )
    assert first_pass(tmp_path, QUESTION, [hit | {"contains_code": True}]) is None
    assert first_pass(tmp_path, QUESTION, [hit, hit | {"text": ANSWER + " Or later."}]) is None
    assert first_pass(tmp_path, QUESTION, [hit | {"text": "Rejected plan\n" + ANSWER}]) is None
    assert first_pass(tmp_path, QUESTION, [hit | {"text": "Notes\n" * 7 + ANSWER}]) is None
    assert first_pass(tmp_path, QUESTION, [hit | {"wing": "elsewhere"}]) is None


def test_replay_refuses_to_claim_savings_if_verification_changes(tmp_path):
    with pytest.raises(ValueError, match="changed verification packet"):
        exercise(tmp_path, QUESTION, {"dock.md": ANSWER}, {"other.md": QUESTION}, ["dock.md"])


def test_history_question_keeps_its_own_source(tmp_path):
    query = "Why did the bridge close?"
    first = {"log.md": "The bridge closed in March."}
    second = {"history.md": query + " The span needed repair."}
    old, new = exercise(tmp_path, query, first, second, ["history.md"])
    assert old == new == ["search", "search", "history.md", "log.md"]


def test_packaged_and_full_guidance_agree_on_stopping():
    from pathlib import Path

    from mempalace_code.agent_plugins import SKILL_PATH, get_agent_plugin_root

    skill = get_agent_plugin_root() / SKILL_PATH
    rules = Path(__file__).resolve().parents[2] / "docs/LLM_USAGE_RULES.md"
    for path in (skill, rules):
        text = " ".join(path.read_text(encoding="utf-8").lower().split())
        assert "start with one focused search" in text
        assert "verify each needed passage against the current source" in text
        assert "once the evidence answers the whole question, stop searching" in text
        assert "missing second source" in text
        assert "exclude obsolete evidence for current claims" in text
