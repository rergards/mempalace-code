"""Synthetic-only credential protection and new-write regression checks."""

import json
from unittest.mock import patch

import pytest

from mempalace_code.credentials import (
    UnsafeCredentialError,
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
    assert safe["topic"] == "[secret:secret source=config.txt:1]"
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
    assert rows["metadatas"][0]["topic"] == "[secret:secret source=config.txt:1]"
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

    def inspect(value):
        observed.append(value)
        return original(value)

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
