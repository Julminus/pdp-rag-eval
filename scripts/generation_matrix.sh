#!/usr/bin/env bash
# Answers and grades for every chunking x retriever x reranker cell (S22), one
# `pdp-rag generate` run each, into docs/results/generation-s22/. The 8k-context models come
# from ollama/*-8k.Modelfile (five 512-word windows don't fit Ollama's default 4,096 tokens).
# Both models are unloaded before each cell: Ollama at temperature 0 is only repeatable from
# a fresh load (measured in llm-evalkit), so every cell generates from the same state. A
# prompt that an earlier cell already sent (the same context) is answered from the cache.
# Replies are cached under data/cache, so a rerun only re-scores.
set -euo pipefail
OLLAMA=${OLLAMA_HOST:-http://127.0.0.1:11434}
GEN=qwen2.5:7b-8k
JUDGE=qwen2.5:14b-8k
OUT=docs/results/generation-s22
mkdir -p "$OUT"
unload() {
  for m in "$GEN" "$JUDGE"; do
    curl -s -o /dev/null "$OLLAMA/api/generate" -d "{\"model\": \"$m\", \"keep_alive\": 0}"
  done
}
for strategy in structural fixed-256 fixed-512; do
  for retriever in dense bm25 hybrid; do
    for rr in "" BAAI/bge-reranker-v2-m3; do
      name="$strategy-$retriever${rr:+-rerank}"
      echo "== $name"
      unload
      uv run --extra rerank pdp-rag generate --strategy "$strategy" --retriever "$retriever" \
        ${rr:+--rerank "$rr"} --model "ollama:$GEN" --judge "ollama:$JUDGE" --num-ctx 8192 \
        --out "$OUT/$name.json" | grep -E "^(answerable|unanswerable) "
    done
  done
done
