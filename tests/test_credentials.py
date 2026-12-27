"""Synthetic-only credential protection and new-write regression checks."""

import json
from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
import yaml

from mempalace_code.credentials import (
    UnsafeCredentialError,
    protect_drawers,
    protect_fact,
    protect_record,
    protect_records,
    protect_text,
)
from mempalace_code.mining.source_text import SKIP_UNSAFE, decode_source

_KEY_BOUNDARY = "-----{} PRIVATE KEY-----"
_KEY_BEGIN = _KEY_BOUNDARY.format("BEGIN")
_KEY_END = _KEY_BOUNDARY.format("END")


@pytest.mark.parametrize(
    "value",
    [
        "sk-" + "A7b" * 12,
        "sk-ant-api03-" + "aB1" * 25,
        "ghp_" + "A1b" * 12,
        "github_" + "pat_" + "Ab1_" * 12,
        "AKIA" + "A1" * 8,
        "AIza" + "aB1_-" * 7,
        "xoxb-" + "1234567890-" * 3,
        "sk_live_" + "aB1" * 12,
        "npm_" + "aB1" * 12,
        "pypi-" + "aB1_" * 12,
    ],
)
def test_provider_values_in_ordinary_text(value):
    raw = f"Keep this sentence. {value} Keep the ending.\r\n"
    safe = protect_text(raw, source_file="config.txt", line_start=8)
    assert value not in safe
    assert safe == "Keep this sentence. [secret:token source=config.txt:8] Keep the ending.\r\n"
    assert protect_text(safe, source_file="config.txt", line_start=8) == safe


@pytest.mark.parametrize(
    "raw, credential",
    [
        ('password = "xy" # keep comment\n', "xy"),
        ('{"clientSecret": "small", "name": "keep"}', "small"),
        ("The password is 'tiny'. Keep this.\n", "tiny"),
        ("Authorization: Bearer opaque-value\n", "opaque-value"),
        ("Proxy-Authorization: Basic dXNlcjpwYXNz\n", "dXNlcjpwYXNz"),
        ("postgresql://user:short-pass@db.local/name\n", "short-pass"),
        ("Server=local;Password=xy;Database=keep", "xy"),
        (
            f'private_key = """{_KEY_BEGIN}\r\nsynthetic-material\r\n{_KEY_END}"""\n',
            "synthetic-material",
        ),
    ],
)
def test_contextual_values_preserve_surroundings_and_lines(raw, credential):
    safe = protect_text(raw)
    assert credential not in safe
    assert "[secret:" in safe
    assert safe.count("\n") == raw.count("\n")
    assert safe.count("\r") == raw.count("\r")
    assert protect_text(safe) == safe


@pytest.mark.parametrize(
    "raw",
    [
        "Email alice@example.invalid and phone +1-555-0100\n",
        "commit " + "a1b2c3d4" * 8 + "\n",
        'password = os.environ["DB_PASSWORD"]\n',
        'api_key = os.getenv("API_KEY")\n',
        "password: ${DB_PASSWORD}\n",
        'password: "${DB_PASSWORD}"\n',
        'secret: "{{ vault.database_password }}"\n',
        "token: <YOUR_TOKEN>\n",
        'public_key = "ordinary public material"\n',
        'key = "ordinary mapping key"\n',
        "key_file: /etc/keys/database.key\n",
    ],
)
def test_unaffected_text_and_references_are_verbatim(raw):
    assert protect_text(raw) == raw


@pytest.mark.parametrize(
    "raw",
    [
        'password = "unterminated\n',
        'password = "part" + "other"\n',
        'password = make_password("literal")\n',
        f"{_KEY_BEGIN}\nincomplete\n",
        "password: |\n  ambiguous block\n",
    ],
)
def test_ambiguous_input_refused_without_input_in_error(raw):
    with pytest.raises(UnsafeCredentialError) as caught:
        protect_text(raw)
    assert raw not in str(caught.value)
    assert caught.value.__cause__ is None
    assert decode_source(raw.encode(), "config.txt").skip_reason == SKIP_UNSAFE


def test_kubernetes_included_data_never_raw_and_repeat_safe():
    raw = 'kind: Secret\nmetadata:\n  name: keep\ndata:\n  ordinary: c3ludGhldGlj\nstringData:\n  another: "short"\n'
    decoded = decode_source(raw.encode(), "secret.yaml", force_include=True)
    assert decoded.skip_reason is None
    assert "c3ludGhldGlj" not in decoded.text
    assert '"short"' not in decoded.text
    assert "name: keep" in decoded.text
    assert decoded.text.count("\n") == raw.count("\n")
    assert protect_text(decoded.text) == decoded.text
    assert decode_source(raw.encode(), "secret.yaml").text == ""


def test_metadata_copies_and_unsafe_ids():
    raw = {"text": 'password="synthetic-pass"', "topic": "synthetic-pass", "id": "safe"}
    safe = protect_record(raw, identities=("id",))
    assert "synthetic-pass" not in json.dumps(safe)
    with pytest.raises(UnsafeCredentialError):
        protect_record({**raw, "id": "synthetic-pass"}, identities=("id",))
    assert protect_record(safe) == safe
    assert protect_record({"password": 1234})["password"] == "[secret:password]"
    assert protect_record({"password": 1234, "note": 1234})["note"] == "[secret:secret]"
    assert (
        protect_fact({"subject": "db", "predicate": "has_password", "object": "xy"})["object"]
        == "[secret:password]"
    )


@pytest.mark.parametrize("method", ["add", "upsert", "replace_source", "replace_mined_sources"])
def test_storage_filters_before_embedding_and_preserves_rows_on_refusal(collection, method):
    collection.add(
        ids=["existing"],
        documents=["keep"],
        metadatas=[{"wing": "demo", "source_file": "config.py", "ingest_mode": "file"}],
    )
    options = {
        "ids": ["new"],
        "documents": ['password="synthetic-value"'],
        "metadatas": [
            {
                "wing": "demo",
                "source_file": "config.py",
                "ingest_mode": "file",
                "topic": "synthetic-value",
            }
        ],
    }
    call = getattr(collection, method)
    if method == "replace_source":
        options.update(source_file="config.py", wing="demo")
    elif method == "replace_mined_sources":
        options.update(source_files=["config.py"], wing="demo")
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        call(**options)
        assert "synthetic-value" not in json.dumps(embed.call_args.args)
    stored = collection.get(ids=["new"], include=["documents", "metadatas"])
    assert "synthetic-value" not in json.dumps(stored)
    before = collection.count()
    options["documents"] = ['password="incomplete']
    with patch.object(collection, "_embed") as embed, pytest.raises(UnsafeCredentialError):
        call(**options)
    embed.assert_not_called()
    assert collection.count() == before


def test_kg_bulk_import_context_and_refusal(kg):
    first = kg.add_triple("db", "password", "short-value")
    assert "short-value" not in json.dumps(kg.query_entity("db"))
    assert kg.add_triple("db", "password", "other-value") == first
    kg.sync_facts([("db", "api_token", "opaque", "config.txt")], source_files=["config.txt"])
    assert "opaque" not in json.dumps(kg.query_entity("db"))
    kg.add_entity("server", properties={"password": "xy", "note": "xy"})
    assert '"xy"' not in json.dumps(list(kg.iter_entities(metadata_only=False)))
    kg.import_facts(
        [
            {
                "id": "imported",
                "subject": "remote",
                "predicate": "has_password",
                "object": "small-pass",
            }
        ]
    )
    assert "small-pass" not in json.dumps(kg.query_entity("remote"))
    before = list(kg.iter_all_triples())
    with pytest.raises(UnsafeCredentialError):
        kg.sync_facts(
            [("db", "uses", 'password="incomplete', "config.txt")], source_files=["config.txt"]
        )
    assert list(kg.iter_all_triples()) == before


def test_single_drawer_retains_cleaned_metadata(collection):
    from mempalace_code.mining.orchestrator import add_drawer

    assert add_drawer(
        collection,
        "demo",
        "general",
        'password="synthetic-copy"',
        "config.txt",
        0,
        "tester",
        language="synthetic-copy",
        markdown_metadata={"note": "synthetic-copy"},
    )
    assert "synthetic-copy" not in json.dumps(collection.get(include=["documents", "metadatas"]))


def test_diary_resolved_identity_cannot_retain_a_secret_copy(monkeypatch):
    from mempalace_code.diary import prepare_entry
    from mempalace_code.mcp.tools.diary import tool_diary_write

    monkeypatch.setenv("MEMPALACE_AGENT_NAME", "synthetic-copy")
    for write in (prepare_entry, tool_diary_write):
        with pytest.raises(UnsafeCredentialError):
            write(None, 'password="synthetic-copy"')


def test_jsonl_protected_before_duplicates_and_dry_run(collection):
    from mempalace_code.export import import_jsonl

    records = [
        {
            "type": "drawer",
            "id": "new",
            "wing": "demo",
            "room": "general",
            "text": 'password="tiny-value"',
            "topic": "tiny-value",
        }
    ]
    with patch.object(collection, "get", wraps=collection.get) as get:
        summary = import_jsonl("unused", collection, records=records, skip_kg=True, dry_run=True)
        assert "tiny-value" not in json.dumps(get.call_args_list, default=str)
    assert summary["imported_drawers"] == 1
    assert collection.count() == 0
    import_jsonl("unused", collection, records=records, skip_kg=True)
    assert "tiny-value" not in json.dumps(collection.get(include=["documents", "metadatas"]))
    assert (
        import_jsonl("unused", collection, records=records, skip_kg=True)["skipped_duplicates"] == 1
    )


def test_mine_before_chunking_line_read_and_retry(tmp_path, monkeypatch, capsys, kg):
    from mempalace_code.mining.orchestrator import _file_hash, mine
    from mempalace_code.reader import read_slice
    from mempalace_code.storage import open_store

    monkeypatch.setenv("MEMPALACE_OPTIMIZE_AFTER_MINE", "0")
    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: demo\nrooms:\n  - name: general\n")
    source = project / "app.py"
    source.write_text('class Keep: pass\npassword="synthetic-pass"\n# keep this line\n')
    palace = str(tmp_path / "palace")
    stats = mine(str(project), palace, kg=kg, skip_optimize=True)
    assert stats["drawers_filed"] > 0
    store = open_store(palace, create=False)
    rows = store.get(include=["documents", "metadatas"])
    assert "synthetic-pass" not in json.dumps(rows)
    result = read_slice(store, str(source), 1, 3)
    lines = {line["line"]: line["text"] for line in result["lines"]}
    assert lines[1] == "class Keep: pass"
    assert lines[3] == "# keep this line"
    assert "source=" + str(source) + ":2" in lines[2]
    initial_hash = _file_hash(source)
    source.write_text('class Keep: pass\npassword="rotated-pass"\n# keep this line\n')
    assert _file_hash(source) == initial_hash
    assert mine(str(project), palace, kg=kg, skip_optimize=True)["drawers_filed"] == 0
    before = store.get(include=["documents", "metadatas"])
    before_facts = list(kg.iter_all_triples())
    source.write_text('password="unterminated\n')
    mine(str(project), palace, kg=kg, skip_optimize=True)
    assert store.get(include=["documents", "metadatas"]) == before
    assert list(kg.iter_all_triples()) == before_facts
    output = capsys.readouterr()
    assert "synthetic-pass" not in output.out + output.err
    assert "rotated-pass" not in output.out + output.err
    source.write_text("class Recovered: pass\n")
    assert mine(str(project), palace, kg=kg, skip_optimize=True)["drawers_filed"] > 0


@pytest.mark.parametrize("mode", ["exchange", "general"])
def test_synthetic_normalized_conversation_before_splitting(tmp_path, monkeypatch, mode):
    from mempalace_code.convo_miner import mine_convos
    from mempalace_code.storage import open_store

    monkeypatch.setenv("MEMPALACE_OPTIMIZE_AFTER_MINE", "0")
    source = tmp_path / "synthetic.txt"
    source.write_text(
        '> Remember this decision\nDecision: use the service. password="synthetic-pass"\n'
    )
    palace = str(tmp_path / "palace")
    observed = []
    target = "_general_excerpts" if mode == "general" else "chunk_exchanges"
    import mempalace_code.convo_miner as miner

    original = getattr(miner, target)

    def observe(content, *args):
        observed.append(content)
        return original(content, *args)

    with patch.object(miner, target, side_effect=observe):
        mine_convos(str(source), palace, wing="synthetic", extract_mode=mode)
    assert observed
    assert "synthetic-pass" not in observed[0]
    store = open_store(palace, create=False)
    assert "synthetic-pass" not in json.dumps(store.get(include=["documents", "metadatas"]))
    before = store.count()
    source.write_text('> Remember this decision\npassword="incomplete\n')
    mine_convos(str(source), palace, wing="synthetic", extract_mode=mode, incremental=False)
    assert store.count() == before


def test_derived_file_reads_use_the_same_policy(tmp_path):
    from mempalace_code.architecture import extract_type_inventory
    from mempalace_code.mining.kg_extract import extract_type_relationships

    source = tmp_path / "config.py"
    source.write_text(
        'password="""\nclass HiddenSecret(Parent): pass\n"""\nclass Keep(Parent): pass\n'
    )
    inventory = extract_type_inventory([source], tmp_path)
    assert [row["type_name"] for row in inventory] == ["Keep"]
    triples = extract_type_relationships(source)
    assert all("HiddenSecret" not in row for row in triples)
    assert any("Keep" in row for row in triples)


def test_mcp_writes_duplicates_and_diary_use_protected_text(
    monkeypatch, config, collection, kg, caplog
):
    from mempalace_code.mcp import runtime
    from mempalace_code.mcp.tools.diary import tool_diary_write
    from mempalace_code.mcp.tools.search import tool_check_duplicate
    from mempalace_code.mcp.tools.write import tool_add_drawer

    monkeypatch.setattr(runtime, "_config", config)
    monkeypatch.setattr(runtime, "_kg", kg)
    monkeypatch.setattr(runtime, "_store", None)
    raw = 'Keep surrounding text. password="synthetic-pass"'
    assert tool_add_drawer("demo", "general", raw)["success"]
    assert tool_add_drawer("demo", "general", raw)["reason"] == "duplicate"
    store = runtime._get_store()
    assert store is not None
    with patch.object(store, "query", wraps=store.query) as query:
        duplicate = tool_check_duplicate(raw, wing="demo")
        assert "synthetic-pass" not in json.dumps(query.call_args.kwargs)
        assert duplicate["is_duplicate"]
    assert "synthetic-pass" not in json.dumps(duplicate)
    assert tool_diary_write("tester", raw)["success"]
    assert "synthetic-pass" not in json.dumps(collection.get(include=["documents", "metadatas"]))
    assert "synthetic-pass" not in caplog.text


def test_cli_diary_recovery_command_and_refusal(tmp_path, monkeypatch, capsys):
    import sys

    from mempalace_code.cli import main
    from mempalace_code.storage import open_store

    palace = str(tmp_path / "palace")
    argv = ["mempalace-code", "--palace", palace, "diary", "write", "--agent", "tester", "--entry"]
    monkeypatch.setattr(sys, "argv", argv + ['password="synthetic-pass"; keep this observation'])
    main()
    output = capsys.readouterr()
    assert "synthetic-pass" not in output.out + output.err
    store = open_store(palace, create=False)
    assert store.count() == 1
    assert "synthetic-pass" not in json.dumps(store.get(include=["documents", "metadatas"]))
    monkeypatch.setattr(sys, "argv", argv + ['password="incomplete'])
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 2
    assert store.count() == 1
    assert "incomplete" not in capsys.readouterr().err
    unsafe_palace = tmp_path / "synthetic-copy"
    monkeypatch.setattr(
        sys,
        "argv",
        ["mempalace-code", "--palace", str(unsafe_palace), *argv[3:], 'password="synthetic-copy"'],
    )
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 2
    assert not unsafe_palace.exists()
    output = capsys.readouterr()
    assert "synthetic-copy" not in output.out + output.err


@pytest.mark.parametrize(
    "password",
    ["true", "null", "None", "p.ass", "config.secret", "pass", "secret", "password", "p[a](b)"],
)
def test_quoted_passwords_are_literals_and_labels_survive(password):
    raw = f'password="{password}" # keep ordinary passage\n'
    safe = protect_record({"text": raw})["text"]
    assert safe == 'password="[secret:password]" # keep ordinary passage\n'
    assert protect_record({"text": safe})["text"] == safe


@pytest.mark.parametrize(
    "raw",
    [
        'password = os.getenv("PASSWORD", "literal-fallback")',
        'password = os.environ.get("PASSWORD", "literal-fallback")',
        'password = "piece" "second-piece"',
        'password = os.getenv("PASSWORD") + "suffix"',
    ],
)
def test_reference_fallbacks_and_composed_literals_are_unsafe(raw):
    with pytest.raises(UnsafeCredentialError):
        protect_text(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "<Password>tiny-pass</Password>",
        '<add key="api_key" value="tiny-pass" />',
        "Authorization: AWS4-HMAC-SHA256 Credential=tiny-pass,Signature=signature-value",
    ],
)
def test_other_config_and_auth_values(raw):
    safe = protect_text(raw)
    assert "tiny-pass" not in safe
    assert protect_text(safe) == safe


def test_included_kubernetes_duplicate_fields_cannot_hide_data():
    raw = "kind: Secret\nkind: ConfigMap\ndata:\n  a: first-value\ndata:\n  b: second-value\n"
    result = decode_source(raw.encode(), "secret.yaml", force_include=True)
    assert result.skip_reason is None
    assert "first-value" not in result.text
    assert "second-value" not in result.text


def test_uncertain_reference_omits_address():
    safe = protect_record(
        {"text": 'password="synthetic"', "source_file": "synthetic.txt", "line_start": 1}
    )
    assert "synthetic" not in safe["text"]
    assert "source=" not in safe["text"]


def test_jwk_private_fields_and_public_components():
    raw = {
        "kty": "RSA",
        "n": "public-modulus",
        "e": "AQAB",
        "d": "private-exponent",
        "p": "private-prime",
    }
    safe = protect_record(raw)
    assert safe["n"] == raw["n"]
    assert safe["e"] == raw["e"]
    assert "private-exponent" not in json.dumps(safe)
    assert "private-prime" not in json.dumps(safe)
    text = protect_text(json.dumps(raw))
    assert "private-exponent" not in text
    assert "private-prime" not in text
    assert protect_text(text) == text


def test_credential_resource_limit_refuses_without_partial_text(monkeypatch):
    import mempalace_code.credentials as credentials
    import mempalace_code.mining.source_text as source_text

    monkeypatch.setattr(credentials, "MAX_CREDENTIAL_CHARS", 32)
    monkeypatch.setattr(source_text, "MAX_CREDENTIAL_CHARS", 32)
    raw = 'password="' + "x" * 40 + '"'
    with pytest.raises(UnsafeCredentialError):
        protect_text(raw)
    decoded = decode_source(raw.encode(), "config.txt", force_include=True)
    assert decoded.skip_reason == SKIP_UNSAFE
    assert decoded.text == ""


def test_private_jwk_alias_refuses_before_writing():
    with pytest.raises(UnsafeCredentialError):
        protect_text("n: &public shared-value\nkty: RSA\nd: *public\n")


@pytest.mark.parametrize(
    "raw", ["password=two words", "The password is correct horse battery staple."]
)
def test_unquoted_multiword_values_refuse_without_leaving_a_suffix(raw):
    with pytest.raises(UnsafeCredentialError):
        protect_text(raw)


@pytest.mark.parametrize(
    "raw",
    [
        'password=os.getenv("PASSWORD") or "fallback"',
        'password=process.env.PASSWORD ?? "fallback"',
        'password="first" if condition else "fallback"',
    ],
)
def test_conditional_secret_expressions_refuse_as_one_record(raw):
    with pytest.raises(UnsafeCredentialError):
        protect_text(raw)


def test_ambiguous_unquoted_authentication_value_is_refused():
    with pytest.raises(UnsafeCredentialError):
        protect_text("Authorization: Basic synthetic first second")


@pytest.mark.parametrize(
    "raw",
    [
        "function detectUser(token: string): TypeScript authentication user detection",
        "export function login(user: string, password: string) { return user; }",
        "def login(password: str): return False\n",
    ],
)
def test_parameter_type_declarations_remain_verbatim(raw):
    assert protect_text(raw) == raw


@pytest.mark.parametrize(
    "raw, expected",
    [
        ('password="string"', 'password="[secret:password]"'),
        ("password: string", "password: [secret:password]"),
        ('password="function detectUser(token: string)"', 'password="[secret:password]"'),
        (
            'def login(password: str = "xy"): pass',
            'def login(password: str = "[secret:password]"): pass',
        ),
    ],
)
def test_type_annotation_exception_does_not_hide_literals(raw, expected):
    assert protect_text(raw) == expected


@pytest.mark.parametrize("password", ["1", "12", "line", "a"])
def test_coincident_values_keep_ordinary_text_names_and_positions(password):
    ordinary = "A line with a count of 1 and 12.\n"
    record = {
        "text": ordinary + f'password="{password}"\n',
        "source_file": "config.txt",
        "line_start": 1,
        "line_end": 12,
        "chunk_index": 1,
        "heading_level": 1,
        "contains_code": 1,
        password: "keep field name",
        "topic": password,
    }
    safe = protect_record(record, identities=("source_file",))
    assert safe["text"] == ordinary + 'password="[secret:password source=config.txt:2]"\n'
    assert safe["line_start"] == 1
    assert safe["line_end"] == 12
    assert safe["chunk_index"] == 1
    assert safe["heading_level"] == 1
    assert safe["contains_code"] == 1
    assert safe[password] == "keep field name"
    assert safe["topic"] == "[secret:secret source=config.txt:2]"
    assert protect_record(safe) == safe


def test_batch_copy_detection_does_not_cross_unrelated_records():
    unrelated = {"id": "synthetic-pass", "text": "synthetic-pass", "chunk_index": 1}
    safe = protect_records(
        [
            {"id": "first", "text": 'password="synthetic-pass"', "topic": "synthetic-pass"},
            unrelated,
        ],
        identities=("id",),
    )
    assert safe[1] == unrelated
    assert safe[0]["topic"] == "[secret:secret]"
    assert "synthetic-pass" not in safe[0]["text"]


@pytest.mark.parametrize("password", ["synthetic-pass", "Synthet1cPass"])
def test_distinctive_secret_copies_in_freeform_metadata_are_consistent(password):
    safe = protect_record(
        {
            "text": f'password="{password}"',
            "note": f"Copied value: {password}",
            "nested": {"copy": password},
        }
    )
    assert password not in json.dumps(safe)
    assert safe["note"] == "Copied value: [secret:secret]"
    assert protect_record(safe) == safe


def test_storage_short_numeric_password_keeps_positions_and_unrelated_rows(collection):
    with pytest.raises(UnsafeCredentialError):
        collection.add(ids=["drawer_1"], documents=['password="1"'], metadatas=[{"chunk_index": 1}])
    assert collection.count() == 0
    collection.add(
        ids=["drawer", "other_1"],
        documents=['Keep line 1.\npassword="1"\n', "Keep the ordinary number 1."],
        metadatas=[
            {
                "source_file": "config.txt",
                "chunk_index": 1,
                "line_start": 1,
                "line_end": 2,
                "topic": "1",
            },
            {"source_file": "other.txt", "chunk_index": 1, "line_start": 1, "line_end": 1},
        ],
    )
    rows = collection.get(ids=["drawer"], include=["documents", "metadatas"])
    assert rows["documents"] == ['Keep line 1.\npassword="[secret:password source=config.txt:2]"\n']
    assert rows["metadatas"][0]["chunk_index"] == 1
    assert rows["metadatas"][0]["line_start"] == 1
    assert rows["metadatas"][0]["line_end"] == 2
    assert rows["metadatas"][0]["topic"] == "[secret:secret source=config.txt:2]"
    assert collection.get(ids=["other_1"], include=["documents"])["documents"] == [
        "Keep the ordinary number 1."
    ]


def test_long_ordinary_line_and_many_replacements_are_bounded():
    import time
    import tracemalloc

    raw = "." * 200_000 + "\n" + 'password="xy"\r\n' * 1000
    raw += 'password="xy"; ' * 1000 + "\n"
    tracemalloc.start()
    started = time.monotonic()
    try:
        safe = protect_text(raw, source_file="config.txt")
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert time.monotonic() - started < 10
    assert peak < 16 * 1024 * 1024
    assert safe.startswith("." * 200_000 + "\n")
    assert "xy" not in safe
    assert "[secret:password source=config.txt:1001]" in safe
    assert "[secret:password source=config.txt:1002]" in safe


def test_each_source_text_is_inspected_once_per_record(monkeypatch):
    import mempalace_code.credentials as credentials

    raw = 'password="synthetic-pass"\n'
    observed = []
    original = credentials._spans

    def inspect(value, **kwargs):
        observed.append(value)
        return original(value, **kwargs)

    monkeypatch.setattr(credentials, "_spans", inspect)
    safe = protect_record(
        {"text": raw, "nested": {"copy": raw}, "source_file": "config.txt", "line_start": 1}
    )
    assert observed.count(raw) == 1
    assert observed.count("config.txt") == 1
    assert "synthetic-pass" not in json.dumps(safe)


@pytest.mark.parametrize(
    "expression", ["${DB_PASSWORD:-tiny}", "${DB_PASSWORD-tiny}", "${DB_PASSWORD:=tiny}"]
)
def test_environment_literal_defaults_are_protected_everywhere(expression):
    for raw in (
        f"password: {expression}\n",
        f'password = "{expression}"\n',
        f"kind: Secret\nstringData:\n  arbitrary: {expression}\n",
    ):
        safe = protect_text(raw)
        assert "tiny" not in safe
        assert "[secret:" in safe
        assert protect_text(safe) == safe


def test_template_literal_default_is_not_a_symbolic_reference():
    raw = "password = \"{{ env.PASSWORD | default('tiny') }}\""
    assert protect_text(raw) == 'password = "[secret:password]"'


def test_password_only_connection_url_is_filtered_before_embedding(collection):
    raw = "Keep redis://:synthetic-value@localhost:6379/0 intact around the password."
    expected = raw.replace("synthetic-value", "[secret:password]")
    assert protect_text(raw) == expected
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        collection.add(ids=["redis"], documents=[raw], metadatas=[{}])
    assert "synthetic-value" not in json.dumps(embed.call_args.args)
    assert collection.get(ids=["redis"], include=["documents"])["documents"] == [expected]


@pytest.mark.parametrize("value", ["first,last", "first&last", "first,last&tail"])
def test_yaml_plain_password_keeps_no_suffix(value):
    raw = f"  password: {value} # keep comment\nnext: ordinary\n"
    safe = protect_text(raw)
    assert safe == "  password: [secret:password] # keep comment\nnext: ordinary\n"
    assert protect_text(safe) == safe
    with pytest.raises(UnsafeCredentialError):
        protect_text(f"password={value}")


@pytest.mark.parametrize(
    "kind", ["!!str Secret", '!!str "Secret"', "!<tag:yaml.org,2002:str> Secret"]
)
def test_tagged_kubernetes_secret_skipped_or_filtered(kind):
    raw = f"kind: {kind}\ndata:\n  arbitrary: c3ludGhldGlj\n"
    assert decode_source(raw.encode(), "secret.yaml").text == ""
    included = decode_source(raw.encode(), "secret.yaml", force_include=True)
    assert included.skip_reason is None
    assert "c3ludGhldGlj" not in included.text
    assert protect_text(included.text) == included.text


def test_structured_kubernetes_properties_add_and_import(kg):
    properties = {
        "kind": "Secret",
        "data": {"arbitrary": "c3ludGhldGlj"},
        "stringData": {"x": "tiny"},
    }
    kg.add_entity("manifest", properties=properties)
    kg.import_facts([], entities=[{"name": "imported", "properties": properties}])
    stored = json.dumps(list(kg.iter_entities(metadata_only=False)))
    assert "c3ludGhldGlj" not in stored
    assert "tiny" not in stored
    assert "arbitrary" in stored
    before = stored
    with pytest.raises(UnsafeCredentialError):
        kg.add_entity("unsafe", properties={"kind": "Secret", "data": {"x": {"nested": "tiny"}}})
    assert json.dumps(list(kg.iter_entities(metadata_only=False))) == before


@pytest.mark.parametrize("predicate", ["has password", " password ", " HAS PASSWORD "])
def test_graph_normalized_context_add_sync_import_and_invalidate(kg, predicate, monkeypatch):
    from mempalace_code.mcp import runtime
    from mempalace_code.mcp.tools.kg import tool_kg_add, tool_kg_invalidate

    monkeypatch.setattr(runtime, "_get_kg", lambda: kg)
    report = tool_kg_add("db", predicate, "tiny")
    assert report["success"]
    assert "tiny" not in json.dumps(report)
    assert "tiny" not in json.dumps(kg.query_entity("db"))
    assert kg.add_triple("db", predicate, "tiny") == report["triple_id"]
    ended = tool_kg_invalidate("db", predicate, "tiny")
    assert ended["success"]
    assert "tiny" not in json.dumps(ended)
    missing = tool_kg_invalidate("missing", predicate, "tiny")
    assert not missing["success"]
    assert "tiny" not in json.dumps(missing)
    kg.sync_facts([("sync", predicate, "tiny", "config.txt")], source_files=["config.txt"])
    kg.import_facts([{"subject": "import", "predicate": predicate, "object": "tiny"}])
    assert "tiny" not in json.dumps(list(kg.iter_all_triples()))


@pytest.mark.parametrize("password", ["abcde", "12345", "a", "1"])
def test_alphabetic_numeric_metadata_copies_and_ids_refuse_atomically(kg, password):
    safe = protect_record(
        {
            "text": f'Ordinary abcde and 12345 remain. password="{password}"',
            "note": f"Copied value: {password}",
        }
    )
    assert safe["text"].startswith("Ordinary abcde and 12345 remain.")
    assert safe["note"] == "Copied value: [secret:secret]"
    kg.add_triple("keep", "uses", "ordinary")
    before = list(kg.iter_all_triples())
    with pytest.raises(UnsafeCredentialError):
        kg.import_facts(
            [
                {
                    "id": f"db_has_password_{password}_date",
                    "subject": "db",
                    "predicate": "has password",
                    "object": password,
                }
            ]
        )
    assert list(kg.iter_all_triples()) == before
    with pytest.raises(UnsafeCredentialError):
        protect_record(
            {"text": f'password="{password}"', "id": f"copy_{password}"}, identities=("id",)
        )


@pytest.mark.parametrize(
    "raw", ["token = argv[i]\n", "if password == candidate:\n    pass\n", "password == other\n"]
)
def test_parser_references_and_comparisons_are_verbatim(raw):
    assert protect_text(raw) == raw
    assert decode_source(raw.encode(), "cli.py").text == raw


def test_index_expression_in_yaml_does_not_become_a_code_reference():
    with pytest.raises(UnsafeCredentialError):
        protect_text("password: argv[i]\n")


@pytest.mark.parametrize("line", [-1, "12", True, 0, None])
def test_unreliable_line_never_invents_a_source_address(line):
    safe = protect_record(
        {"text": 'password="tiny"', "source_file": "config.txt", "line_start": line}
    )
    assert safe["text"] == 'password="[secret:password]"'
    assert safe["line_start"] == line


def test_standalone_private_key_retains_type_and_all_line_boundaries():
    raw = f"{_KEY_BEGIN}\r\nsynthetic-material\n{_KEY_END}"
    safe = protect_text(raw)
    assert safe == "[secret:private_key]\r\n\n"
    assert protect_text(safe) == safe


@pytest.mark.parametrize("mode", ["exchange", "general"])
@pytest.mark.parametrize("with_secret", [False, True])
def test_structured_conversation_retains_only_sanitized_speaker_text(
    tmp_path, monkeypatch, mode, with_secret
):
    import mempalace_code.convo_miner as miner
    from mempalace_code.normalize import NormalizedTranscript, _messages_to_transcript

    suffix = ' password="tiny"' if with_secret else ""
    messages = [
        ("user", "Decision: keep the service.\nKeep the second question line."),
        (
            "assistant",
            "Answer:\n> a quoted line\n" + ("Keep this answer together. " * 20).rstrip() + suffix,
        ),
    ]
    source = tmp_path / "structured.json"
    source.write_text(json.dumps([{"role": role, "content": text} for role, text in messages]))
    target = "chunk_exchanges" if mode == "exchange" else "_general_excerpts"
    original = getattr(miner, target)
    observed = []

    def observe(content, *args):
        assert isinstance(content, NormalizedTranscript)
        assert content.messages == tuple((role, protect_text(text)) for role, text in messages)
        assert (
            ("tiny" not in str(content))
            if with_secret
            else str(content) == str(_messages_to_transcript(messages))
        )
        observed.append(content)
        return original(content, *args)

    monkeypatch.setattr(miner, target, observe)
    miner.mine_convos(str(source), str(tmp_path / "palace"), wing="synthetic", extract_mode=mode)
    assert observed
    expected = _messages_to_transcript([(role, protect_text(text)) for role, text in messages])
    assert miner.chunk_exchanges(observed[0]) == miner.chunk_exchanges(expected)


def test_skipped_and_refused_sources_preserve_facts_while_other_architecture_refreshes(
    tmp_path, kg
):
    from mempalace_code.mining.orchestrator import mine

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: demo\nrooms:\n  - name: general\n")
    healthy = project / "app.py"
    refused = project / "keep.py"
    healthy.write_text("class FirstService: pass\n")
    refused.write_text("class KeptService: pass\n")
    palace = str(tmp_path / "palace")
    mine(str(project), palace, kg=kg, skip_optimize=True)
    kept = kg.query_entity("KeptService")
    (project / "secret.yaml").write_text("kind: Secret\ndata:\n  arbitrary: c3ludGhldGlj\n")
    healthy.write_text("class NextRepository: pass\n")
    refused.write_text('password="unterminated\n')
    mine(str(project), palace, kg=kg, skip_optimize=True)
    assert kg.query_entity("KeptService") == kept
    assert kg.query_relationship("is_pattern")
    current = [r for r in kg.query_relationship("is_pattern") if r["valid_to"] is None]
    assert any(r["subject"] == "NextRepository" for r in current)
    assert not any(r["subject"] == "FirstService" for r in current)
    mine(str(project), palace, kg=kg, skip_optimize=True)
    assert kg.query_entity("KeptService") == kept
    assert [r for r in kg.query_relationship("is_pattern") if r["valid_to"] is None] == current
    refused.write_text("class RecoveredController: pass\n")
    mine(str(project), palace, kg=kg, skip_optimize=True)
    current = [r for r in kg.query_relationship("is_pattern") if r["valid_to"] is None]
    assert any(r["subject"] == "RecoveredController" for r in current)
    assert not any(r["subject"] == "KeptService" for r in current)


@pytest.mark.parametrize("surface", ["mcp", "watch", "watch_all"])
def test_mining_identity_refusal_precedes_diagnostics_and_locks(tmp_path, capsys, surface):
    from mempalace_code.mcp.tools.write import tool_mine
    from mempalace_code.watcher import watch_all, watch_and_mine

    credential = "ghp_" + "Ab1" * 12
    path = str(tmp_path / credential)

    def invoke():
        if surface == "mcp":
            tool_mine(path)
        else:
            call = watch_and_mine if surface == "watch" else watch_all
            call(path, str(tmp_path / "palace"))

    with patch("mempalace_code.watcher.OperationLock.default") as lock:
        with pytest.raises(UnsafeCredentialError) as caught:
            invoke()
        lock.assert_not_called()
    assert credential not in str(caught.value)
    output = capsys.readouterr()
    assert credential not in output.out + output.err


def test_watch_plan_checks_resolved_and_discovered_identities_before_recovery_commands(tmp_path):
    from mempalace_code.watcher import plan_watch_root

    credential = "ghp_" + "Ab1" * 12
    target = tmp_path / credential
    target.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(target, target_is_directory=True)
    with pytest.raises(UnsafeCredentialError):
        plan_watch_root(str(alias), on_commit=False)
    alias.unlink()
    (target / "mempalace.yaml").write_text("wing: demo\n")
    with pytest.raises(UnsafeCredentialError):
        plan_watch_root(str(tmp_path), on_commit=False)


@pytest.mark.parametrize(
    "raw",
    [
        "password: # keep explanatory comment\n  synthetic password\nnext: keep\n",
        "password: synthetic first line\n  and exposed continuation\nnext: keep\n",
        "password: synthetic first line\n  and exposed continuation\ninvalid: [\n",
        "password: &pw tiny\ncopy: *pw\n",
        "password: !!str tiny\n",
    ],
)
def test_multiline_yaml_plain_credentials_refuse_without_partial_write(collection, raw):
    collection.add(ids=["keep"], documents=["unaffected record"], metadatas=[{}])
    before = collection.get(include=["documents", "metadatas"])
    with pytest.raises(UnsafeCredentialError):
        collection.upsert(ids=["keep"], documents=[raw], metadatas=[{}])
    assert collection.get(include=["documents", "metadatas"]) == before
    assert decode_source(raw.encode(), "config.yaml").skip_reason == SKIP_UNSAFE


def test_multiline_yaml_flow_keeps_siblings_and_protects_exact_metadata_copy():
    raw = "config: {\n  password: synthetic-pass, host: localhost,\n  port: 5432\n}\n"
    safe = protect_record({"text": raw, "note": "synthetic-pass"})
    assert safe["text"] == raw.replace("synthetic-pass", "[secret:password]")
    assert safe["note"] == "[secret:secret]"
    assert protect_record(safe) == safe


@pytest.mark.parametrize("reference", ["${var.db_password}", "{{ .Values.db.password }}"])
@pytest.mark.parametrize("quoted", [False, True])
def test_pure_terraform_and_helm_references_remain_verbatim(reference, quoted):
    value = f'"{reference}"' if quoted else reference
    raw = f"password: {value}\n"
    assert protect_text(raw) == raw


@pytest.mark.parametrize("date", ["2026-12-01", "2026-12-01T01:02:03Z"])
def test_numeric_password_does_not_rewrite_valid_kg_temporal_fields(kg, date):
    report = kg.add_triple_report("db", "has_password", "2026", valid_from=date)
    assert report["valid_from"] == date
    assert report["object"] == "[secret:password]"
    safe = protect_fact(
        {
            "subject": "db",
            "predicate": "has_password",
            "object": "2026",
            "valid_from": date,
            "valid_to": "2027-01-01",
            "note": "2026",
        }
    )
    assert safe["valid_from"] == date
    assert safe["valid_to"] == "2027-01-01"
    assert safe["note"] == "[secret:secret]"


@pytest.mark.parametrize("raw", ["password=literal[1]\n", "[db]\npassword = literal[1]\n"])
def test_numeric_subscript_shaped_config_password_is_refused(raw):
    with pytest.raises(UnsafeCredentialError):
        protect_text(raw)


def test_formatted_json_null_and_harmless_fields_remain_verbatim():
    raw = '{\n  "password": null,\n  "host": "localhost",\n  "token": false\n}\n'
    assert protect_text(raw) == raw


@pytest.mark.parametrize("passwords", [("abc", "xyz"), ("123", "456")])
@pytest.mark.parametrize("method", ["add", "import"])
def test_entity_identity_copy_refusal_preserves_existing_entities(kg, passwords, method):
    names = [f"server_{password}" for password in passwords]
    for name in names:
        kg.add_entity(name, properties={"keep": "original"})
    before = list(kg.iter_entities(metadata_only=False))
    for name, password in zip(names, passwords):
        if method == "add":
            with pytest.raises(UnsafeCredentialError):
                kg.add_entity(name, properties={"password": password})
        else:
            with pytest.raises(UnsafeCredentialError):
                kg.import_facts([], entities=[{"name": name, "properties": {"password": password}}])
        assert list(kg.iter_entities(metadata_only=False)) == before


@pytest.mark.parametrize("mode", ["exchange", "general"])
@pytest.mark.parametrize("with_secret", [False, True])
def test_incremental_structured_transcript_hash_includes_sanitized_roles(
    tmp_path, monkeypatch, mode, with_secret
):
    import hashlib

    import mempalace_code.convo_miner as miner
    from mempalace_code.normalize import _messages_to_transcript
    from mempalace_code.storage import open_store

    question = "We decided to keep the service architecture and its current interfaces."
    answer = "A sufficiently long answer explaining the decision."
    intro = "We decided to retain the existing storage architecture."
    reply = "The original storage remains compatible with all current integrations."
    if with_secret:
        answer += ' password="synthetic-original"'
    first = [("user", intro), ("assistant", f"{reply}\n\n> {question}\n{answer}")]
    second = [("user", intro), ("assistant", reply), ("user", question), ("assistant", answer)]
    assert str(_messages_to_transcript(first)) == str(_messages_to_transcript(second))
    source = tmp_path / "synthetic.json"
    palace = str(tmp_path / "palace")
    target = "chunk_exchanges" if mode == "exchange" else "_general_excerpts"
    original = getattr(miner, target)
    seen = []

    def observe(content, *args):
        seen.append(content.messages)
        return original(content, *args)

    monkeypatch.setattr(miner, target, observe)
    repeated = [
        (role, text.replace("synthetic-original", "synthetic-rotated")) for role, text in second
    ]
    for messages in (first, second, repeated):
        source.write_text(json.dumps([{"role": role, "content": text} for role, text in messages]))
        miner.mine_convos(str(source), palace, wing="synthetic", extract_mode=mode)
    assert seen == [
        tuple((role, protect_text(text)) for role, text in turns) for turns in (first, second)
    ]
    assert miner.chunk_exchanges(_messages_to_transcript(first)) != miner.chunk_exchanges(
        _messages_to_transcript(second)
    )
    monkeypatch.setattr(miner, target, original)
    # The plain text path retains its existing byte-based incremental identity.
    plain = tmp_path / "synthetic.txt"
    plain.write_text(str(_messages_to_transcript(second)))
    miner.mine_convos(str(plain), palace, wing="plain")
    rows = open_store(palace, create=False).get(where={"wing": "plain"}, include=["metadatas"])
    expected = hashlib.blake2b(protect_text(plain.read_text()).encode(), digest_size=16).hexdigest()
    assert rows["metadatas"]
    assert all(meta["source_hash"] == expected for meta in rows["metadatas"])


def test_partial_class_shared_support_survives_partial_scan_and_unchanged_recovery(
    tmp_path, kg, monkeypatch
):
    import mempalace_code.mining.orchestrator as miner

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: demo\nrooms:\n  - name: general\n")
    first = project / "First.cs"
    second = project / "Second.cs"
    healthy = project / "Healthy.cs"
    original_second = "namespace Shared;\npublic partial class SharedService {}\n"
    first.write_text("namespace Shared;\npublic partial class SharedService { void First() {} }\n")
    second.write_text(original_second)
    healthy.write_text("public class OldRepository {}\n")
    palace = str(tmp_path / "palace")
    miner.mine(str(project), palace, kg=kg, skip_optimize=True)
    facts = [f for f in kg.query_relationship("is_pattern") if f["subject"] == "SharedService"]
    assert len(facts) == 1
    recorded = facts[0]["source_file"]
    removed, unavailable = (first, second) if recorded == str(first) else (second, first)
    restored_bytes = unavailable.read_bytes()
    removed.write_text("namespace Other;\npublic class ReplacementController {}\n")
    healthy.write_text("public class NextRepository {}\n")
    file_hash = miner._file_hash

    def partial_hash(path):
        if path == unavailable:
            raise OSError("synthetic source unavailable")
        return file_hash(path)

    with monkeypatch.context() as partial:
        partial.setattr(miner, "_file_hash", partial_hash)
        miner.mine(str(project), palace, kg=kg, skip_optimize=True)
    current = [f for f in kg.query_relationship("is_pattern") if f["valid_to"] is None]
    assert any(f["subject"] == "SharedService" for f in current)
    assert any(f["subject"] == "NextRepository" for f in current)
    assert not any(f["subject"] == "OldRepository" for f in current)
    assert unavailable.read_bytes() == restored_bytes
    # No file changes after availability recovers: reconciliation must still run.
    with patch.object(kg, "sync_facts", wraps=kg.sync_facts) as sync:
        miner.mine(str(project), palace, kg=kg, skip_optimize=True)
    assert any(
        "is_pattern" in (call.kwargs.get("predicates") or []) for call in sync.call_args_list
    )
    current = [f for f in kg.query_relationship("is_pattern") if f["valid_to"] is None]
    assert any(f["subject"] == "SharedService" for f in current)


def test_quoted_yaml_scalar_does_not_create_a_partial_copy():
    raw = 'password: str = ""\ncategory: str = "general"\n'
    safe = protect_record({"text": raw, "note": 'str = ""'})
    assert safe["text"] == 'password: [secret:password]\ncategory: str = "general"\n'
    assert safe["note"] == "[secret:secret]"


def test_escaped_credential_still_protects_decoded_copy():
    safe = protect_record({"text": r'password="demo\u002dvalue"', "note": "demo-value"})
    assert safe["text"] == 'password="[secret:password]"'
    assert safe["note"] == "[secret:secret]"


def test_typed_default_does_not_mask_unrelated_annotations():
    text = (
        '    hashed_password: str = ""\r\n'
        '    category: str = "general"\r\n'
        '    status: str = "pending"\r\n'
    )
    assert protect_text(text, source_file="models.py") == text.replace(
        'str = ""', "[secret:password source=models.py:1]"
    )


def test_typed_password_default_protects_value_and_whole_scalar_copies():
    raw = 'str = "demo-value"'
    safe = protect_record({"text": "password: " + raw, "note": "demo-value", "scalar": raw})
    assert safe["text"] == "password: [secret:password]"
    assert safe["note"] == safe["scalar"] == "[secret:secret]"


def test_typed_symbolic_default_and_independent_references_stay_verbatim():
    text = 'password: str = "$DB_PASSWORD"\r\nbackup_password = "$DB_PASSWORD"\r\n'
    record = {"text": text, "note": "$DB_PASSWORD", "scalar": 'str = "$DB_PASSWORD"'}
    assert protect_record(record) == record


def test_typed_reference_does_not_exempt_a_literal_fallback():
    declaration = 'password: str = "$DB_PASSWORD"\n'
    raw = declaration + 'backup_password = "${DB_PASSWORD:-demo-value}"\n'
    assert protect_text(raw) == declaration + 'backup_password = "[secret:password]"\n'


def test_quoted_password_does_not_turn_inner_text_into_a_typed_default():
    value = "str = 'demo-value'"
    category = 'category: str = "demo-value"\r\n'
    raw = f'password = "{value}"\r\n{category}'
    safe = protect_record({"text": raw, "note": "demo-value", "copy": value})
    assert safe["text"] == f'password = "[secret:password]"\r\n{category}'
    assert safe["note"] == "demo-value"
    assert safe["copy"] == "[secret:secret]"


def test_apostrophe_in_quoted_password_does_not_refuse_source():
    raw = b"""password = "str = 'example"\n"""
    source = decode_source(raw, "models.py")
    assert source.skip_reason is None
    assert source.text == 'password = "[secret:password source=models.py:1]"\n'


def test_single_quoted_password_protects_decoded_whole_copy_with_double_quotes():
    value = r'str = "demo\u002dvalue"'
    safe = protect_record(
        {"text": f"password = '{value}'", "raw": value, "decoded": 'str = "demo-value"'}
    )
    assert safe["text"] == "password = '[secret:password]'"
    assert safe["raw"] == safe["decoded"] == "[secret:secret]"


@pytest.mark.parametrize(
    "reference",
    [
        "%DB_PASSWORD%",
        "<DB_PASSWORD>",
        "op://fixture/db/key",
        "vault://fixture/db-key",
        "vault://fixture/db#key",
        "vault://fixture/item?version=2",
        "<YOUR PASSWORD>",
    ],
)
def test_typed_references_and_copies_stay_verbatim(reference):
    scalar = f'str = "{reference}"'
    text = f'password: {scalar}\r\nbackup_password = "{reference}"\r\ncategory: str = "general"\r\n'
    record = {"text": text, "note": reference, "scalar": scalar}
    assert protect_record(record) == record


@pytest.mark.parametrize(
    "compound",
    [
        "vault://fixture/item?password=demo-value",
        "vault://fixture:demo-value@host/item",
        "op://fixture/item?token=demo-value",
        "<password=demo-value>",
    ],
)
def test_typed_compound_default_protects_nested_literal_and_copy(compound):
    ordinary = 'category: str = "general"\r\n'
    text = f'password: str = "{compound}"\r\n{ordinary}'
    safe = protect_record({"text": text, "note": "demo-value"})
    assert safe["text"] == "password: [secret:password]\r\n" + ordinary
    assert safe["note"] == "[secret:secret]"
    assert protect_record(safe) == safe


def test_typed_reference_refuses_ambiguous_nested_literal():
    with pytest.raises(UnsafeCredentialError):
        protect_record(
            {"text": 'password: str = "vault://fixture/item?password=demo-value&more=data"'}
        )


@pytest.mark.parametrize("text", ["Token::Word", "fn parse(token: &str) {}"])
def test_ordinary_rust_syntax_is_verbatim(text):
    assert protect_text(text) == text


@pytest.mark.parametrize("text", ["password: 'demo''0'", "https://u:demo%2D0@host.invalid"])
def test_decoded_metadata_copy_is_also_protected(text):
    if text.startswith("https"):
        value = unquote(urlsplit(text).password or "")
    else:
        value = yaml.safe_load(text)["password"]
    assert value
    assert value not in text
    clean = protect_record({"text": text, "metadata": {"copy": value}})
    assert "[secret:password]" in clean["text"]
    assert value not in clean["metadata"]["copy"]


@pytest.mark.parametrize("text", ["{password: x;demo-0}", "https://host.invalid/?token=x;demo-0"])
def test_semicolon_inside_a_scalar_does_not_leave_a_suffix(text):
    if text.startswith("https"):
        value = parse_qs(urlsplit(text).query)["token"][0]
    else:
        value = yaml.safe_load(text)["password"]
    assert value == "x;demo-0"
    masked = protect_text(text)
    assert "demo-0" not in masked
    assert protect_text(masked) == masked


@pytest.mark.parametrize(
    ("text", "raw", "decoded", "kind"),
    [
        ("{password: x;demo-0, host: db}", "x;demo-0", "x;demo-0", "password"),
        ("{пароль: 'demo''0', host: db}", "demo''0", "demo'0", "password"),
        (r'password: "demo\u002D0"', r"demo\u002D0", "demo-0", "password"),
        ("https://u:demo%2D0@host.invalid/", "demo%2D0", "demo-0", "password"),
        ("https://host.invalid/?token=x;demo-0&keep=y#part", "x;demo-0", "x;demo-0", "token"),
        ("https://host.invalid/?token=demo+%D1%91", "demo+%D1%91", "demo ё", "token"),
    ],
)
def test_retained_copies_refusal_retry_and_export(
    collection, palace_path, tmp_path, text, raw, decoded, kind
):
    from mempalace_code.export import import_jsonl, read_jsonl, write_jsonl
    from mempalace_code.storage import open_store

    collection.add(ids=["keep"], documents=["before"], metadatas=[{"wing": "a"}])
    before = collection.get(include=["documents", "metadatas"])
    record = {
        "type": "drawer",
        "id": "safe",
        "wing": "a",
        "room": "general",
        "text": text,
        "topic": raw,
        "symbol_name": decoded,
    }
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        with pytest.raises(UnsafeCredentialError) as error:
            import_jsonl(
                "unused", collection, records=[record, dict(record, id=decoded)], skip_kg=True
            )
        embed.assert_not_called()
        assert decoded not in str(error.value)
        assert collection.get(include=["documents", "metadatas"]) == before
        result = import_jsonl("unused", collection, records=[record], skip_kg=True)
        assert result["imported_drawers"] == 1
        expected = text.replace(raw, f"[secret:{kind}]")
        embed.assert_called_once_with([expected])

    reopened = open_store(palace_path, create=False, read_only=True)
    exported = str(tmp_path / "export.jsonl")
    assert write_jsonl(exported, reopened)["drawer_count"] == 2
    rows = {row["id"]: row for row in read_jsonl(exported) if row["type"] == "drawer"}
    assert rows["keep"]["text"] == "before"
    assert rows["safe"]["text"] == expected
    assert rows["safe"]["topic"] == rows["safe"]["symbol_name"] == "[secret:secret]"
    for sentinel in (raw, decoded):
        assert sentinel not in json.dumps(rows, ensure_ascii=False)


@pytest.mark.parametrize(
    "text",
    [
        'password: str = "$DB_PASSWORD"',
        "fn parse(token: &str) { let token = Token::Word; }",
        "pub fn parse(token: &str) -> Token { Token::Word }",
        "pub fn scan(token: Option<usize>) -> Option<usize> { token }",
        "pub fn scan(mut token: Option<usize>) -> Option<usize> { token.take() }",
        "fn a() {} fn b(token: Option<usize>) {}",
        "fn a() {} fn b(mut token: Option<usize>) {}",
        "token += 1",
        "if token == 0 { token += 1 }",
        "fn bump() { let mut token = step(); token += step() }",
        "fn next() { token += 1_000; token += 1usize; }",
        "token += 1 # increment",
        "def bump(token):\n    token += 1\n    return token",
        "fn bump(mut token: usize) { token += 1// increment\n}",
        "fn next() -> usize { let mut token = start(); token += 1; token }",
        "def bump(token):\n    token += 1\n    # done\n    return token",
        "token += 1\n# done",
        "fn bump(mut token: usize) {\n    token += 1\n    // done\n}",
        "fn next() { token += 1 /* step */; }",
        "def bump(token):\n    token += 1\n    if token > 9:\n        reset()\n    return token",
        "if ready:\n    token += 1\nelse:\n    skip()",
        "token += text[i]",
        "token += text[0]\nkeep()",
        "fn join() { let mut token = start(); token += &suffix; token += text[i]; }",
        "fn read(&self, token: Option<Token>, flag: bool) {}",
        "fn parse(token: Option < &str >) {}",
        "fn consume(&self, token: &Token) { match token { Token::Word => (), _ => () } }",
        "let token = Token::Word; consume(token);",
        "let result = lexer::Token::Word;",
        "Server=db;Password=${DB_PASSWORD};Database=keep",
        "https://u:${PASSWORD}@host.invalid/?token=${API_TOKEN}&keep=y",
        "https://host.invalid/?token={{ .Values.api }}&password=<DB_PASSWORD>",
    ],
)
def test_ordinary_paths_parameters_and_references(text):
    assert protect_text(text) == text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            'fn parse(token: &str) { let token = "demo-0"; }',
            'fn parse(token: &str) { let token = "[secret:token]"; }',
        ),
        (
            'fn parse(token: Option<usize>) { let token = "demo-0"; }',
            'fn parse(token: Option<usize>) { let token = "[secret:token]"; }',
        ),
        ("/path?token=x;demo-0&keep=y", "/path?token=[secret:token]&keep=y"),
        ("?token=x;demo-0", "?token=[secret:token]"),
        (
            "Server=db;Password=demo-0 ; Database=keep",
            "Server=db;Password=[secret:password] ; Database=keep",
        ),
        (
            "https://host.invalid:443?token=x@y",
            "https://host.invalid:443?token=[secret:token]",
        ),
        ('let token = "Token::Word";', 'let token = "[secret:token]";'),
        ('let token = "fn parse(token: &str)";', 'let token = "[secret:token]";'),
        ('Token::Word; password="demo-0"', 'Token::Word; password="[secret:password]"'),
        (
            "Server=db;Password=demo-0;Database=keep",
            "Server=db;Password=[secret:password];Database=keep",
        ),
        (
            "https://u:a;b@host.invalid/?token=x;y&password=z#part",
            "https://u:[secret:password]@host.invalid/?token=[secret:token]&password=[secret:password]#part",
        ),
    ],
)
def test_syntax_does_not_exempt_adjacent_literals(text, expected):
    assert protect_text(text) == expected
    assert protect_text(expected) == expected


@pytest.mark.parametrize(
    "text",
    [
        'let token: &str = "demo-0";',
        'let token = Token::Word("demo-0");',
        'fn parse(token: &str = "demo-0") {}',
        'fn parse(token: Option<String> = "demo-0") {}',
        "fn parse(token: Option<demo-0>) {}",
        'let token = "Token::Word" + "demo-0";',
        "password: [secret:password]demo-0",
        "https://u:[secret:password]demo-0@host.invalid/",
        "{password: x;demo-0",
        "{password: config.db;demo-0}",
        "password: [secret:password];demo-0",
        "https://u:x@demo-0@host.invalid",
        "https://u:p?demo-0@host.invalid",
        "https://u:p#demo-0@host.invalid",
        "https://host.invalid/?one=it's&to%6ben=demo%2D0",
        "https://u:[secret:password source=cfg.yml:7]demo-0@host.invalid/",
        "https://host.invalid/?token= demo-0",
        "https://host.invalid/?one=it's&token=x;demo-0",
        "password=x;demo-0",
        "https://host.invalid/?token=%FF",
        'let token = "${TOKEN}" + "demo-0";',
        "let token = ${TOKEN}demo-0;",
        'fn parse(token: &str) { let token = "$NAME" "demo-0"; }',
        "https://host.invalid/?token=x'-demo-0",
        "{url: https://host.invalid/?token=x;demo-0, host: db}",
    ],
)
def test_ambiguous_syntax_refuses_entire_write(text):
    with pytest.raises(UnsafeCredentialError):
        protect_text(text)


def test_copy_provenance_requires_a_unique_line():
    record = {
        "text": "# header\r\npassword: demo-0\r\n",
        "source_file": "config.yml",
        "line_start": 7,
        "symbol_name": "demo-0",
    }
    assert protect_record(record)["symbol_name"] == "[secret:secret source=config.yml:8]"
    record["text"] += "password: demo-0\r\n"
    assert protect_record(record)["symbol_name"] == "[secret:secret]"


def test_yaml_single_quotes_do_not_invent_python_escape_equivalents():
    record = {"text": r"password: 'demo\x410'", "topic": "demoA0", "symbol_name": r"demo\x410"}
    safe = protect_record(record)
    assert safe["topic"] == "demoA0"
    assert safe["symbol_name"] == "[secret:secret]"


def test_uri_plus_is_literal_in_userinfo_and_space_in_form_query():
    raw = "https://u:demo+%2D0@host.invalid/?to%6ben=x+%2D1&keep=yes"
    safe = protect_record({"text": raw, "topic": "demo+-0", "symbol_name": "x -1"})
    assert (
        safe["text"] == "https://u:[secret:password]@host.invalid/?to%6ben=[secret:token]&keep=yes"
    )
    assert safe["topic"] == safe["symbol_name"] == "[secret:secret]"
    assert protect_record(safe) == safe


def test_cli_import_and_mcp_add_survive_fresh_cli_export(
    monkeypatch, config, kg, palace_path, tmp_path, capsys
):
    import sys

    from mempalace_code.cli import main
    from mempalace_code.export import read_jsonl
    from mempalace_code.mcp import runtime
    from mempalace_code.mcp.tools.write import tool_add_drawer

    monkeypatch.setattr(runtime, "_config", config)
    monkeypatch.setattr(runtime, "_kg", kg)
    monkeypatch.setattr(runtime, "_store", None)
    incoming = tmp_path / "in.jsonl"
    outgoing = tmp_path / "out.jsonl"
    record = {
        "type": "drawer",
        "id": "cli",
        "wing": "demo",
        "room": "general",
        "text": "{password: x;demo-0, host: db}",
        "symbol_name": "x;demo-0",
    }
    incoming.write_text(json.dumps(record) + "\n")
    cli = ["mempalace-code", "--palace", palace_path]
    monkeypatch.setattr(sys, "argv", [*cli, "import", str(incoming), "--skip-kg"])
    main()
    url = "https://host.invalid/?token=x;demo-1&keep=y"
    assert tool_add_drawer("demo", "general", url)["success"]
    assert tool_add_drawer("demo", "general", url)["reason"] == "duplicate"
    monkeypatch.setattr(sys, "argv", [*cli, "export", "--out", str(outgoing)])
    main()
    rows = [row for row in read_jsonl(str(outgoing)) if row["type"] == "drawer"]
    assert len(rows) == 2
    assert {row["text"] for row in rows} == {
        "{password: [secret:password], host: db}",
        "https://host.invalid/?token=[secret:token]&keep=y",
    }
    assert next(row["symbol_name"] for row in rows if row["id"] == "cli") == "[secret:secret]"
    output = capsys.readouterr()
    for value in ("demo-0", "demo-1"):
        assert value not in outgoing.read_text() + output.out + output.err


@pytest.mark.parametrize(
    "url",
    [
        "https://host.invalid/?token=x';demo-0",
        "https://h.invalid/?token=abc';demo-0&to%6ben=demo-1",
        "https://h.invalid/?token=abc',demo-0",
    ],
)
def test_unmatched_query_quote_refuses_before_embedding(collection, url):
    collection.add(ids=["keep"], documents=["before"], metadatas=[{}])
    before = collection.get(include=["documents", "metadatas"])
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        with pytest.raises(UnsafeCredentialError):
            collection.add(ids=["unsafe"], documents=[url], metadatas=[{}])
        embed.assert_not_called()
        assert collection.get(include=["documents", "metadatas"]) == before
        collection.add(ids=["retry"], documents=["https://h.invalid/?token=demo-0"], metadatas=[{}])
        embed.assert_called_once_with(["https://h.invalid/?token=[secret:token]"])


@pytest.mark.parametrize(
    ("text", "raw", "decoded", "kind"),
    [
        (r"{'password': 'demo\x2d0'}", r"demo\x2d0", "demo-0", "password"),
        (r"{'password': 'demo\x2D0'}", r"demo\x2D0", "demo-0", "password"),
        ("authorization: 'x''demo-0'", "x''demo-0", "x'demo-0", "authorization"),
        ("{authorization: x;demo-0, keep: y}", "x;demo-0", "x;demo-0", "authorization"),
    ],
)
def test_logical_value_and_decoded_drawer_copies(collection, palace_path, text, raw, decoded, kind):
    from mempalace_code.storage import open_store

    expected = text.replace(raw, f"[secret:{kind}]")
    assert protect_text(text) == expected
    assert protect_text(expected) == expected
    meta = {"topic": decoded, "symbol_name": raw}
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        with pytest.raises(UnsafeCredentialError):
            collection.add(ids=[decoded], documents=[text], metadatas=[meta])
        embed.assert_not_called()
        collection.add(ids=["safe"], documents=[text], metadatas=[meta])
        embed.assert_called_once_with([expected])
    reopened = open_store(palace_path, create=False, read_only=True)
    row = reopened.get(include=["documents", "metadatas"])
    assert row["ids"] == ["safe"]
    assert row["documents"] == [expected]
    assert row["metadatas"][0]["topic"] == row["metadatas"][0]["symbol_name"] == "[secret:secret]"


@pytest.mark.parametrize("key", ["authorization", "proxy-authorization", "to%6ben"])
def test_userinfo_and_query_markers_preserve_siblings_on_repeated_writes(key):
    text = f"https://u:demo-0@host.invalid/?{key}=demo-1&keep=y"
    kind = "token" if key == "to%6ben" else "authorization"
    expected = text.replace("demo-0", "[secret:password source=cfg.yml:1]").replace(
        "demo-1", f"[secret:{kind} source=cfg.yml:1]"
    )
    assert protect_text(text, source_file="cfg.yml") == expected
    assert protect_text(expected, source_file="cfg.yml") == expected
    assert protect_text(expected) == expected


@pytest.mark.parametrize(
    "text",
    [
        'const options = {password: "demo-0"};',
        "const options = {password: 'demo-0', keep: true};",
        "const url = 'https://h.invalid/?token=demo-0';",
        'let token = lexer::Token::Word; let token = "demo-0";',
        'let token = crate::lexer::Token::Word; let token = "demo-0";',
    ],
)
def test_complete_quoted_code_values_and_qualified_paths(text):
    kind = "password" if "password" in text else "token"
    expected = text.replace("demo-0", f"[secret:{kind}]")
    assert protect_text(text) == expected
    assert protect_text(expected) == expected


def test_qualified_enum_reference_does_not_exempt_payload_or_quoted_literal():
    assert protect_text('let token = "lexer::Token::Word";') == 'let token = "[secret:token]";'
    with pytest.raises(UnsafeCredentialError):
        protect_text('let token = lexer::Token::Word("demo-0");')


@pytest.mark.parametrize(
    ("text", "source", "copied", "expected"),
    [
        (
            r'url: "https://u:demo\u002D0@h.invalid/"',
            "cfg.yml",
            "demo-0",
            'url: "https://u:[secret:password source=cfg.yml:1]@h.invalid/"',
        ),
        (
            r'{"url":"https://h.invalid/?token=demo\u002d0"}',
            "cfg.json",
            "demo-0",
            '{"url":"https://h.invalid/?token=[secret:token source=cfg.json:1]"}',
        ),
        (
            "https://h.invalid/?next=https://u:demo-0@x.invalid/&authorization=demo-1&keep=y",
            "cfg.yml",
            "demo-1",
            "https://h.invalid/?next=https://u:[secret:password source=cfg.yml:1]@x.invalid/"
            "&authorization=[secret:authorization source=cfg.yml:1]&keep=y",
        ),
        (
            "https://h.invalid/?q=demo-0&authorization=demo-0&keep=y",
            "cfg.yml",
            "demo-0",
            "https://h.invalid/?q=[secret:secret source=cfg.yml:1]"
            "&authorization=[secret:authorization source=cfg.yml:1]&keep=y",
        ),
        (
            "https://u:demo-0@h.invalid/?authorization=demo-1&keep=y",
            "cfg.yml",
            "demo-1",
            "https://u:[secret:password source=cfg.yml:1]@h.invalid/"
            "?authorization=[secret:authorization source=cfg.yml:1]&keep=y",
        ),
    ],
)
def test_uri_scalar_copies_and_neighbor_readback(
    collection, palace_path, text, source, copied, expected
):
    from mempalace_code.storage import open_store

    assert protect_text(text, source_file=source) == expected
    assert protect_text(expected, source_file=source) == expected
    meta = {"source_file": source, "line_start": 1, "topic": copied, "symbol_name": copied}
    no_line = protect_record(
        dict(text=text, topic=copied, source_file=source), identities=("source_file",)
    )
    assert no_line["topic"] == "[secret:secret]"
    safe = protect_record(dict(meta, text=text), identities=("source_file",))
    assert copied not in json.dumps(safe)
    assert protect_record(safe) == safe
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([copied], [text], [{"source_file": source}])
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        with pytest.raises(UnsafeCredentialError):
            collection.add(ids=[copied], documents=[text], metadatas=[meta])
        embed.assert_not_called()
        collection.add(ids=["retry"], documents=[text], metadatas=[meta])
        embed.assert_called_once_with([expected])
    rows = open_store(palace_path, create=False, read_only=True).get(
        include=["documents", "metadatas"]
    )
    assert rows["ids"] == ["retry"]
    assert rows["documents"] == [expected]
    assert rows["metadatas"][0]["topic"] == safe["topic"]
    assert rows["metadatas"][0]["symbol_name"] == safe["symbol_name"]


@pytest.mark.parametrize(
    "text",
    [
        "{url: https://h.invalid/?token=demo-0,keep: yes}",
        "password: config.db,backup-0",
        "password: config.db#backup-0",
        "password: config.db,backup-0\nmissing: [",
        'url: "https://h.invalid/?token=demo-0',
        'url: "https://h.invalid/?token=x demo-0"',
        'url: "https://u:demo-0@h.invalid/',
        r'url: "https://h.invalid/?token=demo\u0026keep=yes"',
        r'url: "https://u:demo\u0040extra@h.invalid/"',
    ],
)
def test_incomplete_or_ambiguous_scalar_refuses_before_embedding(collection, text):
    collection.add(ids=["keep"], documents=["before"], metadatas=[{}])
    before = collection.get(include=["documents", "metadatas"])
    with pytest.raises(UnsafeCredentialError):
        protect_text(text, source_file="cfg.yml")
    with patch.object(collection, "_embed") as embed, pytest.raises(UnsafeCredentialError):
        collection.add(ids=["next"], documents=[text], metadatas=[{}])
    embed.assert_not_called()
    assert collection.get(include=["documents", "metadatas"]) == before


@pytest.mark.parametrize(
    "text",
    [
        "let mut token = None; // pending",
        "let kinds = [Token::Word];",
        "let token = lexer::Token::Word;",
        "password: config.db # explanation",
        "{password: config.db, keep: yes}",
    ],
)
def test_complete_reference_preserved_with_adjacent_literal_guard(text):
    assert protect_text(text, source_file="src/lib.rs") == text
    adjacent = text + '\nlet token = "demo-0";'
    assert protect_text(adjacent) == text + '\nlet token = "[secret:token]";'


@pytest.mark.parametrize("position", ["query", "userinfo"])
def test_json_uri_unicode_pair_protects_decoded_identity(position):
    raw = r"demo\uD801\uDC00%2D0"
    if position == "query":
        text = '{"url":"https://h.invalid/?token=' + raw + '&keep=y"}'
        url = urlsplit(json.loads(text)["url"])
        decoded = parse_qs(url.query)["token"][0]
    else:
        text = '{"url":"https://u:' + raw + '@h.invalid/"}'
        decoded = unquote(urlsplit(json.loads(text)["url"]).password or "")
    assert decoded == "demo\U00010400-0"
    safe = protect_record({"text": text, "topic": decoded})
    assert safe["topic"] == "[secret:secret]"
    assert protect_record(safe) == safe
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([decoded], [text], [{}])


@pytest.mark.parametrize(
    "url",
    [
        "https://h.invalid/demo-outer?token=demo-inner&keep=y",
        "https://a:demo-inner@h.invalid/demo-outer",
        "https://a:demo-inner@h.invalid/demo-outer?token=demo-second&keep=y",
    ],
)
def test_whole_credential_copy_precedes_inner_spans(url):
    text = f'password: "{url}"'
    record = dict(
        text=text,
        topic=url,
        symbol_name=url,
        note=f"before {url} after",
        reference=r"$TOKEN",
        other="demo-outer",
        source_file="cfg.yml",
        line_start=9,
    )
    safe = protect_record(record)
    assert safe["text"] == 'password: "[secret:password source=cfg.yml:9]"'
    assert safe["topic"] == safe["symbol_name"] == "[secret:secret source=cfg.yml:9]"
    assert safe["note"] == "before [secret:secret] after"
    assert safe["reference"] == "$TOKEN"
    assert safe["other"] == "demo-outer"
    assert protect_record(safe) == safe
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([url], [text], [{}])


def test_json_scalar_pair_and_decoded_identity(collection, palace_path):
    from mempalace_code.storage import open_store

    text = r'{"password":"demo\uD801\uDC00-0","keep":"y"}'
    decoded = json.loads(text)["password"]
    expected = '{"password":"[secret:password]","keep":"y"}'
    safe = protect_record(dict(text=text, topic=decoded, symbol_name=decoded))
    assert safe == dict(text=expected, topic="[secret:secret]", symbol_name="[secret:secret]")
    assert protect_record(safe) == safe
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        with pytest.raises(UnsafeCredentialError):
            collection.add(ids=[decoded], documents=[text], metadatas=[{}])
        embed.assert_not_called()
        collection.add(ids=["safe"], documents=[text], metadatas=[{"topic": decoded}])
        embed.assert_called_once_with([expected])
    rows = open_store(palace_path, create=False, read_only=True).get(
        include=["documents", "metadatas"]
    )
    assert rows["ids"] == ["safe"]
    assert rows["documents"] == [expected]
    assert rows["metadatas"][0]["topic"] == "[secret:secret]"


@pytest.mark.parametrize(
    "source",
    [
        None,
        "docs/authorization",
        "docs/Authorization",
        "dir/proxy-authorization",
        "some dir/docs/authorization",
    ],
)
@pytest.mark.parametrize("username", ["demo-0", "demo%2D0"])
def test_opaque_markers_in_both_uri_positions_and_header(source, username):
    address = f" source={source}:1" if source else ""
    url = f"https://{username}:demo%2D0@h.invalid/"
    result = protect_text(url, source_file=source)
    assert result == f"https://[secret:secret{address}]:[secret:password{address}]@h.invalid/"
    assert protect_text(result, source_file=source) == result
    text = "password: demo-0"
    masked = protect_text(text, source_file=source)
    assert masked == f"password: [secret:password{address}]"
    assert protect_text(masked, source_file=source) == masked


@pytest.mark.parametrize("prefix", ["'abc'", '"abc"', "[secret:token]", "${TOKEN}", "<TOKEN>"])
@pytest.mark.parametrize("punctuation", [",", ")", "]", "}"])
def test_query_prefix_requires_complete_field(prefix, punctuation):
    suffix = "&to%6ben=demo-1&keep=y"
    base = "https://h.invalid/?token=" + prefix
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["item"], [base + punctuation + "demo-0" + suffix], [{}])
    complete = base + suffix
    expected = complete.replace("abc", "[secret:token]").replace("demo-1", "[secret:token]")
    assert protect_text(complete) == expected
    assert protect_text(expected) == expected


@pytest.mark.parametrize(
    "statement",
    [
        "let token = None; consume(token);",
        "let mut token = None; if active { consume(token); }",
        "let mut token: Option<usize> = None; // pending",
        "fn show() { let token: Option<&str> = None; consume(token); }",
        "let token : Option < String > = None; consume(token);",
        "let mut token: Option<u32> = None;",
        "if stop { return None; } let mut token: Option<usize> = None;",
        "let token: Option<Token> = None;",
        "fn show() { let token = None; consume(token); }",
        "let token = None; // consume(token);",
        "let token = lexer::Token::Word; consume(token);",
    ],
)
def test_rust_terminated_binding(statement):
    assert protect_text(statement, source_file="sample.rs") == statement
    assert (
        protect_text(statement + '\nlet token = "None";')
        == statement + '\nlet token = "[secret:token]";'
    )
    with pytest.raises(UnsafeCredentialError):
        protect_text('let token = None + "demo-0";')


def test_incoming_marker_provenance_refuses_before_embedding(collection):
    from mempalace_code.credentials import require_safe_identity

    collection.add(ids=["keep"], documents=["ordinary"], metadatas=[{}])
    before = collection.get(include=["documents", "metadatas"])
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        for value in ("ghp_" + "A" * 20, "ghp_" + "A1b" * 12):
            marker = f"[secret:token source=docs/{value}:1]"
            with pytest.raises(UnsafeCredentialError):
                require_safe_identity(marker)
            for document in (
                marker,
                f'{{password: "{marker}", keep: yes}}',
                f"https://u:{marker}@h.invalid/?token=demo-0&keep=y",
            ):
                with pytest.raises(UnsafeCredentialError):
                    protect_text(document)
                with pytest.raises(UnsafeCredentialError):
                    protect_drawers([value], [document], [{"topic": value}])
                with pytest.raises(UnsafeCredentialError):
                    collection.add(
                        ids=["retry"], documents=[document], metadatas=[{"topic": value}]
                    )
            with pytest.raises(UnsafeCredentialError):
                protect_drawers(["sample"], ["ordinary"], [{"symbol_name": marker}])
        embed.assert_not_called()
        assert collection.get(include=["documents", "metadatas"]) == before
        safe = "[secret:token source=docs/authorization:1]"
        collection.add(ids=["retry"], documents=[safe], metadatas=[{}])
        embed.assert_called_once_with([safe])
        assert protect_text(safe) == safe


@pytest.mark.parametrize(
    ("text", "raw", "decoded", "kind"),
    [
        ("kind: Secret\nstringData: {ordinary: 'demo''0'}", "demo''0", "demo'0", "secret"),
        (
            'kind: Secret\ndata: {ordinary: "demo\\u002D0"}\nkeep: yes',
            r"demo\u002D0",
            "demo-0",
            "secret",
        ),
        (
            r'{"kind":"Secret","stringData":{"ordinary":"demo\uD801\uDC00-0"},"keep":1}',
            r"demo\uD801\uDC00-0",
            "demo\U00010400-0",
            "secret",
        ),
        ("kty: oct\nk: demo-0", "demo-0", "demo-0", "private_key"),
        ("{kty: oct, k: 'demo''0', keep: yes}", "demo''0", "demo'0", "private_key"),
    ],
)
def test_structured_scalar_replacement_and_copies(text, raw, decoded, kind):
    source = "docs/authorization"
    line = text[: text.index(raw)].count("\n") + 1
    location = f" source={source}:{line}"
    expected = text.replace(raw, f"[secret:{kind}{location}]")
    safe = protect_record(
        dict(text=text, topic=decoded, symbol_name=raw, source_file=source, line_start=1)
    )
    assert safe["text"] == expected
    assert safe["symbol_name"] == f"[secret:secret{location}]"
    assert safe["topic"] == (safe["symbol_name"] if decoded == raw else "[secret:secret]")
    assert protect_record(safe) == safe
    assert protect_text(expected) == expected
    if kind == "secret":
        included = decode_source(text.encode(), "secret.yaml", force_include=True)
        assert included.skip_reason is None
        assert raw not in included.text
        assert protect_text(included.text) == included.text
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([decoded], [text], [{}])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            '{"password":"https://authorization:demo-0@h.invalid/","keep":1}',
            '{"password":"[secret:password]","keep":1}',
        ),
        (
            "{url: 'https://proxy-authorization:demo-0@h.invalid/', keep: yes}",
            "{url: 'https://proxy-authorization:[secret:password]@h.invalid/', keep: yes}",
        ),
        (
            "https://authorization:demo-0@h.invalid/?authorization=demo-1&keep=y",
            "https://authorization:[secret:password]@h.invalid/?authorization=[secret:authorization]&keep=y",
        ),
        (
            '{"authorization":"Bearer demo-0","keep":1}',
            '{"authorization":"Bearer [secret:authorization]","keep":1}',
        ),
    ],
)
def test_userinfo_header_boundaries(text, expected):
    assert protect_text(text) == expected
    assert protect_text(expected) == expected
    assert protect_record(dict(text=text, topic="demo-0"))["topic"] == "[secret:secret]"
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["demo-0"], [text], [{}])


def test_rust_typed_pending_source_is_verbatim():
    source = (
        "pub fn typed_pending() -> Option<usize> {\n"
        "    let mut token: Option<usize> = None;\n"
        "    token\n"
        "}\n"
    )
    result = decode_source(source.encode(), "typed.rs", force_include=True, source_file="typed.rs")
    assert result.skip_reason is None
    assert result.text == source
    mixed = source + 'let token = "demo-0";'
    assert protect_text(mixed) == source + 'let token = "[secret:token]";'


@pytest.mark.parametrize(
    "text",
    [
        'let token: Option<&str> = Some("demo-0");',
        'let mut token: Option<String> = "demo-0";',
        'let mut token: Option<usize> = None + "demo-0";',
        'let token: Option<usize> = None.or(Some("demo-0"));',
    ],
)
def test_rust_typed_binding_with_literal_is_refused(text):
    with pytest.raises(UnsafeCredentialError):
        protect_text(text)


@pytest.mark.parametrize(
    ("assignment", "masked"),
    [
        ('password += "demo-0";', 'password += "[secret:password]";'),
        ('password\n    += "demo-0";', 'password\n    += "[secret:password]";'),
        (
            'authorization\r\n +=\n "Bearer demo-0";',
            'authorization\r\n +=\n "Bearer [secret:authorization]";',
        ),
        ('token+="demo-0";', 'token+="[secret:token]";'),
        ('authorization += "Bearer demo-0";', 'authorization += "Bearer [secret:authorization]";'),
        (
            'authorization +=\n    "Bearer demo-0";',
            'authorization +=\n    "Bearer [secret:authorization]";',
        ),
        ('password +=\r\n"demo-0";', 'password +=\r\n"[secret:password]";'),
        (
            'authorization += suffix; let password = "demo-0";',
            'authorization += suffix; let password = "[secret:password]";',
        ),
        (
            "authorization += suffix(); let mut token: Option<usize> = None; "
            'let password = "demo-0";',
            "authorization += suffix(); let mut token: Option<usize> = None; "
            'let password = "[secret:password]";',
        ),
    ],
)
def test_compound_assignment_next_to_empty_rust_option(assignment, masked):
    ordinary = (
        "fn typed_pending(stop: bool) -> Option<usize> {\n"
        "    if stop { return None; } let mut token: Option<usize> = None;\n"
        "    token\n"
        "}\n"
    )
    start = ordinary + "fn build() -> String { let mut password = prefix(); "
    end = " password }"
    source = start + assignment + end
    expected = start + masked + end
    assert protect_text(source) == expected
    assert protect_text(expected) == expected
    ids, texts, metadata = protect_drawers(["file"], [source], [{"topic": "demo-0"}])
    assert (ids, texts) == (["file"], [expected])
    assert metadata[0]["topic"] == "[secret:secret]"
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["demo-0"], [source], [{}])
    assert protect_drawers(["demo-0"], [ordinary], [{}]) == (["demo-0"], [ordinary], [{}])


@pytest.mark.parametrize(
    "assignment",
    [
        'password+=demo42; token+="other-0"',
        'password += suffix\n    .unwrap_or("demo-0");',
        'authorization\n += "password=demo-0, user=x";',
        'token += "password=demo-0";',
        'password+="$prefix"demo-0',
        'password+="prefix"}demo-0',
        'password += suffix//;\n    .unwrap_or("demo-0");',
        'token += suffix # }\r\n    + "demo-0";',
        'authorization+=""}demo-0',
        'authorization += "Bearer demo-0" + more;',
        "authorization+=demo42;",
        'authorization += prefix + "demo-0";',
        'password += &"demo-0";',
        'token += r#"demo-0"#;',
        'authorization +=\n    make_value("demo-0");',
    ],
)
def test_ambiguous_append_refuses_mixed_record(assignment):
    ordinary = "pub fn scan(token: Option<usize>) -> Option<usize> { token }\n"
    value = "demo42" if "demo42" in assignment else "demo-0"
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["file"], [ordinary + assignment], [{"topic": value}])
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([value], [ordinary + assignment], [{}])
    assert protect_drawers([value], [ordinary], [{}]) == ([value], [ordinary], [{}])


@pytest.mark.parametrize(
    "body",
    [
        'let authorization_token = "demo-0";',
        'authorization_token += "demo-0";',
    ],
)
def test_rust_option_does_not_hide_authorization_token(body):
    source = "fn a() {} fn b(mut token: Option<usize>) { " + body + " }"
    expected = source.replace("demo-0", "[secret:authorization]")
    assert protect_text(source) == expected
    assert protect_text(expected) == expected
    _, texts, metadata = protect_drawers(["file"], [source], [{"topic": "demo-0"}])
    assert texts == [expected]
    assert metadata[0]["topic"] == "[secret:secret]"
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["demo-0"], [source], [{}])


@pytest.mark.parametrize(
    ("assignment", "kind"),
    [
        ('password /* note */ += "demo-0";', "password"),
        ('password += /* note */ "demo-0";', "password"),
        ('password // note\n    += "demo-0";', "password"),
        ('authorization /* note */ += "Bearer demo-0";', "authorization"),
    ],
)
def test_comment_inside_append_keeps_literal_protected(assignment, kind):
    source = "pub fn scan(token: Option<usize>) -> Option<usize> { token }\n" + assignment
    expected = source.replace("demo-0", f"[secret:{kind}]")
    assert protect_text(source) == expected
    assert protect_text(expected) == expected
    _, texts, metadata = protect_drawers(["file"], [source], [{"topic": "demo-0"}])
    assert texts == [expected]
    assert metadata[0]["topic"] == "[secret:secret]"
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["demo-0"], [source], [{}])


@pytest.mark.parametrize(
    "assignment",
    [
        'password += suffix\n    // note\n    .unwrap_or("demo-0");',
        'password += suffix /* note */ + "demo-0";',
        'password += "demo-0" /* note */ + more;',
    ],
)
def test_comment_after_append_does_not_hide_continuation(assignment):
    source = "pub fn scan(token: Option<usize>) -> Option<usize> { token }\n" + assignment
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["file"], [source], [{"topic": "demo-0"}])


@pytest.mark.parametrize(
    ("counter", "kind"),
    [
        ('token // password="demo-0"\n    += 1;', "password"),
        ('token += // password="demo-0"\n    1;', "password"),
        ('authorization // token="demo-0"\n    += suffix;', "token"),
    ],
)
def test_assignment_in_append_comment_is_protected(counter, kind):
    source = "pub fn scan(token: Option<usize>) -> Option<usize> { token }\n" + counter
    expected = source.replace("demo-0", f"[secret:{kind}]")
    assert protect_text(source) == expected
    assert protect_text(expected) == expected
    _, texts, metadata = protect_drawers(["file"], [source], [{"topic": "demo-0"}])
    assert texts == [expected]
    assert metadata[0]["topic"] == "[secret:secret]"
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["demo-0"], [source], [{}])


@pytest.mark.parametrize(
    "counter",
    [
        'token /* password="demo-0" */ += 1;',
        'token += /* password="demo-0" */ 1;',
    ],
)
def test_assignment_in_append_block_comment_is_refused(counter):
    source = "pub fn scan(token: Option<usize>) -> Option<usize> { token }\n" + counter
    with pytest.raises(UnsafeCredentialError):
        protect_text(source)
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["file"], [source], [{"topic": "demo-0"}])


@pytest.mark.parametrize(
    "assignment",
    [
        'password /* token="demo-1" */ += "demo-0";',
        'password // token="demo-1"\n    += "demo-0";',
        'password += /* token="demo-1" */ "demo-0";',
        'authorization /* token="demo-1" */ += "Bearer demo-0";',
    ],
)
def test_assignment_in_comment_of_literal_append_is_refused(assignment):
    source = "pub fn scan(token: Option<usize>) -> Option<usize> { token }\n" + assignment
    with pytest.raises(UnsafeCredentialError):
        protect_text(source)
    for value in ("demo-0", "demo-1"):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers(["file"], [source], [{"topic": value}])
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([value], [source], [{}])


@pytest.mark.parametrize("operator", ["=", "+=", ": "])
def test_rust_option_refuses_nested_authorization_token(operator):
    source = f'authorization_token{operator}"password=demo-0, user=x"'
    for prefix in ("", "fn b(token: Option<usize>) {}\n"):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers(["file"], [prefix + source], [{"topic": "demo-0"}])
        with pytest.raises(UnsafeCredentialError):
            protect_drawers(["demo-0"], [prefix + source], [{}])
        assert protect_drawers(["demo-0"], ["ok"], [{}]) == (["demo-0"], ["ok"], [{}])


def test_compound_assignment_label_does_not_suppress_copies():
    source = 'password="token += 1"'
    copy = "copy_token += 1"
    _, _, metadata = protect_drawers(["file"], [source], [{"topic": copy}])
    assert metadata[0]["topic"] == "copy_[secret:secret]"
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([copy], [source], [{}])
    assert protect_drawers([copy], ["ok"], [{}]) == ([copy], ["ok"], [{}])


def test_rust_none_turbofish_only_for_complete_declarations():
    for statement in (
        "let token = None::<String>;",
        "let mut token = None::<String>; consume(token);",
    ):
        assert protect_text(statement) == statement
        assert (
            protect_text(statement + ' let token = "demo-0";')
            == statement + ' let token = "[secret:token]";'
        )
    assert protect_text('let token = "None::<String>";') == 'let token = "[secret:token]";'
    with pytest.raises(UnsafeCredentialError):
        protect_text('let token = None::<String> + "demo-0";')


def test_incoming_marker_copy_refuses_across_fields_before_embedding(collection):
    marker = "[secret:private_key source=docs/demo-0:1]"
    documents = [
        "kty: RSA\nd: " + marker + '\np: "demo\\u002D0"',
        "kty: RSA\nd: demo-0\np: " + marker,
        "password=demo-0\n" + marker,
    ]
    for text in documents:
        with pytest.raises(UnsafeCredentialError):
            protect_text(text)
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([marker], ["password=demo-0"], [{}])
    with pytest.raises(UnsafeCredentialError):
        protect_record({"nested": [{"note": marker}], "text": r'password="demo\u002D0"'})
    with pytest.raises(UnsafeCredentialError):
        protect_record({"text": "before " + marker, "nested": [{"password": "demo-0"}]})

    collection.add(ids=["keep"], documents=["ordinary"], metadatas=[{}])
    before = collection.get(include=["documents", "metadatas"])
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        for text in documents:
            with pytest.raises(UnsafeCredentialError):
                collection.add(ids=["retry"], documents=[text], metadatas=[{}])
        with pytest.raises(UnsafeCredentialError):
            collection.add(ids=[marker], documents=["password=demo-0"], metadatas=[{}])
        embed.assert_not_called()
        assert collection.get(include=["documents", "metadatas"]) == before
        safe = "[secret:private_key source=docs/config.yml:1]"
        collection.add(
            ids=["retry"], documents=[documents[1].replace(marker, safe)], metadatas=[{}]
        )
        embed.assert_called_once_with(["kty: RSA\nd: [secret:private_key]\np: " + safe])


@pytest.mark.parametrize("value", ["private_key", "secret", "source", "12"])
def test_marker_label_and_line_are_not_provenance_copies(value):
    marker = "[secret:private_key source=docs/config.yml:12]"
    text = f'password: "{value}"\n{marker}'
    protected = protect_drawers([marker], [text], [{"topic": marker}])
    assert protected == (
        [marker],
        ['password: "[secret:password]"\n' + marker],
        [{"topic": marker}],
    )
    assert protect_drawers(*protected) == protected


@pytest.mark.parametrize(
    ("field", "label"),
    [
        ("stringData: {'ordinary': 'demo''0'}", "secret"),
        ("config: {'password': 'demo''0'}", "password"),
    ],
)
def test_block_yaml_flow_preserves_unrelated_sibling(field, label):
    text = "kind: Secret\nmetadata: {name: demo0}\n" + field
    expected = text.replace("demo''0", f"[secret:{label}]")
    protected = protect_drawers(["demo0"], [text], [{"topic": "demo'0", "symbol_name": "demo0"}])
    assert protected == (
        ["demo0"],
        [expected],
        [{"topic": "[secret:secret]", "symbol_name": "demo0"}],
    )
    assert protect_drawers(*protected) == protected
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["demo'0"], [text], [{}])


@pytest.mark.parametrize("literal", [r"'demo\x2d0'", "'demo''0'"])
def test_ambiguous_python_mapping_keeps_both_decodings(literal):
    import ast

    text = "{'nested': {'password': " + literal + "}}"
    python_value = ast.literal_eval(text)["nested"]["password"]
    yaml_value = yaml.safe_load(text)["nested"]["password"]
    assert python_value != yaml_value
    safe = protect_record({"text": text, "topic": python_value, "symbol_name": yaml_value})
    assert safe["topic"] == safe["symbol_name"] == "[secret:secret]"
    assert protect_record(safe) == safe
    for value in (python_value, yaml_value):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([value], [text], [{}])


@pytest.mark.parametrize(
    "prefix", ["kind: Secret\nstringData: {a: 'demo''0'}", "password: 'demo''0'"]
)
def test_unsafe_flow_copy_refuses_before_embedding(collection, prefix):
    text = prefix + "\nmetadata: {annotations: {note: copy demo'0}}"
    assert yaml.safe_load(text)["metadata"]["annotations"]["note"] == "copy demo'0"
    with pytest.raises(UnsafeCredentialError):
        protect_text(text)
    with patch.object(collection, "_embed") as embed, pytest.raises(UnsafeCredentialError):
        collection.add(ids=["unsafe"], documents=[text], metadatas=[{}])
    embed.assert_not_called()


@pytest.mark.parametrize("note", ['"copy demo\'0"', "demo'0"])
def test_representable_flow_copy_preserves_neighbors(note):
    text = "kind: Secret\nstringData: {a: 'demo''0'}\nmetadata: {note: " + note + ", keep: yes}"
    expected = text.replace("demo''0", "[secret:secret]").replace("demo'0", "[secret:secret]")
    assert protect_text(text) == expected
    assert yaml.safe_load(expected)["metadata"]["keep"] is True
    assert protect_text(expected) == expected


def test_python_mapping_syntax_protects_lambda_copies_and_identities():
    import ast

    text = r"cfg = lambda: {'password': 'demo\x2d0'}"
    assert isinstance(ast.parse(text).body[0], ast.Assign)
    assert isinstance(yaml.safe_load(text), dict)
    expected = "cfg = lambda: {'password': '[secret:password]'}"
    safe = protect_record(dict(text=text, topic="demo-0", symbol_name=r"demo\x2d0"))
    assert safe == dict(text=expected, topic="[secret:secret]", symbol_name="[secret:secret]")
    assert protect_record(safe) == safe
    for identity in ("demo-0", "[secret:key source=src/demo-0:7]"):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([identity], [text], [{}])


def test_mapping_literal_offsets_use_the_matching_python_value_only():
    import ast

    pairs = ", ".join(f"'key{i}': 'demo\\x2d{i}'" for i in range(16))
    text = "имя = lambda: {'kind': 'Secret', 'stringData': {" + pairs + "}}"
    copies = [f"demo-{i}" for i in range(16)]
    with patch.object(ast, "parse", wraps=ast.parse) as parse:
        safe = protect_record(dict(text=text, copies=copies))
    assert parse.call_count == 1
    assert safe["copies"] == ["[secret:secret]"] * len(copies)
    assert protect_record(safe) == safe


def test_yaml_mapping_syntax_preserves_siblings_without_python_decoding():
    import ast

    text = "{name: demo0, 'password': 'demo''0', note: two words}"
    with pytest.raises(SyntaxError):
        ast.parse(text)
    assert yaml.safe_load(text)["password"] == "demo'0"
    expected = text.replace("demo''0", "[secret:password]")
    result = protect_drawers(["demo0"], [text], [{"topic": "demo'0", "symbol_name": "demo0"}])
    assert result == (["demo0"], [expected], [{"topic": "[secret:secret]", "symbol_name": "demo0"}])
    assert protect_drawers(*result) == result


@pytest.mark.parametrize("prefix", ["kty: RSA\nd: demo-0\np: ", "password: demo-0\nnote: "])
def test_escaped_marker_path_checked_against_record_before_embedding(collection, prefix):
    unsafe = prefix + r'"[secret\u003aprivate_key source=demo\u002d0:1]"'
    safe = prefix + r'"[secret\u003aprivate_key source=docs/config\u002eyml:1]"'
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["item"], [unsafe], [{}])
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        with pytest.raises(UnsafeCredentialError):
            collection.add(ids=["item"], documents=[unsafe], metadatas=[{}])
        embed.assert_not_called()
        expected = safe.replace(
            "demo-0", "[secret:private_key]" if prefix.startswith("kty") else "[secret:password]"
        )
        collection.add(ids=["item"], documents=[safe], metadatas=[{}])
        embed.assert_called_once_with([expected])
        assert protect_text(expected) == expected


@pytest.mark.parametrize("prefix", ["kind: Secret\nstringData:\n  a: demo-0", "password: demo-0"])
def test_yaml_block_copy_requires_valid_replacement(collection, prefix):
    text = prefix + "\nnote: demo-0 copy"
    assert yaml.safe_load(text)["note"] == "demo-0 copy"
    with pytest.raises(UnsafeCredentialError):
        protect_text(text)
    with patch.object(collection, "_embed") as embed, pytest.raises(UnsafeCredentialError):
        collection.add(ids=["item"], documents=[text], metadatas=[{}])
    embed.assert_not_called()
    for suffix in ('\nnote: "demo-0 copy"', "\nnote: copy demo-0", "\nnote: everyday input"):
        masked = protect_text(prefix + suffix)
        assert masked.endswith(suffix.replace("demo-0", "[secret:secret]"))
        assert protect_text(masked) == masked
        assert "demo-0" not in str(yaml.safe_load(masked))


@pytest.mark.parametrize(
    "suffix",
    [
        "\ndemo-0 copy",
        "\n# demo-0 copy\n* item",
        '\nprint("demo-0 copy")',
        "\nINFO demo-0 copy",
    ],
)
def test_ordinary_copy_context_does_not_require_yaml(suffix):
    text = 'password="demo-0"' + suffix
    expected = 'password="[secret:password]"' + suffix.replace("demo-0", "[secret:secret]")
    assert protect_text(text) == expected
    assert protect_text(expected) == expected


@pytest.mark.parametrize("separator", [":", r"\u003a"])
def test_escaped_marker_path_in_separate_fields(separator):
    marker = f'"[secret{separator}private_key source=docs/demo' + r'\u002d0:7]"'
    text = r'password="demo\u002d0"'
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([marker], [text], [{}])
    with pytest.raises(UnsafeCredentialError):
        protect_record({"text": text, "nested": [{"note": "note: " + marker}]})

    safe = marker.replace(r"demo\u002d0", r"config\u002eyml")
    result = protect_drawers([safe], [text], [{"note": safe}])
    assert result == ([safe], ['password="[secret:password]"'], [{"note": safe}])
    assert protect_drawers(*result) == result
    assert protect_text("password: " + safe) == "password: " + safe


def test_flow_copy_in_separate_metadata_must_remain_representable():
    with pytest.raises(UnsafeCredentialError):
        protect_record({"text": "password=demo-0", "note": "metadata: {note: copy demo-0}"})


@pytest.mark.parametrize(
    ("name", "scheme", "indent"),
    [
        ("authorization", "Bearer ", ""),
        ("authorization", "", ""),
        ("proxy-authorization", "Basic ", "  "),
        ("authorization", "Token ", "\r\n  "),
        ("password", "", " "),
    ],
    ids=["bearer", "scheme-free", "basic", "token", "indented"],
)
def test_quoted_mapping_value_keeps_its_full_literal(name, scheme, indent):
    raw = r"demo\x2d0"
    body = indent + f"{{'{name}': '{scheme}{raw}'}}"
    kind = "password" if name == "password" else "authorization"
    expected = body.replace(raw, f"[secret:{kind}]")
    result = protect_record(dict(text=body, topic="demo-0", symbol_name=raw))
    assert result == dict(text=expected, topic="[secret:secret]", symbol_name="[secret:secret]")
    assert protect_record(result) == result
    for identity in ("demo-0", "[secret:key source=docs/demo-0:7]"):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([identity], [body], [{}])


def test_quoted_mapping_value_in_block_yaml_keeps_ordinary_siblings():
    text = r"headers: {'authorization': 'Bearer demo\x2d0'}" + "\nnote: demo-0"
    expected = text.replace(r"demo\x2d0", "[secret:authorization]")
    result = protect_drawers(["demo-0"], [text], [{"topic": "demo-0"}])
    assert result == (["demo-0"], [expected], [{"topic": "demo-0"}])
    assert protect_drawers(*result) == result


@pytest.mark.parametrize("value", [r"demo\u002d0", "demo-0"], ids=["raw", "decoded"])
def test_escaped_location_checks_both_path_spellings_before_embedding(collection, value):
    marker = r'"[secret\u003akey source=docs/demo\u002d0:7]"'
    text = f"password: '{value}'"
    key = marker + ": yes"
    assert protect_text(key) == key
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([marker], [text], [{}])
    with pytest.raises(UnsafeCredentialError):
        protect_record({"text": text, "nested": [{"note": marker}]})
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        with pytest.raises(UnsafeCredentialError):
            collection.add(ids=["item"], documents=[text + "\n" + key], metadatas=[{}])
        embed.assert_not_called()
        retry = "password: 'retry-0'\n" + key
        collection.add(ids=["item"], documents=[retry], metadatas=[{}])
        embed.assert_called_once_with([retry.replace("retry-0", "[secret:password]")])


@pytest.mark.parametrize("value", ["key", "7", r"\u003a", "source"])
def test_escaped_location_preserves_marker_syntax_and_line(value):
    marker = r'"[secret\u003akey source=docs/config\u002eyml:7]"'
    text = f"password: '{value}'"
    result = protect_drawers([marker], [text], [{"note": marker}])
    assert result == ([marker], ["password: '[secret:password]'"], [{"note": marker}])
    assert protect_drawers(*result) == result


def test_escaped_location_in_keys_and_values_stays_opaque():
    marker = r'"[secret\u003akey source=docs/authorization:7]"'
    for text in (marker + ": yes", "authorization: " + marker, "note: " + marker):
        assert protect_text(text) == text


def test_escaped_location_offsets_start_at_the_quoted_token_after_a_yaml_tag():
    marker = r'!!str "[secret\u003akey source=docs/config\u002eyml:7]"'
    text = "note: " + marker
    assert protect_text(text) == text
    with pytest.raises(UnsafeCredentialError):
        protect_text(r"password: 'config\u002eyml'" + "\n" + text)


@pytest.mark.parametrize("name", ["authorization", "proxy-authorization"])
@pytest.mark.parametrize("separator", [" ", r"\u0020", r" \t"], ids=["space", "unicode", "mixed"])
@pytest.mark.parametrize("colon", [":", r"\u003a"], ids=["plain", "escaped"])
def test_authorization_scalar_preserves_exact_marker(name, separator, colon):
    from mempalace_code.credentials import require_safe_identity

    marker = f"[secret{colon}key source=docs/password:7]"
    text = f'{name}: "Bearer{separator}{marker}"'
    assert yaml.safe_load(text)[name].split()[-1] == "source=docs/password:7]"
    assert protect_text(text) == text
    require_safe_identity(text)
    result = protect_drawers([text], [text], [{"note": text}])
    assert result == ([text], [text], [{"note": text}])
    assert protect_drawers(*result) == result


@pytest.mark.parametrize("name", ["authorization", "proxy-authorization"])
@pytest.mark.parametrize(
    ("template", "prefix", "payload"),
    [
        ('{name}: "{value}"', r"Bearer\u0020", "demo-0"),
        ('{name}: "{value}"', r"Basic \t", r"demo\u002d0"),
        ("{{'{name}': '{value}'}}", "Bearer ", r"\x20demo\x2d0"),
        ("{{'{name}': '{value}'}}", "Token ", r"\tdemo\x2d0"),
    ],
    ids=["yaml-space", "yaml-tab", "python-space", "python-tab"],
)
def test_authorization_scalar_isolates_each_payload(name, template, prefix, payload):
    body = template.format(name=name, value=prefix + payload)
    expected = template.format(name=name, value=prefix + "[secret:authorization]")
    result = protect_record(dict(text=body, topic="demo-0", symbol_name=payload))
    assert result == dict(text=expected, topic="[secret:secret]", symbol_name="[secret:secret]")
    assert protect_record(result) == result
    raw = prefix + payload
    copied = protect_record(dict(text=body, topic=raw))
    assert copied["text"] == expected
    assert "[secret:" in copied["topic"]
    assert "demo" not in copied["topic"]
    assert protect_record(copied) == copied
    for identity in ("demo-0", "[secret:key source=docs/demo-0:7]", raw):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([identity], [body], [{}])


@pytest.mark.parametrize(
    ("decoration", "comment"),
    [
        ("!!str", "Authorization: Bearer demo-0"),
        ("&label", 'quoted "text" Proxy-Authorization: Basic demo-0'),
        ("!!str &label", "password: demo-0"),
    ],
    ids=["tag", "anchor", "both"],
)
def test_marker_token_excludes_yaml_decoration_and_comment(decoration, comment):
    marker = r'"[secret\u003akey]"'
    text = f"note: {decoration} # {comment}\n  {marker}"
    assert yaml.safe_load(text) == {"note": "[secret:key]"}
    kind = "password" if comment.startswith("password") else "authorization"
    safe = protect_record(dict(text=text, topic="demo-0"))
    assert safe["text"] == text.replace("demo-0", f"[secret:{kind}]")
    assert safe["topic"] == "[secret:secret]"
    assert protect_record(safe) == safe
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["demo-0"], [text], [{}])


def test_marker_token_keeps_neighbors_in_the_same_scalar():
    text = r'note: "before [secret\u003akey source=docs/password:7] after demo-0"'
    body = "password: demo-0\n" + text
    expected = "password: [secret:password]\n" + text.replace("demo-0", "[secret:secret]")
    assert protect_text(body) == expected
    assert protect_text(expected) == expected


def test_authorization_location_refuses_decoded_provider_before_embedding(collection):
    from mempalace_code.credentials import require_safe_identity

    safe = r'authorization: "Bearer [secret\u003akey source=docs/password:7]"'
    unsafe = safe.replace("password", r"ghp\u005f" + "A" * 20)
    with pytest.raises(UnsafeCredentialError):
        require_safe_identity(unsafe)
    with pytest.raises(UnsafeCredentialError):
        protect_drawers([unsafe], ["ordinary"], [{}])
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        with pytest.raises(UnsafeCredentialError):
            collection.add(ids=["item"], documents=[unsafe], metadatas=[{}])
        embed.assert_not_called()
        collection.add(ids=["item"], documents=[safe], metadatas=[{}])
        embed.assert_called_once_with([safe])


@pytest.mark.parametrize(
    "text",
    [
        r"headers = {'authorization': 'Bearer \x20demo\x2d0'}",
        r'authorization = "Basic\u0020demo-0"',
    ],
    ids=["mapping", "assignment"],
)
def test_authorization_scalar_quoted_source_uses_the_complete_literal(text):
    result = protect_record(dict(text=text, topic="demo-0"))
    assert result["topic"] == "[secret:secret]"
    assert "[secret:authorization]" in result["text"]
    assert "demo" not in result["text"]
    assert protect_record(result) == result
    with pytest.raises(UnsafeCredentialError):
        protect_drawers(["demo-0"], [text], [{}])


@pytest.mark.parametrize(
    "text",
    [
        r'authorization = "Bearer [secret\u003akey source=docs/password:7]"',
        r'headers = {"authorization": "Basic\u0020[secret\u003akey source=docs/authorization:7]"}',
        'note: "Bearer\n    version\\t2"',
        'fn handle() { let token = None; consume(token); }\n// "Bearer words"',
    ],
    ids=["assignment", "mapping", "folded-note", "ordinary-rust"],
)
def test_authorization_scalar_preserves_ordinary_source(text):
    from mempalace_code.credentials import require_safe_identity

    require_safe_identity(text)
    assert protect_text(text) == text
    assert protect_drawers(["item"], [text], [{}]) == (["item"], [text], [{}])


@pytest.mark.parametrize("separator", [" ", "\n    ", "\r\n    "], ids=["plain", "lf", "crlf"])
@pytest.mark.parametrize(
    "marker",
    [
        "[secret:secret]",
        r"[secret\u003asecret]",
        r"[secret\u003akey source=docs/config\u002eyml:7]",
    ],
    ids=["literal", "escaped", "location"],
)
def test_folded_note_preserves_markers_and_generated_copies(separator, marker):
    note = 'note: "Bearer' + separator + r"version\t2 "
    ordinary = note + marker + '"'
    assert yaml.safe_load(ordinary)["note"].startswith("Bearer version\t2 ")
    assert protect_text(ordinary) == ordinary
    text = "password: demo-0\n" + note + 'demo-0"'
    expected = "password: [secret:password]\n" + note + '[secret:secret]"'
    assert protect_text(text) == expected
    assert protect_text(expected) == expected
    combined = text[:-1] + " " + marker + '"'
    source = "docs/config.yml"
    result = protect_drawers(["sample"], [combined], [{"source_file": source, "line_start": 7}])
    line = 9 if "\n" in separator else 8
    assert result[1] == [
        "password: [secret:password source=docs/config.yml:7]\n"
        + note
        + f'[secret:secret source=docs/config.yml:{line}] {marker}"'
    ]
    assert protect_drawers(*result) == result


@pytest.mark.parametrize("separator", ["\n    ", "\r\n    "], ids=["lf", "crlf"])
def test_folded_note_still_refuses_unsafe_provenance(separator):
    from mempalace_code.credentials import require_safe_identity

    prefix = 'note: "Bearer' + separator + r"version\t2 "
    unsafe = prefix + r'[secret\u003akey source=docs/demo\u002d0:7]"'
    with pytest.raises(UnsafeCredentialError):
        protect_text("password: demo-0\n" + unsafe)
    with pytest.raises(UnsafeCredentialError):
        require_safe_identity(unsafe.replace(r"demo\u002d0", r"ghp\u005f" + "A" * 20))


@pytest.mark.parametrize("name", ["authorization", "proxy-authorization"])
@pytest.mark.parametrize(
    ("template", "prefix", "separator", "raw"),
    [
        ("{{'{name}': '{value}'}}", "Bearer ", r"\x20", r"demo\x2d0"),
        ("{{'{name}': '{value}'}}", "Token ", r"\t", r"demo\x2d0"),
        ('{name}: "{value}"', " ", "", "demo-0"),
        ('{name}: "{value}"', r"\t", "", "demo-0"),
        ('{name}: "{value}"', " Bearer ", "", "demo-0"),
        ('{name}: "{value}"', r"\tBasic ", r"\t", r"demo\u002d0"),
        ('{name}: "{value}"', "Basic ", r"\t", r"demo\u002d0"),
        ('{name}: "{value}"', "Bearer ", "", "demo-0"),
    ],
    ids=["python-space", "python-tab", "space", "tab", "lead", "escaped-lead", "yaml-tab", "plain"],
)
def test_authorization_payload_spellings(name, template, prefix, separator, raw):
    full = prefix + separator + raw
    text = template.format(name=name, value=full)
    copies = [raw, "demo-0", separator + raw, full]
    result = protect_record(dict(text=text, topic=raw, copies=copies))
    assert "[secret:authorization]" in result["text"]
    for label in ("[secret:secret]", r"[secret\u003akey source=docs/password:7]"):
        marker = template.format(name=name, value=prefix + separator + label)
        assert protect_text(marker) == marker
    assert "demo" not in str(result)
    assert all("[secret:" in value for value in result["copies"])
    assert protect_record(result) == result
    for identity in copies:
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([identity], [text], [{}])


def test_authorization_payload_spellings_refuse_before_embedding(collection):
    body = r"{'authorization': 'Bearer \x20demo\x2d0'}"
    leading = 'authorization: " Bearer demo-0"'
    with patch.object(collection, "_embed", wraps=collection._embed) as embed:
        for text, identity in [(body, r"demo\x2d0"), (leading, "demo-0")]:
            with pytest.raises(UnsafeCredentialError):
                collection.add(ids=[identity], documents=[text], metadatas=[{}])
        embed.assert_not_called()
        collection.add(ids=["retry"], documents=[leading], metadatas=[{}])
        embed.assert_called_once_with(['authorization: " Bearer [secret:authorization]"'])


@pytest.mark.parametrize("scheme", ["Bearer", "Basic", "Token"])
@pytest.mark.parametrize("quote", ["", '"'], ids=["plain", "quoted"])
def test_embedded_authorization_copy_preserves_scheme(scheme, quote):
    header = f"{scheme} demo-0"
    note = f"{header} today"
    text = f'authorization: "{header}"\nnote: {quote}{note}{quote}'
    expected = f"{scheme} [secret:secret] today"
    result = protect_record(dict(text=text, topic=note, symbol_name=header))
    assert result == {
        "text": f'authorization: "{scheme} [secret:authorization]"\nnote: {quote}{expected}{quote}',
        "topic": expected,
        "symbol_name": "[secret:secret]",
    }
    assert yaml.safe_load(result["text"])["note"] == expected
    assert protect_text(text) == result["text"]
    assert protect_record(result) == result


@pytest.mark.parametrize("name", ["authorization", "proxy-authorization"])
@pytest.mark.parametrize("fold", ["\n    ", "\r\n    ", " "], ids=["lf", "crlf", "single"])
@pytest.mark.parametrize("separator", [" ", r"\u0020", r" \t"], ids=["space", "escaped", "mixed"])
def test_embedded_authorization_copy_prefers_longer_payload(name, fold, separator):
    prefix = "Bearer" + separator
    header = prefix + "demo-0"
    note = f"version{fold}{header}-extra [secret:secret]"
    text = f'{name}: "{header}"\npassword: demo-0-extra\nnote: "{note}"'
    masked = f"version{fold}{prefix}[secret:secret] [secret:secret]"
    result = protect_drawers(["item"], [text], [{"topic": note, "symbol_name": header}])
    expected = (
        f'{name}: "{prefix}[secret:authorization]"\npassword: [secret:password]\nnote: "{masked}"'
    )
    assert result == (["item"], [expected], [{"topic": masked, "symbol_name": "[secret:secret]"}])
    assert protect_text(text) == expected
    assert protect_text(expected) == expected
    assert protect_drawers(*result) == result
    for identity in (header, note, "[secret:key source=docs/Bearer demo-0:7]"):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([identity], [text], [{}])


@pytest.mark.parametrize("scheme", ["Bearer", "Basic", "Token"])
@pytest.mark.parametrize("value", ["example", "20331"], ids=["word", "number"])
@pytest.mark.parametrize("separator", [" ", "\t", r"\t"], ids=["space", "tab", "escaped"])
def test_simple_authorization_copy_only_in_known_context(scheme, value, separator):
    prefix = scheme + separator
    header = prefix + value
    other = "Basic" if scheme == "Bearer" else "Bearer"
    ordinary = f'ordinary: "keep {value} today, {other} {value}, Not{scheme} {value}"'
    text = f'authorization: "{header}"\nnote: "{header} today"\n{ordinary}'
    expected = (
        f'authorization: "{prefix}[secret:authorization]"\n'
        f'note: "{prefix}[secret:secret] today"\n{ordinary}'
    )
    assert protect_text(text) == expected
    assert protect_text(expected) == expected
    assert yaml.safe_load(expected)["ordinary"] == yaml.safe_load(text)["ordinary"]
    result = protect_drawers(["item"], [text], [{"topic": header}])
    assert result == (["item"], [expected], [{"topic": "[secret:secret]"}])
    assert protect_drawers(*result) == result
    for identity in (value, header, f"[secret:key source=docs/{value}:7]"):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([identity], [text], [{}])


@pytest.mark.parametrize("separator", [" ", r"\u0020", r" \t"], ids=["space", "escaped", "mixed"])
@pytest.mark.parametrize("value", ["example", "20331"], ids=["word", "number"])
def test_simple_authorization_copy_keeps_longest_payload_and_marker(separator, value):
    prefix = "Bearer" + separator
    longer = value + "-extra"
    note = f"{prefix}{longer} [secret:secret] {prefix}{value} today"
    text = f'proxy-authorization: "{prefix}{value}"\npassword: {longer}\nnote: "{note}"'
    masked = f"{prefix}[secret:secret] [secret:secret] {prefix}[secret:secret] today"
    result = protect_record(dict(text=text, topic=note))
    assert result["text"] == (
        f'proxy-authorization: "{prefix}[secret:authorization]"\n'
        f'password: [secret:password]\nnote: "{masked}"'
    )
    assert result["topic"] == masked
    assert protect_record(result) == result


@pytest.mark.parametrize("lead", ["", r"\t"], ids=["direct", "leading-tab"])
def test_simple_authorization_copy_uses_raw_and_decoded_context(lead):
    text = (
        rf'authorization: "{lead}Bearer\texam\u0070le"'
        "\n"
        rf'note: "{lead}Bearer\texam\u0070le and Bearer\texample"'
        "\n"
        'other: "Bearer\texample and ordinary example"'
    )
    expected = (
        rf'authorization: "{lead}Bearer\t[secret:authorization]"'
        "\n"
        rf'note: "{lead}Bearer\t[secret:secret] and Bearer\t[secret:secret]"'
        "\n"
        'other: "Bearer\t[secret:secret] and ordinary example"'
    )
    assert protect_text(text) == expected
    assert protect_text(expected) == expected


def test_simple_authorization_copy_keeps_schemes_paired_with_payloads():
    headers = 'authorization = "Bearer example"\nproxy-authorization = "Basic 20331"'
    ordinary = "Bearer 20331 and Basic example stay. [secret:secret]"
    note = "Bearer example and Basic 20331"
    text = f"{headers}\n{note}\n{ordinary}"
    expected = (
        'authorization = "Bearer [secret:authorization]"\n'
        'proxy-authorization = "Basic [secret:authorization]"\n'
        f"Bearer [secret:secret] and Basic [secret:secret]\n{ordinary}"
    )
    assert protect_text(text) == expected
    assert protect_text(expected) == expected


@pytest.mark.parametrize("value", ["example", "20331"], ids=["word", "number"])
@pytest.mark.parametrize(
    "gap",
    [" ", "\t", r"\t", r"\x20", r"\u0020", r"\r", r"\n", r"\r\n", "\n    ", "\r\n    "],
    ids=["space", "tab", "escaped-tab", "hex", "unicode", "cr", "lf", "crlf", "fold", "fold-crlf"],
)
def test_logical_authorization_copy_boundaries(value, gap):
    header = f'authorization: "Bearer {value}"'
    ordinary = f'ordinary: "before{gap}{value} today"'
    note = f'note: "before{gap}Bearer {value}{gap}today"'
    text = "\n".join((header, note, ordinary))
    expected = "\n".join(
        (
            'authorization: "Bearer [secret:authorization]"',
            f'note: "before{gap}Bearer [secret:secret]{gap}today"',
            ordinary,
        )
    )
    assert protect_text(text) == expected
    assert yaml.safe_load(expected)["ordinary"] == yaml.safe_load(text)["ordinary"]
    assert protect_text(expected) == expected


@pytest.mark.parametrize("value", ["count", "20331"], ids=["name", "number"])
@pytest.mark.parametrize(
    "neighbor",
    ["_", "5", "я", r"\u005f", r"\x35", r"\u044f"],
    ids=["underscore", "digit", "cyrillic", "escaped-id", "escaped-digit", "escaped-cyrillic"],
)
def test_logical_authorization_copy_preserves_identifiers(value, neighbor):
    note = f'note: "Token {value}{neighbor}total and {neighbor}Token {value}"'
    text = f'authorization: "Token {value}"\n{note}'
    expected = f'authorization: "Token [secret:authorization]"\n{note}'
    assert protect_text(text) == expected
    assert protect_text(expected) == expected


def test_logical_authorization_copy_preserves_longer_value_and_marker():
    text = (
        r'proxy-authorization: "Bearer\texample"'
        "\n"
        "password: example-extra\n"
        r'note: "a\nBearer\texample-\u0065xtra [secret:secret] b\r\nBearer\texample\tend"'
    )
    expected = (
        r'proxy-authorization: "Bearer\t[secret:authorization]"'
        "\n"
        "password: [secret:password]\n"
        r'note: "a\nBearer\t[secret:secret] [secret:secret] b\r\nBearer\t[secret:secret]\tend"'
    )
    result = protect_drawers(["item"], [text], [{}])
    assert result == (["item"], [expected], [{}])
    assert protect_drawers(*result) == result


def test_logical_authorization_copy_checks_encoded_payload_in_identifiers():
    header = r'authorization: "Token co\u0075nt"'
    note = r'note: "Token co\u0075nt_total, \u044fToken co\u0075nt, Token co\u0075nt\u0035"'
    text = header + "\n" + note
    expected = 'authorization: "Token [secret:authorization]"\n' + note
    assert protect_text(text) == expected
    assert protect_text(expected) == expected
    for identity in ("count", r"co\u0075nt"):
        with pytest.raises(UnsafeCredentialError):
            protect_drawers([identity], [text], [{}])


def test_logical_authorization_copy_distinguishes_literal_backslash_from_tab():
    note = r'note: "Token\\tcount and Token\tcount"'
    text = r'authorization: "Token\tcount"' + "\n" + note
    expected = (
        r'authorization: "Token\t[secret:authorization]"'
        "\n"
        r'note: "Token\\tcount and Token\t[secret:secret]"'
    )
    assert protect_text(text) == expected
    assert protect_text(expected) == expected


@pytest.mark.parametrize("header", ["count", r"co\u0075nt"], ids=["literal", "encoded"])
def test_logical_authorization_copy_keeps_independent_literal_protected(header):
    text = (
        f'authorization: "Token {header}"\n'
        r"password: 'co\u0075nt'"
        "\n"
        r'note: "Token co\u0075nt_total"'
    )
    result = protect_text(text)
    assert r"co\u0075nt" not in result
    assert result.endswith('note: "Token [secret:secret]_total"')
    assert protect_text(result) == result


@pytest.mark.parametrize("header", ["count", r"co\u0075nt"], ids=["literal", "encoded"])
@pytest.mark.parametrize("suffix", ["5", r"\u0035"], ids=["digit", "escape"])
@pytest.mark.parametrize("independent", [True, False], ids=["known", "identifier"])
def test_logical_authorization_copy_prefers_longer_literal(header, suffix, independent):
    note = rf'note: "Token co\u0075nt{suffix}"'
    password = "password: count5\n" if independent else ""
    text = f'authorization: "Token {header}"\n{password}{note}'
    expected = 'authorization: "Token [secret:authorization]"\n'
    expected += (
        'password: [secret:password]\nnote: "Token [secret:secret]"' if independent else note
    )
    assert protect_text(text) == expected
    assert protect_text(expected) == expected


@pytest.mark.parametrize("name", ["token", "`HF_TOKEN`"])
def test_availability_prose_keeps_adjacent_assignment_protected(name):
    prose = f"The {name} is available and ready.\r\n"
    assert protect_text(prose + "token=sample42") == prose + "token=[secret:token]"
    with pytest.raises(UnsafeCredentialError):
        protect_text("token=available and ready")


def test_terminal_assignment_in_string_preserves_escape_and_masks_copy():
    text = r'"header\nother access_token=sample\n"' + "\r\n" + 'check("sample")'
    expected = (
        r'"header\nother access_token=[secret:token source=demo.py:1]\n"'
        + "\r\n"
        + 'check("[secret:secret source=demo.py:2]")'
    )
    assert protect_text(text, source_file="demo.py") == expected
    assert protect_text(expected, source_file="demo.py") == expected
    with pytest.raises(UnsafeCredentialError):
        protect_text(r'"access_token=sample\n" + suffix')


@pytest.mark.parametrize("quote", ['"', "'", "`"])
def test_embedded_value_copies_keep_escapes_and_field_names(quote):
    line = r'"access_token=token\n"' + "\n"
    copy = f"check({quote}token\\n{quote})\n"
    mapping = '{"token": "sample42"}'
    expected = (
        r'"access_token=[secret:token]\n"'
        + "\n"
        + f"check({quote}[secret:secret]\\n{quote})\n"
        + '{"token": "[secret:token]"}'
    )
    assert protect_text(line + copy + mapping) == expected
    assert protect_text(expected) == expected
