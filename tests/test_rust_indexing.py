"""Ordinary Rust indexing with the built-in scanner and optional Tree-sitter."""

from pathlib import Path

import pytest

from mempalace_code.mcp.tools.search import TOOL_SPECS
from mempalace_code.mining import chunkers
from mempalace_code.mining.languages import detect_language
from mempalace_code.mining.orchestrator import mine
from mempalace_code.mining.scanner import scan_project
from mempalace_code.mining.symbols import extract_symbol
from mempalace_code.reader import read_slice
from mempalace_code.searcher import VALID_SYMBOL_TYPES, code_search
from mempalace_code.storage import open_store

RUST = """use core::fmt::Display;
mod helpers;
pub mod api {
    pub(in crate::api) async fn request() {}
    pub struct Config<T> { value: T }
}
pub enum Status { Ready }
union Bits { bits: u32 }
pub type Id = usize;
pub const MAX_SIZE: usize = 64; // capacity
static mut COUNT: usize = 0;
macro_rules! build {
    () => {
        fn expanded() {}
    }
}
pub trait Fetch {
    type Item;
    const CAP: usize;
    fn fetch(&self) -> Self::Item;
}
unsafe impl<T: Into<Vec<u8>>> crate::Fetch for api::Config<T> {
    type Item = T;
    const CAP: usize = MAX_SIZE;
    /// Retrieve one item.
    #[inline]
    fn fetch(&self) -> T { todo!() }
}
impl<T> api::Config<T> {
    pub(super) const unsafe fn read(&self) -> usize { 0 }
}
impl Encode for [u8; 16 /* width */] {}
pub unsafe extern "C" fn entry() {
    let bracket = '}';
    fn nested() {}
}
const _: () = ();
pub fn generic<
    const N: usize,
>() {}
"""


@pytest.fixture(params=["default", "treesitter"])
def parser_path(request, monkeypatch):
    if request.param == "default":
        monkeypatch.setattr(chunkers, "get_parser", lambda language: None)
    elif chunkers.get_parser("rust") is None:
        pytest.skip("tree-sitter-rust unavailable")
    return request.param


def _chunks(text):
    chunks = chunkers.chunk_file(text, ".rs", "file.rs")
    lines = text.split("\n")
    covered = []
    for index, chunk in enumerate(chunks):
        assert chunk["chunk_index"] == index
        start, end = chunk["line_start"] - 1, chunk["line_end"]
        assert chunk["content"] == "\n".join(lines[start:end])
        covered.extend(range(start, end))
    assert covered == sorted(set(covered))
    assert {i for i, line in enumerate(lines) if line.strip()} <= set(covered)
    return chunks


def _symbols(chunks):
    return [(c["symbol_name"], c["symbol_type"]) for c in chunks if c["symbol_name"]]


def test_rust_shared_definitions(parser_path):
    chunks = _chunks(RUST)
    assert _symbols(chunks) == [
        ("helpers", "mod"),
        ("api", "mod"),
        ("request", "function"),
        ("Config", "struct"),
        ("Status", "enum"),
        ("Bits", "union"),
        ("Id", "type"),
        ("MAX_SIZE", "const"),
        ("COUNT", "static"),
        ("build", "macro"),
        ("Fetch", "trait"),
        ("Item", "type"),
        ("CAP", "const"),
        ("fetch", "method"),
        ("Config", "impl"),
        ("Item", "type"),
        ("CAP", "const"),
        ("fetch", "method"),
        ("Config", "impl"),
        ("read", "method"),
        ("[u8; 16]", "impl"),
        ("entry", "function"),
        ("generic", "function"),
    ]
    assert any(c["symbol_name"] == "fetch" and "/// Retrieve" in c["content"] for c in chunks)
    assert extract_symbol("impl Display for Config {}", "rust") == ("Display", "impl")


@pytest.mark.parametrize(
    "comment", ["// note", "/* note */", "/* note\ncontinued */", "/* note */ // more"]
)
def test_rust_comments_keep_their_declaration_or_attribute(parser_path, comment):
    first = f"fn first() {{}} {comment}"
    second = f"#[inline] {comment}\nfn second() {{}}"
    chunks = _chunks(f"{first}\n{second}")
    assert _symbols(chunks) == [("first", "function"), ("second", "function")]
    assert [chunk["content"] for chunk in chunks] == [first, second]


@pytest.mark.parametrize("between", ["", "#[test]\n", "// Run in isolation\n\n#[test]\n"])
def test_outer_attributes_span_blank_lines(parser_path, between):
    first = "fn first() {} // keep here\n// Detached"
    second = f"#[cfg(test)] // test only\n \t\n{between}fn second() {{}}"
    chunks = _chunks(f"{first}\n\n{second}")
    assert _symbols(chunks) == [("first", "function"), ("second", "function")]
    assert [chunk["content"] for chunk in chunks] == [first, second]


@pytest.mark.parametrize(
    "docs", ["//! Module docs", "/*! Module\ndocs */", "/// Detached\n \t", "// Detached\n \t"]
)
def test_module_docs_stay_with_the_parent(parser_path, docs):
    parent = f"mod parent {{\n    {docs}"
    item = "    /// Item docs\n    #[inline] // hot path\n    fn run() {}\n}"
    chunks = _chunks(f"{parent}\n{item}")
    assert _symbols(chunks) == [("parent", "mod"), ("run", "function")]
    assert [chunk["content"] for chunk in chunks] == [parent.rstrip(), item]


def test_no_symbols_from_comments_literals_or_macro_arguments(parser_path):
    text = """/* example /* nested */
fn pretend() {}
*/
example!(r##"
fn example() {}
"##, "line
fn hidden() {}
");
use crate::Helper;
"""
    assert _symbols(_chunks(text)) == []
    assert extract_symbol(text, "rust") == ("", "")


def test_oversized_function_keeps_its_symbol_and_next_attribute(parser_path):
    text = (
        "pub fn slow() {\n"
        + "    do_work();\n" * 400
        + "}\n"
        + '/// Following item\n#[cfg(\n    feature = "fast"\n)]\npub fn fast() {}\n'
    )
    chunks = _chunks(text)
    assert len(chunks) > 2
    assert {c["symbol_name"] for c in chunks[:-1]} == {"slow"}
    assert chunks[-1]["symbol_name"] == "fast"
    assert chunks[-1]["content"].startswith("/// Following item\n#[cfg(")


def test_rust_const_generic_braces_do_not_open_impl_body(parser_path):
    text = """pub struct Block;
impl Width<{2 + 3}> for Block {
    fn measure(&self) {}
}
fn follow() {}
"""
    assert _symbols(_chunks(text)) == [
        ("Block", "struct"),
        ("Block", "impl"),
        ("measure", "method"),
        ("follow", "function"),
    ]
    assert extract_symbol(text.split("\n", 1)[1], "rust") == ("Width", "impl")


def test_array_impl_names_exclude_comments_and_expression_fragments(parser_path):
    text = """impl<const N: usize> Encode for [u8; N] {
    fn encode(&self) {}
}
impl Decode for [u8; 32 /* bytes */] {}
impl View for [u8] {}
impl Inspect for [u8; "example".len()] {}
impl Read for [u8; { 32 }] {
    fn read(&self) {}
}
fn follow() {}
"""
    assert _symbols(_chunks(text)) == [
        ("[u8; N]", "impl"),
        ("encode", "method"),
        ("[u8; 32]", "impl"),
        ("[u8]", "impl"),
        ("read", "method"),
        ("follow", "function"),
    ]


def test_supertrait_const_expression_preserves_associated_items(parser_path):
    text = """trait ByteBuf: Buffer<{ 1 + 2 }> {
    type Item;
    const CAP: usize;
    fn read(&self) -> Self::Item;
}
fn follow() {}
"""
    assert _symbols(_chunks(text)) == [
        ("ByteBuf", "trait"),
        ("Item", "type"),
        ("CAP", "const"),
        ("read", "method"),
        ("follow", "function"),
    ]


def test_project_scan_search_and_readback(tmp_path, parser_path):
    project = tmp_path / "mixed"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: mixed\nrooms: [{name: general}]\n")
    palace = str(tmp_path / "palace")
    preamble = "//! Example of handling an error here.\n" * 244
    files = {
        "lib.rs": preamble + "\nmod error;\nmod key;\n",
        "src.rs": RUST,
        "other.py": "def entry(): pass\n",
    }
    assert _symbols(_chunks(files["lib.rs"])) == [("error", "mod"), ("key", "mod")]
    for name, text in files.items():
        (project / name).write_text(text, encoding="utf-8")
    assert {p.name for p in scan_project(str(project))} == set(files)
    assert detect_language(project / "src.rs") == "rust"

    stats = mine(str(project), palace, wing_override="mixed", skip_optimize=True)
    assert stats["files_processed"] == len(files)
    store = open_store(palace, create=False, read_only=True)
    for name, text in files.items():
        lines = text.splitlines()
        result = read_slice(store, name, 1, len(lines), wing="mixed")
        assert [(item["line"], item["text"]) for item in result["lines"]] == [
            (i, line) for i, line in enumerate(lines, 1) if line.strip()
        ]

    modules = code_search(palace, "error", language="rust", symbol_type="mod", symbol_name="error")
    assert [hit["text"] for hit in modules["results"]] == ["mod error;"]
    assert modules["results"][0]["line_range"] == {"start": 246, "end": 246}

    for symbol, kind in [
        ("entry", "function"),
        ("request", "function"),
        ("read", "method"),
        ("Config", "impl"),
        ("[u8; 16]", "impl"),
        ("MAX_SIZE", "const"),
        ("COUNT", "static"),
        ("build", "macro"),
        ("helpers", "mod"),
        ("Fetch", "trait"),
        ("Item", "type"),
    ]:
        result = code_search(
            palace,
            symbol,
            wing="mixed",
            language="Rust",
            symbol_name=symbol,
            symbol_type=kind.upper(),
        )
        assert result["results"]
        assert all(
            (hit["language"], hit["symbol_name"], hit["symbol_type"]) == ("rust", symbol, kind)
            for hit in result["results"]
        )
        if symbol == "MAX_SIZE":
            assert result["literal_evidence"] == "match_returned"
    missing = code_search(palace, "nested", language="rust", symbol_name="nested")
    assert missing["results"] == []
    assert (
        code_search(palace, "absent", symbol_name="NoSuchSymbol")["literal_evidence"]
        == "not_checked"
    )


def test_filters_and_mcp_descriptions():
    props = TOOL_SPECS["mempalace_code_search"]["input_schema"]["properties"]
    bad_language = code_search("", "query", language="not-a-language")
    bad_type = code_search("", "query", symbol_type="not-a-symbol")
    assert "error" in bad_language
    assert "error" in bad_type
    assert "literal_evidence" not in bad_language
    assert "literal_evidence" not in bad_type
    assert props["language"]["description"].endswith(", ".join(bad_language["supported_languages"]))
    assert props["symbol_type"]["description"].endswith(
        "(" + ", ".join(bad_type["valid_symbol_types"]) + ")"
    )
    assert set(bad_type["valid_symbol_types"]) == VALID_SYMBOL_TYPES


def test_incremental_refresh_only_affected_rows(tmp_path, parser_path):
    project = tmp_path / "mixed"
    project.mkdir()
    (project / "mempalace.yaml").write_text("wing: mixed\nrooms: [{name: general}]\n")
    palace = str(tmp_path / "palace")
    source = project / "lib.rs"
    source.write_text("const MAX_SIZE: usize = 4;\nfn old() {}\n")
    (project / "keep.py").write_text("def keep(): pass\n")
    (project / "imports.rs").write_text("use std::fmt;\n")

    def remine(*, failed=0, deleted=0):
        stats = mine(str(project), palace, wing_override="mixed", skip_optimize=True)
        assert stats["files_failed"] == failed
        assert stats["stale_files_removed"] == deleted
        return stats["files_processed"]

    assert remine() == 3
    assert remine() == 0
    store = open_store(palace, create=False)
    rows = store.get(include=["metadatas", "documents"], limit=100)
    assert {m["chunker_strategy"] for m in rows["metadatas"] if m["language"] == "rust"} == (
        {"treesitter_v4", "treesitter_adaptive_v3"}
        if parser_path == "treesitter"
        else {"regex_structural_v4"}
    )
    old_strategies = {
        "lib.rs": "treesitter_v3" if parser_path == "treesitter" else "regex_structural_v3",
        "imports.rs": "treesitter_adaptive_v2",
    }
    for meta in rows["metadatas"]:
        name = Path(meta["source_file"]).name
        if name in old_strategies:
            meta.update(chunker_strategy=old_strategies[name], symbol_name="stale")
    store.upsert(ids=rows["ids"], documents=rows["documents"], metadatas=rows["metadatas"])
    assert remine() == 2
    assert remine() == 0
    assert code_search(palace, "stale", symbol_name="stale")["results"] == []
    assert code_search(palace, "MAX_SIZE", symbol_type="const")["results"]
    source.write_text('fn broken() { let password = "unterminated\n')
    assert remine(failed=1) == 0
    assert code_search(palace, "old", symbol_name="old")["results"]
    source.write_text("fn replacement() {}\n")
    assert remine() == 1
    assert code_search(palace, "old", symbol_name="old")["results"] == []
    assert code_search(palace, "replacement", symbol_name="replacement")["results"]
    assert remine() == 0
    source.unlink()
    assert remine(deleted=1) == 0
    assert code_search(palace, "replacement", symbol_name="replacement")["results"] == []
    assert code_search(palace, "keep", symbol_name="keep")["results"]
    assert remine() == 0
