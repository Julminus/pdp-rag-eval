#!/usr/bin/env bash
# What's next, item 1: the default setup with one change each (--compare, --neighbours),
# made exactly as docs/results/generation-s22/structural-dense.json (the baseline): clause
# chunks, dense retrieval, no reranker, the 8k models from ollama/. Both models are unloaded
# before each run, so each generates from a fresh load. The rule that judges the results is
# in scripts/variants_table.py, committed before these ran.
set -euo pipefail
OLLAMA=${OLLAMA_HOST:-http://127.0.0.1:11434}
GEN=qwen2.5:7b-8k
JUDGE=qwen2.5:14b-8k
OUT=docs/results/variants
mkdir -p "$OUT"
unload() {
  for m in "$GEN" "$JUDGE"; do
    curl -s -o /dev/null "$OLLAMA/api/generate" -d "{\"model\": \"$m\", \"keep_alive\": 0}"
  done
}
for variant in "$@"; do  # compare, neighbours, or both
  echo "== $variant"
  unload
  uv run pdp-rag generate "--$variant" --model "ollama:$GEN" --judge "ollama:$JUDGE" \
    --num-ctx 8192 --out "$OUT/$variant.json" | grep -E "^(answerable|unanswerable) "
done
unload
