"""Attribute embedding RSS and ablate supported FastEmbed options in a fresh process.

Use the installed wheel's Python outside the checkout. Experimental option injection
is confined to this process; it does not modify the installed wheel or model cache.
"""

from __future__ import annotations

import argparse
import gc
import importlib
import importlib.metadata
import json
import time
from pathlib import Path

from remote_memory_bench import QUERIES, memory


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads", type=int)
    parser.add_argument("--no-arena", action="store_true")
    parser.add_argument("--vectors", required=True)
    parser.add_argument("--fixture", required=True)
    args = parser.parse_args()

    def snapshot(stage: str, elapsed: float | None = None) -> None:
        import os

        print(json.dumps({"stage": stage, "elapsed_s": elapsed, **memory(os.getpid())}), flush=True)

    snapshot("python")
    for name in (
        "mempalace_code.storage",
        "numpy",
        "pyarrow",
        "lancedb",
        "onnxruntime",
        "tokenizers",
        "fastembed",
    ):
        importlib.import_module(name)
        snapshot(name)

    import fastembed
    import numpy as np
    from fastembed.common.onnx_model import OnnxModel
    from fastembed.text.onnx_text_model import OnnxTextModel

    from mempalace_code import storage
    from mempalace_code.storage import _FastEmbedder

    assert "site-packages" in str(Path(storage.__file__)), "use the installed wheel"
    print(
        json.dumps(
            {
                "versions": {
                    name: importlib.metadata.version(name)
                    for name in ("mempalace-code", "fastembed", "onnxruntime", "lancedb", "pyarrow")
                }
            }
        ),
        flush=True,
    )
    load_onnx = OnnxModel._load_onnx_model
    load_tokenizer = OnnxTextModel._load_tokenizer

    def observed_onnx(self, *args, **kwargs):
        snapshot("before_onnx_session")
        result = load_onnx(self, *args, **kwargs)
        snapshot("after_onnx_session")
        return result

    def observed_tokenizer(self, *args, **kwargs):
        result = load_tokenizer(self, *args, **kwargs)
        snapshot("after_tokenizer_loaded")
        return result

    OnnxModel._load_onnx_model = observed_onnx
    OnnxTextModel._load_tokenizer = observed_tokenizer
    constructor = fastembed.TextEmbedding

    def experimental_options(**kwargs):
        if args.threads is not None:
            kwargs["threads"] = args.threads
        if args.no_arena:
            kwargs["enable_cpu_mem_arena"] = False
        return constructor(**kwargs)

    fastembed.TextEmbedding = experimental_options
    start = time.monotonic()
    embedder = _FastEmbedder(local_files_only=True)
    snapshot("model_loaded", time.monotonic() - start)
    for index, query in enumerate(QUERIES):
        start = time.monotonic()
        embedder.compute_source_embeddings([query])
        if index in (0, 19):
            snapshot(f"search_{index + 1}", time.monotonic() - start)
    texts = json.loads(Path(args.fixture).read_text())["texts"] + QUERIES
    vectors = embedder.compute_source_embeddings(texts)
    np.save(args.vectors, np.array(vectors))
    snapshot("fixed_input_batch")
    del embedder
    gc.collect()
    snapshot("model_released")
    from mempalace_code.mcp.tools import search

    reclaim = getattr(search, "_release_search_memory", None)
    if reclaim is not None:
        reclaim()
        snapshot("allocator_reclaimed")


if __name__ == "__main__":
    main()
