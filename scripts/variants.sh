#!/usr/bin/env bash
# What's next, items 1 and 2: the default setup with one change each (--compare, --neighbours,
# --sentences, --cited-sentences, --cite-pasal-1, --calibrate-refusal, --control-sentence), or
# `default` for no change, made exactly as
# docs/results/generation-s22/structural-dense.json (the baseline): clause chunks, dense
# retrieval, no reranker (with RERANK=1, the reranker on instead), the 8k models from
# ollama/. Both models are unloaded before each run, so each generates from a fresh load
# (a prompt an earlier run already sent is answered from the reply cache). The rules that
# judge the results are in scripts/variants_table.py, sentences_table.py, heldout_table.py,
# pasal_1_prompt_table.py and refusal_prompt_table.py, each committed before its runs.
# OUT and CACHE choose where reports and replies go (sentences_table.py says how it ran);
# GOLDEN another question file and RERANK=1 the matrix's pick, the reranker on
# (heldout_table.py, S24f).
set -euo pipefail
OLLAMA=${OLLAMA_HOST:-http://127.0.0.1:11434}
GEN=qwen2.5:7b-8k
JUDGE=qwen2.5:14b-8k
OUT=${OUT:-docs/results/variants}
CACHE=${CACHE:-data/cache}
extra=()
[ -n "${GOLDEN:-}" ] && extra+=(--golden "$GOLDEN")
[ -n "${RERANK:-}" ] && extra+=(--rerank BAAI/bge-reranker-v2-m3)
mkdir -p "$OUT"
if [ -n "${RERANK:-}" ]; then  # the reranker's scores first, in their own process (no torch later)
  uv run --extra rerank python scripts/rerank_cache.py "${GOLDEN:-data/golden/questions.yaml}" \
    "$CACHE"
fi
unload() {
  for m in "$GEN" "$JUDGE"; do
    curl -s -o /dev/null "$OLLAMA/api/generate" -d "{\"model\": \"$m\", \"keep_alive\": 0}"
  done
}
for variant in "$@"; do  # default, compare, neighbours, sentences, cited-sentences, cite-pasal-1,
  # calibrate-refusal, control-sentence
  echo "== $variant"
  flag=()
  [ "$variant" = default ] || flag=("--$variant")
  unload
  uv run ${RERANK:+--extra rerank} pdp-rag generate ${flag[@]+"${flag[@]}"} \
    ${extra[@]+"${extra[@]}"} --model "ollama:$GEN" --judge "ollama:$JUDGE" --num-ctx 8192 \
    --cache "$CACHE" --out "$OUT/$variant.json" | grep -E "^(answerable|unanswerable) "
done
unload
