from __future__ import annotations

import ast
import importlib.util
import json
import sys
import urllib.error
from datetime import UTC, datetime
from email.message import Message
from pathlib import Path

import pytest


def _load(script="release_public_read"):
    name = f"{script}_test"
    path = Path(__file__).parents[1] / "scripts" / f"{script}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


public = _load()


class Response:
    def __init__(
        self,
        body: bytes,
        url: str,
        *,
        length: str | None = None,
    ) -> None:
        self._body = body
        self._url = url
        self.headers = Message()
        if length is not None:
            self.headers["Content-Length"] = length

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def geturl(self) -> str:
        return self._url

    def read(self, limit: int) -> bytes:
        return self._body[:limit]


class Opener:
    def __init__(self, responses: list[bytes | Response | BaseException]) -> None:
        self.responses = list(responses)
        self.requests = []
        self.timeouts = []

    def open(self, request, timeout):
        self.requests.append(request)
        self.timeouts.append(timeout)
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        if isinstance(response, Response):
            return response
        return Response(response, request.full_url, length=str(len(response)))


def _json(value: object) -> bytes:
    return json.dumps(value).encode()


CHECK_RUN_ID = 99_722_321_144
EXPECTED_SHA = "a" * 40


def _check_run(**updates):
    value = {
        "id": CHECK_RUN_ID,
        "name": public.MINILM_CHECK_NAME,
        "status": "completed",
        "conclusion": "failure",
        "head_sha": EXPECTED_SHA,
        "html_url": "https://github.com/ignored",
    }
    value.update(updates)
    return value


def _annotation(**updates):
    value = {
        "annotation_level": "failure",
        "title": public.MINILM_ANNOTATION_TITLE,
        "message": "ERROR: MiniLM runtime cache is unavailable",
        "path": "ignored/path",
        "raw_details": "ignored details",
    }
    value.update(updates)
    return value


def test_check_runs_uses_one_bounded_credential_free_get():
    opener = Opener([_json({"total_count": 0, "check_runs": []})])
    reader = public.PublicReader(opener)
    result = reader(public.check_runs(public.PUBLIC_REPOSITORY, "a" * 40, "release-required", 100))

    assert result.data == {"total_count": 0, "check_runs": []}
    assert result.error == ""
    assert opener.timeouts == [public.TIMEOUT_SECONDS]
    request = opener.requests[0]
    assert request.get_method() == "GET"
    assert request.get_header("User-agent") == public.USER_AGENT
    assert request.get_header("Authorization") is None
    assert request.get_header("Cookie") is None


def test_check_run_annotations_binds_two_exact_sterile_gets():
    opener = Opener([_json(_check_run()), _json([_annotation()])])
    result = public.PublicReader(opener)(
        public.check_run_annotations(public.PUBLIC_REPOSITORY, CHECK_RUN_ID, EXPECTED_SHA)
    )

    assert result.error == ""
    assert result.data == {
        "expectedSha": EXPECTED_SHA,
        "checkRunId": CHECK_RUN_ID,
        "checkName": public.MINILM_CHECK_NAME,
        "annotationLevel": "failure",
        "title": public.MINILM_ANNOTATION_TITLE,
        "message": "ERROR: MiniLM runtime cache is unavailable",
    }
    assert opener.timeouts == [public.TIMEOUT_SECONDS, public.TIMEOUT_SECONDS]
    assert [request.full_url for request in opener.requests] == [
        f"{public.GITHUB_API}/repos/{public.PUBLIC_REPOSITORY}/check-runs/{CHECK_RUN_ID}",
        f"{public.GITHUB_API}/repos/{public.PUBLIC_REPOSITORY}/check-runs/{CHECK_RUN_ID}"
        "/annotations?per_page=100&page=1",
    ]
    for request in opener.requests:
        assert request.get_method() == "GET"
        assert request.get_header("Authorization") is None
        assert request.get_header("Cookie") is None


@pytest.mark.parametrize(
    "message",
    [
        "ERROR: MiniLM compatibility current_vector_norm failed",
        "ERROR: active mempalace-code distribution is not installed",
        "ERROR: installed MiniLM runtime is unavailable",
    ],
)
def test_check_run_annotation_accepts_every_compatibility_message_prefix(message):
    evidence = public._check_run_annotation_evidence(
        [_annotation(message=message)],
        check_run_id=CHECK_RUN_ID,
        expected_sha=EXPECTED_SHA,
    )

    assert evidence["message"] == message


@pytest.mark.parametrize("check_run_id", [0, -1, 10**12 + 1, True])
def test_check_run_annotation_invalid_id_is_rejected_before_requests(check_run_id):
    opener = Opener([])
    with pytest.raises(ValueError, match="invalid check run id"):
        public.check_run_annotations(public.PUBLIC_REPOSITORY, check_run_id, EXPECTED_SHA)
    assert opener.requests == []


@pytest.mark.parametrize("expected_sha", ["a" * 39, "g" * 40, "../" + "a" * 37])
def test_check_run_annotation_invalid_sha_is_rejected_before_requests(expected_sha):
    with pytest.raises(ValueError, match="SHA"):
        public.check_run_annotations(public.PUBLIC_REPOSITORY, CHECK_RUN_ID, expected_sha)


@pytest.mark.parametrize(
    "updates",
    [
        {"head_sha": "b" * 40},
        {"name": "installed-application (ubuntu-latest, 3.11, arm64)"},
        {"status": "in_progress"},
        {"conclusion": "success"},
    ],
)
def test_check_run_annotation_rejects_stale_name_or_state_before_second_get(updates):
    opener = Opener([_json(_check_run(**updates))])
    result = public.PublicReader(opener)(
        public.check_run_annotations(public.PUBLIC_REPOSITORY, CHECK_RUN_ID, EXPECTED_SHA)
    )

    assert result.data is None
    assert "does not match" in result.error
    assert len(opener.requests) == 1


@pytest.mark.parametrize(
    "annotations",
    [
        [],
        [_annotation(annotation_level="warning")],
        [_annotation(title="Other failure")],
        [_annotation(message="WARNING: another benchmark")],
        [_annotation(message="ERROR: ")],
        [_annotation(message="MiniLM compatibility failed")],
        [_annotation(), _annotation(message="ERROR: MiniLM second failure")],
        [_annotation(message="ERROR: MiniLM" + "x" * 628)],
    ],
)
def test_check_run_annotation_requires_one_bounded_exact_match(annotations):
    opener = Opener([_json(_check_run()), _json(annotations)])
    result = public.PublicReader(opener)(
        public.check_run_annotations(public.PUBLIC_REPOSITORY, CHECK_RUN_ID, EXPECTED_SHA)
    )

    assert result.data is None
    assert "exactly one" in result.error


def test_check_run_annotation_rejects_full_page_as_incomplete():
    opener = Opener([_json(_check_run()), _json([_annotation()] * 100)])
    result = public.PublicReader(opener)(
        public.check_run_annotations(public.PUBLIC_REPOSITORY, CHECK_RUN_ID, EXPECTED_SHA)
    )

    assert result.data is None
    assert "bounded pagination limit" in result.error


@pytest.mark.parametrize(
    ("first", "second", "error"),
    [
        ({"name": public.MINILM_CHECK_NAME}, [_annotation()], "malformed evidence"),
        (_check_run(head_sha=1), [_annotation()], "malformed evidence"),
        (_check_run(), {}, "unexpected annotation response shape"),
        (_check_run(), [{"title": public.MINILM_ANNOTATION_TITLE}], "malformed evidence"),
        (_check_run(), [_annotation(message=None)], "malformed evidence"),
    ],
)
def test_check_run_annotation_rejects_malformed_declared_fields(first, second, error):
    result = public.PublicReader(Opener([_json(first), _json(second)]))(
        public.check_run_annotations(public.PUBLIC_REPOSITORY, CHECK_RUN_ID, EXPECTED_SHA)
    )
    assert result.data is None
    assert error in result.error


@pytest.mark.parametrize("response_index", [0, 1])
def test_check_run_annotation_rejects_redirects_and_oversized_bodies(response_index):
    metadata_url = f"{public.GITHUB_API}/repos/{public.PUBLIC_REPOSITORY}/check-runs/{CHECK_RUN_ID}"
    annotation_url = metadata_url + "/annotations?per_page=100&page=1"
    good: list[bytes | Response | BaseException] = [
        _json(_check_run()),
        _json([_annotation()]),
    ]
    redirected = list(good)
    redirected[response_index] = Response(b"{}", "https://example.com/elsewhere", length="2")
    oversized = list(good)
    oversized[response_index] = Response(
        b"x" * (public.JSON_LIMIT + 1),
        metadata_url if response_index == 0 else annotation_url,
    )

    redirect_result = public.PublicReader(Opener(redirected))(
        public.check_run_annotations(public.PUBLIC_REPOSITORY, CHECK_RUN_ID, EXPECTED_SHA)
    )
    oversized_result = public.PublicReader(Opener(oversized))(
        public.check_run_annotations(public.PUBLIC_REPOSITORY, CHECK_RUN_ID, EXPECTED_SHA)
    )

    assert redirect_result.error == "redirects are forbidden"
    assert oversized_result.error == "response exceeds the endpoint size limit"


@pytest.mark.parametrize(
    ("factory", "args"),
    [
        (public.check_runs, ("other/repo", "a" * 40, "release-required", 100)),
        (public.check_run_annotations, ("other/repo", CHECK_RUN_ID, EXPECTED_SHA)),
        (public.check_runs, (public.PUBLIC_REPOSITORY, "../main", "release-required", 100)),
        (public.check_runs, (public.PUBLIC_REPOSITORY, "a" * 40, "other-check", 100)),
        (public.workflow_runs, (public.PUBLIC_REPOSITORY, "Unknown", 10)),
        (
            lambda repo, workflow, limit, branch: public.workflow_runs(
                repo, workflow, limit, branch=branch
            ),
            (public.PUBLIC_REPOSITORY, "Tests", 10, "feature"),
        ),
        (public.branch_rules, (public.PUBLIC_REPOSITORY, "../main")),
        (public.branch_rules, (public.PUBLIC_REPOSITORY, "feature")),
        (public.pypi_metadata, ("other-package",)),
        (public.reviewed_upstream_head, ("other/repo", "main")),
    ],
)
def test_unsupported_targets_are_rejected_before_a_request(factory, args):
    opener = Opener([])
    with pytest.raises(ValueError, match="unsupported|invalid|SHA"):
        factory(*args)
    assert opener.requests == []


@pytest.mark.parametrize("branch", ["release/v1.16.1", "release/v1.16.1-rc3"])
def test_dependency_audit_query_accepts_only_explicit_candidate_branch(branch):
    query = public.workflow_runs(public.PUBLIC_REPOSITORY, "Dependency Audit", 30, branch=branch)
    assert query.values[3] == branch
    for workflow in ("Tests", "Publish to PyPI"):
        with pytest.raises(ValueError, match="unsupported workflow branch"):
            public.workflow_runs(public.PUBLIC_REPOSITORY, workflow, 30, branch=branch)


def test_candidate_audit_transport_sends_the_explicit_branch_filter():
    branch = "release/v1.16.1-rc3"
    opener = Opener(
        [
            _json(
                {
                    "total_count": 1,
                    "workflow_runs": [
                        {
                            "id": 1,
                            "status": "completed",
                            "conclusion": "success",
                            "event": "workflow_dispatch",
                            "head_branch": branch,
                            "head_sha": "a" * 40,
                            "updated_at": "2026-08-16T00:00:00Z",
                        }
                    ],
                }
            )
        ]
    )
    result = public.PublicReader(opener)(
        public.workflow_runs(public.PUBLIC_REPOSITORY, "Dependency Audit", 30, branch=branch)
    )
    assert result.ok
    assert result.data[0]["headBranch"] == branch
    assert result.data[0]["headSha"] == "a" * 40
    assert "branch=release%2Fv1.16.1-rc3" in opener.requests[0].full_url


def _workflow_run(run_id, **updates):
    run = {
        "id": run_id,
        "status": "completed",
        "conclusion": "failure",
        "event": "workflow_dispatch",
        "head_branch": "main",
        "head_sha": "b" * 40,
        "created_at": "2026-12-10T00:00:00Z",
        "updated_at": "2026-12-10T00:00:00Z",
    }
    run.update(updates)
    return run


@pytest.mark.parametrize("workflow", ["Dependency Audit", "Tests", "Publish to PyPI"])
def test_workflow_inventory_reads_all_pages_before_selecting_newest_candidate(
    monkeypatch, workflow
):
    branch = "main" if workflow != "Publish to PyPI" else None
    runs = [_workflow_run(run_id, head_sha=EXPECTED_SHA) for run_id in range(1, 31)]
    runs.append(
        _workflow_run(
            31,
            conclusion="success",
            head_sha=EXPECTED_SHA,
            created_at="2026-12-11T00:00:00Z",
            updated_at="2026-12-11T00:00:00Z",
        )
    )
    opener = Opener(
        [_json({"total_count": 31, "workflow_runs": page}) for page in (runs[:30], runs[30:])]
    )
    reader = public.PublicReader(opener)
    if workflow == "Dependency Audit":
        admission = _load("release_admission_checks")
        monkeypatch.setattr(admission, "_load_public_read", lambda: public)
        result = admission.check_dependency_audit_freshness(
            public.PUBLIC_REPOSITORY,
            public_read=reader,
            expected_sha=EXPECTED_SHA,
            now=datetime(2026, 12, 11, 1, tzinfo=UTC),
        )
        assert result.status == "ok", result
    else:
        status = _load("release_status_gate")
        monkeypatch.setattr(status, "_load_public_read", lambda: public)
        monkeypatch.setattr(status, "WORKFLOW_RUN_LIMIT_BY_SHA", 30)
        result = status.check_workflow_run(
            "fixture", workflow, public.PUBLIC_REPOSITORY, branch, reader, expected_sha=EXPECTED_SHA
        )
        assert result.status == "ok", result.detail
    assert len(opener.requests) == 2
    for page, request in enumerate(opener.requests, 1):
        suffix = f"?per_page=30&page={page}" + ("&branch=main" if branch else "")
        assert request.full_url == (
            f"{public.GITHUB_API}/repos/{public.PUBLIC_REPOSITORY}/actions/workflows/"
            f"{public._WORKFLOW_FILES[workflow]}/runs{suffix}"
        )
        assert request.get_method() == "GET"
        assert request.get_header("Authorization") is None
        assert request.get_header("Cookie") is None


@pytest.mark.parametrize("total", [0, 1, 30, 60])
def test_workflow_inventory_accepts_empty_single_page_and_exact_page_bound(monkeypatch, total):
    monkeypatch.setattr(public, "MAX_WORKFLOW_RUN_PAGES", 2)
    runs = [_workflow_run(run_id) for run_id in range(1, total + 1)]
    pages = [runs[offset : offset + 30] for offset in range(0, total, 30)] or [[]]
    opener = Opener([_json({"total_count": total, "workflow_runs": page}) for page in pages])
    result = public.PublicReader(opener)(
        public.workflow_runs(public.PUBLIC_REPOSITORY, "Tests", 30, branch="main")
    )
    assert result.ok, result.error
    assert len(result.data) == total
    assert len(opener.requests) == len(pages)


@pytest.mark.parametrize("workflow", ["Dependency Audit", "Tests"])
@pytest.mark.parametrize("head_branch", ["other", None])
def test_workflow_inventory_refuses_off_branch_evidence_on_later_page(workflow, head_branch):
    first = {"total_count": 31, "workflow_runs": [_workflow_run(i) for i in range(1, 31)]}
    second = {
        "total_count": 31,
        "workflow_runs": [
            _workflow_run(31, head_branch=head_branch, head_sha=EXPECTED_SHA, conclusion="success")
        ],
    }
    opener = Opener([_json(first), _json(second)])
    result = public.PublicReader(opener)(
        public.workflow_runs(public.PUBLIC_REPOSITORY, workflow, 30, branch="main")
    )
    assert result.data is None
    assert "requested branch" in result.error or "malformed item" in result.error
    assert len(opener.requests) == 2


@pytest.mark.parametrize("total", [True, -1, "31", None])
def test_workflow_inventory_rejects_invalid_total(total):
    opener = Opener([_json({"total_count": total, "workflow_runs": []})])
    result = public.PublicReader(opener)(
        public.workflow_runs(public.PUBLIC_REPOSITORY, "Tests", 30)
    )
    assert result.data is None
    assert "response shape" in result.error


@pytest.mark.parametrize(
    "problem,error",
    [
        ("changed-total", "total_count changed"),
        ("short", "complete pagination"),
        ("oversized", "complete pagination"),
        ("duplicate", "duplicate run id"),
        ("malformed-item", "non-object"),
        ("malformed-page", "response shape"),
        ("invalid-id", "invalid or duplicate run id"),
        ("invalid-json", "valid UTF-8 JSON"),
        ("offline", "public GET failed"),
    ],
)
def test_workflow_inventory_discards_partial_evidence_on_bad_later_page(problem, error):
    first = {"total_count": 31, "workflow_runs": [_workflow_run(i) for i in range(1, 31)]}
    second = {"total_count": 31, "workflow_runs": [_workflow_run(31)]}
    if problem == "changed-total":
        second["total_count"] = 32
    elif problem == "short":
        second["workflow_runs"] = []
    elif problem == "oversized":
        second["workflow_runs"].append(_workflow_run(32))
    elif problem == "duplicate":
        second["workflow_runs"] = [_workflow_run(1)]
    elif problem == "malformed-item":
        second["workflow_runs"] = [None]
    elif problem == "malformed-page":
        second["workflow_runs"] = {}
    elif problem == "invalid-id":
        second["workflow_runs"] = [_workflow_run(0)]
    response = (
        OSError("private detail")
        if problem == "offline"
        else b"not JSON"
        if problem == "invalid-json"
        else _json(second)
    )
    opener = Opener([_json(first), response])
    result = public.PublicReader(opener)(
        public.workflow_runs(public.PUBLIC_REPOSITORY, "Tests", 30)
    )
    assert result.data is None
    assert error in result.error
    assert len(opener.requests) == 2


def test_workflow_inventory_refuses_count_beyond_page_bound_before_partial_success(monkeypatch):
    monkeypatch.setattr(public, "MAX_WORKFLOW_RUN_PAGES", 2)
    opener = Opener(
        [_json({"total_count": 61, "workflow_runs": [_workflow_run(i) for i in range(1, 31)]})]
    )
    result = public.PublicReader(opener)(
        public.workflow_runs(public.PUBLIC_REPOSITORY, "Tests", 30)
    )
    assert result.data is None
    assert "bounded pagination limit" in result.error
    assert len(opener.requests) == 1


@pytest.mark.parametrize(
    "url",
    [
        "http://files.pythonhosted.org/packages/a.whl",
        "https://user@files.pythonhosted.org/packages/a.whl",
        "https://files.pythonhosted.org:444/packages/a.whl",
        "https://example.com/packages/a.whl",
        "https://files.pythonhosted.org/packages/../a.whl",
        "https://files.pythonhosted.org/packages/%2e%2e/a.whl",
        "https://files.pythonhosted.org/packages/a.whl?token=x",
    ],
)
def test_distribution_url_rejects_alternate_or_ambiguous_targets(url):
    with pytest.raises(ValueError, match="unsupported PyPI distribution URL"):
        public.pypi_distribution(url)


def test_redirect_and_oversized_body_fail_closed_with_bounded_diagnostics():
    query = public.pypi_metadata(public.PUBLIC_PACKAGE)
    expected_url = f"{public.PYPI_API}/pypi/{public.PUBLIC_PACKAGE}/json"
    redirect = public.PublicReader(
        Opener([Response(b"{}", "https://example.com/elsewhere", length="2")])
    )(query)
    oversized = public.PublicReader(
        Opener([Response(b"x" * (public.JSON_LIMIT + 1), expected_url)])
    )(query)

    assert redirect.data is None
    assert redirect.error == "redirects are forbidden"
    assert oversized.data is None
    assert oversized.error == "response exceeds the endpoint size limit"
    assert len(oversized.error) <= public.ERROR_LIMIT


def test_declared_length_and_malformed_json_fail_closed():
    query = public.pypi_metadata(public.PUBLIC_PACKAGE)
    url = f"{public.PYPI_API}/pypi/{public.PUBLIC_PACKAGE}/json"
    incomplete = public.PublicReader(Opener([Response(b"{}", url, length="3")]))(query)
    malformed = public.PublicReader(Opener([Response(b"{", url, length="1")]))(query)

    assert incomplete.error == "response length does not match Content-Length"
    assert malformed.error == "response was not valid UTF-8 JSON"


def test_workflow_and_release_adapters_preserve_predicate_schema():
    workflow = {
        "total_count": 1,
        "workflow_runs": [
            {
                "status": "completed",
                "conclusion": "success",
                "head_branch": "main",
                "head_sha": "a" * 40,
                "display_title": "test",
                "html_url": "https://github.com/run",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:01:00Z",
                "event": "push",
                "id": 42,
            }
        ],
    }
    releases = [{"tag_name": "v1.0.0", "draft": False, "prerelease": False}]
    latest = {"tag_name": "v1.0.0"}
    reader = public.PublicReader(Opener([_json(workflow), _json(releases), _json(latest)]))

    runs = reader(public.workflow_runs(public.PUBLIC_REPOSITORY, "Tests", 30)).data
    normalized_releases = reader(public.releases(public.PUBLIC_REPOSITORY, 20)).data

    assert runs == [
        {
            "status": "completed",
            "conclusion": "success",
            "headBranch": "main",
            "headSha": "a" * 40,
            "displayTitle": "test",
            "url": "https://github.com/run",
            "createdAt": "2026-01-01T00:00:00Z",
            "event": "push",
            "databaseId": 42,
            "updatedAt": "2026-01-01T00:01:00Z",
        }
    ]
    assert normalized_releases == [
        {
            "tagName": "v1.0.0",
            "isDraft": False,
            "isPrerelease": False,
            "isLatest": True,
            "publishedAt": None,
        }
    ]


def _repository_tag(name: str, sha: str) -> dict[str, object]:
    # GitHub's list-repository-tags response exposes the resolved commit SHA.
    return {
        "name": name,
        "commit": {"sha": sha, "url": f"https://api.github.com/repos/ignored/commits/{sha}"},
        "zipball_url": "https://api.github.com/repos/ignored/zipball/ignored",
        "tarball_url": "https://api.github.com/repos/ignored/tarball/ignored",
        "node_id": "ignored",
    }


def test_repository_tags_resolve_39_commit_refs_with_one_credential_free_get():
    tags = [_repository_tag(f"v1.{index}.0", f"{index + 1:040X}") for index in range(39)]
    opener = Opener([_json(tags)])
    reader = public.PublicReader(opener)

    result = reader(public.matching_version_tags(public.PUBLIC_REPOSITORY))

    assert result.data == [
        {"ref": f"refs/tags/v1.{index}.0", "sha": f"{index + 1:040x}", "type": "commit"}
        for index in range(39)
    ]
    assert result.error == ""
    assert len(opener.requests) == 1
    request = opener.requests[0]
    assert request.full_url == (
        "https://api.github.com/repos/rergards/mempalace-code/tags?per_page=100&page=1"
    )
    assert request.get_method() == "GET"
    assert request.get_header("Authorization") is None
    assert request.get_header("Cookie") is None
    assert request.get_header("Accept") == "application/vnd.github+json"
    assert request.get_header("User-agent") == public.USER_AGENT
    assert opener.timeouts == [public.TIMEOUT_SECONDS]


def test_build_opener_contains_proxy_bypass_and_redirect_refusal():
    opener = public.build_opener()
    proxy_handlers = [
        handler
        for handler in opener.handlers
        if isinstance(handler, public.urllib.request.ProxyHandler)
    ]
    redirect_handlers = [
        handler for handler in opener.handlers if isinstance(handler, public._NoRedirect)
    ]

    assert proxy_handlers == []
    assert len(redirect_handlers) == 1
    handler_names = {type(handler).__name__ for handler in opener.handlers}
    assert not handler_names & {
        "HTTPBasicAuthHandler",
        "HTTPDigestAuthHandler",
        "ProxyBasicAuthHandler",
        "ProxyDigestAuthHandler",
        "HTTPCookieProcessor",
    }


def test_ambient_credential_and_proxy_traps_do_not_change_the_opener(monkeypatch):
    for name in (
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NETRC",
        "GH_CONFIG_DIR",
        "SSH_AUTH_SOCK",
    ):
        monkeypatch.setenv(name, "must-not-be-observed")
    opener = public.build_opener()
    assert not [
        handler
        for handler in opener.handlers
        if isinstance(handler, public.urllib.request.ProxyHandler)
    ]


@pytest.mark.parametrize(
    ("query", "payload"),
    [
        (
            public.check_runs(public.PUBLIC_REPOSITORY, "a" * 40, "release-required", 100),
            {
                "total_count": 0,
                "check_runs": [
                    {
                        "name": "release-required",
                        "head_sha": "a" * 40,
                        "status": "completed",
                    }
                ],
            },
        ),
        (
            public.workflow_runs(public.PUBLIC_REPOSITORY, "Tests", 100),
            {
                "total_count": 0,
                "workflow_runs": [
                    {
                        "status": "completed",
                        "event": "push",
                        "head_branch": "main",
                        "head_sha": "a" * 40,
                        "created_at": "2026-01-01T00:00:00Z",
                        "id": 1,
                    }
                ],
            },
        ),
        (
            public.workflow_jobs(public.PUBLIC_REPOSITORY, 1),
            {
                "total_count": 0,
                "jobs": [{"name": "build", "status": "completed", "id": 1}],
            },
        ),
    ],
)
def test_counted_github_collections_require_exact_pagination_proof(query, payload):
    result = public.PublicReader(Opener([_json(payload)]))(query)
    assert result.data is None
    assert "complete pagination" in result.error


@pytest.mark.parametrize("payload", [None, {}, "tags", [None], [True], [[]]])
def test_repository_tags_reject_malformed_response_shapes(payload):
    result = public.PublicReader(Opener([_json(payload)]))(
        public.matching_version_tags(public.PUBLIC_REPOSITORY)
    )
    assert result.data is None
    assert "response shape" in result.error or "malformed item" in result.error


@pytest.mark.parametrize(
    "item",
    [
        {"name": "v1.0.0"},
        {"name": "v1.0.0", "commit": None},
        {"name": "v1.0.0", "commit": []},
        {"name": "v1.0.0", "commit": "a" * 40},
        {"name": "v1.0.0", "commit": {}},
        {"ref": "refs/tags/v1.0.0", "object": {"sha": "a" * 40, "type": "tree"}},
    ],
)
def test_repository_tags_require_the_declared_name_and_commit_shape(item):
    result = public.PublicReader(Opener([_json([item])]))(
        public.matching_version_tags(public.PUBLIC_REPOSITORY)
    )
    assert result.data is None
    assert "invalid" in result.error


@pytest.mark.parametrize("name", ["v1.0.0", "snapshot"])
@pytest.mark.parametrize("sha", [None, True, 1, [], {}, "", "a" * 39, "a" * 41, "g" * 40])
def test_repository_tags_reject_invalid_commit_shas_before_filtering(name, sha):
    result = public.PublicReader(Opener([_json([{"name": name, "commit": {"sha": sha}}])]))(
        public.matching_version_tags(public.PUBLIC_REPOSITORY)
    )
    assert result.data is None
    assert "invalid commit target" in result.error


@pytest.mark.parametrize(
    "name",
    [
        None,
        True,
        1,
        [],
        {},
        "",
        "v bad",
        "v\n",
        "v\x7f",
        "v~1",
        "v^1",
        "v:1",
        "v?",
        "v*",
        "v[1]",
        "v\\1",
        "/v1",
        "v1/",
        "v//1",
        "v1.",
        "v..1",
        "v@{1}",
        ".hidden",
        "v/.hidden",
        "v.lock",
        "v.lock/1",
    ],
)
def test_repository_tags_reject_invalid_git_ref_names(name):
    result = public.PublicReader(Opener([_json([_repository_tag(name, "a" * 40)])]))(
        public.matching_version_tags(public.PUBLIC_REPOSITORY)
    )
    assert result.data is None
    assert "invalid name" in result.error


@pytest.mark.parametrize("name", ["v1.0.0", "snapshot"])
def test_repository_tags_reject_duplicate_names_in_the_full_inventory(name):
    tags = [_repository_tag(name, "a" * 40), _repository_tag(name, "b" * 40)]
    result = public.PublicReader(Opener([_json(tags)]))(
        public.matching_version_tags(public.PUBLIC_REPOSITORY)
    )
    assert result.data is None
    assert "duplicate name" in result.error


def test_repository_tags_filter_valid_non_version_names_after_validation():
    tags = [
        _repository_tag("snapshot/review+1", "a" * 40),
        _repository_tag("v1.0.0", "b" * 40),
        _repository_tag("release-1", "c" * 40),
        _repository_tag("vnext/review+1", "d" * 40),
    ]
    result = public.PublicReader(Opener([_json(tags)]))(
        public.matching_version_tags(public.PUBLIC_REPOSITORY)
    )
    assert result.error == ""
    assert result.data == [
        {"ref": "refs/tags/v1.0.0", "sha": "b" * 40, "type": "commit"},
        {"ref": "refs/tags/vnext/review+1", "sha": "d" * 40, "type": "commit"},
    ]


@pytest.mark.parametrize(("limit", "count"), [(2, 2), (2, 3), (100, 100), (100, 101)])
def test_repository_tags_bound_the_raw_inventory_before_non_version_filtering(limit, count):
    tags = [_repository_tag(f"snapshot-{index}", "a" * 40) for index in range(count)]
    opener = Opener([_json(tags)])
    result = public.PublicReader(opener)(
        public.matching_version_tags(public.PUBLIC_REPOSITORY, limit)
    )
    assert result.data is None
    assert "bounded pagination limit" in result.error
    assert len(opener.requests) == 1
    assert opener.requests[0].full_url.endswith(f"/tags?per_page={limit}&page=1")


@pytest.mark.parametrize("limit", [True, 0, -1, 101, 1000])
def test_repository_tags_request_limit_cannot_exceed_one_api_page(limit):
    with pytest.raises(ValueError, match="invalid limit"):
        public.matching_version_tags(public.PUBLIC_REPOSITORY, limit)


def test_repository_tags_accept_an_empty_inventory_and_do_not_cache_reads():
    opener = Opener([_json([]), _json([_repository_tag("v1.0.0", "a" * 40)])])
    reader = public.PublicReader(opener)
    query = public.matching_version_tags(public.PUBLIC_REPOSITORY)
    assert reader(query).data == []
    assert reader(query).data == [{"ref": "refs/tags/v1.0.0", "sha": "a" * 40, "type": "commit"}]
    assert len(opener.requests) == 2


def test_release_reader_fetches_overflow_entry_and_fails_closed():
    release = {"tag_name": "v1.0.0", "draft": False, "prerelease": False}
    opener = Opener([_json([release] * 100), _json([release] * 100)])
    result = public.PublicReader(opener)(public.releases(public.PUBLIC_REPOSITORY, 200))
    assert result.data is None
    assert "bounded pagination limit" in result.error
    assert len(opener.requests) == 2


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.HTTPError("https://redacted.invalid", 403, "forbidden", Message(), None),
        urllib.error.HTTPError("https://redacted.invalid", 429, "limited", Message(), None),
        TimeoutError("sensitive local detail"),
    ],
    ids=["http-forbidden", "http-rate-limited", "timeout"],
)
def test_transport_failures_are_sanitized_and_bounded(failure):
    result = public.PublicReader(Opener([failure]))(public.pypi_metadata(public.PUBLIC_PACKAGE))
    assert result.data is None
    assert len(result.error) <= public.ERROR_LIMIT
    assert "sensitive local detail" not in result.error


def test_cli_prints_fixed_version_tags(monkeypatch, capsys):
    monkeypatch.setattr(
        public,
        "DEFAULT_READER",
        lambda _query: public.PublicResult(
            data=[{"ref": "refs/tags/v1.2.3", "sha": "a" * 40, "type": "commit"}]
        ),
    )
    assert public.main(["--version-tags"]) == 0
    assert capsys.readouterr().out == "v1.2.3\n"


def test_module_imports_only_the_standard_library():
    """Every release gate loads this module, so it must run on a bare system Python."""
    script = Path(__file__).parents[1] / "scripts" / "release_public_read.py"
    tree = ast.parse(script.read_text(encoding="utf-8"))
    imported = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module and not node.level
    }

    assert imported - {"__future__"} <= sys.stdlib_module_names


def test_cli_orders_version_tags_by_version_not_string(monkeypatch, capsys):
    """A string sort ends at v1.9.0; the release-prep skill reads the last line as newest."""
    refs = ["v1.14.2", "v1.2.0", "v1.9.0", "v1.14.0", "vnext", "v1.10.0rc1", "v1.10.0"]
    monkeypatch.setattr(
        public,
        "DEFAULT_READER",
        lambda _query: public.PublicResult(
            data=[{"ref": f"refs/tags/{ref}", "sha": "a" * 40, "type": "commit"} for ref in refs]
        ),
    )

    assert public.main(["--version-tags"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "v1.10.0rc1",
        "vnext",
        "v1.2.0",
        "v1.9.0",
        "v1.10.0",
        "v1.14.0",
        "v1.14.2",
    ]


def test_cli_prints_deterministic_check_run_annotation_evidence(monkeypatch, capsys):
    opener = Opener([_json(_check_run()), _json([_annotation()])])
    monkeypatch.setattr(public, "DEFAULT_READER", public.PublicReader(opener))

    assert (
        public.main(
            [
                "--check-run-annotations",
                str(CHECK_RUN_ID),
                "--expect-sha",
                EXPECTED_SHA.upper(),
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        '{"annotationLevel":"failure","checkName":"installed-application '
        '(ubuntu-latest, 3.11, x64)","checkRunId":99722321144,'
        '"expectedSha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",'
        '"message":"ERROR: MiniLM runtime cache is unavailable",'
        '"title":"MiniLM runtime compatibility"}\n'
    )


@pytest.mark.parametrize(
    "argv",
    [
        ["--check-run-annotations", "0", "--expect-sha", EXPECTED_SHA],
        ["--check-run-annotations", str(CHECK_RUN_ID), "--expect-sha", "bad"],
        ["--check-run-annotations", str(CHECK_RUN_ID)],
        ["--public-main-sha", "--expect-sha", EXPECTED_SHA],
    ],
)
def test_cli_rejects_invalid_annotation_arguments_without_request(monkeypatch, capsys, argv):
    opener = Opener([])
    monkeypatch.setattr(public, "DEFAULT_READER", public.PublicReader(opener))

    assert public.main(argv) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("release-public-read: ERROR — ")
    assert opener.requests == []


def test_public_query_exposes_no_superseded_command_compatibility():
    forbidden = {
        "fixture_arguments",
        "_map_gh",
        "_map_git",
        "gh",
        "git",
        "http",
        "__getitem__",
        "__iter__",
        "__contains__",
        "__len__",
    }
    assert forbidden.isdisjoint(public._PublicQuery.__dict__)


def _compare_page(inventory, total, **updates):
    data = {
        "status": "ahead",
        "behind_by": 0,
        "ahead_by": total,
        "total_commits": total,
        "base_commit": {"sha": "a" * 40},
        "merge_base_commit": {"sha": "a" * 40},
        "commits": [{"sha": sha} for sha in inventory],
    }
    data.update(updates)
    return data


def _compare_query(head):
    return public.reviewed_upstream_compare(
        public.REVIEWED_UPSTREAM_REPOSITORY, public.REVIEWED_UPSTREAM_BRANCH, "a" * 40, head
    )


def test_upstream_compare_proves_complete_paginated_inventory_with_sterile_gets():
    commits = [f"{value:040x}" for value in range(1, 102)]
    opener = Opener(
        [_json(_compare_page(commits[:100], 101)), _json(_compare_page(commits[100:], 101))]
    )
    result = public.PublicReader(opener)(_compare_query(commits[-1]))
    assert result.error == ""
    assert result.data == {"base": "a" * 40, "head": commits[-1], "commits": commits}
    assert len(opener.requests) == 2
    for page, request in enumerate(opener.requests, 1):
        assert request.full_url == (
            f"{public.GITHUB_API}/repos/MemPalace/mempalace/compare/{'a' * 40}...{commits[-1]}"
            f"?per_page=100&page={page}"
        )
        assert request.get_header("Authorization") is None
        assert request.get_header("Cookie") is None


@pytest.mark.parametrize(
    "updates",
    [
        {"status": "diverged"},
        {"behind_by": 1},
        {"merge_base_commit": {"sha": "b" * 40}},
        {"base_commit": {"sha": "b" * 40}},
        {"total_commits": 1001},
        {"total_commits": "1"},
        {"commits": []},
        {"commits": [{"sha": "bad"}]},
        {"ahead_by": 2},
    ],
)
def test_upstream_compare_refuses_unproven_coverage(updates):
    opener = Opener([_json(_compare_page(["c" * 40], 1, **updates))])
    result = public.PublicReader(opener)(_compare_query("c" * 40))
    assert result.error
    assert result.data is None


@pytest.mark.parametrize(
    "problem", ["duplicate", "wrong-head", "truncated", "changed-total", "offline"]
)
def test_upstream_compare_refuses_pagination_anomalies(problem):
    commits = [f"{value:040x}" for value in range(1, 102)]
    second = _compare_page(commits[100:], 101)
    if problem == "duplicate":
        second["commits"] = [{"sha": commits[0]}]
    elif problem == "wrong-head":
        second["commits"] = [{"sha": "c" * 40}]
    elif problem == "truncated":
        second["commits"] = []
    elif problem == "changed-total":
        second["total_commits"] = 102
        second["ahead_by"] = 102
    response = OSError("offline") if problem == "offline" else _json(second)
    opener = Opener([_json(_compare_page(commits[:100], 101)), response])
    result = public.PublicReader(opener)(_compare_query(commits[-1]))
    assert result.error


@pytest.mark.parametrize(
    "repo,branch", [("Other/repo", "develop"), ("MemPalace/mempalace", "main")]
)
def test_upstream_compare_rejects_non_owner_endpoint(repo, branch):
    with pytest.raises(ValueError, match="unsupported upstream"):
        public.reviewed_upstream_compare(repo, branch, "a" * 40, "b" * 40)
