"""
test_architecture_extraction.py — Tests for the architecture extraction pass.

Covers: config parsing, pattern detection, layer detection, type inventory
scanning, KG emission, mining integration, stale-fact invalidation, and
malformed-rule robustness.
"""

import multiprocessing
import os
import shutil
import tempfile
from pathlib import Path

import pytest
import yaml

from mempalace_code.architecture import (
    _NS_PROJECT_SENTINEL,
    ARCH_PREDICATES,
    DEFAULT_LAYERS,
    DEFAULT_PATTERNS,
    detect_layer,
    detect_patterns,
    extract_type_inventory,
    load_arch_config,
    namespace_project_source_file,
    run_arch_pass,
)
from mempalace_code.knowledge_graph import KnowledgeGraph

# ── Helpers ───────────────────────────────────────────────────────────────────


def _active_triples(kg):
    conn = kg._conn()
    rows = conn.execute(
        "SELECT subject, predicate, object FROM triples WHERE valid_to IS NULL"
    ).fetchall()
    conn.close()
    return {(r[0], r[1], r[2]) for r in rows}


def _extract_inventory_child(paths, project_root, connection):
    try:
        connection.send(extract_type_inventory([Path(path) for path in paths], Path(project_root)))
    finally:
        connection.close()


# ── load_arch_config ──────────────────────────────────────────────────────────


class TestLoadArchConfig:
    def test_no_architecture_key_returns_defaults(self):
        cfg = load_arch_config({"wing": "myapp"})
        assert cfg["enabled"] is True
        assert cfg["patterns"] == list(DEFAULT_PATTERNS)
        assert cfg["layers"] == list(DEFAULT_LAYERS)

    def test_enabled_false(self):
        cfg = load_arch_config({"architecture": {"enabled": False}})
        assert cfg["enabled"] is False

    def test_enabled_non_bool_defaults_true(self):
        cfg = load_arch_config({"architecture": {"enabled": "yes"}})
        assert cfg["enabled"] is True

    def test_custom_patterns_parsed(self):
        raw = {
            "architecture": {
                "patterns": [
                    {"name": "Handler", "suffixes": ["Handler"], "type_names": ["AuditProcessor"]}
                ]
            }
        }
        cfg = load_arch_config(raw)
        assert len(cfg["patterns"]) == 1
        p = cfg["patterns"][0]
        assert p["name"] == "Handler"
        assert p["suffixes"] == ["Handler"]
        assert p["type_names"] == ["AuditProcessor"]

    def test_custom_patterns_replaces_defaults(self):
        raw = {"architecture": {"patterns": [{"name": "Service", "suffixes": ["Service"]}]}}
        cfg = load_arch_config(raw)
        names = [p["name"] for p in cfg["patterns"]]
        assert "Service" in names
        assert "Repository" not in names  # default patterns not merged in

    def test_custom_layers_parsed(self):
        raw = {
            "architecture": {
                "layers": [{"name": "Business", "namespace_globs": ["*.Audit"], "priority": 1}]
            }
        }
        cfg = load_arch_config(raw)
        assert len(cfg["layers"]) == 1
        assert cfg["layers"][0]["name"] == "Business"
        assert cfg["layers"][0]["namespace_globs"] == ["*.Audit"]

    # AC-3: malformed rule entries are silently ignored

    def test_scalar_pattern_list_ignored(self):
        raw = {"architecture": {"patterns": "Service"}}
        cfg = load_arch_config(raw)
        assert cfg["patterns"] == list(DEFAULT_PATTERNS)

    def test_non_dict_pattern_entry_ignored(self):
        raw = {"architecture": {"patterns": ["Service", None, 42]}}
        cfg = load_arch_config(raw)
        # No valid dict entries → falls back to defaults
        assert cfg["patterns"] == list(DEFAULT_PATTERNS)

    def test_pattern_missing_name_ignored(self):
        raw = {
            "architecture": {
                "patterns": [
                    {"suffixes": ["Service"]},  # no name key
                    {"name": "Factory", "suffixes": ["Factory"]},
                ]
            }
        }
        cfg = load_arch_config(raw)
        assert len(cfg["patterns"]) == 1
        assert cfg["patterns"][0]["name"] == "Factory"

    def test_pattern_non_string_name_ignored(self):
        raw = {"architecture": {"patterns": [{"name": 123, "suffixes": ["Service"]}]}}
        cfg = load_arch_config(raw)
        assert cfg["patterns"] == list(DEFAULT_PATTERNS)

    def test_layer_non_list_namespace_globs_ignored(self):
        raw = {
            "architecture": {"layers": [{"name": "UI", "namespace_globs": "*.UI", "priority": 1}]}
        }
        cfg = load_arch_config(raw)
        # namespace_globs is not a list → entry dropped → fallback to defaults
        assert cfg["layers"] == list(DEFAULT_LAYERS)

    def test_non_dict_raw_config(self):
        cfg = load_arch_config(None)
        assert cfg["enabled"] is True
        assert cfg["patterns"] == list(DEFAULT_PATTERNS)

    def test_non_dict_architecture_block(self):
        cfg = load_arch_config({"architecture": "enabled"})
        assert cfg["enabled"] is True
        assert cfg["patterns"] == list(DEFAULT_PATTERNS)


# ── detect_patterns ───────────────────────────────────────────────────────────


class TestDetectPatterns:
    def test_service_suffix(self):
        assert detect_patterns("UserService", DEFAULT_PATTERNS) == ["Service"]

    def test_repository_suffix(self):
        assert detect_patterns("UserRepository", DEFAULT_PATTERNS) == ["Repository"]

    def test_controller_suffix(self):
        assert detect_patterns("UserController", DEFAULT_PATTERNS) == ["Controller"]

    def test_viewmodel_suffix(self):
        assert detect_patterns("MainViewModel", DEFAULT_PATTERNS) == ["ViewModel"]

    def test_vm_suffix(self):
        assert detect_patterns("OrderVM", DEFAULT_PATTERNS) == ["ViewModel"]

    def test_factory_suffix(self):
        assert detect_patterns("OrderFactory", DEFAULT_PATTERNS) == ["Factory"]

    def test_no_match(self):
        assert detect_patterns("AuditHandler", DEFAULT_PATTERNS) == []

    def test_exact_suffix_name_not_matched(self):
        # "Service" alone should not self-match (type_name == suffix)
        assert detect_patterns("Service", DEFAULT_PATTERNS) == []

    # AC-5: multiple pattern facts (non-exclusive)
    def test_multiple_patterns(self):
        patterns = detect_patterns("BillingServiceFactory", DEFAULT_PATTERNS)
        assert "Service" in patterns
        assert "Factory" in patterns

    def test_explicit_type_names_override(self):
        patterns_cfg = [{"name": "Service", "suffixes": [], "type_names": ["AuditHandler"]}]
        result = detect_patterns("AuditHandler", patterns_cfg)
        assert result == ["Service"]

    def test_explicit_type_names_no_suffix_needed(self):
        # AuditHandler has no Service suffix but is in type_names
        patterns_cfg = [
            {"name": "Service", "suffixes": ["Service"], "type_names": ["AuditHandler"]}
        ]
        result = detect_patterns("AuditHandler", patterns_cfg)
        assert "Service" in result

    def test_empty_patterns_list(self):
        assert detect_patterns("UserService", []) == []


# ── detect_layer ─────────────────────────────────────────────────────────────


class TestDetectLayer:
    def test_namespace_glob_ui(self):
        assert detect_layer("SomeClass", "Company.Web", DEFAULT_LAYERS) == "UI"

    def test_namespace_glob_data(self):
        assert detect_layer("SomeClass", "Company.Persistence", DEFAULT_LAYERS) == "Data"

    def test_namespace_glob_business(self):
        assert detect_layer("SomeClass", "Company.Application", DEFAULT_LAYERS) == "Business"

    def test_namespace_glob_infrastructure(self):
        assert (
            detect_layer("SomeClass", "Company.Infrastructure", DEFAULT_LAYERS) == "Infrastructure"
        )

    def test_type_suffix_service_business(self):
        assert detect_layer("UserService", "", DEFAULT_LAYERS) == "Business"

    def test_type_suffix_repository_data(self):
        assert detect_layer("UserRepository", "", DEFAULT_LAYERS) == "Data"

    def test_type_suffix_controller_ui(self):
        assert detect_layer("UserController", "", DEFAULT_LAYERS) == "UI"

    def test_type_suffix_viewmodel_ui(self):
        assert detect_layer("MainViewModel", "", DEFAULT_LAYERS) == "UI"

    def test_no_match(self):
        assert detect_layer("AuditProcessor", "Company.Core", DEFAULT_LAYERS) is None

    # AC-5: namespace glob takes precedence over type suffix
    def test_namespace_wins_over_suffix(self):
        # BillingServiceFactory is under Infrastructure namespace → Infrastructure layer
        # even though "Service" suffix would map to Business
        layer = detect_layer("BillingServiceFactory", "Company.Infrastructure", DEFAULT_LAYERS)
        assert layer == "Infrastructure"

    # AC-5: single layer fact
    def test_returns_single_layer(self):
        layer = detect_layer("BillingServiceFactory", "Company.Infrastructure", DEFAULT_LAYERS)
        assert isinstance(layer, str)

    def test_priority_order(self):
        # UI has priority 1, Business priority 2 — both could match if we had *.Web namespace
        # and Service type suffix. Namespace glob (UI, priority 1) wins.
        layer = detect_layer("FrontendService", "Company.Web", DEFAULT_LAYERS)
        assert layer == "UI"

    def test_custom_layer_config(self):
        layers = [
            {"name": "Audit", "namespace_globs": ["*.Audit"], "priority": 1, "type_suffixes": []}
        ]
        assert detect_layer("AuditHandler", "Company.Audit", layers) == "Audit"


# ── extract_type_inventory ────────────────────────────────────────────────────


class TestExtractTypeInventory:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def teardown_method(self):
        shutil.rmtree(str(self.tmpdir))

    def test_cs_class_extracted(self):
        f = self.tmpdir / "UserService.cs"
        f.write_text("namespace Company.Services;\npublic class UserService { }", encoding="utf-8")
        inv = extract_type_inventory([f], self.tmpdir)
        types = [e["type_name"] for e in inv]
        assert "UserService" in types
        ns = next(e["namespace"] for e in inv if e["type_name"] == "UserService")
        assert ns == "Company.Services"

    def test_cs_multiple_types(self):
        f = self.tmpdir / "Types.cs"
        f.write_text(
            "namespace Company.Domain;\n"
            "public class UserEntity { }\n"
            "public interface IUserRepository { }\n",
            encoding="utf-8",
        )
        inv = extract_type_inventory([f], self.tmpdir)
        types = {e["type_name"] for e in inv}
        assert "UserEntity" in types
        assert "IUserRepository" in types

    def test_cs_block_comment_stripped(self):
        f = self.tmpdir / "Example.cs"
        f.write_text(
            "/* class FakeClass {} */\nnamespace Foo;\npublic class RealClass { }", encoding="utf-8"
        )
        inv = extract_type_inventory([f], self.tmpdir)
        types = {e["type_name"] for e in inv}
        assert "RealClass" in types
        assert "FakeClass" not in types

    def test_fs_type_extracted(self):
        f = self.tmpdir / "Domain.fs"
        f.write_text("namespace Company.Domain\ntype UserAggregate = { Id: int }", encoding="utf-8")
        inv = extract_type_inventory([f], self.tmpdir)
        types = {e["type_name"] for e in inv}
        assert "UserAggregate" in types

    def test_vb_class_extracted(self):
        f = self.tmpdir / "UserService.vb"
        f.write_text(
            "Namespace Company.Services\nPublic Class UserService\nEnd Class",
            encoding="utf-8",
        )
        inv = extract_type_inventory([f], self.tmpdir)
        types = {e["type_name"] for e in inv}
        assert "UserService" in types

    def test_py_class_extracted(self):
        pkg = self.tmpdir / "company" / "services"
        pkg.mkdir(parents=True)
        f = pkg / "user_service.py"
        f.write_text("class UserService:\n    pass\n", encoding="utf-8")
        inv = extract_type_inventory([f], self.tmpdir)
        assert any(e["type_name"] == "UserService" for e in inv)
        ns = next(e["namespace"] for e in inv if e["type_name"] == "UserService")
        assert ns == "company.services"

    def test_non_source_file_skipped(self):
        f = self.tmpdir / "README.md"
        f.write_text("# class FakeClass\n", encoding="utf-8")
        inv = extract_type_inventory([f], self.tmpdir)
        assert inv == []

    def test_unreadable_file_skipped(self):
        inv = extract_type_inventory([self.tmpdir / "nonexistent.cs"], self.tmpdir)
        assert inv == []

    def test_regular_reader_oserror_skipped(self, monkeypatch):
        f = self.tmpdir / "raced.py"
        calls = []

        def fail_read(path, *, encoding, errors):
            calls.append((path, encoding, errors))
            raise OSError("raced source")

        monkeypatch.setattr("mempalace_code.architecture.read_protected_text", fail_read)

        inv = extract_type_inventory([f], self.tmpdir)

        assert inv == []
        assert calls == [(f, "utf-8", "ignore")]

    @pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="platform has no FIFO support")
    def test_raced_fifo_returns_without_blocking(self):
        control = self.tmpdir / "control.py"
        control.write_text("class RegularControl:\n    pass\n", encoding="utf-8")
        f = self.tmpdir / "raced.py"
        f.write_text("class BeforeRace:\n    pass\n", encoding="utf-8")
        source_files = [control, f]
        f.unlink()
        try:
            os.mkfifo(f)
        except (NotImplementedError, OSError) as exc:
            pytest.skip(f"FIFO creation is unavailable: {exc}")

        try:
            context = multiprocessing.get_context("spawn")
        except ValueError as exc:
            pytest.skip(f"spawn multiprocessing is unavailable: {exc}")
        parent_connection, child_connection = context.Pipe(duplex=False)
        process = context.Process(
            target=_extract_inventory_child,
            args=([str(path) for path in source_files], str(self.tmpdir), child_connection),
        )
        started = False
        try:
            try:
                process.start()
                started = True
            except (OSError, RuntimeError) as exc:
                pytest.skip(f"spawn multiprocessing is unavailable: {exc}")
            child_connection.close()
            process.join(timeout=3)
            assert not process.is_alive(), "architecture extraction blocked on a raced FIFO"
            assert process.exitcode == 0
            assert parent_connection.poll(1)
            assert parent_connection.recv() == [
                {
                    "type_name": "RegularControl",
                    "namespace": "",
                    "source_file": str(control),
                }
            ]
        finally:
            child_connection.close()
            if started and process.is_alive():
                process.terminate()
                process.join(timeout=1)
            if started:
                assert not process.is_alive(), "architecture extraction child did not terminate"
            parent_connection.close()

    def test_lowercase_type_ignored(self):
        f = self.tmpdir / "helpers.cs"
        f.write_text("namespace Foo;\nclass helper { }\npublic class Helper { }", encoding="utf-8")
        inv = extract_type_inventory([f], self.tmpdir)
        types = {e["type_name"] for e in inv}
        assert "Helper" in types
        assert "helper" not in types

    def test_source_file_path_stored(self):
        f = self.tmpdir / "Service.cs"
        f.write_text("namespace A;\npublic class UserService { }", encoding="utf-8")
        inv = extract_type_inventory([f], self.tmpdir)
        assert inv[0]["source_file"] == str(f)


# ── run_arch_pass ─────────────────────────────────────────────────────────────


class TestRunArchPass:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def teardown_method(self):
        shutil.rmtree(str(self.tmpdir))

    def _make_kg(self):
        return KnowledgeGraph(db_path=str(self.tmpdir / "kg.sqlite3"))

    def test_is_pattern_emitted(self):
        kg = self._make_kg()
        inventory = [
            {"type_name": "UserService", "namespace": "Company.Domain", "source_file": "a.cs"}
        ]
        run_arch_pass(inventory, load_arch_config({}), "myapp", kg)
        results = kg.query_entity("Service", direction="incoming")
        subjects = {r["subject"] for r in results if r["predicate"] == "is_pattern"}
        assert "UserService" in subjects

    def test_is_layer_emitted(self):
        kg = self._make_kg()
        inventory = [
            {"type_name": "UserRepository", "namespace": "Company.Data", "source_file": "a.cs"}
        ]
        run_arch_pass(inventory, load_arch_config({}), "myapp", kg)
        results = kg.query_entity("Data", direction="incoming")
        subjects = {r["subject"] for r in results if r["predicate"] == "is_layer"}
        assert "UserRepository" in subjects

    def test_in_namespace_emitted(self):
        kg = self._make_kg()
        inventory = [
            {"type_name": "UserService", "namespace": "Company.Services", "source_file": "a.cs"}
        ]
        run_arch_pass(inventory, load_arch_config({}), "myapp", kg)
        results = kg.query_entity("UserService", direction="outgoing")
        ns_facts = [r for r in results if r["predicate"] == "in_namespace"]
        assert any(r["object"] == "Company.Services" for r in ns_facts)

    def test_in_project_emitted(self):
        kg = self._make_kg()
        inventory = [
            {"type_name": "UserService", "namespace": "Company.Services", "source_file": "a.cs"}
        ]
        run_arch_pass(inventory, load_arch_config({}), "myapp", kg)
        results = kg.query_entity("UserService", direction="outgoing")
        proj_facts = [r for r in results if r["predicate"] == "in_project"]
        assert any(r["object"] == "myapp" for r in proj_facts)

    def test_namespace_in_project_emitted_with_sentinel(self):
        kg = self._make_kg()
        inventory = [
            {"type_name": "UserService", "namespace": "Company.Services", "source_file": "a.cs"}
        ]
        run_arch_pass(inventory, load_arch_config({}), "myapp", kg)
        conn = kg._conn()
        rows = conn.execute(
            "SELECT source_file FROM triples WHERE subject=? AND predicate='in_project' AND valid_to IS NULL",
            (kg._entity_id("Company.Services"),),
        ).fetchall()
        conn.close()
        assert any(r[0] == namespace_project_source_file("myapp") for r in rows)

    # AC-1: fixture project
    def test_ac1_service_and_data_layer(self):
        kg = self._make_kg()
        inventory = [
            {"type_name": "UserService", "namespace": "Company.App", "source_file": "s.cs"},
            {"type_name": "UserRepository", "namespace": "Company.Data", "source_file": "r.cs"},
            {"type_name": "UserController", "namespace": "Company.Web", "source_file": "c.cs"},
            {"type_name": "MainViewModel", "namespace": "Company.UI", "source_file": "v.cs"},
            {"type_name": "OrderFactory", "namespace": "Company.App", "source_file": "f.cs"},
        ]
        run_arch_pass(inventory, load_arch_config({}), "myapp", kg)

        svc_hits = kg.query_entity("Service", direction="incoming")
        assert any(
            r["subject"] == "UserService" and r["predicate"] == "is_pattern" for r in svc_hits
        )

        data_hits = kg.query_entity("Data", direction="incoming")
        assert any(
            r["subject"] == "UserRepository" and r["predicate"] == "is_layer" for r in data_hits
        )

    # AC-2: custom config (AuditHandler classified as Service by type_names)
    def test_ac2_custom_type_names_config(self):
        raw_config = {
            "wing": "audit",
            "architecture": {
                "patterns": [
                    {"name": "Service", "suffixes": ["Service"], "type_names": ["AuditHandler"]}
                ],
                "layers": [
                    {
                        "name": "Business",
                        "namespace_globs": ["*.Audit"],
                        "priority": 1,
                        "type_suffixes": [],
                    }
                ],
            },
        }
        kg = self._make_kg()
        inventory = [
            {"type_name": "AuditHandler", "namespace": "Company.Audit", "source_file": "a.cs"}
        ]
        run_arch_pass(inventory, load_arch_config(raw_config), "audit", kg)

        svc_hits = kg.query_entity("Service", direction="incoming")
        assert any(
            r["subject"] == "AuditHandler" and r["predicate"] == "is_pattern" for r in svc_hits
        )

        biz_hits = kg.query_entity("Business", direction="incoming")
        assert any(
            r["subject"] == "AuditHandler" and r["predicate"] == "is_layer" for r in biz_hits
        )

    # AC-5: BillingServiceFactory gets Service + Factory patterns, single Infrastructure layer
    def test_ac5_multiple_patterns_single_layer(self):
        kg = self._make_kg()
        inventory = [
            {
                "type_name": "BillingServiceFactory",
                "namespace": "Company.Infrastructure",
                "source_file": "b.cs",
            }
        ]
        run_arch_pass(inventory, load_arch_config({}), "myapp", kg)

        active = _active_triples(kg)
        entity_id = kg._entity_id("BillingServiceFactory")
        service_id = kg._entity_id("Service")
        factory_id = kg._entity_id("Factory")
        infra_id = kg._entity_id("Infrastructure")

        assert (entity_id, "is_pattern", service_id) in active
        assert (entity_id, "is_pattern", factory_id) in active

        layer_triples = [(s, p, o) for s, p, o in active if s == entity_id and p == "is_layer"]
        assert len(layer_triples) == 1
        assert layer_triples[0][2] == infra_id

    def test_enabled_false_emits_nothing(self):
        kg = self._make_kg()
        inventory = [
            {"type_name": "UserService", "namespace": "Company.App", "source_file": "s.cs"}
        ]
        cfg = {"enabled": False, "patterns": list(DEFAULT_PATTERNS), "layers": list(DEFAULT_LAYERS)}
        n = run_arch_pass(inventory, cfg, "myapp", kg)
        assert n == 0

    def test_no_namespace_skips_in_namespace(self):
        kg = self._make_kg()
        inventory = [{"type_name": "UserService", "namespace": "", "source_file": "s.cs"}]
        run_arch_pass(inventory, load_arch_config({}), "myapp", kg)
        results = kg.query_entity("UserService", direction="outgoing")
        ns_facts = [r for r in results if r["predicate"] == "in_namespace"]
        assert ns_facts == []


# ── Invalidation (predicates filter) ─────────────────────────────────────────


class TestPredicatesFilter:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def teardown_method(self):
        shutil.rmtree(str(self.tmpdir))

    def test_predicate_filter_expires_only_matching(self):
        kg = KnowledgeGraph(db_path=str(self.tmpdir / "kg.sqlite3"))
        kg.add_triple("UserService", "is_pattern", "Service", source_file="a.cs")
        kg.add_triple("UserService", "inherits", "BaseService", source_file="a.cs")

        kg.invalidate_by_source_file("a.cs", predicates=["is_pattern"])

        active = _active_triples(kg)
        svc_id = kg._entity_id("UserService")
        svc_obj = kg._entity_id("Service")
        base_obj = kg._entity_id("BaseService")
        assert (svc_id, "is_pattern", svc_obj) not in active  # expired
        assert (svc_id, "inherits", base_obj) in active  # preserved

    def test_no_predicate_filter_expires_all(self):
        kg = KnowledgeGraph(db_path=str(self.tmpdir / "kg.sqlite3"))
        kg.add_triple("UserService", "is_pattern", "Service", source_file="a.cs")
        kg.add_triple("UserService", "inherits", "BaseService", source_file="a.cs")

        kg.invalidate_by_source_file("a.cs")

        active = _active_triples(kg)
        svc_id = kg._entity_id("UserService")
        svc_obj = kg._entity_id("Service")
        base_obj = kg._entity_id("BaseService")
        assert (svc_id, "is_pattern", svc_obj) not in active
        assert (svc_id, "inherits", base_obj) not in active

    def test_predicate_filter_different_file_not_affected(self):
        kg = KnowledgeGraph(db_path=str(self.tmpdir / "kg.sqlite3"))
        kg.add_triple("UserService", "is_pattern", "Service", source_file="a.cs")
        kg.add_triple("OrderService", "is_pattern", "Service", source_file="b.cs")

        kg.invalidate_by_source_file("a.cs", predicates=["is_pattern"])

        active = _active_triples(kg)
        usr_id = kg._entity_id("UserService")
        ord_id = kg._entity_id("OrderService")
        svc_obj = kg._entity_id("Service")
        assert (usr_id, "is_pattern", svc_obj) not in active  # file a.cs expired
        assert (ord_id, "is_pattern", svc_obj) in active  # file b.cs untouched

    def test_project_prefix_invalidation_respects_path_boundaries(self):
        """AC-5: project-root invalidation honours path boundary; trailing slash and
        symlinked project_path inputs behave identically to the canonical path."""
        import os

        kg = KnowledgeGraph(db_path=str(self.tmpdir / "kg_ac5.sqlite3"))

        # Use real tempdir subdirs so that Path.resolve() is accurate.
        # Build all paths from the resolved root so stored source_file values match
        # what invalidate_arch_by_project_root computes via Path.resolve().
        proj_root = str((self.tmpdir / "proj").resolve())
        sibling = str((self.tmpdir / "proj-other").resolve())
        os.makedirs(proj_root, exist_ok=True)
        os.makedirs(sibling, exist_ok=True)

        proj_file = os.path.join(proj_root, "src", "AlphaService.cs")
        sibling_file = os.path.join(sibling, "BetaService.cs")
        sentinel = namespace_project_source_file("myapp")

        kg.add_triple("AlphaService", "is_pattern", "Service", source_file=proj_file)
        kg.add_triple("AlphaService", "in_namespace", "Pkg", source_file=proj_file)
        kg.add_triple("Pkg", "in_project", "myapp", source_file=sentinel)
        kg.add_triple("BetaService", "is_pattern", "Service", source_file=sibling_file)
        # Non-arch predicate under proj_root must survive
        kg.add_triple("AlphaService", "inherits", "Base", source_file=proj_file)

        kg.invalidate_arch_by_project_root(
            list(ARCH_PREDICATES),
            project_root=proj_root,
            sentinels=[sentinel],
        )

        active = _active_triples(kg)
        alpha_id = kg._entity_id("AlphaService")
        beta_id = kg._entity_id("BetaService")
        svc_id = kg._entity_id("Service")
        pkg_id = kg._entity_id("Pkg")
        myapp_id = kg._entity_id("myapp")
        base_id = kg._entity_id("Base")

        # Arch predicates under proj_root must be expired
        assert (alpha_id, "is_pattern", svc_id) not in active
        assert (alpha_id, "in_namespace", pkg_id) not in active
        assert (pkg_id, "in_project", myapp_id) not in active
        # Sibling-prefix triple must survive (path boundary honoured)
        assert (beta_id, "is_pattern", svc_id) in active
        # Non-arch predicate must survive
        assert (alpha_id, "inherits", base_id) in active

        # --- Trailing-slash variant ---
        kg2 = KnowledgeGraph(db_path=str(self.tmpdir / "kg_ac5_slash.sqlite3"))
        kg2.add_triple("AlphaService", "is_pattern", "Service", source_file=proj_file)
        kg2.add_triple("BetaService", "is_pattern", "Service", source_file=sibling_file)
        kg2.invalidate_arch_by_project_root(
            ["is_pattern"],
            project_root=proj_root + "/",
            sentinels=[],
        )
        active2 = _active_triples(kg2)
        assert (alpha_id, "is_pattern", svc_id) not in active2
        assert (beta_id, "is_pattern", svc_id) in active2

        # --- Symlink variant ---
        sym_path = str(self.tmpdir / "sym_proj")
        os.symlink(proj_root, sym_path)
        kg3 = KnowledgeGraph(db_path=str(self.tmpdir / "kg_ac5_sym.sqlite3"))
        kg3.add_triple("AlphaService", "is_pattern", "Service", source_file=proj_file)
        kg3.add_triple("BetaService", "is_pattern", "Service", source_file=sibling_file)
        kg3.invalidate_arch_by_project_root(
            ["is_pattern"],
            project_root=sym_path,
            sentinels=[],
        )
        active3 = _active_triples(kg3)
        assert (alpha_id, "is_pattern", svc_id) not in active3
        assert (beta_id, "is_pattern", svc_id) in active3

    def test_project_root_with_like_wildcards_does_not_match_siblings(self):
        """Project roots containing SQL LIKE metacharacters (`_`, `%`) must not
        match sibling paths that happen to satisfy the wildcard pattern.

        Regression for HARDEN round 1: an unescaped `LIKE '/tmp/a_b/%'` would
        also match `/tmp/aXb/...` because `_` is treated as a wildcard.
        """
        kg = KnowledgeGraph(db_path=str(self.tmpdir / "kg_wild.sqlite3"))

        # Use real tempdir subdirs so Path.resolve() is accurate. Stored
        # source_file values must use resolved roots to match what
        # invalidate_arch_by_project_root computes via Path.resolve().
        os.makedirs(str(self.tmpdir / "a_b"), exist_ok=True)
        os.makedirs(str(self.tmpdir / "aXb"), exist_ok=True)
        os.makedirs(str(self.tmpdir / "p%t"), exist_ok=True)
        os.makedirs(str(self.tmpdir / "pANYt"), exist_ok=True)
        proj_root_under = str((self.tmpdir / "a_b").resolve())
        proj_root_pct = str((self.tmpdir / "p%t").resolve())

        # These siblings must NOT be matched by the LIKE pattern when escaped.
        # `aXb` would match `a_b` if `_` is treated as a single-char wildcard.
        # `pANYt` would match `p%t` if `%` is treated as multi-char wildcard.
        sibling_under = str((self.tmpdir / "aXb").resolve()) + "/Beta.cs"
        sibling_pct = str((self.tmpdir / "pANYt").resolve()) + "/Gamma.cs"

        proj_file_under = proj_root_under + "/src/Alpha.cs"
        proj_file_pct = proj_root_pct + "/src/Delta.cs"

        kg.add_triple("Alpha", "is_pattern", "Service", source_file=proj_file_under)
        kg.add_triple("Beta", "is_pattern", "Service", source_file=sibling_under)
        kg.add_triple("Delta", "is_pattern", "Service", source_file=proj_file_pct)
        kg.add_triple("Gamma", "is_pattern", "Service", source_file=sibling_pct)

        # Mine `a_b` — only Alpha should expire.
        kg.invalidate_arch_by_project_root(["is_pattern"], project_root=proj_root_under)

        active = _active_triples(kg)
        svc_id = kg._entity_id("Service")
        assert (kg._entity_id("Alpha"), "is_pattern", svc_id) not in active
        assert (kg._entity_id("Beta"), "is_pattern", svc_id) in active, (
            "sibling /tmp/aXb/... must not be expired by LIKE pattern for /tmp/a_b/"
        )
        assert (kg._entity_id("Delta"), "is_pattern", svc_id) in active
        assert (kg._entity_id("Gamma"), "is_pattern", svc_id) in active

        # Now mine `p%t` — only Delta should expire.
        kg.invalidate_arch_by_project_root(["is_pattern"], project_root=proj_root_pct)

        active = _active_triples(kg)
        assert (kg._entity_id("Delta"), "is_pattern", svc_id) not in active
        assert (kg._entity_id("Gamma"), "is_pattern", svc_id) in active, (
            "sibling /tmp/pANYt/... must not be expired by LIKE pattern for /tmp/p%t/"
        )

    def test_all_arch_predicates_selectively_expired(self):
        kg = KnowledgeGraph(db_path=str(self.tmpdir / "kg.sqlite3"))
        kg.add_triple("UserService", "is_pattern", "Service", source_file="a.cs")
        kg.add_triple("UserService", "is_layer", "Business", source_file="a.cs")
        kg.add_triple("UserService", "in_namespace", "Company.App", source_file="a.cs")
        kg.add_triple("UserService", "in_project", "myapp", source_file="a.cs")
        kg.add_triple("UserService", "inherits", "BaseService", source_file="a.cs")

        kg.invalidate_by_source_file("a.cs", predicates=list(ARCH_PREDICATES))

        active = _active_triples(kg)
        svc_id = kg._entity_id("UserService")
        base_obj = kg._entity_id("BaseService")
        assert (svc_id, "inherits", base_obj) in active  # non-arch preserved
        for subj, pred, _ in active:
            if subj == svc_id and pred in ARCH_PREDICATES:
                raise AssertionError(f"Arch predicate {pred!r} was not expired for UserService")


# ── Mining integration (AC-4 stale fact invalidation) ────────────────────────


class TestMiningIntegration:
    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()

    def teardown_method(self):
        shutil.rmtree(self.tmpdir)

    def _write(self, rel_path, content):
        p = Path(self.tmpdir) / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def _make_project(self, extra_config=None):
        cfg = {"wing": "test_arch", "rooms": [{"name": "general", "description": "General"}]}
        if extra_config:
            cfg.update(extra_config)
        self._write(
            "mempalace.yaml",
            yaml.dump(cfg, default_flow_style=False),
        )

    def _mine(self, incremental=True):
        from mempalace_code.knowledge_graph import KnowledgeGraph
        from mempalace_code.miner import mine

        kg_path = os.path.join(self.tmpdir, "kg.sqlite3")
        kg = KnowledgeGraph(db_path=kg_path)
        palace_path = os.path.join(self.tmpdir, "palace")
        mine(self.tmpdir, palace_path, kg=kg, incremental=incremental)
        return kg

    # AC-1: basic pattern + layer queryability after mining
    def test_ac1_service_pattern_queryable_after_mine(self):
        self._make_project()
        self._write(
            "src/UserService.cs",
            "namespace Company.Application;\npublic class UserService { }",
        )
        self._write(
            "src/UserRepository.cs",
            "namespace Company.Data;\npublic class UserRepository { }",
        )
        # Minimal .cs content to give the miner something to chunk
        kg = self._mine(incremental=False)

        results = kg.query_entity("Service", direction="incoming")
        assert any(
            r["subject"] == "UserService" and r["predicate"] == "is_pattern" for r in results
        )

        results = kg.query_entity("Data", direction="incoming")
        assert any(
            r["subject"] == "UserRepository" and r["predicate"] == "is_layer" for r in results
        )

    # AC-3: malformed architecture: block in mempalace.yaml → no exception
    def test_ac3_malformed_arch_config_no_exception(self):
        cfg = {
            "wing": "test_arch",
            "rooms": [{"name": "general", "description": "General"}],
            "architecture": {"patterns": "Service"},  # invalid: scalar instead of list
        }
        self._write("mempalace.yaml", yaml.dump(cfg, default_flow_style=False))
        self._write("src/UserService.cs", "namespace A;\npublic class UserService { }")
        kg = self._mine(incremental=False)
        # Should complete without exception; no arch facts from malformed rules
        results = kg.query_entity("Service", direction="incoming")
        # With malformed patterns, defaults are used — Service is still detected
        # The important thing is no exception was raised
        assert isinstance(results, list)

    # Regression: disabling architecture between mines must expire prior arch facts
    def test_disabling_architecture_expires_prior_facts(self):
        # First mine with default (enabled) config produces arch facts.
        self._make_project()
        svc_file = self._write(
            "src/UserService.cs",
            "namespace Company.Application;\npublic class UserService { }",
        )

        kg = self._mine(incremental=False)

        results = kg.query_entity("Service", direction="incoming")
        active_subjects = {r["subject"] for r in results if r["valid_to"] is None}
        assert "UserService" in active_subjects

        # Second mine with architecture.enabled: false must expire the prior facts,
        # so they no longer surface as current.
        cfg = {
            "wing": "test_arch",
            "rooms": [{"name": "general", "description": "General"}],
            "architecture": {"enabled": False},
        }
        self._write("mempalace.yaml", yaml.dump(cfg, default_flow_style=False))
        # Touch the source file so its content is unchanged but config flips.
        svc_file.write_text(svc_file.read_text(encoding="utf-8"), encoding="utf-8")

        kg2 = self._mine(incremental=False)

        results_after = kg2.query_entity("Service", direction="incoming")
        current_subjects = {r["subject"] for r in results_after if r["valid_to"] is None}
        assert "UserService" not in current_subjects

    # ── Multi-wing helpers ────────────────────────────────────────────────

    def _make_wing_dir(self, wing_name, extra_config=None):
        """Create a project subdirectory with its own mempalace.yaml."""
        wing_dir = os.path.join(self.tmpdir, wing_name)
        os.makedirs(wing_dir, exist_ok=True)
        cfg = {"wing": wing_name, "rooms": [{"name": "general", "description": "General"}]}
        if extra_config:
            cfg.update(extra_config)
        (Path(wing_dir) / "mempalace.yaml").write_text(
            yaml.dump(cfg, default_flow_style=False), encoding="utf-8"
        )
        return wing_dir

    def _mine_wing(self, project_dir, kg):
        from mempalace_code.miner import mine

        palace_path = os.path.join(self.tmpdir, "palace")
        mine(project_dir, palace_path, kg=kg, incremental=False)

    def _shared_kg(self):
        from mempalace_code.knowledge_graph import KnowledgeGraph

        return KnowledgeGraph(db_path=os.path.join(self.tmpdir, "kg.sqlite3"))

    # AC-1: sequential single-wing mines must not wipe other wings' arch facts

    def test_sequential_wing_mines_preserve_prior_arch_facts(self):
        kg = self._shared_kg()

        alpha_dir = self._make_wing_dir("alpha_project")
        (Path(alpha_dir) / "AlphaService.cs").write_text(
            "namespace Alpha.App;\npublic class AlphaService { }", encoding="utf-8"
        )
        (Path(alpha_dir) / "AlphaRepository.cs").write_text(
            "namespace Alpha.Data;\npublic class AlphaRepository { }", encoding="utf-8"
        )

        beta_dir = self._make_wing_dir("beta_project")
        (Path(beta_dir) / "BetaService.cs").write_text(
            "namespace Beta.App;\npublic class BetaService { }", encoding="utf-8"
        )
        (Path(beta_dir) / "BetaDataAdapter.cs").write_text(
            "namespace Beta.Data;\npublic class BetaDataAdapter { }", encoding="utf-8"
        )

        self._mine_wing(alpha_dir, kg)
        self._mine_wing(beta_dir, kg)

        svc_hits = kg.query_entity("Service", direction="incoming")
        current_svc = {
            r["subject"] for r in svc_hits if r["current"] and r["predicate"] == "is_pattern"
        }
        assert "AlphaService" in current_svc, "AlphaService must survive beta mine"
        assert "BetaService" in current_svc

        data_hits = kg.query_entity("Data", direction="incoming")
        current_data = {
            r["subject"] for r in data_hits if r["current"] and r["predicate"] == "is_layer"
        }
        assert "AlphaRepository" in current_data, (
            "AlphaRepository layer fact must survive beta mine"
        )

    # AC-2: namespace→project sentinel is scoped per wing

    def test_namespace_project_sentinel_is_scoped_per_wing(self):
        kg = self._shared_kg()

        alpha_dir = self._make_wing_dir("alpha_project")
        (Path(alpha_dir) / "AlphaSharedUtil.cs").write_text(
            "namespace Company.Shared;\npublic class AlphaSharedUtil { }", encoding="utf-8"
        )

        beta_dir = self._make_wing_dir("beta_project")
        (Path(beta_dir) / "BetaSharedUtil.cs").write_text(
            "namespace Company.Shared;\npublic class BetaSharedUtil { }", encoding="utf-8"
        )

        self._mine_wing(alpha_dir, kg)
        self._mine_wing(beta_dir, kg)

        # Both in_project facts for Company.Shared must be current
        ns_facts = kg.query_entity("Company.Shared", direction="outgoing")
        current_projects = {
            r["object"] for r in ns_facts if r["current"] and r["predicate"] == "in_project"
        }
        assert "alpha_project" in current_projects
        assert "beta_project" in current_projects

        # Active sentinel source_file values must be distinct (one per wing)
        conn = kg._conn()
        rows = conn.execute(
            "SELECT DISTINCT source_file FROM triples"
            " WHERE predicate='in_project' AND valid_to IS NULL AND subject=?",
            (kg._entity_id("Company.Shared"),),
        ).fetchall()
        conn.close()
        sentinel_values = {r[0] for r in rows}
        assert namespace_project_source_file("alpha_project") in sentinel_values
        assert namespace_project_source_file("beta_project") in sentinel_values

    # AC-3: disabling architecture on one wing must not expire other wings' arch facts

    def test_disabling_architecture_expires_only_current_wing_facts(self):
        kg = self._shared_kg()

        alpha_dir = self._make_wing_dir("alpha_project")
        (Path(alpha_dir) / "AlphaService.cs").write_text(
            "namespace Pkg;\npublic class AlphaService { }", encoding="utf-8"
        )

        beta_dir = self._make_wing_dir("beta_project")
        (Path(beta_dir) / "BetaService.cs").write_text(
            "namespace Pkg;\npublic class BetaService { }", encoding="utf-8"
        )

        self._mine_wing(alpha_dir, kg)
        self._mine_wing(beta_dir, kg)

        # Re-mine alpha with architecture disabled
        alpha_dir_disabled = self._make_wing_dir(
            "alpha_project",
            extra_config={"architecture": {"enabled": False}},
        )
        # Carry over the source file
        (Path(alpha_dir_disabled) / "AlphaService.cs").write_text(
            "namespace Pkg;\npublic class AlphaService { }", encoding="utf-8"
        )
        self._mine_wing(alpha_dir_disabled, kg)

        svc_hits = kg.query_entity("Service", direction="incoming")
        current_after = {
            r["subject"] for r in svc_hits if r["current"] and r["predicate"] == "is_pattern"
        }
        assert "AlphaService" not in current_after, "Alpha arch facts must be expired"
        assert "BetaService" in current_after, "Beta arch facts must be unaffected"

    # AC-4: deleting a source file in one wing must not expire other wings' arch facts

    def test_deleted_source_expires_current_wing_arch_facts_without_touching_other_wings(self):
        kg = self._shared_kg()

        alpha_dir = self._make_wing_dir("alpha_project")
        alpha_svc = Path(alpha_dir) / "AlphaService.cs"
        alpha_svc.write_text("namespace Pkg;\npublic class AlphaService { }", encoding="utf-8")
        alpha_ctrl = Path(alpha_dir) / "AlphaController.cs"
        alpha_ctrl.write_text("namespace Pkg;\npublic class AlphaController { }", encoding="utf-8")

        beta_dir = self._make_wing_dir("beta_project")
        (Path(beta_dir) / "BetaService.cs").write_text(
            "namespace Pkg;\npublic class BetaService { }", encoding="utf-8"
        )

        self._mine_wing(alpha_dir, kg)
        self._mine_wing(beta_dir, kg)

        # Delete AlphaService.cs and re-mine alpha
        alpha_svc.unlink()
        self._mine_wing(alpha_dir, kg)

        svc_hits = kg.query_entity("Service", direction="incoming")
        current_svc = {
            r["subject"] for r in svc_hits if r["current"] and r["predicate"] == "is_pattern"
        }
        assert "AlphaService" not in current_svc, (
            "AlphaService fact must be gone after file deleted"
        )
        assert "BetaService" in current_svc, "BetaService fact must be unaffected"

        ctrl_hits = kg.query_entity("Controller", direction="incoming")
        current_ctrl = {
            r["subject"] for r in ctrl_hits if r["current"] and r["predicate"] == "is_pattern"
        }
        assert "AlphaController" in current_ctrl, "AlphaController fact must be re-emitted"

    def test_legacy_ns_project_sentinel_expired_for_current_wing_only(self):
        """HARDEN round 1: pre-WING-SCOPE namespace→project rows used a single
        shared sentinel with no wing suffix.  After upgrade, mining a wing must
        retire only that wing's legacy rows; other wings' legacy rows survive
        until those wings are themselves mined.
        """
        kg = self._shared_kg()

        # Seed legacy rows (as if written by a pre-WING-SCOPE release).
        kg.add_triple("Pkg", "in_project", "alpha_project", source_file=_NS_PROJECT_SENTINEL)
        kg.add_triple("Pkg", "in_project", "beta_project", source_file=_NS_PROJECT_SENTINEL)

        # Mine alpha. The legacy row for alpha must be expired.
        alpha_dir = self._make_wing_dir("alpha_project")
        (Path(alpha_dir) / "AlphaService.cs").write_text(
            "namespace Pkg;\npublic class AlphaService { }", encoding="utf-8"
        )
        self._mine_wing(alpha_dir, kg)

        conn = kg._conn()
        rows = conn.execute(
            "SELECT object, valid_to FROM triples WHERE source_file=? AND predicate='in_project'",
            (_NS_PROJECT_SENTINEL,),
        ).fetchall()
        conn.close()

        legacy_state = {obj: valid_to for obj, valid_to in rows}
        assert legacy_state[kg._entity_id("alpha_project")] is not None, (
            "alpha legacy ns_project sentinel row must be expired after alpha mine"
        )
        assert legacy_state[kg._entity_id("beta_project")] is None, (
            "beta legacy ns_project sentinel row must survive until beta is mined"
        )

    # AC-4: stale fact removed when file is replaced
    def test_ac4_stale_fact_invalidated_on_rename(self):
        self._make_project()
        svc_file = Path(self.tmpdir) / "src" / "UserService.cs"
        svc_file.parent.mkdir(parents=True, exist_ok=True)
        svc_file.write_text("namespace A;\npublic class UserService { }", encoding="utf-8")

        kg = self._mine(incremental=False)

        results = kg.query_entity("Service", direction="incoming")
        assert any(r["subject"] == "UserService" for r in results)

        # Replace UserService.cs with UserManager.cs
        svc_file.unlink()
        mgr_file = Path(self.tmpdir) / "src" / "UserManager.cs"
        mgr_file.write_text("namespace A;\npublic class UserManager { }", encoding="utf-8")

        kg2 = self._mine(incremental=False)

        # UserService fact must no longer be current
        results_after = kg2.query_entity("Service", direction="incoming")
        current_subjects = {r["subject"] for r in results_after if r["valid_to"] is None}
        assert "UserService" not in current_subjects

        # UserManager has no Service suffix → no Service pattern fact
        assert "UserManager" not in current_subjects


class _ArchitectureDrawers:
    """In-memory drawer boundary; source reads and SQLite graph sync stay real."""

    def __init__(self):
        self.rows = {}

    def count_by(self, field):
        return {row[1][field]: 1 for row in self.rows.values()}

    def get_source_file_hashes(self, wing, **kwargs):
        return {
            meta["source_file"]: meta["source_hash"]
            for _, meta in self.rows.values()
            if meta["wing"] == wing
        }

    def upsert(self, ids, documents, metadatas):
        self.rows.update(zip(ids, zip(documents, metadatas)))

    def iter_all(self, *, where, batch_size):
        wing = where["$and"][0]["wing"]
        sources = where["$and"][1]["source_file"]["$in"]
        yield [
            {"id": key, "text": text, **meta}
            for key, (text, meta) in self.rows.items()
            if meta["wing"] == wing and meta["source_file"] in sources
        ]

    def replace_mined_sources(self, sources, wing, **kwargs):
        self.delete_by_source_files(sources, wing)
        self.upsert(**kwargs)

    def delete_by_source_files(self, sources, wing, **kwargs):
        doomed = [
            key
            for key, (_, meta) in self.rows.items()
            if meta["source_file"] in sources and meta["wing"] == wing
        ]
        for key in doomed:
            del self.rows[key]
        return len(doomed)

    def delete_by_source_file(self, source, wing, **kwargs):
        return self.delete_by_source_files([source], wing)


def _architecture_rows(kg):
    conn = kg._conn()
    try:
        return conn.execute(
            "SELECT id, subject, predicate, object, source_file, valid_from, valid_to "
            "FROM triples ORDER BY id"
        ).fetchall()
    finally:
        conn.close()


@pytest.mark.parametrize("failed_indices", [(0,), (0, 1), (1,)])
def test_architecture_read_failure_preserves_and_retries(tmp_path, monkeypatch, failed_indices):
    from mempalace_code import architecture, source_io
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    sources = [project / name for name in ("First.cs", "Partial.cs", "Sibling.cs")]
    for path, namespace, name in zip(
        sources,
        ("Unique.Domain", "Unique.Domain", "Sibling.Data"),
        ("SharedService", "SharedService", "OldRepository"),
    ):
        path.write_text(
            f"namespace {namespace};\npublic partial class {name} {{ }}\n" + "// padding\n" * 40
        )
    sources[0].write_text(sources[0].read_text() + "public class UniqueService {}\n")
    drawers = _ArchitectureDrawers()
    kg = KnowledgeGraph(db_path=str(tmp_path / "graph.sqlite3"))
    monkeypatch.setattr(
        orchestrator, "_run_copy_reconcile", lambda *a, **k: orchestrator._no_copy_reconcile()
    )

    def mine(incremental=True, graph: KnowledgeGraph | None = kg):
        return orchestrator.mine(
            str(project),
            str(tmp_path / "palace"),
            collection=drawers,
            kg=graph,
            incremental=incremental,
            warmup=False,
            skip_optimize=True,
        )

    mine(False)
    kg.add_triple("ForeignService", "in_project", "beta", source_file="/synthetic/beta.cs")
    kg.add_triple("Legacy", "in_project", "alpha", source_file=_NS_PROJECT_SENTINEL)
    before = _architecture_rows(kg)
    sources[2].write_text(sources[2].read_text().replace("OldRepository", "NewRepository"))
    if failed_indices == (1,):
        sources[0].write_text(sources[0].read_text().replace("SharedService", "ReplacementService"))
    failed_sources = {sources[index] for index in failed_indices}
    original_read = architecture.read_protected_text
    original_hash = orchestrator._file_hash
    original_collect = orchestrator._collect_specs_for_file
    hashed, read_drawers, failed = set(), set(), set()

    def hash_source(path):
        result = original_hash(path)
        hashed.add(path)
        return result

    def collect(path, *args, **kwargs):
        result = original_collect(path, *args, **kwargs)
        read_drawers.add(path)
        return result

    def read_architecture(path, **kwargs):
        if path in failed_sources:
            assert path in hashed
            assert path in read_drawers
            failed.add(path)
            if path == sources[1]:

                def partial_read(fd, *, max_bytes):
                    assert os.read(fd, 16)
                    raise OSError("synthetic failure after partial architecture read")

                with monkeypatch.context() as partial:
                    partial.setattr(source_io, "_read_fd", partial_read)
                    return original_read(path, **kwargs)
            raise OSError("synthetic architecture-only read failure")
        return original_read(path, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(orchestrator, "_file_hash", hash_source)
        patch.setattr(orchestrator, "_collect_specs_for_file", collect)
        patch.setattr(architecture, "read_protected_text", read_architecture)
        error = None
        try:
            mine(False)
        except OSError as exc:
            error = exc
    assert failed == failed_sources
    after = _architecture_rows(kg)
    protected = [
        row
        for row in before
        if row[1] != kg._entity_id("OldRepository") and row[4] != _NS_PROJECT_SENTINEL
    ]
    assert all(row in after for row in protected), "valid rows and namespace support must survive"
    assert error is not None, "incomplete architecture extraction must not report success"
    assert all(row in after for row in before), "architecture and legacy sync must be deferred"
    assert any("NewRepository" in text for text, _ in drawers.rows.values())
    reads = []

    def restored_read(path, **kwargs):
        reads.append(path)
        return original_read(path, **kwargs)

    monkeypatch.setattr(architecture, "read_protected_text", restored_read)
    mine()
    assert set(sources) <= set(reads), (
        "unchanged bytes must retry incomplete architecture extraction"
    )
    assert any(
        r["subject"] == "NewRepository" and r["current"]
        for r in kg.query_entity("Repository", direction="incoming")
    )
    assert not any(row["current"] for row in kg.query_entity("OldRepository"))
    stable = _architecture_rows(kg)
    reads.clear()
    assert mine()["files_processed"] == 0
    assert reads == []
    assert _architecture_rows(kg) == stable
    assert all(row[:4] + row[5:] in [r[:4] + r[5:] for r in stable] for row in protected)
    if failed_indices == (1,):
        assert all(
            row[4] == str(sources[1])
            for row in stable
            if row[1] == kg._entity_id("SharedService") and row[-1] is None
        ), "successful recovery must move support from the replaced declaration"
    active = [row[1:4] for row in stable if row[-1] is None]
    assert len(active) == len(set(active))

    sources[0].write_text("")
    sources[1].unlink()
    mine()
    assert not any(row["current"] for row in kg.query_entity("SharedService"))
    assert not any(row["current"] for row in kg.query_entity("Unique.Domain"))
    assert any(
        r["subject"] == "ForeignService" for r in kg.query_entity("beta", direction="incoming")
    )

    def forbidden(*args, **kwargs):
        raise AssertionError("disabled or no-KG mine must not read architecture")

    monkeypatch.setattr(architecture, "read_protected_text", forbidden)
    mine(False, graph=None)
    (project / "mempalace.yaml").write_text("wing: alpha\narchitecture:\n  enabled: false\n")
    mine()
    assert not any(row["current"] for row in kg.query_entity("NewRepository"))


def test_architecture_empty_deleted_disabled_and_no_kg_controls(tmp_path, monkeypatch):
    from mempalace_code import architecture
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    config = project / "mempalace.yaml"
    config.write_text("wing: alpha\n")
    source = project / "Service.cs"
    source.write_text("namespace Control;\npublic class ControlService {}\n" + "// pad\n" * 50)
    drawers = _ArchitectureDrawers()
    kg = KnowledgeGraph(db_path=str(tmp_path / "graph.sqlite3"))
    monkeypatch.setattr(
        orchestrator, "_run_copy_reconcile", lambda *a, **k: orchestrator._no_copy_reconcile()
    )

    def mine(graph: KnowledgeGraph | None = kg):
        return orchestrator.mine(
            str(project),
            str(tmp_path / "palace"),
            collection=drawers,
            kg=graph,
            incremental=False,
            warmup=False,
            skip_optimize=True,
        )

    mine()
    original = source.read_text()
    for replacement in ("", None):
        if replacement is None:
            source.unlink()
        else:
            source.write_text(replacement)
        mine()
        assert not any(row["current"] for row in kg.query_entity("ControlService"))
        assert not any(row["current"] for row in kg.query_entity("Control"))
        source.write_text(original)
        mine()
        assert any(row["current"] for row in kg.query_entity("ControlService"))

    before = _architecture_rows(kg)

    def forbidden(*args, **kwargs):
        raise AssertionError("disabled or no-KG mine must not read architecture")

    monkeypatch.setattr(architecture, "read_protected_text", forbidden)
    mine(None)
    assert _architecture_rows(kg) == before
    config.write_text("wing: alpha\narchitecture:\n  enabled: false\n")
    mine()
    assert not any(row["current"] for row in kg.query_entity("ControlService"))
    assert not any(row["current"] for row in kg.query_entity("Control"))


@pytest.mark.parametrize(
    "interruption",
    ["deleted_support", "deleted_support_nested", "no_kg_full", "no_kg_incremental"],
)
def test_architecture_shared_support_and_pending_retry(tmp_path, monkeypatch, interruption):
    from mempalace_code import architecture
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    declarations = [project / directory / "Shared.cs" for directory in ("first", "second")]
    for source in declarations:
        source.parent.mkdir()
    sibling = project / "Sibling.cs"
    for source in declarations:
        source.write_text(
            "namespace Shared.Domain;\npublic partial class SharedService {}\n" + "// pad\n" * 50
        )
    sibling.write_text("namespace Other;\npublic class OldRepository {}\n" + "// pad\n" * 50)
    drawers = _ArchitectureDrawers()
    kg = KnowledgeGraph(db_path=str(tmp_path / "graph.sqlite3"))
    monkeypatch.setattr(
        orchestrator, "_run_copy_reconcile", lambda *a, **k: orchestrator._no_copy_reconcile()
    )

    def mine(incremental=True, graph: KnowledgeGraph | None = kg):
        return orchestrator.mine(
            str(project),
            str(tmp_path / "palace"),
            collection=drawers,
            kg=graph,
            incremental=incremental,
            warmup=False,
            skip_optimize=True,
        )

    mine(False)
    before = _architecture_rows(kg)
    surviving_rows = [
        row
        for row in before
        if row[1] in {kg._entity_id("SharedService"), kg._entity_id("Shared.Domain")}
    ]
    assert surviving_rows
    assert all(row[-1] is None for row in surviving_rows)
    recorded = next(Path(row[4]) for row in surviving_rows if row[2] == "is_pattern")
    survivor = next(path for path in declarations if path != recorded)
    if interruption.startswith("deleted_support"):
        # Select the actual deduplicated provenance, independent of walk order.
        kg.add_triple("Independent", "depends_on", "Library", source_file=str(recorded))
        recorded.unlink()
    sibling.write_text(sibling.read_text().replace("OldRepository", "NewRepository"))
    original_read = architecture.read_protected_text
    original_hash = orchestrator._file_hash
    original_collect = orchestrator._collect_specs_for_file
    hashed, collected, failed = set(), set(), set()

    def hash_source(path):
        result = original_hash(path)
        hashed.add(path)
        return result

    def collect(path, *args, **kwargs):
        result = original_collect(path, *args, **kwargs)
        collected.add(path)
        return result

    def unreadable(path, **kwargs):
        if path == survivor:
            assert path in hashed
            assert path in collected
            failed.add(path)
            raise OSError("synthetic architecture-only read failure")
        return original_read(path, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(orchestrator, "_file_hash", hash_source)
        patch.setattr(orchestrator, "_collect_specs_for_file", collect)
        patch.setattr(architecture, "read_protected_text", unreadable)
        with pytest.raises(OSError, match="synthetic architecture-only"):
            mine(False)
    assert failed == {survivor}
    assert all(row in _architecture_rows(kg) for row in surviving_rows)
    if interruption.startswith("deleted_support"):
        assert not any(row["current"] for row in kg.query_entity("Independent"))
    assert any("NewRepository" in text for text, _ in drawers.rows.values())
    assert any(row["current"] for row in kg.query_entity("OldRepository"))
    reads = []

    def restored(path, **kwargs):
        reads.append(path)
        return original_read(path, **kwargs)

    monkeypatch.setattr(architecture, "read_protected_text", restored)
    if interruption.startswith("no_kg"):
        snapshot = _architecture_rows(kg)
        mine(interruption == "no_kg_incremental", graph=None)
        assert reads == []
        assert _architecture_rows(kg) == snapshot
    mine()
    assert survivor in reads
    assert sibling in reads
    assert any(row["current"] for row in kg.query_entity("NewRepository"))
    assert not any(row["current"] for row in kg.query_entity("OldRepository"))
    recovered = [row for row in _architecture_rows(kg) if row[1] in {r[1] for r in surviving_rows}]
    assert [row[:4] + row[5:] for row in recovered] == [
        row[:4] + row[5:] for row in surviving_rows
    ], "recovery must preserve IDs and temporal fields"
    for row in recovered:
        if interruption != "deleted_support_nested" and row[4] != namespace_project_source_file(
            "alpha"
        ):
            assert Path(row[4]).exists(), "successful recovery must record surviving support"
    stable = _architecture_rows(kg)
    reads.clear()
    assert mine()["files_processed"] == 0
    assert reads == []
    assert _architecture_rows(kg) == stable
    current = [row[1:4] for row in stable if row[-1] is None]
    assert len(current) == len(set(current))
    if interruption.startswith("deleted_support"):
        nested = survivor.parent / ".git"
        nested.mkdir()
        sibling.write_text(sibling.read_text().replace("NewRepository", "LatestRepository"))
        snapshot = _architecture_rows(kg)
        mine(False, graph=None)
        assert _architecture_rows(kg) == snapshot
        mine(False)
        assert all(row in _architecture_rows(kg) for row in recovered)
        assert any(row["current"] for row in kg.query_entity("LatestRepository"))
        assert not any(row["current"] for row in kg.query_entity("NewRepository"))
        nested.rmdir()
        mine(False)
        assert all(row in _architecture_rows(kg) for row in recovered)
        stable = _architecture_rows(kg)
        mine()
        mine()
        assert _architecture_rows(kg) == stable
    for source in declarations:
        if source.exists():
            source.unlink()
    mine()
    assert not any(row["current"] for row in kg.query_entity("SharedService"))
    assert not any(row["current"] for row in kg.query_entity("Shared.Domain"))


@pytest.mark.parametrize("scope", ["protected_source", "nested_prefix", "excluded_file"])
def test_architecture_stale_scope_controls(tmp_path, monkeypatch, scope):
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    directory = project / "child"
    directory.mkdir()
    source = directory / "Control.cs"
    source.write_text("namespace Control;\npublic class ControlService {}\n" + "// pad\n" * 50)
    sibling = project / "Sibling.cs"
    sibling.write_text("public class OldRepository {}\n" + "// pad\n" * 50)
    drawers = _ArchitectureDrawers()
    kg = KnowledgeGraph(db_path=str(tmp_path / "graph.sqlite3"))
    monkeypatch.setattr(
        orchestrator, "_run_copy_reconcile", lambda *a, **k: orchestrator._no_copy_reconcile()
    )

    def mine():
        return orchestrator.mine(
            str(project),
            str(tmp_path / "palace"),
            collection=drawers,
            kg=kg,
            incremental=False,
            warmup=False,
            skip_optimize=True,
        )

    mine()
    before = [
        row
        for row in _architecture_rows(kg)
        if row[1] in {kg._entity_id("ControlService"), kg._entity_id("Control")}
    ]
    kg.add_triple("Manual", "custom_relation", "Kept", source_file=str(source))
    kg.add_triple("Independent", "depends_on", "Library", source_file=str(source))
    if scope == "protected_source":
        original_hashes = drawers.get_source_file_hashes

        def protected_hashes(wing, **kwargs):
            protected = kwargs.get("protected_source_files")
            if protected is not None:
                protected.add(str(source))
            return original_hashes(wing, **kwargs)

        monkeypatch.setattr(drawers, "get_source_file_hashes", protected_hashes)
        source.unlink()
    elif scope == "nested_prefix":
        (directory / ".git").mkdir()
    else:
        rules = orchestrator.get_scan_filter_rules(orchestrator.MempalaceConfig())
        monkeypatch.setattr(
            orchestrator,
            "get_scan_filter_rules",
            lambda *args: rules._replace(skip_files=rules.skip_files | {source.name}),
        )
    sibling.write_text(sibling.read_text().replace("OldRepository", "NewRepository"))
    mine()
    if scope == "nested_prefix":
        assert all(row in _architecture_rows(kg) for row in before)
        assert any(row["current"] for row in kg.query_entity("Independent"))
        assert any(row["current"] for row in kg.query_entity("Manual"))
    else:
        assert not any(row["current"] for row in kg.query_entity("ControlService"))
        assert not any(row["current"] for row in kg.query_entity("Control"))
        assert not any(row["current"] for row in kg.query_entity("Independent"))
        assert any(row["current"] for row in kg.query_entity("Manual")) == (
            scope == "protected_source"
        )
    assert any(row["current"] for row in kg.query_entity("NewRepository"))


def test_architecture_provenance_refresh_preserves_graph_controls(tmp_path):
    from mempalace_code.architecture import refresh_arch_facts

    kg = KnowledgeGraph(db_path=str(tmp_path / "graph.sqlite3"))
    sources = [str(tmp_path / name) for name in ("First.cs", "Second.cs")]
    inventory = [
        {"type_name": "SharedService", "namespace": "Shared.Domain", "source_file": source}
        for source in sources
    ]
    config = load_arch_config({})
    refresh_arch_facts(inventory, config, "alpha", tmp_path, kg)
    kg.add_triple("Manual", "custom_relation", "Kept", source_file=sources[0])
    before = _architecture_rows(kg)
    refresh_arch_facts(list(reversed(inventory)), config, "alpha", tmp_path, kg)
    assert _architecture_rows(kg) == before, "still-supported provenance must stay stable"
    kg.sync_facts(
        [("SharedService", "is_pattern", "Service", sources[1])],
        source_files=sources,
        predicates=["is_pattern"],
    )
    assert _architecture_rows(kg) == before, "ordinary graph callers retain existing behavior"
    refresh_arch_facts(inventory[1:], config, "alpha", tmp_path, kg)
    after = _architecture_rows(kg)
    assert [row[:4] + row[5:] for row in after] == [row[:4] + row[5:] for row in before]
    for row in after:
        if row[2] in ARCH_PREDICATES and row[4] != namespace_project_source_file("alpha"):
            assert row[4] == sources[1]
        elif row[2] == "custom_relation":
            assert row in before
    refresh_arch_facts(inventory[1:], config, "alpha", tmp_path, kg)
    assert _architecture_rows(kg) == after


@pytest.mark.parametrize("lost_support", ["deleted", "replaced"])
@pytest.mark.parametrize("rejection", ["credential", "read_error"])
@pytest.mark.parametrize(
    ("language", "support_scope"),
    [
        ("cs", "complete"),
        ("vb", "complete"),
        ("cs", "included_nested"),
        ("vb", "included_nested"),
        ("cs", "scoped_only"),
        ("vb", "scoped_only"),
        ("vb", "case_variant"),
    ],
)
def test_protected_partial_support_with_strict_retry(
    tmp_path,
    monkeypatch,
    collection,
    palace_path,
    kg,
    lost_support,
    rejection,
    language,
    support_scope,
):
    from mempalace_code import architecture
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    declarations = [project / f"{name}.{language}" for name in ("First", "Second")]
    includes = []
    if support_scope == "included_nested":
        nested = project / "nested"
        nested.mkdir()
        (nested / ".git").mkdir()
        declarations[1] = nested / declarations[1].name
        includes = ["nested"]
    credential = "ghp_" + "Ab1" * 12
    if language == "cs":
        original = (
            "namespace Shared.Data;\npublic class Preamble {\n"
            + "// padding to separate the namespace and partial declaration\n" * 60
            + "}\npublic partial class SharedService {}\n"
            + f"// {credential}\n"
        )
    else:
        original = (
            "Namespace Shared.Data\nPublic Class Preamble\n"
            + "' padding to separate the namespace and partial declaration\n" * 60
            + "End Class\nPublic Partial Class SharedService\nEnd Class\nEnd Namespace\n"
            + f"' {credential}\n"
        )
    originals = dict.fromkeys(declarations, original)
    if support_scope == "case_variant":
        originals[declarations[1]] = original.replace("SharedService", "SHAREDService").replace(
            "Shared.Data", "SHARED.Data"
        )
    declarations[0].write_text(original)
    if support_scope == "complete":
        declarations[1].write_text(original)
    sibling = project / "Sibling.cs"
    sibling.write_text("public class OldRepository {}\n" + "// pad\n" * 50)

    def mine(incremental=True, graph=kg):
        return orchestrator.mine(
            str(project),
            palace_path,
            collection=collection,
            kg=graph,
            incremental=incremental,
            warmup=False,
            skip_optimize=True,
            include_ignored=includes,
        )

    mine(False)
    if support_scope != "complete":
        declarations[1].write_text(originals[declarations[1]])
        mine()
    shared_ids = {kg._entity_id("SharedService"), kg._entity_id("Shared.Data")}
    conn = kg._conn()
    try:
        conn.execute("UPDATE triples SET valid_from='2020-01-01T00:00:00+00:00'")
        conn.commit()
        shared_names = {
            key: name
            for key, name in conn.execute("SELECT id, name FROM entities")
            if key in shared_ids
        }
    finally:
        conn.close()
    shared = [row for row in _architecture_rows(kg) if row[1] in shared_ids]
    recorded = next(Path(row[4]) for row in shared if row[2] == "is_pattern")
    survivor = next(path for path in declarations if path != recorded)
    if support_scope != "complete":
        assert recorded == declarations[0]
    if support_scope == "included_nested":
        assert not orchestrator.is_canonical_project_source(str(survivor), project)
    if support_scope == "case_variant":
        assert {
            "type_name": "SHAREDService",
            "namespace": "SHARED.Data",
            "source_file": str(survivor),
        } in architecture.extract_type_inventory([survivor], project, strict=True)
    mined_by_source = orchestrator._rows_by_source(collection, "alpha", [str(survivor)])
    assert mined_by_source is not None
    mined = mined_by_source[str(survivor)]
    assert any(
        "sharedservice" in row["text"].lower() and "shared.data" not in row["text"].lower()
        for row in mined
    )
    assert any(row["object"] == "Data" for row in kg.query_entity("SharedService"))
    if lost_support == "deleted":
        recorded.unlink()
    else:
        recorded.write_text("public class ReplacementController {}\n" + "// pad\n" * 50)
    if rejection == "credential":
        survivor.write_text('password="unterminated\n')
    sibling.write_text("public class NextRepository {}\n" + "// pad\n" * 50)
    original_hash = orchestrator._file_hash
    original_read = architecture.read_protected_text
    original_rows = orchestrator._rows_by_source
    kg.add_triple("Legacy", "in_project", "alpha", source_file=_NS_PROJECT_SENTINEL)
    before_retry = _architecture_rows(kg)
    arch_reads = []

    def hash_source(path):
        if path == survivor and rejection == "read_error":
            raise OSError("synthetic earlier source read failure")
        return original_hash(path)

    def strict_read(path, **kwargs):
        arch_reads.append(path)
        assert path != survivor, "earlier rejected sources must not be reread"
        if path == sibling:
            raise OSError("synthetic strict protected architecture read failure")
        return original_read(path, **kwargs)

    with monkeypatch.context() as patch:
        if support_scope == "scoped_only":
            original_hashes = collection.get_source_file_hashes

            def scoped_hashes(wing, **kwargs):
                hashes = original_hashes(wing, **kwargs)
                if kwargs.get("project_root"):
                    assert hashes is not None
                    assert str(survivor) in hashes
                    return hashes
                return {}

            patch.setattr(collection, "get_source_file_hashes", scoped_hashes)
        patch.setattr(orchestrator, "_file_hash", hash_source)
        patch.setattr(architecture, "read_protected_text", strict_read)
        with pytest.raises(OSError, match="synthetic strict protected"):
            mine(False)
        assert sibling in arch_reads
        assert all(row in _architecture_rows(kg) for row in shared)
        assert _architecture_rows(kg) == before_retry
        assert orchestrator._load_config_fingerprint(palace_path, "alpha", project) == ""
        patch.setattr(architecture, "read_protected_text", original_read)

        def reversed_rows(*args):
            rows = original_rows(*args)
            assert rows is not None
            return {source: list(reversed(group)) for source, group in rows.items()}

        patch.setattr(orchestrator, "_rows_by_source", reversed_rows)
        mine()
        recovered = [row for row in _architecture_rows(kg) if row[1] in {r[1] for r in shared}]
        assert [row[:4] + row[5:] for row in recovered] == [row[:4] + row[5:] for row in shared], (
            "partial recovery must preserve IDs and validity times"
        )
        assert all(
            row[4] == str(survivor)
            for row in recovered
            if row[4] != namespace_project_source_file("alpha")
        ), "removed declarations must not remain as supporting provenance"
        conn = kg._conn()
        try:
            assert {
                key: name
                for key, name in conn.execute("SELECT id, name FROM entities")
                if key in shared_ids
            } == shared_names
        finally:
            conn.close()
        assert any(row["current"] for row in kg.query_entity("NextRepository"))
        assert not any(row["current"] for row in kg.query_entity("OldRepository"))
        stable = _architecture_rows(kg)
        patch.setattr(orchestrator, "_rows_by_source", lambda *args: None)
        with pytest.raises(OSError, match="Stored architecture support"):
            mine()
        assert _architecture_rows(kg) == stable
        mine(graph=None)
        assert _architecture_rows(kg) == stable
        assert orchestrator._load_config_fingerprint(palace_path, "alpha", project) == ""

    survivor.write_text(originals[survivor])
    reads = []

    def restored_read(path, **kwargs):
        reads.append(path)
        return original_read(path, **kwargs)

    monkeypatch.setattr(architecture, "read_protected_text", restored_read)
    mine()
    assert survivor in reads, "unchanged restored bytes must retry the pending pass"
    stable = _architecture_rows(kg)
    reads.clear()
    assert mine()["embedder_warmed"] is False
    assert reads == []
    assert _architecture_rows(kg) == stable
    stored = collection.get(include=["documents", "metadatas"])
    assert credential not in str(stored)
    assert "[secret:token source=" in str(stored)
    survivor.unlink()
    if support_scope == "included_nested":
        sibling.write_text("public class FinalRepository {}\n" + "// pad\n" * 50)
    mine()
    assert not any(row["current"] for row in kg.query_entity("SharedService"))
    assert not any(row["current"] for row in kg.query_entity("Shared.Data"))


@pytest.mark.parametrize("note_kind", ["manual", "diary"])
def test_architecture_stored_notes_cannot_support_deleted_declaration(
    tmp_path, monkeypatch, collection, palace_path, kg, note_kind
):
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    recorded = project / "Service.cs"
    recorded.write_text("namespace Lost.Data;\npublic class LostService {}\n" + "// pad\n" * 50)
    survivor = project / "Survivor.cs"
    survivor.write_text("public class KeptController {}\n" + "// pad\n" * 50)

    def mine():
        return orchestrator.mine(
            str(project), palace_path, collection=collection, kg=kg, skip_optimize=True
        )

    mine()
    collection.upsert(
        ids=["quoted-declaration"],
        documents=["namespace Lost.Data;\npublic partial class LostService {}"],
        metadatas=[
            {
                "wing": "alpha",
                "room": "general",
                "source_file": str(survivor),
                "ingest_mode": note_kind,
                "chunker_strategy": f"{note_kind}_v1",
                "type": "note" if note_kind == "diary" else "",
            }
        ],
    )
    recorded.unlink()
    survivor.write_text('password="unterminated\n')
    mine()
    assert not any(row["current"] for row in kg.query_entity("LostService"))
    assert not any(row["current"] for row in kg.query_entity("Lost.Data"))
    assert any(row["current"] for row in kg.query_entity("KeptController"))
    assert collection.get(ids=["quoted-declaration"])["ids"] == ["quoted-declaration"]


def test_architecture_pending_retry_survives_nested_exclusion(
    tmp_path, monkeypatch, collection, palace_path, kg
):
    from mempalace_code import architecture
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    source = project / "component" / "Service.cs"
    source.parent.mkdir()
    source.write_text("namespace Old.Data;\npublic class OldService {}\n" + "// pad\n" * 50)

    def mine(graph=kg):
        return orchestrator.mine(
            str(project), palace_path, collection=collection, kg=graph, skip_optimize=True
        )

    mine()
    before = _architecture_rows(kg)
    source.write_text("namespace New.Data;\npublic class NewService {}\n" + "// pad\n" * 50)
    original_read = architecture.read_protected_text
    original_collect = orchestrator._collect_specs_for_file
    collected = []

    def collect(path, *args, **kwargs):
        result = original_collect(path, *args, **kwargs)
        collected.append(path)
        return result

    def fail_second_read(path, **kwargs):
        if path == source:
            assert path in collected
            raise OSError("synthetic strict second-read failure")
        return original_read(path, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(orchestrator, "_collect_specs_for_file", collect)
        patch.setattr(architecture, "read_protected_text", fail_second_read)
        with pytest.raises(OSError, match="synthetic strict second-read"):
            mine()
    assert _architecture_rows(kg) == before
    assert orchestrator._load_config_fingerprint(palace_path, "alpha", project) == ""
    with monkeypatch.context() as patch:
        patch.setattr(collection, "warmup", lambda: pytest.fail("no-KG no-op warmed the model"))
        assert mine(graph=None)["embedder_warmed"] is False
    assert _architecture_rows(kg) == before
    marker = source.parent / ".git"
    marker.mkdir()
    mine()
    assert _architecture_rows(kg) == before
    assert orchestrator._load_config_fingerprint(palace_path, "alpha", project) == ""
    with monkeypatch.context() as patch:
        patch.setattr(collection, "warmup", lambda: pytest.fail("no-KG no-op warmed the model"))
        assert mine(graph=None)["embedder_warmed"] is False
    marker.rmdir()
    reads = []

    def restored(path, **kwargs):
        reads.append(path)
        return original_read(path, **kwargs)

    monkeypatch.setattr(architecture, "read_protected_text", restored)
    mine()
    assert source in reads, "unchanged filed bytes still require the pending architecture pass"
    assert not any(row["current"] for row in kg.query_entity("OldService"))
    assert any(row["current"] for row in kg.query_entity("NewService"))
    stable = _architecture_rows(kg)
    reads.clear()
    assert mine()["embedder_warmed"] is False
    assert reads == []
    assert _architecture_rows(kg) == stable


def test_architecture_pending_no_kg_noop_uses_default_warmup(
    tmp_path, monkeypatch, collection, palace_path, kg
):
    from mempalace_code import architecture
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    source = project / "Service.cs"
    original = "public class OldService {}\n" + "// pad\n" * 50
    source.write_text(original)

    def mine(graph=kg):
        return orchestrator.mine(
            str(project), palace_path, collection=collection, kg=graph, skip_optimize=True
        )

    mine()
    stable = _architecture_rows(kg)
    with monkeypatch.context() as patch:
        patch.setattr(collection, "warmup", lambda: pytest.fail("unchanged no-KG run warmed model"))
        assert mine(graph=None)["embedder_warmed"] is False
    source.write_text('password="unterminated\n')
    mine()
    assert orchestrator._load_config_fingerprint(palace_path, "alpha", project) == ""
    with monkeypatch.context() as patch:
        patch.setattr(collection, "warmup", lambda: pytest.fail("pending no-KG run warmed model"))
        patch.setattr(
            architecture, "read_protected_text", lambda *a, **kw: pytest.fail("no-KG arch read")
        )
        for _ in range(2):
            assert mine(graph=None)["embedder_warmed"] is False
            assert orchestrator._load_config_fingerprint(palace_path, "alpha", project) == ""
    assert _architecture_rows(kg) == stable
    source.write_text(original)
    reads = []
    original_read = architecture.read_protected_text

    def restored(path, **kwargs):
        reads.append(path)
        return original_read(path, **kwargs)

    monkeypatch.setattr(architecture, "read_protected_text", restored)
    mine()
    assert source in reads
    assert _architecture_rows(kg) == stable


@pytest.mark.parametrize("unsafe_identity", [True, False])
def test_architecture_nested_identity_guard_precedes_warning(tmp_path, capsys, unsafe_identity):
    from mempalace_code.credentials import UnsafeCredentialError
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    marker = "ghp_" + "Ab1" * 12
    nested = project / (marker if unsafe_identity else "ordinary_nested")
    nested.mkdir()
    (nested / ".git").symlink_to(nested / "missing-marker")
    caught = None
    try:
        orchestrator.mine(str(project), str(tmp_path / "palace"), dry_run=True)
    except UnsafeCredentialError as exc:
        caught = exc
    output = capsys.readouterr()
    assert marker not in output.err, "nested identity must be checked before printing its warning"
    assert marker not in output.out
    if unsafe_identity:
        assert caught is not None
        assert marker not in str(caught)
        assert output.err == ""
    else:
        assert caught is None
        assert output.err == (
            f"  WARNING: {nested}: its .git marker could not be classified; the directory "
            "was not mined and its stored drawers are kept.\n"
        )


@pytest.mark.parametrize("hash_projection", ["complete", "scoped_only"])
def test_architecture_legacy_credential_path_refused_before_deletion(
    tmp_path, monkeypatch, collection, palace_path, kg, capsys, hash_projection
):
    from mempalace_code.credentials import UnsafeCredentialError
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    source = project / "Service.cs"
    source.write_text("namespace Legacy;\npublic class LegacyService {}\n" + "// pad\n" * 50)

    def mine(graph=kg):
        return orchestrator.mine(
            str(project), palace_path, collection=collection, kg=graph, skip_optimize=True
        )

    mine()
    credential = "ghp_" + "Ab1" * 12
    legacy_source = str(project / f"{credential}.cs")
    # Seed only the disposable stores as a pre-protection package would have done.
    collection._table.update(where="wing = 'alpha'", values={"source_file": legacy_source})
    conn = kg._conn()
    try:
        conn.execute(
            "UPDATE triples SET source_file=? WHERE source_file=?", (legacy_source, str(source))
        )
        conn.commit()
    finally:
        conn.close()
    source.unlink()
    before = collection.get(include=["documents", "metadatas"])
    before_kg = _architecture_rows(kg)
    fingerprint = orchestrator._load_config_fingerprint(palace_path, "alpha", project)
    if hash_projection == "scoped_only":
        original_hashes = collection.get_source_file_hashes

        def scoped_hashes(wing, **kwargs):
            return original_hashes(wing, **kwargs) if kwargs.get("project_root") else {}

        monkeypatch.setattr(collection, "get_source_file_hashes", scoped_hashes)
    capsys.readouterr()
    for graph in (kg, None, kg):
        with pytest.raises(UnsafeCredentialError) as caught:
            mine(graph)
        assert credential not in str(caught.value)
        assert collection.get(include=["documents", "metadatas"]) == before
        assert _architecture_rows(kg) == before_kg
        assert orchestrator._load_config_fingerprint(palace_path, "alpha", project) == fingerprint
    output = capsys.readouterr()
    assert credential not in output.out + output.err


def test_architecture_second_read_credential_refusal_defers_sync(tmp_path, monkeypatch):
    from mempalace_code import architecture
    from mempalace_code.credentials import UnsafeCredentialError
    from mempalace_code.mining import orchestrator

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: alpha\n")
    source = project / "Service.cs"
    original = "namespace Shared;\npublic class KeptService {}\n" + "// pad\n" * 50
    source.write_text(original)
    sibling = project / "Sibling.cs"
    sibling.write_text("public class OldRepository {}\n" + "// pad\n" * 50)
    drawers = _ArchitectureDrawers()
    kg = KnowledgeGraph(db_path=str(tmp_path / "graph.sqlite3"))
    palace = str(tmp_path / "palace")

    def mine(incremental=True, graph: KnowledgeGraph | None = kg):
        return orchestrator.mine(
            str(project),
            palace,
            collection=drawers,
            kg=graph,
            incremental=incremental,
            warmup=False,
            skip_optimize=True,
        )

    mine(False)
    before = _architecture_rows(kg)
    sibling.write_text("public class NextRepository {}\n" + "// pad\n" * 50)
    original_hash = orchestrator._file_hash
    original_collect = orchestrator._collect_specs_for_file
    original_read = architecture.read_protected_text
    hashed, collected, read = set(), set(), set()

    def hash_source(path):
        result = original_hash(path)
        hashed.add(path)
        return result

    def collect(path, *args, **kwargs):
        result = original_collect(path, *args, **kwargs)
        collected.add(path)
        return result

    def refuse_second_read(path, **kwargs):
        if path == source:
            assert path in hashed
            assert path in collected
            read.add(path)
            path.write_text('password="synthetic-unclosed\n')
        return original_read(path, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(orchestrator, "_file_hash", hash_source)
        patch.setattr(orchestrator, "_collect_specs_for_file", collect)
        patch.setattr(architecture, "read_protected_text", refuse_second_read)
        with pytest.raises(UnsafeCredentialError) as caught:
            mine(False)
    assert read == {source}, "the actual protected second read must refuse the input"
    assert "synthetic-unclosed" not in str(caught.value)
    assert _architecture_rows(kg) == before
    source.write_text(original)
    mine(False, graph=None)
    assert _architecture_rows(kg) == before
    assert orchestrator._load_config_fingerprint(palace, "alpha", project) == ""
    reads = []

    def restored(path, **kwargs):
        reads.append(path)
        return original_read(path, **kwargs)

    monkeypatch.setattr(architecture, "read_protected_text", restored)
    mine()
    assert source in reads
    assert any(row["current"] for row in kg.query_entity("NextRepository"))
    assert not any(row["current"] for row in kg.query_entity("OldRepository"))
