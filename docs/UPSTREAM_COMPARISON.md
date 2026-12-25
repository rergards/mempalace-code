# Upstream Comparison - Reviewed Snapshot

This is the source-pinned comparison between `rergards/mempalace-code` and public upstream `mempalace`. It records applicability decisions for this fork. Upstream was not executed or benchmarked.

## Snapshot

| Field | Value |
|---|---|
| Reviewed date | `2026-12-25` (UTC) |
| Canonical upstream repository | <https://github.com/MemPalace/mempalace> |
| Branch reviewed | `develop` |
| Commit reviewed | `8815db887bd3c6a078cc9bcdffacecf5f898b408` |
| Previous reviewed commit | `43122aefb8ed58e9fa4e1953e15ce70026339ec2` |
| Previous reviewed date | `2026-10-03` |
| Upstream release described by its changelog | `3.13.0` (2026-12-19), including changes folded into the release notes after preparation |
| Fork commit at review time | release preparation worktree |

## Source Links

Exact compare range: <https://github.com/MemPalace/mempalace/compare/43122aefb8ed58e9fa4e1953e15ce70026339ec2...8815db887bd3c6a078cc9bcdffacecf5f898b408>

- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/README.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/CHANGELOG.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/pyproject.toml>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.codex-plugin/plugin.json>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.claude-plugin/plugin.json>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.agents/plugins/marketplace.json>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.mcp.json>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.dsh-plugin/README.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/crates/README.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/benchmarks/PRIVATE_PALACE.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/docs/rfcs/003-agent-logstream-coordination.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/docs/rfcs/004-replicated-palace.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/docs/rfcs/005-agent-identity-routing.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/integrations/shared/coordination-protocol.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/website/guide/lightweight-mcp.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/config.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/split_mega_files.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/update_awareness.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/hub_client.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/logstream.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/__init__.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/http.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/protocol.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/runtime.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/searcher/__init__.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/searcher/ranking.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/embedding.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/qdrant.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/rust_exact.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/__init__.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/parser.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli_write_routing.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/knowledge_graph.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_light_server.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/query_parser.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/normalize.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/entity_registry.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/diary_ingest.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/daemon.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/source_identity.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/wal.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/sync.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/schemas.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/_inproc_sqlite.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_proxy.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/cmd_repair.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/palace/mined.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/docs/CLOSETS.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/convo_miner.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/palace_audit.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/chroma.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/_session.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/searcher/candidates.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/_guards.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/tools_write.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/cmd_sync.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/tools_coord.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/_hub.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/website/reference/benchmarks.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/skills/mempalace-recall/SKILL.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/tools_read.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/hallways.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/tunnels_tool.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/hooks_cli.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/rooms.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/cmd_rooms.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/palace/writes.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/embeddinggemma2.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/llm_client.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/tool_capabilities.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/paths.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/timeutil.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/fsio.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/_filters.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/stored_text.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.github/workflows/publish.yml>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/sqlite_exact.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/entity_detector.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/tools_kg.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/miner.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/repair.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/mcp/test_write_tools.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_embeddinggemma2.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_retention_env.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_embedding.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/hooks/cursor/lib/common.sh>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/hooks/antigravity/lib/common.sh>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/benchmarks/longmemeval_bench.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/i18n/en.json>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/palace/palace_lock.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/conftest.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/integrations/openclaw/SKILL.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.dsh-plugin/lib/recall.js>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.github/workflows/release-native.yml>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.github/workflows/docker-publish.yml>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/closet_llm.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/layers.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/maintenance_paths.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/_mine_exit_watchdog.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/_proc.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/_net.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/room_detector_local.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_backends.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/integrations/hermes/__init__.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/uv.lock>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.github/workflows/ci.yml>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_embedding_api.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_llm_client.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_mcp_http_transport.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/deploy/com.mempalace.server.plist>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/_source_state.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_convo_source_snapshot.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/plugins/mempalace/sidecars/palace/bridge.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/searcher/query.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_antigravity_node_hooks.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_hook_mine_shutdown.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_embeddinggemma2_chroma_warning.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/cmd_kg.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_server/tools_diary.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_sqlite_exact_drawer_lookup.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/docs/rfcs/007-source-revision-publication.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/revisions.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/retention.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_remine_preserves_prior_text.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/_blas_threads.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_repair.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/transcript_cursor.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_transcript_cursor.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_mcp_mine.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/_fragments.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/_numpy.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_fragments.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/spellcheck.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_spellcheck_extra.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/integrity_check.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/chroma_sqlite.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_integrity_check.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_miner_fts5_validation.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_closet_llm.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_diary_write_path.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/wing_split.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_hooks_cli.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_wing_split.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/mcp/test_kg.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/base.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_layers.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/secret_env.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/cmd_serve.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_secret_env.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/deploy/docker-compose.server.yml>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/daemon_forward.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_hybrid_candidate_union.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/lexical.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_lexical.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/cmd_mine.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_cli.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_embeddinggemma.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/palace/mine_lock.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_daemon_forward.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/pgvector.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/searcher/sqlite_bm25.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_sqlite_exact_backend.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_pgvector_backend.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_convo_miner_unreadable_source.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_convo_miner.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_normalize.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_knowledge_graph.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/palace_graph.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/migrate.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_wing_graph_migration.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/hooks/devin/mcp_validate.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/hooks/devin/README.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_devin_mcp_validate.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/deploy/windows/install-hub-task.ps1>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/deploy/windows/mempalace-hub-runner.ps1>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_windows_hub_task.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/chroma_disk_guard.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/sqlite_salvage.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_repair_fts_rebuild.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_hnsw_quarantine_replay.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_sqlite_salvage.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.claude-plugin/hooks/hooks.json>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_claude_plugin_hook_config.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/__init__.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_onnxruntime_telemetry.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_onnx_graph.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/hooks/cursor/install.sh>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_cursor_hooks_shell.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/query_sanitizer.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_query_sanitizer.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/mcp/test_argument_validation.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_fsio.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/docs/RELEASING.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/docs/recovery/index-metadata-recovery.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/examples/software_engineering_memory.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/website/guide/remote-server.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_migrate.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.cursor-plugin/README.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/benchmarks/locomo_bench.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/benchmarks/logstream_list_events_benchmark.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/exporter.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/project_scanner.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/benchmarks/test_list_drawers_pagination.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/mcp/test_read_tools.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_bench_llm_rerank.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_chroma_listing_snapshot.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_closets.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_convo_miner_unit.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_embedding_external_data.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_exporter.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_hnsw_metadata_guard.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_knowledge_graph_metadata.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_logstream.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_project_scanner.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_searcher.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_spellcheck.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_union_lexical_distances.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tools/pipeline/README.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tools/pipeline/review/ast_invariants.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tools/pipeline/workers/patch_compiler.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_pipeline_review_gates.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_embedding_tokenizer_compat.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mine_scope.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_repair_sidecar_lifecycle.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/.github/dependabot.yml>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/benchmarks/model_eval/metrics.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_model_eval_host_label.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_antigravity_hooks_shell.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_secret_file_coverage.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tools/pipeline/workers/train_builder.py>

- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/format_miner.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/mcp_instructions.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/scripts/write_release_checksums.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/searcher/cli_search.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/searcher/media_search.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/hooks/hooks.json>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/hooks/codex/mempal-hook.sh>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/backends/_windows_close.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/crates/mempalace-cli/src/main.rs>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_writer_lock_owner_death.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/website/guide/configuration.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/service.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/hooks/antigravity/mempal_save_hook_antigravity.sh>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/cli/cmd_tunnels.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/mempalace/palace/__init__.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/scripts/backfill_authored_at.py>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/docs/authored-at.md>
- <https://github.com/MemPalace/mempalace/blob/8815db887bd3c6a078cc9bcdffacecf5f898b408/tests/test_convo_exchange_dates.py>

## Upstream Delta Since the Previous Pin

The cumulative range contains exactly 950 commits in 210 behavior groups. The second 2026-12-25 review adds 36 commits to the first review that day. The 2026-12-25 refresh preserves all 852 commits and 181 decisions from 2026-12-20. The 2026-12-20 refresh preserves all 782 commits and 169 decisions from 2026-12-19. The 2026-12-19 refresh preserves all 710 commits and 150 decisions from 2026-12-16. The 2026-12-16 refresh retains all 699 commits and 146 decisions reviewed on 2026-12-15. The 2026-12-15 refresh preserves the 671 commits and 126 decisions reviewed on 2026-12-10. The 2026-12-10 refresh preserves all 599 commits and 93 decisions from 2026-11-25. The 2026-11-25 refresh preserves all 588 commits and 89 decisions from 2026-11-23. The 2026-11-23 refresh preserves all 518 commits and 77 decisions from 2026-11-10. The 2026-11-10 refresh preserves all 491 commits and 72 decisions from 2026-11-08. The final 2026-11-08 refresh preserves all 487 commits and 70 decisions from the earlier review that day. The 2026-11-08 refresh retains all 447 commits and 55 decisions from 2026-11-02. It retains all 438 commits and 46 decisions from the preceding 2026-10-31 review, including all 413 commits and 21 decisions from the 2026-10-30 review. That review preserved all 409 commits and 19 decisions from 2026-10-23, whose range changed 443 paths; the complete local Git range supplied that inventory because the GitHub compare API listed only its first 300 files. Each SHA is owned once below.

The preceding refresh was reviewed on 2026-10-30 UTC. The incremental range from `f41e8e75ddaadf5588d5127715fa531d79eadb45` to `84582fb055a6429261f9c779da86c0561ec80adc` contains four commits dated 2026-10-25 and changes 14 paths. Public branch-head and compare responses bind this increment to the reviewed head. Incremental compare: <https://github.com/MemPalace/mempalace/compare/f41e8e75ddaadf5588d5127715fa531d79eadb45...84582fb055a6429261f9c779da86c0561ec80adc>.

The second refresh was reviewed on 2026-10-31 UTC. The incremental range from `84582fb055a6429261f9c779da86c0561ec80adc` to `d1069b991cedc757e2c1887fd1bef041f823421a` adds 15 commits and changes 51 paths. Primary branch-head and complete compare responses bind the increment to the reviewed head. Incremental compare: <https://github.com/MemPalace/mempalace/compare/84582fb055a6429261f9c779da86c0561ec80adc...d1069b991cedc757e2c1887fd1bef041f823421a>. The release-critical publisher update is adopted through the signed v1.14.3 action pin, fixing GHSA-5xjx-3w67-w9x9. Its primary advisory is <https://github.com/pypa/gh-action-pypi-publish/security/advisories/GHSA-5xjx-3w67-w9x9>. The remaining groups record equivalent local KG lookup behavior, a deferred local Git-exclude gap, and changes to upstream-only owners.

The third refresh was reviewed on 2026-10-31 UTC. The complete incremental range from `d1069b991cedc757e2c1887fd1bef041f823421a` to `da6e21fbbebff250193812a5786180bb65cfa459` adds 10 commits and changes 26 paths (+1228/-138 lines). Primary captured compare and diff responses cover the full increment. Incremental compare: <https://github.com/MemPalace/mempalace/compare/d1069b991cedc757e2c1887fd1bef041f823421a...da6e21fbbebff250193812a5786180bb65cfa459>. The release-critical cross-HOME writer guard is adopted in the local candidate through its existing lease owner and a permanent sibling anchor, pending qualification. Upstream was not executed.

The fourth refresh was reviewed on 2026-11-02 UTC. The complete incremental range from `da6e21fbbebff250193812a5786180bb65cfa459` to `4f7745afbd9d0197c6475b4c7ac846d4932eaeda` adds nine commits and changes 23 paths. Primary credential-free branch and complete compare responses bind every SHA. Incremental compare: <https://github.com/MemPalace/mempalace/compare/da6e21fbbebff250193812a5786180bb65cfa459...4f7745afbd9d0197c6475b4c7ac846d4932eaeda>. The applicable test-isolation correction is adopted in the development candidate, with a synthetic negative control and subprocess regression. Local closed-window KG replay deduplication already covers the duplicate defect; provenance identity intentionally differs from upstream. Remaining changes belong to absent backend, hub, or integration owners, or upstream release notes. Upstream was not executed.

The fifth refresh was reviewed on 2026-11-08 UTC. The complete incremental range from `4f7745afbd9d0197c6475b4c7ac846d4932eaeda` to `15ebc1762708ee5ed1b80f7052a2216e55153d61` adds 40 commits in 15 behavior groups. Primary public compare responses cover the initial 33 commits through `785521606a98a406f77bd22754d798523efc9f6c` and all seven additional commits through the final pin. Incremental compare: <https://github.com/MemPalace/mempalace/compare/4f7745afbd9d0197c6475b4c7ac846d4932eaeda...15ebc1762708ee5ed1b80f7052a2216e55153d61>. The applicable L1 trust boundary and repeated-wildcard denial-of-service corrections are adopted in their existing local owners at source commit `480cce1612d02d8e2023aac19b3f7fffe1c8f0f6`, with independent review and affected checks. Upstream was not executed. Fallback child-import reachability remains unknown and deferred; no blanket subprocess safety claim is made.

The sixth refresh was reviewed on 2026-11-08 UTC. The complete incremental range from `15ebc1762708ee5ed1b80f7052a2216e55153d61` to `7003005d844642abdb6fef0eef3ff41a81e88f6a` adds four commits in two behavior groups and changes six paths. Primary public compare, individual commit, and pinned file responses cover the entire tail. Incremental compare: <https://github.com/MemPalace/mempalace/compare/15ebc1762708ee5ed1b80f7052a2216e55153d61...7003005d844642abdb6fef0eef3ff41a81e88f6a>. Changes are confined to upstream CI, development dependencies, and test DNS isolation. Optional CI parallelism is deferred; the DNS fixture targets absent upstream external-model test owners. This tail changes no runtime implementation or security guard. Prior safety decisions and their evidence remain unchanged. Upstream was not executed.

The seventh refresh was reviewed on 2026-11-10 UTC. The complete incremental range from `7003005d844642abdb6fef0eef3ff41a81e88f6a` to `927d467d72764ced1f2be900b95cbc7dae4b4581` adds 27 commits in five behavior groups, including 13 merge commits. Primary public compare and individual commit patches cover the entire tail in primary compare order. Incremental compare: <https://github.com/MemPalace/mempalace/compare/7003005d844642abdb6fef0eef3ff41a81e88f6a...927d467d72764ced1f2be900b95cbc7dae4b4581>. The Codex response_item format extension is deferred under the existing event_msg-only/refusal contract. A same-path unsupported replacement can remove prior source-owned conversation drawers for that source, wing and extraction mode. Manual, diary, project and KG data are outside this removal path. Raw source bytes remain unchanged; recovery of former stored content is not proven. Anthropic and HTTP changes target absent owners; the remaining changes affect upstream tests, CI and changelog only. No fork runtime or safety guard changes. Upstream was not executed. The SHA-256 inventory anchor for those 518 cumulative commits was `97642e2b11b200f4463c6cbf81b17bb49b063e97c08a17773bcf0ed2cd1fcde4`.

The eighth refresh was reviewed on 2026-11-23 UTC. The complete incremental range from `927d467d72764ced1f2be900b95cbc7dae4b4581` to `dfa318af2d41ad6c64fc3b08c28d16410c9b634b` adds 70 commits and changes 105 paths. A read-only local Git object inventory was matched against all 70 entries of the primary compare response. Topic-branch merge patches were reviewed against their first parent and reconciled with the final net delta. Earlier decisions remain byte-identical. The new range adds conversation source-state checks, prior-text journaling, KG import/concurrency corrections, server performance controls and Antigravity/lightweight-HTTP features. The fork retains its explicit replacement and refusal contracts. Snapshot atomicity, per-write prior-text history and broader SQLite operation retries remain deferred. Incremental compare is <https://github.com/MemPalace/mempalace/compare/927d467d72764ced1f2be900b95cbc7dae4b4581...dfa318af2d41ad6c64fc3b08c28d16410c9b634b>.

The tenth refresh was reviewed on 2026-12-10 UTC. The complete incremental range from `7ea916dcf6c80490aeea8f4a732bb23344c10327` to `4b446e965a3bcac02bc6416a7b437e486453f2af` adds 72 commits and changes 145 paths (+13700/-662 lines). The retained public compare response includes all 72 commit identities and patches for all 145 paths; the full aggregate diff was inspected by behavioral owner, including failure/refusal tests and integration results. Public live-head checks bind the reviewed endpoint. Incremental compare: <https://github.com/MemPalace/mempalace/compare/7ea916dcf6c80490aeea8f4a732bb23344c10327...bcfca4e6cfe6f060912d5cd87ca771d5e7babe7a>. Existing KG-invalidation outcomes, candidate preservation, unreadable-source reporting and ONNX telemetry controls are locally covered. Spellcheck registry loading, KG metadata backfill, CJK lexical matching, direct conversation-wing consistency, Aider parsing, hook import safety and bounded Windows temporary allocation remain explicitly deferred. The hook import-safety finding is release-critical and remains open; passing the comparison guard does not qualify that runtime behavior. No upstream code was executed and no runtime change is included.

The 2026-12-15 review covers the [28 additional commits](https://github.com/MemPalace/mempalace/compare/4b446e965a3bcac02bc6416a7b437e486453f2af...bcfca4e6cfe6f060912d5cd87ca771d5e7babe7a) across 38 paths. The review used the public compare result and individual patches, including both merge results. The release heading and Unreleased notes are unchanged.

The 2026-12-16 UTC review covers [11 additional commits](https://github.com/MemPalace/mempalace/compare/bcfca4e6cfe6f060912d5cd87ca771d5e7babe7a...f95a9a279fa19d0712d9e369c47e3032ae65a7d9) across 53 distinct paths. The public comparison, per-commit file lists and selected patches cover four merges and seven topic commits. Each merge owns its topic commits below. The upstream changelog did not change.

The 2026-12-19 UTC review covers [68 additional commits](https://github.com/MemPalace/mempalace/compare/f95a9a279fa19d0712d9e369c47e3032ae65a7d9...d96ee6fc4e9a101b2faa1e0e7df55a31574a55f4), including 33 merges. The comparison follows ancestry, so it includes the earlier release merge brought in by the main-to-develop sync. The prior inventory anchor was `5a94412f80932d4c09ea75d42890d6af59f22ca07b144e219d5721035fbe4dcd`. Each of the 18 new groups below owns its listed commits once.

A second review on 2026-12-19 covers [four more commits](https://github.com/MemPalace/mempalace/compare/d96ee6fc4e9a101b2faa1e0e7df55a31574a55f4...a8053412d0095dc7cc97d3cbdd75dc4f1f76d2be) in one group, including two merges. It preserves all 168 decisions and the 778 commits bound by the prior anchor `d32cc5321bb8b026a4e59df6dabac34ad6bfacaeca50828152621eecef7858e3`.

The 2026-12-20 review covers [70 additional commits](https://github.com/MemPalace/mempalace/compare/a8053412d0095dc7cc97d3cbdd75dc4f1f76d2be...cf4cbcad042e71bc20333d6afe71ee164ae92ef6), including 42 merges. Each of the 12 first-parent merges owns the changes it introduced. The prior inventory anchor was `20b1f7e83529b5cc9e21a41491ab695b48f69dfe765da01701eb3e549ac3a4f8`.

The 2026-12-25 review covers [62 additional commits](https://github.com/MemPalace/mempalace/compare/cf4cbcad042e71bc20333d6afe71ee164ae92ef6...8246b2eaad376a312a203ff258a6e0c8bbf8b94d), including 35 merges. Each of the 18 first-parent merges groups the commits it introduced. The prior inventory anchor was `3cd127d2f93bc541e97a0445d2cc1c79ede66ed2a060d54bdcd1a9b3a3e9b6ae`.

A second review on 2026-12-25 covers [36 additional commits](https://github.com/MemPalace/mempalace/compare/8246b2eaad376a312a203ff258a6e0c8bbf8b94d...8815db887bd3c6a078cc9bcdffacecf5f898b408), including 14 merges. Each of the 11 first-parent merges groups the commits it introduced. The prior inventory anchor was `bb60c0083e69123d6c39a70ed2986eb9ab4717b218ae2ad8901860df8c437c80`.

| Delta decision | Commits | Stance | Release-critical | Review group |
|---|---|---|---|---|
| `embedding-and-native-media` | 8 | `deferred` | no | `59546275` |
| `integration-history` | 175 | `irrelevant` | no | `35dc6215` |
| `retrieval-and-time` | 27 | `deferred` | no | `6256ff37` |
| `source-mining-and-replacement` | 22 | `deferred` | no | `b10d49d7` |
| `alternative-backend-storage` | 21 | `irrelevant` | no | `8062d827` |
| `mcp-protocol-and-server` | 23 | `deferred` | no | `fb315bc3` |
| `configuration-and-state-publication` | 23 | `deferred` | no | `076f7054` |
| `release-documentation-and-ci` | 33 | `irrelevant` | no | `47d5d245` |
| `optional-upstream-maintenance` | 23 | `deferred` | no | `325aae03` |
| `network-and-process-routing` | 10 | `irrelevant` | no | `1392e181` |
| `agent-hooks` | 11 | `irrelevant` | no | `ec7264aa` |
| `entity-name-preservation` | 2 | `adopted` | yes | `e704a212` |
| `conversation-fidelity` | 10 | `deferred` | no | `44e62e1f` |
| `external-model-consent` | 5 | `irrelevant` | no | `50c1f959` |
| `graph-path-and-import-policy` | 3 | `deferred` | no | `bf750e94` |
| `shared-mcp-argument-guards` | 3 | `equivalent-local` | no | `59df4934` |
| `atomic-source-replacement` | 4 | `equivalent-local` | no | `3c3b0b0d` |
| `source-decoding-policy` | 3 | `deferred` | no | `52077e9c` |
| `verbatim-spellcheck-policy` | 3 | `equivalent-local` | no | `ce04e03a` |
| `windows-http-port-exclusivity` | 2 | `irrelevant` | no | `b2781d45` |
| `hallway-sqlite-store` | 2 | `irrelevant` | no | `84582fb0` |
| `upstream-20261031-publisher-trust-store-refresh` | 1 | `adopted` | yes | `476eb444` |
| `upstream-20261031-alternative-backend-metadata-streaming` | 1 | `irrelevant` | no | `6de95b04` |
| `upstream-20261031-uncapped-stored-kg-lookups` | 1 | `equivalent-local` | no | `d15d0580` |
| `upstream-20261031-http-call-timing` | 1 | `irrelevant` | no | `911b1fe5` |
| `upstream-20261031-daemon-standard-output` | 1 | `irrelevant` | no | `07804291` |
| `upstream-20261031-chroma-searchable-coverage` | 1 | `irrelevant` | no | `647674ea` |
| `upstream-20261031-embeddinggemma2-scipy-test` | 1 | `irrelevant` | no | `f1ee8823` |
| `upstream-20261031-daemon-module-retention-regression` | 1 | `irrelevant` | no | `9f94639a` |
| `upstream-20261031-case-variant-wing-rename-regression` | 1 | `irrelevant` | no | `3c184ada` |
| `upstream-20261031-repository-local-excludes` | 1 | `deferred` | no | `466968ce` |
| `upstream-20261031-language-aware-entity-filters` | 1 | `irrelevant` | no | `65fb76e9` |
| `upstream-20261031-codex-rollout-cwd-routing` | 1 | `irrelevant` | no | `f4764f68` |
| `upstream-20261031-conversation-authored-instant` | 1 | `irrelevant` | no | `a844900f` |
| `upstream-20261031-registered-cjk-entity-boundaries` | 1 | `irrelevant` | no | `5a249612` |
| `upstream-20261031-effective-embedding-device-reporting` | 1 | `irrelevant` | no | `d1069b99` |
| `upstream-20261031-per-call-peer-writer-lease` | 1 | `equivalent-local` | no | `38063ee0` |
| `upstream-20261031-embedder-heap-release` | 1 | `irrelevant` | no | `0b3d5177` |
| `upstream-20261031-pathname2url-surrogate-test` | 1 | `irrelevant` | no | `a36e15ef` |
| `upstream-20261031-hook-shell-path-parsers` | 1 | `irrelevant` | no | `ff4961dd` |
| `upstream-20261031-hook-worktree-wing-collapse` | 1 | `irrelevant` | no | `abe196f9` |
| `upstream-20261031-longmemeval-corpus-ndcg` | 1 | `irrelevant` | no | `b0c6cdf5` |
| `upstream-20261031-english-code-entity-stopwords` | 1 | `irrelevant` | no | `34b742f3` |
| `upstream-20261031-checkpoint-request-lock` | 1 | `irrelevant` | no | `c291f6c9` |
| `upstream-20261031-http-listen-backlog` | 1 | `irrelevant` | no | `7597c4cf` |
| `upstream-20261031-cross-home-writer-exclusion` | 1 | `adopted` | yes | `da6e21fb` |
| `upstream-20261102-linux-ofd-constant` | 1 | `irrelevant` | no | `5d6e4475` |
| `upstream-20261102-test-ambient-environment` | 1 | `adopted` | yes | `9006f9d0` |
| `upstream-20261102-chroma-live-quarantine` | 1 | `irrelevant` | no | `4d706a99` |
| `upstream-20261102-sqlite-hook-writer-context` | 1 | `irrelevant` | no | `4324f8b0` |
| `upstream-20261102-live-hub-sync` | 1 | `irrelevant` | no | `53c46288` |
| `upstream-20261102-closed-kg-replay` | 1 | `equivalent-local` | no | `663d8a12` |
| `upstream-20261102-openclaw-instructions` | 1 | `irrelevant` | no | `606a1d4b` |
| `upstream-20261102-dsh-agent-created` | 1 | `irrelevant` | no | `540a14e7` |
| `upstream-20261102-changelog-consolidation` | 1 | `irrelevant` | no | `4f7745af` |
| `upstream-20261108-pql-parser` | 2 | `irrelevant` | no | `6450bc0c` |
| `upstream-20261108-native-release-actions` | 6 | `irrelevant` | no | `a4bbadf4` |
| `upstream-20261108-hook-checkpoint` | 4 | `irrelevant` | no | `15d9c28f` |
| `upstream-20261108-reasoning-model-clients` | 2 | `irrelevant` | no | `cd385723` |
| `upstream-20261108-tier-one-mixed` | 1 | `deferred` | no | `2da78c88` |
| `upstream-20261108-hook-mine-shutdown` | 3 | `irrelevant` | no | `f36b1b69` |
| `upstream-20261108-yaml-taxonomy` | 5 | `deferred` | no | `0bf5bc20` |
| `upstream-20261108-chroma-quarantine` | 3 | `irrelevant` | no | `0208c81d` |
| `upstream-20261108-security-audit` | 2 | `adopted` | yes | `951b14bf` |
| `upstream-20261108-test-pipe` | 1 | `irrelevant` | no | `37b2d300` |
| `upstream-20261108-stored-memory-trust` | 1 | `adopted` | yes | `3a097079` |
| `upstream-20261108-security-followup` | 1 | `equivalent-local` | no | `1dc2ce4a` |
| `upstream-20261108-upstream-lock-advisories` | 2 | `irrelevant` | no | `c2382a05` |
| `upstream-20261108-hub-diary-additional` | 4 | `irrelevant` | no | `e0f82d96` |
| `upstream-20261108-chroma-fts-repair-additional` | 3 | `irrelevant` | no | `4689d26d` |
| `upstream-20261108-ci-parallelism` | 2 | `deferred` | no | `7fce397f` |
| `upstream-20261108-test-dns-isolation` | 2 | `irrelevant` | no | `7003005d` |
| `upstream-20261110-codex-response-item-fallback` | 6 | `deferred` | no | `d7fa5364` |
| `upstream-20261110-anthropic-request-budget` | 3 | `irrelevant` | no | `c30d6ac3` |
| `upstream-20261110-http-bind-without-reverse-dns` | 4 | `irrelevant` | no | `066ea1dc` |
| `upstream-20261110-test-and-ci-synchronization` | 10 | `irrelevant` | no | `927d467d` |
| `upstream-20261110-changelog-release-notes` | 4 | `irrelevant` | no | `fa0a0add` |
| `upstream-20261123-lease-regression` | 4 | `equivalent-local` | no | `988bb9a4` |
| `upstream-20261123-launchagent-template` | 4 | `irrelevant` | no | `f4b7fdea` |
| `upstream-20261123-conversation-source-snapshots` | 17 | `deferred` | no | `dfa318af` |
| `upstream-20261123-antigravity-sidecar` | 10 | `irrelevant` | no | `28ea6b09` |
| `upstream-20261123-upstream-test-isolation` | 6 | `irrelevant` | no | `358e25cd` |
| `upstream-20261123-release-regression-import-identity` | 2 | `equivalent-local` | no | `c5eaf272` |
| `upstream-20261123-sqlite-exact-lookup` | 4 | `irrelevant` | no | `81b8153e` |
| `upstream-20261123-ci-action-updates` | 4 | `irrelevant` | no | `8eb77266` |
| `upstream-20261123-remine-prior-text-journal` | 8 | `deferred` | no | `24d3d904` |
| `upstream-20261123-server-blas-and-lazy-imports` | 8 | `deferred` | no | `94e87147` |
| `upstream-20261123-lightweight-http` | 2 | `irrelevant` | no | `2b4aa7e2` |
| `upstream-20261123-kg-process-retries` | 1 | `deferred` | no | `b2ef8fed` |
| `upstream-20261125-rebuild-sidecars` | 3 | `equivalent-local` | no | `0e1a73e3` |
| `upstream-20261125-stop-hook-cursor` | 4 | `irrelevant` | no | `ca80b35c` |
| `upstream-20261125-mine-file-refusal` | 2 | `equivalent-local` | no | `6145418d` |
| `upstream-20261125-llm-json-mode-refusal` | 2 | `irrelevant` | no | `7ea916dc` |
| `upstream-20261210-startup-bytecode` | 3 | `irrelevant` | no | `87ae5024` |
| `upstream-20261210-spellcheck-registry` | 3 | `deferred` | no | `7946e283` |
| `upstream-20261210-chroma-reserved-metadata` | 2 | `irrelevant` | no | `b87ecaa2` |
| `upstream-20261210-chroma-scoped-integrity` | 9 | `irrelevant` | no | `d9581c45` |
| `upstream-20261210-closet-completion-and-llm` | 3 | `irrelevant` | no | `c66bf199` |
| `upstream-20261210-checkpoint-idempotency` | 1 | `irrelevant` | no | `b2f5321c` |
| `upstream-20261210-hook-worktree-attribution` | 2 | `irrelevant` | no | `d29629a0` |
| `upstream-20261210-kg-invalidate-outcome` | 2 | `equivalent-local` | no | `c49d3ea7` |
| `upstream-20261210-chroma-wake-reader` | 1 | `irrelevant` | no | `381c01d7` |
| `upstream-20261210-server-secret-files` | 1 | `irrelevant` | no | `53bd2b3e` |
| `upstream-20261210-integration-merges` | 2 | `irrelevant` | no | `4b446e96` |
| `upstream-20261210-candidate-identity` | 1 | `equivalent-local` | no | `83cb12ac` |
| `upstream-20261210-cjk-lexical-tokens` | 1 | `deferred` | no | `6d5b9d1f` |
| `upstream-20261210-mine-file-refusal` | 1 | `equivalent-local` | no | `898e7332` |
| `upstream-20261210-gemma-and-cuda-runtime` | 3 | `irrelevant` | no | `5e48deee` |
| `upstream-20261210-hub-routing-and-http` | 5 | `irrelevant` | no | `ca943cf5` |
| `upstream-20261210-alternative-backend-performance` | 3 | `irrelevant` | no | `b7f78f8d` |
| `upstream-20261210-rebuild-peer-config` | 1 | `irrelevant` | no | `306c7ebe` |
| `upstream-20261210-unreadable-conversations` | 1 | `equivalent-local` | no | `b8974838` |
| `upstream-20261210-explicit-conversation-wing` | 1 | `deferred` | no | `41b46962` |
| `upstream-20261210-aider-markdown` | 1 | `deferred` | no | `b2cd8c59` |
| `upstream-20261210-kg-duplicate-backfill` | 1 | `deferred` | no | `48a69ccc` |
| `upstream-20261210-wing-graph-migration` | 1 | `irrelevant` | no | `f32f778d` |
| `upstream-20261210-devin-validation-hook` | 1 | `irrelevant` | no | `977ff12d` |
| `upstream-20261210-windows-hub-task` | 3 | `irrelevant` | no | `f7f28547` |
| `upstream-20261210-chroma-repair-and-growth` | 6 | `irrelevant` | no | `91093eb5` |
| `upstream-20261210-windows-client-hooks` | 2 | `irrelevant` | no | `bb5c9d65` |
| `upstream-20261210-onnx-telemetry` | 1 | `equivalent-local` | no | `ef181901` |
| `upstream-20261210-hook-python-import-safety` | 1 | `deferred` | yes | `5eb0ea95` |
| `upstream-20261210-literal-query-routing` | 2 | `irrelevant` | no | `1c549ea6` |
| `upstream-20261210-bounded-windows-temp-allocation` | 1 | `deferred` | no | `b1b28277` |
| `upstream-20261210-upstream-docs-release-train` | 5 | `irrelevant` | no | `2f22a042` |
| `upstream-20261210-migration-cli-status` | 1 | `irrelevant` | no | `28895392` |
| `upstream-20261215-spellcheck-punctuation` | 1 | `deferred` | no | `71838241` |
| `upstream-20261215-conversation-rooms` | 3 | `deferred` | no | `4e82b1ef` |
| `upstream-20261215-markdown-export` | 1 | `irrelevant` | no | `63b4053e` |
| `upstream-20261215-invalidation-bounds` | 1 | `equivalent-local` | no | `3a6f93ff` |
| `upstream-20261215-empty-search-test` | 1 | `irrelevant` | no | `6f851d7f` |
| `upstream-20261215-cursor-and-checkpoints` | 3 | `irrelevant` | no | `4cf9a205` |
| `upstream-20261215-hook-null-input` | 1 | `deferred` | no | `cd91fc3a` |
| `upstream-20261215-merges` | 2 | `irrelevant` | no | `41f7f068` |
| `upstream-20261215-chroma-metadata` | 3 | `irrelevant` | no | `3af31a23` |
| `upstream-20261215-benchmark-truncation` | 1 | `deferred` | no | `e3b10bf0` |
| `upstream-20261215-graph-provenance` | 1 | `equivalent-local` | no | `a3cf8f6a` |
| `upstream-20261215-git-output-decoding` | 1 | `deferred` | no | `edbca203` |
| `upstream-20261215-logstream-pages` | 1 | `irrelevant` | no | `ad3b032a` |
| `upstream-20261215-drawer-pages` | 2 | `irrelevant` | no | `db8f2a3b` |
| `upstream-20261215-http-discovery` | 1 | `irrelevant` | no | `acd03463` |
| `upstream-20261215-bm25-union` | 1 | `irrelevant` | no | `1f664f79` |
| `upstream-20261215-external-onnx-data` | 1 | `irrelevant` | no | `b4df194d` |
| `upstream-20261215-tunnel-endpoints` | 1 | `irrelevant` | no | `4937f754` |
| `upstream-20261215-diary-state` | 1 | `irrelevant` | no | `57e3c31e` |
| `upstream-20261215-batch-consistency` | 1 | `irrelevant` | no | `350f9329` |
| `upstream-20261216-integration-train` | 5 | `irrelevant` | no | `71c38f95` |
| `upstream-20261216-tokenizers-cap` | 2 | `equivalent-local` | no | `31785ea7` |
| `upstream-20261216-tokenizers-adapter` | 2 | `deferred` | no | `9db10ca8` |
| `upstream-20261216-l1-read-budget` | 2 | `irrelevant` | no | `f95a9a27` |
| `upstream-20261219-main-sync` | 4 | `irrelevant` | no | `eec32551` |
| `upstream-20261219-hub-and-daemon` | 9 | `irrelevant` | no | `f85278ac` |
| `upstream-20261219-chroma-open` | 3 | `irrelevant` | no | `ad43de98` |
| `upstream-20261219-hook-writer-wait` | 3 | `equivalent-local` | no | `c89e8566` |
| `upstream-20261219-repair-reader` | 2 | `irrelevant` | no | `e35dc916` |
| `upstream-20261219-telemetry-scope` | 2 | `equivalent-local` | no | `fcd9a5ca` |
| `upstream-20261219-transcript-append` | 1 | `deferred` | no | `9dcdf307` |
| `upstream-20261219-build-workflows` | 2 | `irrelevant` | no | `2ceb26f5` |
| `upstream-20261219-dependency-tracking` | 2 | `deferred` | no | `bcdafccd` |
| `upstream-20261219-mcp-hints` | 2 | `deferred` | no | `368cc26d` |
| `upstream-20261219-windows-hooks` | 3 | `irrelevant` | no | `6cc095e3` |
| `upstream-20261219-example-privacy` | 10 | `irrelevant` | no | `28966d8b` |
| `upstream-20261219-http-refusals` | 4 | `irrelevant` | no | `69e337e6` |
| `upstream-20261219-l1-retry` | 4 | `irrelevant` | no | `316eb5f5` |
| `upstream-20261219-credential-files` | 5 | `irrelevant` | no | `58165853` |
| `upstream-20261219-release-metadata` | 7 | `irrelevant` | no | `4cd4004c` |
| `upstream-20261219-pipeline-credit` | 3 | `irrelevant` | no | `a843bedb` |
| `upstream-20261219-migration-cleanup` | 2 | `irrelevant` | no | `d96ee6fc` |
| `upstream-20261219-coordination-skill` | 4 | `irrelevant` | no | `a8053412` |
| `upstream-20261220-lock-retry` | 3 | `irrelevant` | no | `5cc81b94` |
| `upstream-20261220-upstream-lockfile` | 7 | `irrelevant` | no | `2559176c` |
| `upstream-20261220-python-environments` | 7 | `deferred` | no | `f73cdade` |
| `upstream-20261220-initialize-guidance` | 7 | `deferred` | no | `c1cce371` |
| `upstream-20261220-qdrant-prefetch` | 6 | `irrelevant` | no | `243b8b2d` |
| `upstream-20261220-shared-identity` | 5 | `irrelevant` | no | `7ffd5e0a` |
| `upstream-20261220-native-checksums` | 6 | `irrelevant` | no | `c91afbf1` |
| `upstream-20261220-distance-cutoff` | 8 | `deferred` | no | `55cb037e` |
| `upstream-20261220-rank-fusion` | 6 | `deferred` | no | `2c3d84e4` |
| `upstream-20261220-hallway-cap` | 7 | `irrelevant` | no | `d4408d3a` |
| `upstream-20261220-offline-download` | 6 | `irrelevant` | no | `94083d6e` |
| `upstream-20261220-release-notes` | 2 | `irrelevant` | no | `cf4cbcad` |
| `upstream-20261225-graph-selection` | 2 | `irrelevant` | no | `16fb4676` |
| `upstream-20261225-transcript-stamps` | 2 | `deferred` | no | `b19e0bf7` |
| `upstream-20261225-legacy-repair` | 2 | `irrelevant` | no | `fedf4d75` |
| `upstream-20261225-replay-evidence` | 2 | `irrelevant` | no | `c9deb78d` |
| `upstream-20261225-lexical-stream` | 2 | `deferred` | no | `49ef6827` |
| `upstream-20261225-response-items` | 3 | `irrelevant` | no | `fcad759c` |
| `upstream-20261225-codex-hook-layout` | 4 | `irrelevant` | no | `4fbd9ed2` |
| `upstream-20261225-tunnel-storage` | 2 | `irrelevant` | no | `2c65c3e9` |
| `upstream-20261225-collection-identity` | 2 | `irrelevant` | no | `e4f8db7b` |
| `upstream-20261225-windows-close` | 3 | `irrelevant` | no | `298ab392` |
| `upstream-20261225-native-paths` | 6 | `irrelevant` | no | `1186c69c` |
| `upstream-20261225-detached-venv` | 4 | `irrelevant` | no | `88244d8c` |
| `upstream-20261225-vector-eviction` | 5 | `irrelevant` | no | `9d76d936` |
| `upstream-20261225-hallway-records` | 7 | `irrelevant` | no | `f02bf499` |
| `upstream-20261225-lock-succession` | 3 | `deferred` | no | `cd28dc52` |
| `upstream-20261225-sqlite-scale` | 3 | `irrelevant` | no | `11fd4601` |
| `upstream-20261225-daemon-outcome` | 3 | `irrelevant` | no | `9ee90973` |
| `upstream-20261225-editor-routing` | 7 | `irrelevant` | no | `8246b2ea` |
| `upstream-20261225-maintenance-notes` | 5 | `irrelevant` | no | `49f4e00f` |
| `upstream-20261225-refused-keyword` | 2 | `irrelevant` | no | `996f0bae` |
| `upstream-20261225-backfill-wing` | 2 | `deferred` | no | `d75b926a` |
| `upstream-20261225-cursor-interpreter` | 3 | `irrelevant` | no | `f8046f19` |
| `upstream-20261225-tunnel-records` | 3 | `irrelevant` | no | `8cf788f5` |
| `upstream-20261225-moved-collisions` | 4 | `deferred` | no | `a375a5f4` |
| `upstream-20261225-replay-ended` | 2 | `irrelevant` | no | `ce33524b` |
| `upstream-20261225-aider-markers` | 3 | `deferred` | no | `b0249adf` |
| `upstream-20261225-short-prompt-text` | 3 | `deferred` | no | `ae485c0c` |
| `upstream-20261225-exchange-times` | 4 | `deferred` | no | `ee9c165b` |
| `upstream-20261225-changelog-coverage` | 5 | `irrelevant` | no | `8815db88` |

Current inventory anchor: `4a3b85ba750b23400bce2a027f1313ee6f0e2bcee1d4af27d802dffb62ae97f7` (`sha256`, 950 commits).

Review groups:

- `59546275`: `70bba021`, `55ed1df4`, `1f0803a3`, `50907320`, `ed0080c8`, `1df2027e`, `857fbec4`
- `35dc6215`: `0b36d963`, `775cb669`, `9404981a`, `a0452516`, `7a69f2e8`, `74125442`, `602d796c`, `d9bf01e2`, `196f91e0`, `9b0cebf6`, `2776769e`, `7d439152`, `34b18a29`, `89067bfb`, `71b6c04c`, `aca9e13a`, `e3f1a596`, `535a97d3`, `3851d5aa`, `77520405`, `953dd327`, `f43e7bdb`, `2f4fc20e`, `f50be7bb`, `0bbd89e2`, `a618e6b6`, `a2c3df8f`, `a963b881`, `6fceaafe`, `3ce7486d`, `e8419fce`, `0d8b27de`, `f90760aa`, `7e0b26c1`, `aae7cbec`, `ae9a3a13`, `8155a90d`, `40c41a0c`, `6765742a`, `f9a09dab`, `9b0c7551`, `abb64424`, `adc09a23`, `0a9848a1`, `88eb6fd1`, `cab1d653`, `a75d5692`, `6710f273`, `37292840`, `d85066ba`, `261ae4d0`, `7fba7b9b`, `119ae8d5`, `66892d4c`, `555f10c0`, `b2225b90`, `103f0bea`, `8dfad107`, `c369cd61`, `22a5e2a7`, `b310d8e2`, `03cf4614`, `b43c8283`, `2e26458d`, `f45bef02`, `d50c8003`, `1ed85405`, `fe665495`, `ca7b370f`, `90c96f34`, `d3cf274b`, `272da43f`, `5cf2541a`, `40ed88cd`, `21c91645`, `2ddf01fb`, `0c4286ad`, `75b58c10`, `8dfd9f90`, `11117244`, `4703014f`, `bde4921b`, `f7cacaaa`, `7169b53c`, `b4efd9a3`, `75faf6b3`, `2d51b394`, `0e045b98`, `3b280ef0`, `b1e074ba`, `d9a370a7`, `ebde50d7`, `20996c01`, `da4fa3f8`, `7634934e`, `a673f716`, `a467a2d3`, `97b316ce`, `7ca764a1`, `fc863986`, `a44c6f2b`, `91f346c6`, `9a9d6e76`, `368326a2`, `7318fe13`, `995ab04d`, `700b95dc`, `9507de1d`, `08dda841`, `dd40b58e`, `cc93971d`, `e3c127a7`, `1a36a52a`, `45a7bd79`, `d53c84b7`, `bf26afe2`, `3da74e0f`, `4c14b162`, `17c0a1bd`, `49098f2b`, `4d5ea224`, `f31285a7`, `b2c44895`, `7f09b037`, `bd4fb7fd`, `0f531e0c`, `8784f817`, `2c103667`, `0c435e49`, `308152e1`, `9b7805c5`, `e8e9e720`, `1a4282b1`, `4b417743`, `11071994`, `d7fffb56`, `724b886b`, `db04a695`, `af791502`, `d523a3f5`, `c04ab950`, `36ee91e5`, `791943af`, `60a4f45a`, `5a97a666`, `e46130bc`, `391e8f91`, `9f91851c`, `166e55a9`, `a166d93a`, `bcb2edb3`, `417bb982`, `b81abe6f`, `ec98e19e`, `bc7557e7`, `36dbfae9`, `c21d34b9`, `a8a17238`, `a4ba4e43`, `ee728957`, `74df9fab`, `8970bfe6`, `b5a13ce6`, `3fe52ef1`, `3ec047e8`, `03a0918d`, `ee37474d`, `3b6061fd`, `38f7c78f`, `49baf516`, `2a96e4e0`, `4e7eab04`, `f884dd4c`, `f41e8e75`
- `6256ff37`: `0a41b363`, `3de80464`, `6e0acfd1`, `8024b45c`, `432fa4fa`, `e1c7b488`, `18e6a3fb`, `3d2523e2`, `59388b8e`, `e07e13fd`, `d2c0d389`, `7bfdeea2`, `f92a4e24`, `f888f321`, `b5319d1b`, `947474c8`, `0740543d`, `96169415`, `f34bf1d5`, `d094a5a4`, `a6b97bd5`, `072a332a`, `25f6f373`, `8693e7ce`, `85498c06`, `d2476723`
- `b10d49d7`: `3762dc16`, `d439d1e6`, `22e3627d`, `b2471587`, `c3fec40e`, `9e013e9e`, `155b4475`, `662adc0c`, `03557f56`, `82338ca6`, `e97b81e2`, `1747e5ca`, `1a2b44a3`, `686454f6`, `a778964f`, `dcfc3e14`, `579abf8a`, `1627bfeb`, `2098beeb`, `e622f564`, `779992a9`
- `8062d827`: `fd0133a0`, `f0a23f02`, `7da9bd19`, `45074ca6`, `722e8fac`, `119505da`, `4d6f151c`, `edf80ffc`, `5483c5a8`, `ea996233`, `74092c94`, `d7e67e4a`, `e03a200f`, `dcfdb9d9`, `cfa57ea5`, `d65f64ce`, `1be5ceea`, `616e7c38`, `1febb8d2`, `1f768ccf`
- `fb315bc3`: `d4038612`, `f3dfae89`, `55fe447b`, `7bad1ecd`, `45bff470`, `d42074c2`, `cca1f4ab`, `eccbb6a5`, `b29529c2`, `1683156f`, `f5915003`, `5d531fe7`, `3428b87f`, `d6e1a682`, `2e70bdc8`, `6d275357`, `4dd9b35c`, `7558d80c`, `80d3eb6f`, `43bffd71`, `2a11534e`, `484d8091`
- `076f7054`: `1aa276a6`, `4f15d56b`, `72531d86`, `1ac3a4c8`, `cd92dd8a`, `0647c99e`, `70c22b49`, `23a56ae6`, `4ca0a6a4`, `9ef21c5d`, `ef94cd14`, `931c80da`, `28f12c54`, `83da7333`, `48838f9f`, `4af367cc`, `b708fe47`, `a1e7a4fe`, `4a932d21`, `293b81c0`, `37d04d37`, `28ed775e`
- `47d5d245`: `643134bc`, `927ad73c`, `1a60c408`, `71394308`, `5a22d238`, `f9b19f97`, `aa319ef1`, `e7ff3fa0`, `9da2aa32`, `9199b73f`, `719d678e`, `7e645f0f`, `c63ba1c5`, `654a083d`, `ee8313db`, `ef4a22df`, `f90cc8b2`, `37b07e8b`, `534dd99b`, `f74451af`, `0f0a50a8`, `950581fe`, `1cd72d26`, `fc58e301`, `b5b40229`, `6a7b0062`, `951b2314`, `e35a584e`, `17d352ae`, `b7d76122`, `8f48f2e1`, `98ac69ac`
- `325aae03`: `20d396c8`, `a8881614`, `d5f00dc9`, `569beda6`, `9bbcebcc`, `6981b124`, `21e5fdf4`, `0c18e0e5`, `d5a01317`, `f83eb0e1`, `4a80e318`, `1156ab03`, `bb1f2a1f`, `fe8900df`, `eeb92059`, `9368be02`, `fa8efbad`, `9f77b877`, `759e876b`, `8dd706ab`, `93aac28c`, `0d706124`
- `1392e181`: `6bc21b3e`, `5528b8ac`, `501e8d71`, `3d91f06a`, `909549e1`, `490c446f`, `0741fd5a`, `ee41fd81`, `07f928eb`
- `ec7264aa`: `6e2a0fda`, `b4bf16ba`, `47b25712`, `45349c1e`, `8b0070cd`, `2cd12648`, `6b828093`, `c3376ea6`, `4d8707ef`, `4d6cb17e`
- `e704a212`: `0c70e213`
- `44e62e1f`: `ad4b40f6`, `b9460dc4`, `071d1807`, `a66d5cd8`, `1798e405`, `bb85f72e`, `30046f94`, `1a1733d2`, `79022e32`
- `50c1f959`: `64b8a2b2`, `a92e4da5`, `a84a9c72`, `3137000c`
- `bf750e94`: `df06dc86`, `e55c7e44`
- `59df4934`: `d0405ddd`, `9958c87b`
- `3c3b0b0d`: `4da9ee7d`, `8fc9ab2e`, `383d0e88`
- `52077e9c`: `43d42bbd`, `ab5021f0`
- `ce04e03a`: `a8229654`, `8ed0d9c4`
- `b2781d45`: `9a377de8`
- `84582fb0`: `5ffa138a`
- `476eb444`
- `6de95b04`
- `d15d0580`
- `911b1fe5`
- `07804291`
- `647674ea`
- `f1ee8823`
- `9f94639a`
- `3c184ada`
- `466968ce`
- `65fb76e9`
- `f4764f68`
- `a844900f`
- `5a249612`
- `d1069b99`
- `38063ee0`
- `0b3d5177`
- `a36e15ef`
- `ff4961dd`
- `abe196f9`
- `b0c6cdf5`
- `34b742f3`
- `c291f6c9`
- `7597c4cf`
- `da6e21fb`
- `5d6e4475`
- `9006f9d0`
- `4d706a99`
- `4324f8b0`
- `53c46288`
- `663d8a12`
- `606a1d4b`
- `540a14e7`
- `4f7745af`
- `6450bc0c`: `85b4b119`
- `a4bbadf4`: `15fabf40`, `c395c2c9`, `8f54c975`, `140dab21`, `0b9376d9`
- `15d9c28f`: `7a30716d`, `45c4fcb4`, `27c22d85`
- `cd385723`: `e6440560`
- `2da78c88`
- `f36b1b69`: `be634bc7`, `45522cde`
- `0bf5bc20`: `d00b94fb`, `f8e35362`, `52a69b4f`, `fa6ae179`
- `0208c81d`: `e1ae7036`, `9060624b`
- `951b14bf`: `01b06355`
- `37b2d300`
- `3a097079`
- `1dc2ce4a`
- `c2382a05`: `78552160`
- `e0f82d96`: `b6c029a9`, `a2b19e81`, `15ebc176`
- `4689d26d`: `34aceeba`, `4796687c`
- `7fce397f`: `2804d85e`
- `7003005d`: `b5bfa9a7`
- `d7fa5364`: `deac3076`, `fa9d1ce1`, `89d87d85`, `cbba486d`, `55972811`
- `c30d6ac3`: `2da2f82c`, `38ddf76c`
- `066ea1dc`: `41a874de`, `14c0d409`, `85fa3d54`
- `927d467d`: `4e950dfd`, `c83f683a`, `d1456b9a`, `944989e4`, `fca68e1c`, `29b63b0f`, `c1e2cb98`, `54dc8bf5`, `d439a195`
- `fa0a0add`: `fa17a9dc`, `d5a59d25`, `76046382`
- `988bb9a4`: `65e731ba`, `b11fe977`, `e7395191`
- `f4b7fdea`: `b41392fa`, `38e131c1`, `3fe146f2`
- `dfa318af`: `e3aad66e`, `5ef9053c`, `2d3c35ba`, `62910f80`, `75ec3c8e`, `423e053b`, `c984df24`, `c9a9e594`, `f0ea3e93`, `6ed35564`, `abc10812`, `3f0bc5f2`, `8a1e558a`, `d79c73bb`, `8b2deb04`, `daef4782`
- `28ea6b09`: `56778911`, `e4cc93ff`, `2c2d9f62`, `ebacc018`, `3aa55394`, `ae6cbb3e`, `a7602235`, `33b1455b`, `05e15eba`
- `358e25cd`: `dd827a88`, `076f987f`, `5f304f37`, `f974e1b9`, `f379ed49`
- `c5eaf272`: `87460ec7`
- `81b8153e`: `9e3c41e0`, `0ed1be82`, `d4a0bf80`
- `8eb77266`: `02aa910a`, `8941c6cb`, `16d13e4a`
- `24d3d904`: `c56b5a49`, `1c65c691`, `4d108b52`, `9fc486dc`, `2745bc79`, `700717ce`, `8dc627de`
- `94e87147`: `a0a9c976`, `e225cb67`, `990e0aee`, `fec575bb`, `c201f709`, `b8e2a81f`, `51717e00`
- `2b4aa7e2`: `98514587`
- `b2ef8fed`
- `0e1a73e3`: `252ba8e0`, `71401b9d`
- `ca80b35c`: `2812973f`, `35668852`, `e08f6100`
- `6145418d`: `ce1e2db1`
- `7ea916dc`: `18774cba`
- `87ae5024`: `8c70e952`, `ef9a38bb`
- `7946e283`: `9a8d7b4c`, `81b88ff1`
- `b87ecaa2`: `aae4d8aa`
- `d9581c45`: `554382a6`, `6628d5ea`, `242a9cb4`, `00dee45e`, `daf42a29`, `43954067`, `0378ee26`, `ea9853ad`
- `c66bf199`: `ab9252a3`, `69322f54`
- `b2f5321c`
- `d29629a0`: `aa18fd94`
- `c49d3ea7`: `b603385e`
- `381c01d7`
- `53bd2b3e`
- `4b446e96`: `acc9e7a4`
- `83cb12ac`
- `6d5b9d1f`
- `898e7332`
- `5e48deee`: `23649140`, `614a74c9`
- `ca943cf5`: `22b17ea0`, `c7b26553`, `26ef3758`, `ec66cc2c`
- `b7f78f8d`: `11ebe17a`, `ef7e77ad`
- `306c7ebe`
- `b8974838`
- `41b46962`
- `b2cd8c59`
- `48a69ccc`
- `f32f778d`
- `977ff12d`
- `f7f28547`: `b55134ee`, `85468f64`
- `91093eb5`: `760245bf`, `cfb15690`, `9e8517b7`, `7410cc05`, `23fcdc80`
- `bb5c9d65`: `02e2a789`
- `ef181901`
- `5eb0ea95`
- `1c549ea6`: `eb36043a`
- `b1b28277`
- `2f22a042`: `8888a8fe`, `096b1d34`, `318b1987`, `86abf299`
- `28895392`
- `71838241`
- `4e82b1ef`: `0994de37`, `9beef20b`
- `63b4053e`
- `3a6f93ff`
- `6f851d7f`
- `4cf9a205`: `56b58fc4`, `195d5716`
- `cd91fc3a`
- `41f7f068`: `bcfca4e6`
- `3af31a23`: `14b777c2`, `68413bbb`
- `e3b10bf0`
- `a3cf8f6a`
- `edbca203`
- `ad3b032a`
- `db8f2a3b`: `bc9f2c4f`
- `acd03463`
- `1f664f79`
- `b4df194d`
- `4937f754`
- `57e3c31e`
- `350f9329`
- `71c38f95`: `23d3bb9c`, `897db2a3`, `66b97072`, `b835ba21`
- `31785ea7`: `445a2730`
- `9db10ca8`: `28b1c4b3`
- `f95a9a27`: `58624867`
- `eec32551`: `4df7b830`, `7ae08a02`, `f6cc7a95`
- `f85278ac`: `d39010f0`, `bb3a6684`, `b80a1d54`, `30f2ebd1`, `e366778c`, `07be6b47`, `c7fc915c`, `87e1d981`
- `ad43de98`: `4f8b5458`, `4a7c34b3`
- `c89e8566`: `e5687ce0`, `a18a4537`
- `e35dc916`: `78a8f715`
- `fcd9a5ca`: `4fb8fc55`
- `9dcdf307`
- `2ceb26f5`: `c78358a1`
- `bcdafccd`: `69fcc816`
- `368cc26d`: `66af1e19`
- `6cc095e3`: `ebb0361e`, `77e02253`
- `28966d8b`: `4a22500c`, `1679bc4a`, `9b7087c5`, `8b30a61e`, `bd8a4969`, `2d9f126e`, `7c2c0288`, `56d4b5a4`, `4c10980d`
- `69e337e6`: `3ccbca64`, `2d8a1e56`, `6aa093e7`
- `316eb5f5`: `be83ee13`, `72eda026`, `f574e376`
- `58165853`: `ade522a8`, `4c71a3fe`, `be9488b2`, `e434a32f`
- `4cd4004c`: `51a7468d`, `b1b4eac0`, `276a4198`, `6b3e7c41`, `a8e996f3`, `6144109f`
- `a843bedb`: `28a06bed`, `9ff71941`
- `d96ee6fc`: `a9e9bbe4`
- `a8053412`: `ecb6bce1`, `5b60e949`, `456dab49`
- `5cc81b94`: `11be0689`, `4ba71844`
- `2559176c`: `0f014090`, `184f861c`, `c7a49b6e`, `0bd52817`, `0833fc44`, `83d31910`
- `f73cdade`: `a3e5dc12`, `6369a53f`, `246de588`, `824454f6`, `0abb84c3`, `e38fe58a`
- `c1cce371`: `870d58fd`, `13bca4f4`, `22c4f01f`, `29b367cb`, `2894a24b`, `b64363d3`
- `243b8b2d`: `f7227dc3`, `65f5340b`, `efa15618`, `c209f904`, `28d38e95`
- `7ffd5e0a`: `65a95029`, `9072d020`, `52c924d1`, `f993854b`
- `c91afbf1`: `07187f13`, `8b1b6d2a`, `aabc1a43`, `78416f2b`, `cb00da1d`
- `55cb037e`: `914a8f2d`, `57bbb7c5`, `5073119b`, `c68ff826`, `21239c8f`, `c4ad00c0`, `999b3e6a`
- `2c3d84e4`: `f21fac51`, `d2b1d14d`, `66b45020`, `5a6c9362`, `47176834`
- `d4408d3a`: `a38bdf96`, `c013c871`, `c6c10b53`, `6c10f5ed`, `aaff1acc`, `0dc6859a`
- `94083d6e`: `17a91e1b`, `5c55244d`, `5802015f`, `5272fc88`, `0d15f8b5`
- `cf4cbcad`: `107bd207`
- `16fb4676`: `63d6dcef`
- `b19e0bf7`: `0c30b131`
- `fedf4d75`: `f85f7774`
- `c9deb78d`: `c47fdcd7`
- `49ef6827`: `f8b5e2c5`
- `fcad759c`: `8e7f6ead`, `dfaf60d1`
- `4fbd9ed2`: `d86170f9`, `08423d9a`, `740741f8`
- `2c65c3e9`: `24f886cd`
- `e4f8db7b`: `b1c77ebb`
- `298ab392`: `676f6035`, `cae090cb`
- `1186c69c`: `8c09dbfd`, `18a28611`, `0e609498`, `f0bccd38`, `d715ecc5`
- `88244d8c`: `766efafe`, `14354cad`, `87ce0fb1`
- `9d76d936`: `bb055b96`, `a0b0ea22`, `e28f6965`, `f5dc0ff7`
- `f02bf499`: `3b54a2a7`, `78899572`, `4e67729e`, `2ed691bc`, `a16b8728`, `aeed0e8b`
- `cd28dc52`: `46443713`, `72e09c1b`
- `11fd4601`: `d6d5f6b9`, `576b60a9`
- `9ee90973`: `deea6573`, `c2440077`
- `8246b2ea`: `543b91c8`, `8a52af4f`, `5a6466cc`, `5f42ebf8`, `fddc7b21`, `9704bd14`
- `49f4e00f`: `53d00c06`, `e997e120`, `8d82d86e`, `6864b640`
- `996f0bae`: `df8b0333`
- `d75b926a`: `b0d59a61`
- `f8046f19`: `8bbfc911`, `87f6a8c9`
- `8cf788f5`: `366bad06`, `4557f478`
- `a375a5f4`: `a643fed0`, `523e0375`, `de99e13f`
- `ce33524b`: `8aa22768`
- `b0249adf`: `e4bd6428`, `29c611f3`
- `ae485c0c`: `d313f89a`, `7a69545f`
- `ee9c165b`: `30934b58`, `0459698d`, `cb61d6c5`
- `8815db88`: `da76c532`, `e49dd146`, `cd58c430`, `30f73600`

### Applicability

- `embedding-and-native-media`: DirectML serialization, EmbeddingGemma2/media and model-wrapper changes belong to upstream embedding owners. The fork keeps canonical CPU MiniLM/FastEmbed provenance and model/dimension checks; no model, media interface, accelerator or benchmark claim changes. Any model change retains the independent code/text gates.
- `integration-history`: Merge history integrates the behavior groups below. Remerge resolutions in palace writes, normalization, search, backend helpers and filesystem helpers were inspected with Git; they are assessed at the final frozen source rather than treated as independent features. No merge or history contract is imported.
- `retrieval-and-time`: The fork has normalized LanceDB vectors and its own deterministic code ranking. Upstream multi-backend cosine scales, closet boosts, BM25 union/ties and timezone/date-window contracts are not the same interface. No ranking migration, benchmark equivalence or new time-filter capability is claimed.
- `source-mining-and-replacement`: Upstream source formats, registry rows, quick-check shortcuts, general-mode rewrites and media/daemon forwarding differ from fork scanner and generated-copy policy. Exact source replacement is assessed separately; no broad parser or ingest-version migration is imported.
- `alternative-backend-storage`: Chroma/raw-SQLite, sqlite_exact, Rust, remote backend filters/vector validation and backend-specific stored-text escaping have no corresponding current storage backend in this LanceDB-only package. The fork does not gain those dependencies or backend contracts.
- `mcp-protocol-and-server`: Upstream capability refactoring, HTTP locks/tokens, light PQL facade, revision logs and tunnel bookkeeping are separate owners and interfaces. The fork retains its typed stdio registry and no update_drawer/revision-log or HTTP service. Shared argument-validation safety is assessed in its own group; no blanket protocol equivalence is claimed.
- `configuration-and-state-publication`: The fork has its own configuration, atomic publication and lock owners. Upstream shared fsio, Windows retry, alternate YAML naming, environment parser and path consolidation are not copied wholesale. Existing invalid-registry and backup/restore refusal evidence remains scoped to its actual owners, without claiming equivalent behavior for every upstream state file.
- `release-documentation-and-ci`: The projects have independent release versions, Python ranges, lint rules, Docker/native artifacts and CI. Upstream3.12.0 requires Python3.10; this fork retains its reviewed3.11-3.14 matrix. Upstream export/removed onboarding information updates the comparison only and does not change fork commands.
- `optional-upstream-maintenance`: Upstream closets, AAAK collections, wing aliases/splitting, format miners, persistent tunnels and short-drawer dedup retirement are not imported. Fork cleanup keeps its manual/unique data protections and receipt-bound migration. New upstream maintenance semantics do not authorize deletion or reorganization here.
- `network-and-process-routing`: The fork exposes stdio MCP and local watcher ownership, without upstream hub, daemon forwarding, HTTP proxy or mesh. Upstream token/proxy/browser and process-routing changes have no such reachable surface in this release.
- `agent-hooks`: Upstream hook interpreter routing, asynchronous checkpointing and Hermes diary ownership are outside the fork default code-question workflow. This review neither enables conversation persistence nor changes global client instructions or hook installation.
- `entity-name-preservation`: The fork reproduced silent entity-name collisions at its legacy normalized IDs. Its existing KG owner now refuses distinct names before writes, import, invalidation and name-scoped reads, with transaction and snapshot guards. Existing IDs and schema stay unchanged. Upstream punctuation-preserving new IDs and property-merge semantics are not imported; the pre-existing add_entity property-replacement contract remains separate.
- `conversation-fidelity`: The fork uses per-source content hashes, explicit decoding refusal and its own transcript rendering/chunking contracts. Upstream branch selection, transform stamps, multipart rendering and cross-file conversation migration are not asserted as identical. No conversation corpus was inspected or re-mined for this review.
- `external-model-consent`: The fork has no upstream LLM client, closet generator or OpenAI-compatible embedding endpoint. Upstream now defaults its LLM client to local Ollama and requires consent for external endpoints; API credentials are not intrinsic to local reranking. No external-model feature is added.
- `graph-path-and-import-policy`: The fork already resolves its palace-owned SQLite KG through open_palace_kg and a guarded legacy-adoption owner. Upstream graph-selection and import-conflict policy are different durable contracts; automatic graph switching, merging and a new import command are not added. The confirmed name collision in the local adoption path is fixed in the separate preservation group.
- `shared-mcp-argument-guards`: The fork already validates required strings, booleans, enums, ranges, text bounds, unknown arguments and sanitized handler failures in its dispatcher. Its existing real stdio regressions exercise refusal and continued service. No upstream coercion or network-token contract is copied.
- `atomic-source-replacement`: The fork add_drawers_batch delegates changed-source replacement to one LanceDB composite merge. Failure leaves old source rows and manual rows outside the replacement scope. Existing source-failure and storage merge regressions are the evidence; upstream closet/AAAK cleanup contracts are absent.
- `source-decoding-policy`: Upstream now carries stray bytes and records transforms through its own wire/storage paths. The fork refuses undecodable sources instead of filing replacement characters. A reversible stored-text representation would change its durable contract and requires separate acceptance; no such migration is introduced.
- `verbatim-spellcheck-policy`: The fork already passes spellcheck=False for supported conversation mining and preserves code identifiers. Upstream opt-in spell correction and transform stamps are not enabled; the existing local predicates establish the refusal to silently spell-correct.

The adopted preservation guard refuses ambiguity; it does not assign new upstream-style IDs or repair facts that an older version already merged. Such data stays preserved for operator investigation. The complete inventory is in the manifest. A stance describes only the stated behavior, not every implementation detail in a merge commit.

- `windows-http-port-exclusivity`: `irrelevant`. Upstream reserves its Windows HTTP hub port with SO_EXCLUSIVEADDRUSE to prevent another server from receiving hub connections and Authorization headers. The fork exposes stdio MCP through its existing launcher and dispatcher and has no HTTP hub or listening socket on this path. No HTTP transport or socket state owner is introduced.
- `hallway-sqlite-store`: `irrelevant`. Upstream imports persistent hallway JSON into SQLite on first write, retains the imported source, pages reads and updates only the mined wing. Mixed upstream versions can still write retired JSON. This fork has no persistent hallway sidecar or hallway migration route; its graph owner derives room relationships from LanceDB metadata. Persistent hallway storage and its lifecycle remain outside this release.

- `upstream-20261031-per-call-peer-writer-lease`: `equivalent-local`. The fork already takes and releases its palace write lease around each writing tool call through mempalace_code/mcp/runtime.py. Read calls do not retain a process-lifetime writer lease. Source inspection establishes per-call ownership. The named regression verifies release after a lease-body error; it does not exercise MCP transport.
- `upstream-20261031-embedder-heap-release`: `irrelevant`. Upstream releases its embedder arena and allocator heap after mining. The fork uses a different FastEmbed/ONNX embedding owner and cache lifecycle. This source change does not establish a corresponding fork regression or a measured RAM improvement; no memory-release or benchmark claim is made.
- `upstream-20261031-pathname2url-surrogate-test`: `irrelevant`. Upstream corrects a test-only Python-version boundary for pathname2url surrogate handling. The fork does not use this upstream test or its embedding path conversion owner; no runtime change is adopted.
- `upstream-20261031-hook-shell-path-parsers`: `irrelevant`. Upstream preserves filesystem path characters in Cursor and Antigravity shell stdin parsers. Those hook parsers are absent from the fork. Existing fork hook ownership remains unchanged.
- `upstream-20261031-hook-worktree-wing-collapse`: `irrelevant`. Upstream collapses its project-local .worktrees directories into a project wing in its hook CLI. The fork uses a different hook/mining owner and does not import this wing identity rule.
- `upstream-20261031-longmemeval-corpus-ndcg`: `irrelevant`. Upstream normalizes LongMemEval NDCG against the full corpus. The fork legacy LongMemEval harness requires an isolated ChromaDB environment and has no qualified text baseline. The default model is unchanged; this review neither qualifies that harness nor relaxes the independent code and text gates.
- `upstream-20261031-english-code-entity-stopwords`: `irrelevant`. Upstream adds generic code terms to its English entity stopwords. The fork uses different parser/symbol and knowledge-graph extraction owners and does not import the upstream language stopword pipeline.
- `upstream-20261031-checkpoint-request-lock`: `irrelevant`. Upstream releases its global REQUEST_LOCK around checkpoint embedding phases. The fork has no corresponding checkpoint REQUEST_LOCK owner. This absence establishes inapplicability, without claiming equivalent checkpoint lock behavior.
- `upstream-20261031-http-listen-backlog`: `irrelevant`. Upstream increases its HTTP MCP server listen backlog. The fork exposes credential-free stdio MCP and has no corresponding HTTP listener or socket backlog.
- `upstream-20261031-cross-home-writer-exclusion`: `adopted`. The local candidate adopts cross-HOME writer exclusion through the existing palace_write_lease owner with a permanent canonical-palace sibling anchor, while retaining the legacy HOME lease. The parent must exist and be usable; unsafe or unavailable anchors fail closed, without a HOME-only fallback. Existing safe regular single-link same-UID anchors are opened without content writes, truncation or removal, including read-only and nonempty anchors. Older different-HOME clients need an upgrade to participate. This is a local release candidate pending qualification, not a released behavior claim.

- `5d6e4475`
- `9006f9d0`
- `4d706a99`
- `4324f8b0`
- `53c46288`
- `663d8a12`
- `606a1d4b`
- `540a14e7`
- `4f7745af`

- `upstream-20261108-pql-parser`: `irrelevant`. Fork has no upstream PQL parser; search accepts literal text through local search owner.
- `upstream-20261108-native-release-actions`: `irrelevant`. Updates upstream-only release-native and Docker workflow action pins; this fork has separate release owners.
- `upstream-20261108-hook-checkpoint`: `irrelevant`. Upstream save-hook queued checkpoint behavior; fork has no equivalent save-hook queue.
- `upstream-20261108-reasoning-model-clients`: `irrelevant`. Reasoning-model request parameters and token budget apply to absent external LLM client/closet pipeline.
- `upstream-20261108-tier-one-mixed`: `deferred`. The fork already reads identity as UTF-8; BOM-specific handling remains a minor deferred difference. Legacy maintenance artifact families, Chroma rebuild clients and logstream replica preservation target absent owners. Upstream MCP canonical wing slugs differ from the local taxonomy identity contract, so no normalization migration is adopted.
- `upstream-20261108-hook-mine-shutdown`: `irrelevant`. Upstream hook PID cleanup/interpreter exit watchdog; fork watcher has independent lifetime, not upstream hook supervisor.
- `upstream-20261108-yaml-taxonomy`: `deferred`. Upstream YAML canonical slugs differ from fork validation and taxonomy identities. Fork config/mining owners must retain documented names; no normalization migration is authorized.
- `upstream-20261108-chroma-quarantine`: `irrelevant`. Chroma HNSW metadata quarantine owner is retired from fork.
- `upstream-20261108-security-audit`: `adopted`. The applicable repeated-** denial-of-service correction is adopted in the existing GitignoreMatcher._match_from_root owner with iterative rolling-state matching, bounded work and no recursive depth. Local source commit 480cce1612d02d8e2023aac19b3f7fffe1c8f0f6 passed independent review; 11 focused gitignore checks passed, including 3,885 old-semantics comparisons and deep inputs. The old matcher fails the deterministic bound at 521 comparisons versus 520. Init YAML/entities writers already refuse symlinks and preserve regular destination mode; this fork does not append project .gitignore. Credentialed HTTP clients, Qdrant, remote logstream/SSE, Antigravity and Chroma lock-holder owners are absent. Fallback Python module launch commands remain unchanged: attacker-controlled working-directory reachability is unknown and deferred for a bounded follow-up. No blanket child-import safety is claimed; that uncertainty does not establish a current candidate acceptance violation.
- `upstream-20261108-test-pipe`: `irrelevant`. Test-only stdin closure for upstream Chroma lock holder absent here.
- `upstream-20261108-stored-memory-trust`: `adopted`. The applicable wake-up trust boundary is adopted in mempalace_code/layers.py at local source commit 480cce1612d02d8e2023aac19b3f7fffe1c8f0f6, independently reviewed. L1 stored reference text is fenced deterministically, hostile display labels are bounded to one line and stored drawers stay unchanged. The existing output budget is preserved. All 36 focused layer checks passed, including actual wake-up CLI behavior. Hermes integration is absent; no external client or model is introduced.
- `upstream-20261108-security-followup`: `equivalent-local`. The existing room_detector_local.validate_regular_destination/write_regular_destination owner uses lstat, temporary publication and the existing file mode. This covers the regular-file mode regression while preserving symlink refusal. Antigravity helper imports and replicated logstream HLC validation target absent owners; no new hook or coordination route is added.
- `upstream-20261108-upstream-lock-advisories`: `irrelevant`. Only the upstream uv.lock resolver output changes. This fork has independent dependency floors and its own release resolver audit; upstream locked versions neither change nor qualify the fork dependency set.
- `upstream-20261108-hub-diary-additional`: `irrelevant`. Live HTTP hub save-hook forwarding is absent from local CLI/stdin MCP fork.
- `upstream-20261108-chroma-fts-repair-additional`: `irrelevant`. FTS5 Chroma rebuild integrity gates target retired backend, not LanceDB storage.

- `upstream-20261108-ci-parallelism`: `deferred`. Optional upstream CI performance change. The fork has independent release-required jobs and runner qualification; no current release acceptance requires parallel tests or cancellation changes.
- `upstream-20261108-test-dns-isolation`: `irrelevant`. The fixture patches upstream llm_client._resolves_private and OpenAICompatEmbeddingFunction tests. The fork has neither owner and keeps local FastEmbed/ONNX embeddings. This tail changes no runtime implementation or security guard.

## 2026-11-23 Applicability Review

- `upstream-20261123-lease-regression` uses `equivalent-local`. The fork uses a per-call palace writer lease in mempalace_code/mcp/runtime.py and has no HTTP transport. The existing operation-lock regression proves lease release after a body error. These upstream tests add coverage of their HTTP owner without changing the fork lease contract.

- `upstream-20261123-launchagent-template` uses `irrelevant`. The template launches the upstream hub/server. Fork watcher schedules are owned by mempalace_code/watcher.py and the installed launchd lifecycle owner. The upstream daemon template is outside that interface.

- `upstream-20261123-conversation-source-snapshots` uses `deferred`. The fork already computes BLAKE2b over raw source bytes and scopes stored state by wing, ingest_mode and extract_mode in mempalace_code/convo_miner.py. This detects same-size edits with restored mtime on the next scan. It reads bytes for hashing and normalization separately and does not provide the new upstream before/after-fstat snapshot guarantee. Growing-source races and a configurable transcript byte cap remain residual gaps. Existing full replacement and read-error preservation behavior stays explicit. Topic-branch merges bring previously reviewed develop changes into this branch; the final owner patches and recorded first-parent patch inventory were reviewed. This decision does not claim equivalent snapshot preservation or journal recovery.

- `upstream-20261123-antigravity-sidecar` uses `irrelevant`. The fork ships a portable CLI/stdio agent plugin and has no Antigravity sidecar, upstream hub proxy, Chroma SQLite recency path or web UI. The associated Chroma fallback ordering fixes target those absent owners.

- `upstream-20261123-upstream-test-isolation` uses `irrelevant`. These changes affect upstream tests for absent Antigravity hooks, Chroma warning filtering and the upstream mine watchdog. Fork pytest environment isolation and current tests remain independently owned. No runtime change is inferred from these fixtures.

- `upstream-20261123-release-regression-import-identity` uses `equivalent-local`. Fork KG imports use _merge_import in mempalace_code/knowledge_graph.py with a transaction and preflight collision checks. Existing regressions require collision refusals to preserve every row and to be atomic within new batches. This preserves identity by refusal while upstream reports and skips unresolved imports. Chroma escaped-document storage and upstream HTTP embedding lease hooks have no fork counterparts.

- `upstream-20261123-sqlite-exact-lookup` uses `irrelevant`. The current fork storage backend is LanceDB. The upstream SQLite-exact backend and its parent/drawer schema are absent, so query-plan changes do not apply.

- `upstream-20261123-ci-action-updates` uses `irrelevant`. The fork has no Docker publish workflow. Its existing setup-python pin is already v7.1.0, covered by the completed dependency-fix CI. Upstream workflow ownership and release-native jobs remain independent.

- `upstream-20261123-remine-prior-text-journal` uses `deferred`. Fork conversation replacement deliberately upserts changed drawers and removes stale source-owned IDs. It preserves manual/project/diary rows through wing and ingest-mode filtering but has no drawer_revisions.jsonl owner or recovery contract for overwritten text. The existing backup owner is separate from per-write journaling. RFC 007 introduces a durable journal and deletion lifecycle; adopting that state owner requires its own scoped design and migration acceptance. Prior-text recovery after replacement remains unproven in this release. Only synthetic fixtures were inspected.

- `upstream-20261123-server-blas-and-lazy-imports` uses `deferred`. The final upstream patch removes import-time environment mutation and caps threads in its server/proxy/sidecar entry points. The fork has its own FastEmbed/ONNX runtime, official-SDK stdio launcher and no lightweight HTTP server. Its measured inference batch-memory fix is retained. No measured fork thread-contention acceptance gap justifies new environment mutation or an embedder-cache lifecycle. The mock get_collection compatibility fix targets the absent upstream searcher package.

- `upstream-20261123-lightweight-http` uses `irrelevant`. The fork exposes named stdio tool profiles through the official MCP SDK. It has no upstream hub HTTP transport or PQL facade. Adding a transport and authentication surface is outside this release comparison.

- `upstream-20261123-kg-process-retries` uses `deferred`. The fork opens operation-local SQLite connections, uses BEGIN IMMEDIATE for writes and imports, and retries bounded WAL initialization. Existing concurrent collision and fresh-database tests cover that local owner. Upstream adds operation-wide retry decorators and cached connection lifecycle management. Those broader retry semantics are not claimed by the fork and are deferred pending a reproduced gap through its operation-local path.

## 2026-11-25 Applicability Review

The complete incremental range adds 11 commits and changes 10 paths. Primary compare and individual commit patches cover the complete range. Incremental compare: <https://github.com/MemPalace/mempalace/compare/dfa318af2d41ad6c64fc3b08c28d16410c9b634b...7ea916dcf6c80490aeea8f4a732bb23344c10327>. Existing decisions remain unchanged.

- `upstream-20261125-rebuild-sidecars` uses `equivalent-local`. Fork full repair replaces only lance/ through _save_and_swap in mempalace_code/cli_commands/maintenance.py. Every other existing palace entry remains in place and is also copied to the recovery backup. Existing KG/state-sidecar preservation and repeated-backup regressions cover that owner. The fork refuses missing and retired Chroma palaces, so the upstream fresh Chroma-destination creation route is absent. This decision concerns sidecar preservation; it does not claim the upstream rebuild algorithm or add a revision-journal workflow.

- `upstream-20261125-stop-hook-cursor` uses `irrelevant`. The fork has no mempalace.hooks_cli or transcript_cursor owner and does not consume the upstream Stop-hook transcript counter. Its optional conversation-save hooks are a separate interface. This upstream-only cursor optimization does not change supported fork mining or stdio behavior, and no conversation persistence or hook workflow is added.

- `upstream-20261125-mine-file-refusal` uses `equivalent-local`. The fork tool_mine accepts a directory argument and returns success=false with Path is not a directory before starting the miner when a regular file is supplied. The existing file-path refusal regression exercises this typed MCP owner. Upstream mode selection and single-file convos routing are separate interfaces and are not copied.

- `upstream-20261125-llm-json-mode-refusal` uses `irrelevant`. The fork has no upstream LLM client, external classification endpoint or response_format request path. Default embeddings remain local FastEmbed/ONNX; optional custom embedding models do not implement this LLM classification client. No provider request, fallback route or external-model capability is introduced.

- `upstream-20261210-startup-bytecode` uses `irrelevant`. Cache compiled fragment code and defer network/numpy imports during startup. The fork has no upstream exec-fragment loader or backend numpy shim. The merge brings develop into that topic; its effective loader and import changes do not alter the fork official-SDK launcher. No startup benchmark or equivalent performance claim is made.

- `upstream-20261210-spellcheck-registry` uses `deferred`. Read known names from the registry people and projects maps rather than a nonexistent entities map. Applicable optional API defect: mempalace_code/spellcheck.py::_load_known_names still reads _data[entities], while EntityRegistry stores people and projects. Canonical names and aliases are consequently absent from its protection set. Recommend a scoped field-traversal correction with synthetic registry tests; mining keeps spellcheck disabled by default. No spelling or source-content change is made in this refresh.

- `upstream-20261210-chroma-reserved-metadata` uses `irrelevant`. Keep Chroma reserved metadata out of its lexical results. This is a Chroma metadata projection fix, not a change to the fork LanceDB row schema. Current packages retire the Chroma runtime; no corresponding backend adapter is shipped.

- `upstream-20261210-chroma-scoped-integrity` uses `irrelevant`. Run scoped/full Chroma SQLite integrity checks in a child, bind clean-check cache and crash evidence, distinguish unverifiable checks, and close Windows handles before healing or rename. The changed btree/FTS checks, written-ID journal, cache invalidation, child-parent lifetime and Windows handle release all depend on Chroma SQLite tables and its repair owner. The fork uses LanceDB and refuses legacy Chroma operations. Unknown is correctly separated from corruption upstream; that does not establish a missing fork Chroma gate. Topic merges and symlink-state regressions are included.

- `upstream-20261210-closet-completion-and-llm` uses `irrelevant`. Complete source state only after closet rebuilding, count tokens for every LLM attempt, and stop retrying truncated closet responses. The fork has no upstream closet index or LLM closet generator. Its deterministic drawers and source replacement owner do not write closet completion markers. LLM retry and token-accounting changes are outside its supported runtime.

- `upstream-20261210-checkpoint-idempotency` uses `irrelevant`. Use a deterministic idempotency key for daemon-queued diary checkpoints. The daemon mcp_tool/checkpoint queue and its replay key do not exist in the fork. Local diary writes have a different direct owner; adopting the queue or its durable identity would require a separate contract.

- `upstream-20261210-hook-worktree-attribution` uses `irrelevant`. Resolve linked Git worktrees through bounded pointer reads and recognize .worktrees in upstream wing splitting. The fork does not ship the upstream transcript-cwd attribution hooks_cli or wing_split implementation. Its project mining resolves configured project identity through mining/projects.py; optional save scripts use an explicitly configured source. This is not a mandate to enable or repair conversation persistence.

- `upstream-20261210-kg-invalidate-outcome` uses `equivalent-local`. Report a no-match KG invalidation as unsuccessful in MCP and Hermes instead of claiming an ended fact. The fork KG invalidate returns a structured report; MCP reports success=false and no_current_fact when nothing changed, and preserves the recorded end for an already-ended fact. The named regressions cover both refusals. Hermes itself is absent, so no Hermes interoperability is claimed. Local predicates: `tests/test_uat_kg.py::TestInvalidateReport::test_missing_fact_is_not_reported_as_success`, `tests/test_uat_kg.py::TestInvalidateReport::test_already_ended_fact_reports_the_stored_end`.

- `upstream-20261210-chroma-wake-reader` uses `irrelevant`. Read recent wake-up metadata without opening Chroma and fetch only selected document text. The recent_reader protocol and read-only Chroma SQL selection target an absent backend. Fork wake-up uses its LanceDB storage/layers owner; no equivalent Chroma initialization or memory saving is claimed.

- `upstream-20261210-server-secret-files` uses `irrelevant`. Support mutually exclusive secret-file/environment forms for HTTP bearer and Qdrant keys, with refusal on unreadable or empty files; update deployment templates. HTTP serving, Qdrant credentials and their Compose/systemd templates are absent from the fork runtime. Public source examples were read only; no credentials, user configuration, service or container were accessed or executed.

- `upstream-20261210-integration-merges` uses `irrelevant`. Merge the daemon-single-writer topic and the final develop release train. These integration commits join topic histories whose effective changes are classified in the adjacent groups. The complete 145-path net diff includes the daemon forwarding and release-train results; no separate fork runtime change is justified by a merge title. Every merge SHA remains owned exactly once.

- `upstream-20261210-candidate-identity` uses `equivalent-local`. Deduplicate hybrid union candidates by logical drawer and chunk identity rather than source filename. The fork does not implement the upstream BM25 union. Its searcher keeps storage candidate IDs and its local hybrid_rerank preserves every candidate, including distinct drawers sharing a source. The existing regression asserts candidate preservation. This is scoped semantic equivalence, not adoption of upstream union retrieval. Local predicates: `tests/test_search_reranker.py::TestHybridRerank::test_all_candidates_preserved`.

- `upstream-20261210-cjk-lexical-tokens` uses `deferred`. Split Chinese/Japanese runs into overlapping bigrams for lexical matching, retaining longer runs for SQLite FTS fallback. Potential quality improvement: fork search_reranker._tokenize splits on non-ASCII characters and supplies no CJK lexical evidence. There is no supported multilingual model/configuration claim. Evaluate a bounded tokenizer change against the existing code/text retrieval contracts before adoption; this refresh changes neither tokens nor model gates.

- `upstream-20261210-mine-file-refusal` uses `equivalent-local`. Explain the directory-only mining refusal when a file is supplied, while retaining single-file conversation routing. The fork already refuses a file supplied to directory-only MCP mine before mining, and its CLI convos mode has an explicit single-transcript route. The exact upstream CLI wording is not copied. These regressions bind the two local supported behaviors. Local predicates: `tests/test_mcp_server.py::TestToolMine::test_path_is_file_not_directory`, `tests/test_cli.py::TestMineConvosSingleFile::test_convos_mode_mines_a_single_transcript_file`.

- `upstream-20261210-gemma-and-cuda-runtime` uses `irrelevant`. Disable EmbeddingGemma CPU arenas, preload CUDA DLLs on Windows, and pin the supported Gemma model revision. These changes select upstream Gemma/GPU execution and its model files. The fork retains provenance-pinned CPU FastEmbed MiniLM; arbitrary SentenceTransformer models remain an explicit extra. No Gemma/GPU support or model change is introduced, and no model benchmark gate is waived.

- `upstream-20261210-hub-routing-and-http` uses `irrelevant`. Refuse unhealthy/auth-rejected hub search, yield only to readers during CPU work, forward lease-blocked writes to the verified daemon, return HTTP 405 Allow: POST, and refresh proxy idle activity. The fork has no HTTP hub, daemon forwarding queue, proxy keepalive watchdog or reader-yield dispatch. Upstream verifies lock PID, registered palace and health before forwarding; unaccepted work refuses, accepted timeout reports an unknown outcome with job ID rather than retrying locally. These boundaries are useful in that architecture but do not justify adding a live mutation route to this fork.

- `upstream-20261210-alternative-backend-performance` uses `irrelevant`. Stream sqlite_exact vectors into a preallocated matrix, avoid retrying pgvector query cancellation, and score small Chroma lexical collections directly. All three changes are inside backend owners the current LanceDB-only fork does not distribute. Matrix growth for concurrent additions and the pgvector SQLSTATE distinction do not map to the local LanceDB API. No performance equivalence is asserted.

- `upstream-20261210-rebuild-peer-config` uses `irrelevant`. Preserve peers.json during upstream palace rebuilding. The upstream mesh peers configuration is not a fork state owner. Existing local repair preserves its own documented sidecars; copying a nonexistent peers.json contract would add unsupported mesh state.

- `upstream-20261210-unreadable-conversations` uses `equivalent-local`. Report source-open failures and leave unreadable conversations eligible for retry instead of counting them as already filed. Fork convo_miner catches read_regular_bytes and normalize read failures, reports files_failed, and leaves existing source drawers/state intact for retry. Its scanner checks regular paths rather than opening each file; a permission failure therefore reaches the reported read path. The local full-normalization-failure regression proves preservation, not upstream scanner internals. Local predicates: `tests/test_convo_miner.py::test_full_normalization_failure_preserves_existing_source`.

- `upstream-20261210-explicit-conversation-wing` uses `deferred`. Canonicalize and validate an explicitly provided conversation wing in the upstream resolver. Fork CLI rejects unsafe explicit wing values before opening storage, but convo_miner itself keeps an explicit wing verbatim. Upstream slug identities differ from the fork configured taxonomy; earlier deferred normalization decisions still apply. Assess entry-point consistency while preserving existing identities, rather than silently adopting an upstream slug migration.

- `upstream-20261210-aider-markdown` uses `deferred`. Recognize the exact .aider.chat.history.md filename and group consecutive prompt lines before transcript conversion. The fork has no dedicated Aider markdown parser. This is an optional format extension, not a defect in a promised supported format. Adopt only through scoped synthetic format fixtures and verbatim-content acceptance; no user conversations were inspected.

- `upstream-20261210-kg-duplicate-backfill` uses `deferred`. Backfill NULL provenance/start fields on an identical active KG fact and accept a stronger confidence without replacing settled values. Applicable metadata improvement: fork KnowledgeGraph._find_or_insert returns the existing ID before applying later valid_from, source_file, source_closet or confidence evidence. Recommend scoped NULL-only backfill and confidence tests while preserving the fork closed-window replay identity and transaction contracts. Upstream-only source_drawer_id/adapter_name fields are not proposed as a new local schema.

- `upstream-20261210-wing-graph-migration` uses `irrelevant`. Rekey saved hallway and tunnel node IDs using a pending wing map and preserve learned graph dynamics across migration. Fork palace_graph derives room/wing edges from current storage metadata and has no upstream saved hallway/tunnel JSON dynamics or pending-node map. Its wing_migration owner handles fork rows and KG through a separate receipt contract; copying upstream persisted node IDs would introduce unrelated state.

- `upstream-20261210-devin-validation-hook` uses `irrelevant`. Add a fail-open Devin pre-tool validator with bounded HTTP schema discovery, config-fingerprint cache and server-compatible required/enum/additional-property checks. The fork has no Devin integration or HTTP MCP endpoint. The new hook deliberately never spawns stdio servers and approves unavailable or malformed discovery. It is not a replacement for the fork server argument guards and no AI client interoperability was run.

- `upstream-20261210-windows-hub-task` uses `irrelevant`. Install a per-user loopback Windows hub task, restart clean exits and lease refusals, set normal priority and allow startup-test time. The fork ships no hub service or Windows scheduled-task lifecycle. The task installer, loopback default, restart/backoff, priority and test timeout changes remain upstream-only. No service or task was installed.

- `upstream-20261210-chroma-repair-and-growth` uses `irrelevant`. Add transactional FTS-only rebuild, Chroma disk/HNSW growth guards, a quarantine-loss ledger, writable quick_check fallback, per-segment staleness checks and offline SQLite salvage. These operations manipulate retired Chroma SQLite/FTS/HNSW state. The ledger exposes unknown or unreplayable losses before quarantine; guards allow deletion under low space; FTS rebuild refuses non-FTS damage. Salvage uses an archived source, absent destination, bounded recover subprocess, SQL authorizer and census/report, with failed staging retained. The fork supported LanceDB repair/backup contract is different, so these are not safe drop-in fixes or new recovery promises. Associated sqlite CLI CI installation is likewise unnecessary here.

- `upstream-20261210-windows-client-hooks` uses `irrelevant`. Retry refused Windows job breakaway once and normalize backslashes in direct plugin Bash hook wrappers. The upstream detached spawn and direct Claude plugin wrapper owners are not the fork maintained hook launcher. No job-object breakaway or client plugin hook command is added. Existing optional conversation persistence remains opt-in.

- `upstream-20261210-onnx-telemetry` uses `equivalent-local`. Default ORT_DISABLE_TELEMETRY to 1 before any ONNX import, preserving an explicit caller setting. Fork mempalace_code/__init__.py already calls os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1") before runtime imports. Existing subprocess regressions verify both the default and preservation of an explicit setting. No new process environment policy is introduced. Local predicates: `tests/test_uat_leases.py::test_importing_mempalace_disables_onnxruntime_telemetry`, `tests/test_uat_leases.py::test_explicit_onnxruntime_telemetry_setting_wins`.

- `upstream-20261210-hook-python-import-safety` uses `deferred`. Remove the working directory from Cursor Python helper import search and enable PYTHONSAFEPATH for child interpreters. The exact Cursor integration is absent, but the defensive import boundary applies to maintained fork hooks/mempal_save_hook.sh and hooks/mempal_precompact_hook.sh: their python3 -c helpers import standard-library modules from the invoking working directory without this guard. Recommend a scoped hook import-safety change and synthetic workspace tests. No untrusted module was executed and no hook workflow was enabled. This refresh records the safety finding without repairing runtime code.

- `upstream-20261210-literal-query-routing` uses `irrelevant`. Keep same-line question sanitization intact and treat structured search query text as literal instead of reparsing PQL keywords. The fork has no upstream question sanitizer, lightweight PQL router or query-to-command reparsing path. Its official-SDK search tools accept typed query text directly. No lightweight query-language compatibility or sanitization equivalence is claimed.

- `upstream-20261210-bounded-windows-temp-allocation` uses `deferred`. Bound new temporary-directory name attempts, retry collisions only, and share Windows file-replacement retries. A potentially applicable Windows failure-path improvement: fork backup.py, maintenance.py and wing_migration.py still call tempfile.mkdtemp/TemporaryDirectory. The upstream fix avoids a Windows permission-error name sweep and consolidates replace retries; the fork has no identical fsio module. Recommend evaluating the affected local allocation/publication owners with denied-directory and sharing-violation fixtures. No local Windows reproduction or blanket allocator replacement is claimed.

- `upstream-20261210-upstream-docs-release-train` uses `irrelevant`. Correct the benchmark link, recovery guidance and release preflight grep; document SSH/Docker stdio lifetime and engineering memory; collect unreleased 3.13 notes. These edits describe upstream commands, deployment and examples. The changelog adds an Unreleased section preparing 3.13.0; the latest released heading remains 3.12.0. They establish neither an executed benchmark nor a fork transport/recovery requirement. Existing fork release instructions remain authoritative.

- `upstream-20261210-migration-cli-status` uses `irrelevant`. Exit nonzero when the upstream migration function returns false. Fork cmd_migrate_storage unconditionally raises ChromaRuntimeRetiredError before inspecting legacy arguments. It cannot return the upstream false result as success. Upstream migration remains outside current packages; no bridge execution or migration is performed.

## 2026-12-15 Applicability Review

- `upstream-20261215-spellcheck-punctuation` uses `deferred`. Preserve quoted and bracketed names while correcting words inside punctuation. The optional spellcheck_user_text helper only strips trailing punctuation. Mining never invokes it. Changes to name recognition and correction need focused optional API tests.

- `upstream-20261215-conversation-rooms` uses `deferred`. Skip workflow state and classifier dumps, assign rooms per exchange and refine the handling of weak technical terms, hyphens and terminal output. The fork already calls detect_convo_room on each chunk. Its scan_convos filters and room vocabulary differ. Additional exclusions and weights can change which user files are indexed and how they are found. They need explicit fixture coverage before adoption.

- `upstream-20261215-markdown-export` uses `irrelevant`. Disambiguate normalized wing directories and Markdown filenames, including the reserved index name. The fork writes drawers and graph facts as JSONL through mempalace_code/export.py. It derives no directory or filename from a wing or room, so the Markdown overwrite path is absent.

- `upstream-20261215-invalidation-bounds` uses `equivalent-local`. Test rejection of inverted graph intervals and acceptance of equal endpoints and open starts. KnowledgeGraph.invalidate checks each present start inside the transaction and rejects only an earlier end. An absent start imposes no lower bound.

- `upstream-20261215-empty-search-test` uses `irrelevant`. Assert an empty collection query deterministically returns None. The upstream assertion is specific to that search API. The fork exposes successful empty hit lists with evidence status and does not adopt the None contract.

- `upstream-20261215-cursor-and-checkpoints` uses `irrelevant`. Restrict generated cursor edits to detectable changes, correct Cursor installation help and omit hand-back and resume notices from checkpoints. The fork does not ship that cursor sidecar, Cursor plugin or checkpoint transcript selector. The optional shell hooks use a separate exchange counter.

- `upstream-20261215-hook-null-input` uses `deferred`. Treat null transcript paths as absent and null session IDs as unknown. The shell save hook checks file existence but its JSON reader can stringify null as None. Normalization needs its own hook input tests. This comparison makes no change to optional session handling.

- `upstream-20261215-merges` uses `irrelevant`. Integrate both December 13 batches into develop. The final file blob IDs for each merge match the last changes on its topic branch across all 38 paths. The adjacent groups cover those edits and neither merge adds an independent behavior.

- `upstream-20261215-chroma-metadata` uses `irrelevant`. Validate HNSW memo bounds on the same bytes used for loading and preserve transient read errors. The current LanceDB package has no Chroma HNSW metadata reader. The legacy bridge is separately versioned and outside this package.

- `upstream-20261215-benchmark-truncation` uses `deferred`. Preserve ranking when a benchmark reranker reply stops at the generation limit. The legacy LongMemEval script has a separate optional reranker. It is outside installed search and the current source evaluation. Any change belongs with isolated benchmark validation.

- `upstream-20261215-graph-provenance` uses `equivalent-local`. Include source_file for both directions of entity queries. Both sides of KnowledgeGraph.query_entity select the same fact columns and use _fact_row, which already returns source_file.

- `upstream-20261215-git-output-decoding` uses `deferred`. Decode Git project and identity output with explicit UTF-8 replacement and handle missing output. The fork does not run that global identity scanner. Its origin lookup in mining/projects.py still uses locale text mode and falls back to the folder on failure. A decoding change needs naming and scope compatibility checks.

- `upstream-20261215-logstream-pages` uses `irrelevant`. Index filtered event pages by append order and benchmark selective reads. The fork has no logstream event store or list_events paging API.

- `upstream-20261215-drawer-pages` uses `irrelevant`. Read bounded drawer pages and totals in one Chroma SQLite snapshot and align whitespace handling for bookkeeping flags. The fork has neither this SQLite projection nor the upstream list_drawers MCP operation. Its LanceDB retrieval has separate scope and ranking rules.

- `upstream-20261215-http-discovery` uses `irrelevant`. Test that server/discover bypasses the HTTP request lock. The fork exposes stdio MCP and does not run this HTTP request dispatcher.

- `upstream-20261215-bm25-union` uses `irrelevant`. Compute missing vector distances for BM25 union hits even without a distance cutoff. The fork promotes whole-query literal matches in scoped LanceDB results. It has no upstream SQLite BM25 union scorer.

- `upstream-20261215-external-onnx-data` uses `irrelevant`. Place external ONNX data beside the model when cache symlinks resolve into separate blobs. The pinned MiniLM FastEmbed cache uses a single ONNX model file. Optional SentenceTransformer loading does not call this upstream model loader.

- `upstream-20261215-tunnel-endpoints` uses `irrelevant`. Validate entity and topic tunnel endpoints consistently when following a stored tunnel. The fork derives tunnel suggestions through find_tunnels and has no persistent create_tunnel and follow_tunnel pair.

- `upstream-20261215-diary-state` uses `irrelevant`. Read the diary ingestion checkpoint as UTF-8 and replace it atomically. The fork stores diary entries in drawers and does not maintain the upstream diary_ingest checkpoint file.

- `upstream-20261215-batch-consistency` uses `irrelevant`. Keep event reads in one snapshot, refine sentinel SQL and publish staged ONNX files atomically. This follow-up affects the same upstream logstream, Chroma bookkeeping and external-data loader paths. None is an owner in the fork.

## 2026-12-16 Applicability Review

- `upstream-20261216-integration-train` uses `irrelevant`. [Merge #3162](https://github.com/MemPalace/mempalace/pull/3162) adds upstream maintainer tooling. `23d3bb9c` introduces PR triage and batching, `897db2a3` adds structural checks, `66b97072` corrects SQLite cleanup, impact analysis, patch paths and screening, and `b835ba21` tightens review gates and attribution. All 47 paths belong to `tools/pipeline` or its tests. The fork does not run this pipeline.

- `upstream-20261216-tokenizers-cap` uses `equivalent-local` for the reviewed dependency graph. [The temporary cap](https://github.com/MemPalace/mempalace/commit/445a27308db76c112783bf590578858c4a23babf) in #3177 kept upstream's direct `tokenizers` requirement below 1. The fork also depends on the old API. In `mempalace_code/storage.py`, `_FastEmbedder` calls `_configure_canonical_fastembed_padding`, which uses `enable_padding` and checks the 256-token width and padding metadata. The fork requires `fastembed>=0.9.1,<0.10`. [FastEmbed 0.9.1](https://pypi.org/pypi/fastembed/0.9.1/json) requires `tokenizers>=0.15,<1.0`, and the fork locks `tokenizers` 0.22.2. The locked custom-model path also uses [Transformers 5.15.1](https://pypi.org/pypi/transformers/5.15.1/json), which requires `tokenizers>=0.22.0,<=0.23.0`. Recheck these bounds when dependencies change.

- `upstream-20261216-tokenizers-adapter` uses `deferred`. [The follow-up port](https://github.com/MemPalace/mempalace/commit/28b1c4b37ec49ce5af505585fc717775686ab59c) in #3185 supersedes the cap. Upstream now requires `tokenizers>=0.15,<2` and supports both the 0.x methods and 1.x configuration properties with `compile()`. Its adapter targets Chroma MiniLM and EmbeddingGemma. The fork uses FastEmbed and optional SentenceTransformer. Before allowing 1.x, verify fixed padding, token IDs and attention masks, and check the separate tokenizer calls in `benchmarks/source_eval/run.py`. The current fork makes no 1.x compatibility claim.

- `upstream-20261216-l1-read-budget` uses `irrelevant`. [Merge #3186](https://github.com/MemPalace/mempalace/pull/3186) passes the 300 ms recent-read budget at call time on the fallback path. Only the real-read comparison tests raise it to 30 seconds. The fork's `Layer1._rank` reads LanceDB metadata and `Layer1.generate` fetches up to 150 candidate documents in batches of 30 by ID. Neither uses the upstream recent reader or its timed fallback. The fork limits the rendered text to 3,200 characters.

## 2026-12-19 Applicability Review

- [`upstream-20261219-main-sync`](https://github.com/MemPalace/mempalace/commit/eec32551b7e0ab1e584d36023d334cd70bc2e95f) — `irrelevant`. Bring the earlier release merge from main into the develop history for 3.13.0. The release merge predates the previous review but enters the comparison through this sync. The sync merge into develop has no file changes. Its history does not introduce a second implementation to port.

- [`upstream-20261219-hub-and-daemon`](https://github.com/MemPalace/mempalace/commit/f85278ac486aafd435055055deca160cfb4ed70d) — `irrelevant`. Require a token by default on loopback hubs, verify hub and daemon listeners before forwarding requests, and constrain mining by source identity and allowed roots. The fork exposes MCP over stdio. Its optional same-user Unix socket serves search only. There is no HTTP hub, bearer-token forwarding or remote mining service. Local `mempalace_mine` requires an initialized project and the scanner excludes a nested configured palace. Neither check implements a remote root allowlist.

- [`upstream-20261219-chroma-open`](https://github.com/MemPalace/mempalace/commit/ad43de98eaab4e837d9f0c0507cbd11504ed928e) — `irrelevant`. Prevent a working-directory `.env` file from redirecting a local Chroma palace to a remote API. The current package opens LanceDB and has no Chroma client. The separately versioned legacy migration bridge is outside this review.

- [`upstream-20261219-hook-writer-wait`](https://github.com/MemPalace/mempalace/commit/c89e8566380805e0cd0b8078c3131519942d99f8) — `equivalent-local`. Wait for a busy palace when a hook starts a mine. The optional save and pre-compact hooks invoke ordinary conversation mining. Its write lease already waits up to 30 minutes by default for another palace writer. Cross-process serialization requires POSIX locks. A timeout or an exclusive maintenance lease can still prevent ingestion.

- [`upstream-20261219-repair-reader`](https://github.com/MemPalace/mempalace/commit/e35dc916546acba56296884124a8b121654367b4) — `irrelevant`. Close the SQLite reader that extracts sidecar sequence IDs during repair. The fork rebuilds Lance tables and does not read this upstream sequence sidecar. Its SQLite knowledge graph has a separate lifecycle.

- [`upstream-20261219-telemetry-scope`](https://github.com/MemPalace/mempalace/commit/fcd9a5ca2e7d6d9e2e4637bebde6753a5f6e3ce2) — `equivalent-local`. Clarify when the default ONNX Runtime telemetry opt-out takes effect. The fork sets `ORT_DISABLE_TELEMETRY` with `setdefault` at package import and before FastEmbed loads. An explicit value wins. The offline guide now states the import-order limit for applications that load ONNX Runtime first.

- [`upstream-20261219-transcript-append`](https://github.com/MemPalace/mempalace/commit/9dcdf307fa571e36d7ee495cf5e6dacba3a7a842) — `deferred`. Avoid rewriting old drawers when a transcript grows by appending messages. The fork hashes normalized messages including speaker boundaries and re-chunks changed transcripts. Reusing an unchanged prefix would need evidence for the last exchange, edits, protected text and removal of obsolete rows.

- [`upstream-20261219-build-workflows`](https://github.com/MemPalace/mempalace/commit/2ceb26f584d8d0f3cea7ff8311d0950d6aab02c6) — `irrelevant`. Narrow workflow permissions, disable persisted checkout credentials and remove `sccache` from native release builds. The fork has no upstream native or container release build. Its Tests and publish workflows already default to read-only contents and disable credential persistence at checkout. Publication permissions are job-specific.

- [`upstream-20261219-dependency-tracking`](https://github.com/MemPalace/mempalace/commit/bcdafccd73a81c31688073cef5c2f7b4fbdb29e1) — `deferred`. Extend Dependabot coverage to uv, Cargo and website Bun lockfiles. This fork tracks Actions and the Go scanner with Dependabot. Its Python lock changes follow a separate audited upgrade process. Adding automated Python updates would require integrating that process. There is no corresponding Rust or Bun release here.

- [`upstream-20261219-mcp-hints`](https://github.com/MemPalace/mempalace/commit/368cc26dd8a22bd296f745f32f6cdd1841b5eaae) — `deferred`. Mark tools as closed-world and identify additive writers with non-destructive hints. The fork publishes its own stdio profiles. Each tool needs a review of its actual effects before advertising these hints. In particular, re-mining can replace or remove existing drawers.

- [`upstream-20261219-windows-hooks`](https://github.com/MemPalace/mempalace/commit/6cc095e395697d4c5e0e6c05806a8d993732133d) — `irrelevant`. Launch plugin hook scripts directly with Bash to avoid nested command quoting on Windows. The portable Agent Plugin registers a minimal stdio server and a skill. It does not ship the affected Claude plugin hook manifest. The separate shell hook examples do not establish Windows compatibility.

- [`upstream-20261219-example-privacy`](https://github.com/MemPalace/mempalace/commit/28966d8b3f1714d0f3489c89a7c2a08998a07737) — `irrelevant`. Remove machine-specific details from upstream pipeline tools, benchmark material, sidecars and tests, and add regression checks. The changes concern upstream fixtures, reports and integrations. The fork has separate public-safety checks and requires a privacy review of its own outgoing tree and artifacts.

- [`upstream-20261219-http-refusals`](https://github.com/MemPalace/mempalace/commit/69e337e6d31dc9cef868cf5b334c7d138192d7fb) — `irrelevant`. Read HTTP request bodies before returning refusals. The same branch increases a macOS wake-hook test timeout. The fork has neither HTTP request handling for MCP or daemon writes nor the Antigravity wake-hook test. Stdio error recovery uses a separate protocol loop.

- [`upstream-20261219-l1-retry`](https://github.com/MemPalace/mempalace/commit/316eb5f55479503be3f90353a8b4afebe2b94b7f) — `irrelevant`. Preserve the original wake-up reader error when a retry delay would exceed the remaining budget and adjust the fallback test. `Layer1` in the fork ranks local metadata and fetches batches by ID. It has no timed recent-reader retry or fallback with this error path.

- [`upstream-20261219-credential-files`](https://github.com/MemPalace/mempalace/commit/58165853f4b499e743b464f4b0b4a658dc156967) — `irrelevant`. Support file-based credentials for additional remote providers and sync peers, guard those files from mining and retain peer settings during rebuilds. The fork has no matching provider or peer credential configuration. Its local protection of recognized values during ingestion does not implement a credential loader or guarantee exclusion of arbitrary secret files.

- [`upstream-20261219-release-metadata`](https://github.com/MemPalace/mempalace/commit/4cd4004ca6f0eda8169194df412b13a6be894598) — `irrelevant`. Set the upstream package and plugin versions to 3.13.0 and date the release notes. The snapshot reflects the upstream changelog and package version. The fork versions its own distribution independently.

- [`upstream-20261219-pipeline-credit`](https://github.com/MemPalace/mempalace/commit/a843bedb270d8431dd1e3a2aea95fe587ed9ccb8) — `irrelevant`. Validate contributor trailers and detect credit supplied only in a trailer in the upstream integration pipeline. The fork does not run the upstream train builder. Its commit and release review rules remain independent.

- [`upstream-20261219-migration-cleanup`](https://github.com/MemPalace/mempalace/commit/d96ee6fc4e9a101b2faa1e0e7df55a31574a55f4) — `irrelevant`. Close the staging Chroma client and retry removal of temporarily busy migration directories on Windows. This change follows the 3.13.0 changelog entry. The fork has no Chroma staging client. Wing migration requires receipt-bound evidence before removing any staged data. A retry cannot replace that proof.

- [`upstream-20261219-coordination-skill`](https://github.com/MemPalace/mempalace/commit/a8053412d0095dc7cc97d3cbdd75dc4f1f76d2be) — `irrelevant`. Upstream `mempalace rules --coordination skill` moves logstream instructions into an on-demand skill. Identity, memory rules and the declared-idle rule stay in the prompt. Inline coordination remains the default. The fork has no logstream or rules command that renders this protocol.

## 2026-12-20 Applicability Review

- [`upstream-20261220-lock-retry`](https://github.com/MemPalace/mempalace/commit/5cc81b94524437b2b1bf1a3f923e840da15d4aaf) — `irrelevant`. Retry transient Windows lock-file open errors during concurrent deletion. A single stat distinguishes directories and read-only files. The local operation lease keeps a stable lock inode and checks ownership on reuse. Upstream’s delete-and-reopen path has no role in this protocol.

- [`upstream-20261220-upstream-lockfile`](https://github.com/MemPalace/mempalace/commit/2559176c98518b6411c1d0c089fb91a8adba8340) — `irrelevant`. Refresh advisory-affected packages in the upstream lockfile and document the cryptography wheel availability change on Intel macOS and 32-bit Windows. The fork resolves its own package ranges and checks its own lockfile. Release checks cover a fresh resolution and audit separately. The upstream lock cannot establish wheel availability for this package.

- [`upstream-20261220-python-environments`](https://github.com/MemPalace/mempalace/commit/f73cdadec2c243f1da190d5f2bba26ca006d048d) — `deferred`. Inspect Python environment markers and directory contents in both project and format mining, preserving ordinary source directories with environment-like names. The fork’s scanner and watcher share name-based exclusions. Expanding eligible directories would change both initial imports and later writes. It needs matching behavior for partial environments, unreadable directories and live file events.

- [`upstream-20261220-initialize-guidance`](https://github.com/MemPalace/mempalace/commit/c1cce3714ac46bb0a8c254484ed77af0e328080f) — `deferred`. Return instructions on MCP initialization that treat stored text as data and identify the status call for each catalog. The fork labels stored memory in its context layers. Its stdio catalogs differ from the upstream catalogs, so initialization guidance needs separate checks against each enabled profile and its actual tools.

- [`upstream-20261220-qdrant-prefetch`](https://github.com/MemPalace/mempalace/commit/243b8b2dfb04d22ca499dca9478682c996b2e5f9) — `irrelevant`. Limit Qdrant prefetch to the files being mined and split metadata matches into bounded batches. LanceDB owns local storage. The fork has no Qdrant collection or scroll request.

- [`upstream-20261220-shared-identity`](https://github.com/MemPalace/mempalace/commit/7ffd5e0aaf9b40f7a31396d987536c912f21dcaf) — `irrelevant`. Align the identity fields named in shared-brain coordination rules with individual tool schemas. The fork does not render this coordination protocol or implement the logstream tools it addresses.

- [`upstream-20261220-native-checksums`](https://github.com/MemPalace/mempalace/commit/c91afbf1d28cdcd65ca84f5a117d2d1269c5eaad) — `irrelevant`. Generate and check a SHA256SUMS manifest for native wheels and executables before attaching the assets to a release. The fork distributes a Python wheel and a source archive. Support for parsing Rust source adds no native release executables. Distribution hashes remain part of artifact verification.

- [`upstream-20261220-distance-cutoff`](https://github.com/MemPalace/mempalace/commit/55cb037e42d9e2dffa0dc17c0145b8bfac96be84) — `deferred`. Add a CLI distance cutoff, pass it to compatible hubs and explain the BM25-only fallback. Report short files separately during mining. The fork’s search owner applies scope and literal evidence to its own candidates. A distance cutoff would need consistent CLI and MCP semantics for lexical matches. Mining summaries also need an explicit choice about printing filenames.

- [`upstream-20261220-rank-fusion`](https://github.com/MemPalace/mempalace/commit/2c3d84e44d479bfb7a8fa06c2f79f94d7589befa) — `deferred`. Allow reciprocal rank fusion with k = 60 alongside the default weighted linear fusion. Validate the configured strategy and check compatibility before forwarding a search. The fork ranks scoped local candidates. A fusion change needs measured recall and latency on its own text and code queries, including exact identifiers at larger result limits. The upstream setting supplies no such comparison.

- [`upstream-20261220-hallway-cap`](https://github.com/MemPalace/mempalace/commit/d4408d3a46f78989d22ec89c337f9d564369b2f9) — `irrelevant`. Skip automatic hallway recomputation above a configurable wing size, initially 100,000 drawers, and print a manual rebuild command. The fork has no persistent hallway index with a mine-time rebuild or a corresponding manual command.

- [`upstream-20261220-offline-download`](https://github.com/MemPalace/mempalace/commit/94083d6e66fb6281d89f40244a03178d1e60be0d) — `irrelevant`. Explain offline failures when the ChromaDB embedding helper downloads a model on first use, and check for the optional download hook. The fork uses a provenance-checked FastEmbed cache with an explicit fetch-model step. Its default embedding path never calls the ChromaDB download hook.

- [`upstream-20261220-release-notes`](https://github.com/MemPalace/mempalace/commit/cf4cbcad042e71bc20333d6afe71ee164ae92ef6) — `irrelevant`. Fold changes merged after release preparation into the upstream 3.13.0 changelog section. This adjusts the description of an upstream release. The fork records its changes and verifies its own release artifacts independently.

## 2026-12-25 Applicability Review

- [`upstream-20261225-graph-selection`](https://github.com/MemPalace/mempalace/commit/16fb467696906f106901225cd90062a3e6357457) — `irrelevant`. Use the selected palace when listing or deleting tunnels and reading hallways. The fork derives connections from rooms in the selected collection. It does not open a separate tunnel file for deletion.

- [`upstream-20261225-transcript-stamps`](https://github.com/MemPalace/mempalace/commit/b19e0bf74f17a87d37c4e8f942e39ecf4130f517) — `deferred`. Repair incomparable transcript stamps on the next import while reusing embeddings. Conversation imports here match source hashes, extraction modes and chunking strategies. Reusing embeddings during a repair needs a separate check of those identities and retained rows.

- [`upstream-20261225-legacy-repair`](https://github.com/MemPalace/mempalace/commit/fedf4d75ad3c9ee1493395871408565c6bb903d1) — `irrelevant`. Check for divergence in legacy HNSW indexes before repair opens Chroma. The installed storage backend is LanceDB. Legacy imports use a separate historical bridge.

- [`upstream-20261225-replay-evidence`](https://github.com/MemPalace/mempalace/commit/c9deb78d831b707cd93170ea7f9e6a931060d538) — `irrelevant`. Require evidence of HNSW replay before moving a Chroma segment or upgrading it. Local recovery does not move or upgrade Chroma segments.

- [`upstream-20261225-lexical-stream`](https://github.com/MemPalace/mempalace/commit/49ef68271759cdf11a033881032582a423c63432) — `deferred`. Apply scope before trimming by recency and stream BM25 scores over the matching SQLite rows. The local search path uses LanceDB and a separate literal candidate pool. A ranking change needs a scoped recall and latency comparison on that backend.

- [`upstream-20261225-response-items`](https://github.com/MemPalace/mempalace/commit/fcad759c9fa1c1a2bfc934d1d4deb7042c9a88fe) — `irrelevant`. Recover user text from response items when canonical turns are absent and skip malformed text blocks. No Codex rollout checkpoint reader runs in the fork’s installed memory plugin.

- [`upstream-20261225-codex-hook-layout`](https://github.com/MemPalace/mempalace/commit/4fbd9ed29b5fd947f45c0710d89ebdea6699f0e5) — `irrelevant`. Resolve Codex hook commands relative to the plugin root and use the standard hook layout. The fork distributes its own MCP entry points and does not install these Codex event hooks.

- [`upstream-20261225-tunnel-storage`](https://github.com/MemPalace/mempalace/commit/2c65c3e9a7a68d3445aa3476e4d87015b5761341) — `irrelevant`. Validate traversable endpoints and preserve unknown tunnel records on writes. Local room crossings are derived from indexed drawers. There is no mutable tunnel document to rewrite.

- [`upstream-20261225-collection-identity`](https://github.com/MemPalace/mempalace/commit/e4f8db7bc350f7ab9f7db6cc202ad58e8b2d12c7) — `irrelevant`. Refresh stale Chroma collection handles and bind direct SQLite reads to a collection UUID. The local MCP server has no direct read path through Chroma’s SQLite metadata.

- [`upstream-20261225-windows-close`](https://github.com/MemPalace/mempalace/commit/298ab39230342b2c4354ea91b8d975efe6d890ca) — `irrelevant`. Wait for Windows to release files after the final Chroma close and consume request bodies in redirect tests. Neither the Chroma client lifetime nor that redirect test fixture participates in the LanceDB watcher.

- [`upstream-20261225-native-paths`](https://github.com/MemPalace/mempalace/commit/1186c69c87fed3378930d2a605a552d06f1e9448) — `irrelevant`. Resolve the native SQLite database from the configured palace and absolute XDG paths. The fork’s Python CLI does not ship the native SQLite search executable.

- [`upstream-20261225-detached-venv`](https://github.com/MemPalace/mempalace/commit/88244d8cbeb8403a5da68eb038adabf068d3a1fc) — `irrelevant`. Keep the loaded package directory when trimming inherited Python paths in a detached environment. The fork package initializer does not remove entries from the Python path.

- [`upstream-20261225-vector-eviction`](https://github.com/MemPalace/mempalace/commit/9d76d93643ac3db3cdf25bd2fc9e5331fc83609a) — `irrelevant`. Limit vector cache eviction to the written SQLite collection. A side branch also changed the reranking pool, with no net change to the candidate module at this merge. LanceDB owns vector storage here. The fork already controls overfetch for intent queries in retrieval_rerank.py.

- [`upstream-20261225-hallway-records`](https://github.com/MemPalace/mempalace/commit/f02bf49997ce7590679020f653d1001baae8f126) — `irrelevant`. Skip malformed hallway entries on reads and keep invalid count merges from changing stored records. The fork has no legacy hallway count import or re-key operation. Its graph counts come from indexed rooms.

- [`upstream-20261225-lock-succession`](https://github.com/MemPalace/mempalace/commit/cd28dc52a40fb318a86522d79c6395482277c1ef) — `deferred`. Exercise exclusive succession after a writer dies while holding the lock. The fork uses its own operation lease. Equivalent process tests need to exercise the local lock and its ownership checks.

- [`upstream-20261225-sqlite-scale`](https://github.com/MemPalace/mempalace/commit/11fd4601813644d27bb4dee07e2113990ccaf14f) — `irrelevant`. Document the full scan cost of SQLite exact search and the need to move data separately when switching backends. The fork does not offer the SQLite exact backend or its backend selector.

- [`upstream-20261225-daemon-outcome`](https://github.com/MemPalace/mempalace/commit/9ee9097387e8b830a10cf136702b6a9f339e92c0) — `irrelevant`. Check daemon job completion and separate transcript deduplication by wing. The local watcher calls the project miner directly. It never submits transcripts to this daemon queue.

- [`upstream-20261225-editor-routing`](https://github.com/MemPalace/mempalace/commit/8246b2eaad376a312a203ff258a6e0c8bbf8b94d) — `irrelevant`. Follow editor hook policy, bound daemon probes and route eligible mining requests through the daemon. The upstream Cursor and Antigravity integrations and their daemon submission path are outside the installed plugin.

## Second 2026-12-25 Applicability Review

- [`upstream-20261225-maintenance-notes`](https://github.com/MemPalace/mempalace/commit/49f4e00fcdec494952aaf63cf19606d82502982b) — `irrelevant`. Record the 3.12.1 tokenizers cap on the development branch. Only the changelog changed in this merge. This fork uses FastEmbed and its own dependency lock, which resolves tokenizers 0.22.2.

- [`upstream-20261225-refused-keyword`](https://github.com/MemPalace/mempalace/commit/996f0baecc1dd99e001f1339455735ccd09aa357) — `irrelevant`. Keep keyword queries available when Chroma refuses a stale HNSW segment. LanceDB owns retrieval in this fork. There is no Chroma segment quarantine to recover here.

- [`upstream-20261225-backfill-wing`](https://github.com/MemPalace/mempalace/commit/d75b926a8f158993bb6e6efc097576b689569c24) — `deferred`. Let conversation backfills preserve a previously assigned wing. The recovery patch addresses project source records. A new conversation destination option would change the import contract independently.

- [`upstream-20261225-cursor-interpreter`](https://github.com/MemPalace/mempalace/commit/f8046f1927c9ec7a5e2baa7877303265d8987464) — `irrelevant`. Check the interpreter used by Cursor mining hooks and report daemon timeouts. The fork's watch command runs the installed miner directly and does not invoke this Cursor integration.

- [`upstream-20261225-tunnel-records`](https://github.com/MemPalace/mempalace/commit/8cf788f5de361b0aebe8244086936aa7bd1eb512) — `irrelevant`. Preserve unusable tunnel rows on writes and report failed deletes. The fork derives tunnel crossings from shared rooms. It does not maintain that writable tunnel file.

- [`upstream-20261225-moved-collisions`](https://github.com/MemPalace/mempalace/commit/a375a5f40525823420749530d09deb10b3b993f9) — `deferred`. Respect moved drawers when re-mining a source and distinguish manual records from other wings. The upstream reconciliation uses upstream placement IDs and similarity matching. This patch retains existing project records on read failure without introducing a new heuristic for reassignment.

- [`upstream-20261225-replay-ended`](https://github.com/MemPalace/mempalace/commit/ce33524b0269ff6e3351f229a596f5bcc1148499) — `irrelevant`. Keep an imported closed fact separate from the open fact with the same triple. The fork already selects an open row only for an open write and matches closed rows by the complete validity window.

- [`upstream-20261225-aider-markers`](https://github.com/MemPalace/mempalace/commit/b0249adf6928935226ec8090b0812c94a475a56e) — `deferred`. Recognize Aider history prompt markers without discarding headings and block quotations. This affects conversation normalization. The project index recovery does not parse Aider history.

- [`upstream-20261225-short-prompt-text`](https://github.com/MemPalace/mempalace/commit/ae485c0c6cf12726e8fd266fd9d2ea48550f7614) — `deferred`. Keep indentation in short sessions and omit blank chunks. This is a separate conversation chunking choice. The patch recovers stored project relationships without changing transcript ingestion.

- [`upstream-20261225-exchange-times`](https://github.com/MemPalace/mempalace/commit/ee9c165b11df30471d1b9e5a1b717bd122168214) — `deferred`. Date each conversation chunk by its starting exchange and preserve the filing time when correcting a later timestamp. This fork records the filing date at import. Changing transcript dates and backfilling old entries require a separate decision on provenance. The project indexer recovery leaves existing dates unchanged.

- [`upstream-20261225-changelog-coverage`](https://github.com/MemPalace/mempalace/commit/8815db887bd3c6a078cc9bcdffacecf5f898b408) — `irrelevant`. Document changes missing from the upstream 3.13.0 release notes, including the first conversation import after upgrade. This merge only edits the upstream changelog. This fork publishes its own release notes and does not run that upgrade.

## Capability Comparison

| Area | Upstream at the reviewed commit | This fork today |
|---|---|---|
| Product and storage | General-purpose memory with ChromaDB, sqlite_exact, optional Rust exact search, and server backends | Code-first memory with one LanceDB owner |
| MCP and distribution | 47-tool full MCP registry with tool effect hints, optional three-tool PQL facade, hub/daemon/logstream surfaces, plugins and native artifacts | 29-tool full stdio profile and four-tool portable minimal profile, distributed as a Python package |
| Retrieval | Hybrid retrieval, optional local or explicitly accepted external LLM reranking, weighted linear or reciprocal rank fusion, a CLI distance cutoff, date provenance, and multiple backend optimizations | Local deterministic vector and code hybrid rerank; no LLM reranker |
| Palace upkeep | `audit` scoring plus guided repair: LLM-proposed rooms, wing split, tunnel propose/prune, KG predicate normalization | `health`, `repair`, `cleanup`, and receipt-bound wing migration; no audit score or LLM-assisted reorganization |
| Coordination | Hub and daemon listener verification, allowed roots for network hub mining, logstream with optional on-demand rules, and replication foundations | Local watcher and miner locks, optional same-user search over a Unix socket, no hub or replication |
| Privacy | Optional provider and peer credential files, no entity-registry Wikipedia lookup | Typed markers for recognized credentials on new writes, no entity research network lookup |

## Capability Identifiers

Upstream, advertised at the reviewed commit:

- `embeddinggemma-init-recommendation`
- `hybrid-retrieval`
- `optional-llm-reranking`
- `backend-chromadb`
- `backend-sqlite-exact`
- `backend-milvus`
- `backend-qdrant`
- `backend-pgvector`
- `chroma-sqlite-metadata-read-paths`
- `sqlite-exact-indexed-structured-fields`
- `mcp-tools-47-readme`
- `claude-plugin-tools-47`
- `codex-plugin-tools-47`
- `codex-plugin-metadata`
- `openai-compatible-embeddings`
- `search-date-window`
- `hermes-memory-provider-core`
- `source-adapters-mine`
- `agent-logstream-artifact-handoffs`
- `logstream-multi-master-sync-foundation`
- `live-palace-hub-write-routing`
- `read-replica-mesh-preview`
- `multiarch-docker-image`
- `process-lifetime-single-writer`
- `agent-logstream-watch`
- `opt-in-release-awareness`
- `live-hub-cli-search-forwarding`
- `concurrent-hub-palace-reads`
- `agent-logstream-topic-routing`
- `agent-logstream-reverse-pagination`
- `embeddinggemma-batch-size-override`
- `qdrant-bounded-get-scroll`
- `closet-search-source-index`
- `private-palace-search-benchmark`
- `lightweight-mcp-pql-three-tools`
- `kg-entity-candidate-temporal-buckets`
- `on-demand-logstream-coordination`
- `optional-native-rust-exact`
- `xdg-config-default-new-installs`
- `cli-daemon-write-routing`
- `configurable-hybrid-rank-weights`
- `drawer-last-modified`
- `search-date-provenance`
- `kg-timeline-pagination`
- `dsh-plugin`
- `entity-registry-no-unconfigured-network`
- `diary-pagination-beyond-legacy-limit`
- `mcp-tools-47-registry`
- `palace-audit-guided-repair`
- `opt-in-embeddinggemma2-native-media`
- `external-llm-explicit-consent`
- `mcp-schema-argument-validation`
- `kg-preserved-entity-punctuation`
- `conversation-source-fingerprints`
- `remine-prior-text-journal`
- `antigravity-marketplace-sidecar`
- `lightweight-mcp-hub-http`
- `hub-listener-verification`
- `hub-mine-allowed-roots`
- `mcp-tool-effect-hints`
- `provider-and-peer-credential-files`
- `append-only-transcript-reuse`
- `configurable-rrf-fusion`
- `cli-search-max-distance`
- `mine-hallway-size-cap`
- `mcp-stored-text-instructions`
- `native-asset-checksums`

This fork, current:

- `code-first-mining`
- `backend-lancedb-default`
- `local-deterministic-code-search-hybrid-rerank`
- `no-llm-reranker`
- `no-supported-multilingual-configuration-migration`
- `no-server-vector-backends`
- `mcp-tools-29`
- `stdio-mcp-only`
- `agent-plugins-1-0-portable-package`
- `agent-plugin-minimal-profile-four-tools`
- `direct-mcp-full-profile-29-tools`
- `no-agent-logstream`
- `no-palace-replication`
- `no-published-docker-image`

## Capability Sources

- `embeddinggemma-init-recommendation`: `README.md`, `CHANGELOG.md`
- `hybrid-retrieval`: `README.md`
- `optional-llm-reranking`: `README.md`
- `backend-chromadb`: `README.md`
- `backend-sqlite-exact`: `README.md`
- `backend-milvus`: `README.md`
- `backend-qdrant`: `README.md`
- `backend-pgvector`: `README.md`
- `chroma-sqlite-metadata-read-paths`: `CHANGELOG.md`
- `sqlite-exact-indexed-structured-fields`: `CHANGELOG.md`
- `mcp-tools-47-readme`: `README.md`
- `claude-plugin-tools-47`: `.claude-plugin/plugin.json`
- `codex-plugin-tools-47`: `.codex-plugin/plugin.json`
- `codex-plugin-metadata`: `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `.mcp.json`
- `openai-compatible-embeddings`: `README.md`
- `search-date-window`: `CHANGELOG.md`
- `hermes-memory-provider-core`: `CHANGELOG.md`
- `source-adapters-mine`: `CHANGELOG.md`
- `agent-logstream-artifact-handoffs`: `CHANGELOG.md`, `docs/rfcs/003-agent-logstream-coordination.md`
- `logstream-multi-master-sync-foundation`: `CHANGELOG.md`, `docs/rfcs/004-replicated-palace.md`
- `live-palace-hub-write-routing`: `CHANGELOG.md`, `docs/rfcs/003-agent-logstream-coordination.md`
- `read-replica-mesh-preview`: `docs/rfcs/004-replicated-palace.md`
- `multiarch-docker-image`: `README.md`
- `process-lifetime-single-writer`: `CHANGELOG.md`
- `agent-logstream-watch`: `CHANGELOG.md`
- `opt-in-release-awareness`: `README.md`, `CHANGELOG.md`, `mempalace/update_awareness.py`
- `live-hub-cli-search-forwarding`: `CHANGELOG.md`, `mempalace/hub_client.py`, `mempalace/mcp_server/__init__.py`
- `concurrent-hub-palace-reads`: `CHANGELOG.md`, `mempalace/mcp_server/__init__.py`
- `agent-logstream-topic-routing`: `mempalace/logstream.py`, `docs/rfcs/003-agent-logstream-coordination.md`
- `agent-logstream-reverse-pagination`: `mempalace/logstream.py`, `docs/rfcs/003-agent-logstream-coordination.md`
- `embeddinggemma-batch-size-override`: `CHANGELOG.md`, `mempalace/embedding.py`
- `qdrant-bounded-get-scroll`: `CHANGELOG.md`, `mempalace/backends/qdrant.py`
- `closet-search-source-index`: `CHANGELOG.md`, `mempalace/searcher/__init__.py`
- `private-palace-search-benchmark`: `benchmarks/PRIVATE_PALACE.md`
- `lightweight-mcp-pql-three-tools`: `website/guide/lightweight-mcp.md`, `mempalace/mcp_light_server.py`, `mempalace/query_parser.py`, `mempalace/cli/__init__.py`, `pyproject.toml`
- `kg-entity-candidate-temporal-buckets`: `mempalace/mcp_server/__init__.py`, `mempalace/knowledge_graph.py`
- `on-demand-logstream-coordination`: `README.md`, `CHANGELOG.md`, `integrations/shared/coordination-protocol.md`
- `optional-native-rust-exact`: `README.md`, `CHANGELOG.md`, `crates/README.md`, `mempalace/backends/rust_exact.py`
- `xdg-config-default-new-installs`: `CHANGELOG.md`, `mempalace/config.py`
- `cli-daemon-write-routing`: `CHANGELOG.md`, `mempalace/cli_write_routing.py`
- `configurable-hybrid-rank-weights`: `CHANGELOG.md`, `mempalace/searcher/ranking.py`
- `drawer-last-modified`: `CHANGELOG.md`
- `search-date-provenance`: `CHANGELOG.md`, `mempalace/searcher/__init__.py`
- `kg-timeline-pagination`: `CHANGELOG.md`, `mempalace/knowledge_graph.py`
- `dsh-plugin`: `CHANGELOG.md`, `.dsh-plugin/README.md`
- `entity-registry-no-unconfigured-network`: `CHANGELOG.md`, `mempalace/entity_registry.py`
- `diary-pagination-beyond-legacy-limit`: `CHANGELOG.md`, `mempalace/diary_ingest.py`
- `mcp-tools-47-registry`: `mempalace/mcp_server/schemas.py`, `website/guide/lightweight-mcp.md`
- `palace-audit-guided-repair`: `README.md`, `CHANGELOG.md`, `mempalace/palace_audit.py`
- `opt-in-embeddinggemma2-native-media`: `mempalace/embeddinggemma2.py`, `CHANGELOG.md`
- `external-llm-explicit-consent`: `mempalace/llm_client.py`, `CHANGELOG.md`
- `mcp-schema-argument-validation`: `mempalace/mcp_server/_guards.py`, `mempalace/mcp_server/protocol.py`
- `kg-preserved-entity-punctuation`: `mempalace/knowledge_graph.py`, `CHANGELOG.md`
- `conversation-source-fingerprints`: `mempalace/_source_state.py`, `mempalace/convo_miner.py`
- `remine-prior-text-journal`: `mempalace/revisions.py`, `mempalace/palace/writes.py`
- `antigravity-marketplace-sidecar`: `plugins/mempalace/sidecars/palace/bridge.py`
- `lightweight-mcp-hub-http`: `mempalace/mcp_light_server.py`, `mempalace/mcp_server/http.py`
- `hub-listener-verification`: `CHANGELOG.md`, `mempalace/hub_client.py`, `mempalace/daemon_forward.py`
- `hub-mine-allowed-roots`: `CHANGELOG.md`, `mempalace/mine_scope.py`
- `mcp-tool-effect-hints`: `CHANGELOG.md`, `mempalace/tool_capabilities.py`
- `provider-and-peer-credential-files`: `CHANGELOG.md`, `mempalace/secret_env.py`, `tests/test_secret_file_coverage.py`
- `append-only-transcript-reuse`: `mempalace/convo_miner.py`, `tests/test_convo_source_snapshot.py`
- `configurable-rrf-fusion`: `mempalace/config.py`, `mempalace/searcher/ranking.py`
- `cli-search-max-distance`: `mempalace/searcher/cli_search.py`, `mempalace/cli/_hub.py`
- `mine-hallway-size-cap`: `mempalace/hallways.py`, `mempalace/miner.py`
- `mcp-stored-text-instructions`: `mempalace/mcp_instructions.py`, `mempalace/mcp_light_server.py`
- `native-asset-checksums`: `.github/workflows/release-native.yml`, `scripts/write_release_checksums.py`

## Fork Stance

**Previously adopted safety.** The fork refuses raw fallback for recognized incomplete Codex rollouts, preserves malformed or unreadable entity registries, bounds entity-registry temporary-name collisions, and contains no callable Wikipedia research path. Its stdio loop answers a line that `json.loads` rejects with `ValueError` or `RecursionError` with `-32700` and keeps serving.

**Equivalent protocol behavior.** Existing tests cover diary reads beyond the former limit, malformed JSON-RPC envelopes with preserved request IDs and session continuity, and `--palace` placement before or after a subcommand. MCP imports ignore host-process arguments; executable flag parsing is owned by `dispatch.main(argv)`.

**Storage boundary.** LanceDB remains the only current backend. Rust exact search, ChromaDB, sqlite_exact, pgvector, Qdrant, hub, daemon, logstream, upstream distributed sync, JSON write-audit WAL, closets, persistent hallway and tunnel files, and replication contracts are outside this release.

**Equivalent conversation chunking.** `mempalace_code/convo_miner.py` keeps every non-blank transcript line with its line breaks: text before a turn joins that turn, long exchanges split at paragraph or line boundaries, and short units merge into a neighbour. Exchange rows are stamped `convo_turn_v3` with a source hash, so the next convos mine rebuilds rows of earlier strategies once.

**Equivalent repair lease.** `mempalace_code/cli_commands/maintenance.py` runs the full `repair` rebuild, `repair --rollback`, and `cleanup` under the installation's exclusive operation lease. Every palace writer (mine, convos mine, import, backup, and MCP writes) holds the shared side of that lease through `operation_lock.palace_write_lease`, so no drawer can be written between the rebuild's extraction and its swap.

**Deferred additions.** Ranking weights, last-modified metadata, date provenance, KG pagination, XDG default migration, and bulk drawer MCP tools require their own acceptance and migration evidence.

**Entity-name preservation.** Distinct names that collide at an existing normalized KG ID are refused before mutation. The guard covers direct entity/triple writes, synchronization, import, legacy adoption, invalidation and name-scoped reads. Case differences and surrounding whitespace still resolve together. Existing IDs and schema remain unchanged; queries use one snapshot and writers serialize their check and mutation.

**Model and plugin changes.** Upstream now selects models through `init --embedding-model`; its old onboarding module is removed. EmbeddingGemma2 and native media retrieval are optional and experimental. Its local Ollama reranker needs a local model/service, while external LLM endpoints require explicit acceptance. The fork retains its current model policy, stdio profiles and rejection of LLM reranking.

## Evidence Limits

- Upstream source/history review only; no upstream build, benchmark or interoperability run.
- The inventory covers every commit in the pinned range. The second 2026-12-25 review matched the public comparison to Git for all 36 commits and 67 paths, then reviewed the 11 merge groups by source. The 2026-12-25 review matched the new commits against the public comparison and Git history, checked all 18 merge differences by path and inspected selected implementation changes. The 2026-12-20 review checked the full inventory against Git history and inspected the changes introduced by all 12 first-parent merges. The 2026-12-19 review used the primary comparison order, parent lists, commit subjects, file inventories and selected diffs. Merge file lists can repeat paths from earlier work. The review assesses applicability to this fork without certifying upstream behavior.
- New KG regressions reproduce the old misattribution and verify atomic refusal, read snapshots, legacy adoption and concurrent writers. Independent engineering review is separate from release qualification.
- Existing source predicates and exact-wheel evidence retain their own dates and identities. A runtime change requires a rebuilt wheel and fresh affected installed acceptance before release.
- No cross-project performance or quality claim is made. Deferred and absent-owner features remain outside this release.

## Automation Policy

Static mode validates manifest shape, pins, source links, capability mappings, decisions, local predicates, inventory count and digest, document synchronization, and the README snapshot's commit and review date. Live mode adds one credential-free read of the public upstream head and fails closed on drift.

Canonical release command:

```bash
python scripts/release_preflight.py --tag vX.Y.Z --require-clean --check-live-upstream
```

## Drift Recovery

If live mode reports a different upstream head, review the exact new range, update both comparison files and the README snapshot, run the static guard and focused predicates, then retry the release preflight. Do not tag against stale evidence.

Recovery command:

```bash
python scripts/upstream_comparison_guard.py --check-live --json
```
