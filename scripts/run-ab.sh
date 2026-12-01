#!/usr/bin/env bash
# Interleaved A/B: alternates base / gh3150 for ROUNDS rounds, FORKS forks each, so slow drift
# (thermal state, background load) hits both variants alike. One JSON file per round and variant.
# Usage: scripts/run-ab.sh <outdir> [extra JMH args...]
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?outdir}; shift
ROUNDS=${ROUNDS:-3}; FORKS=${FORKS:-2}
export BENCH_DATA=${BENCH_DATA:-$PWD/data}
mkdir -p "$OUT"
for r in $(seq 1 "$ROUNDS"); do
  # rotate the order each round so no variant always runs first (position bias)
  read -r -a vs <<< "${VARIANTS:-base gh3150}"
  n=${#vs[@]}; ordered=()
  for i in $(seq 0 $((n - 1))); do ordered+=("${vs[$(( (i + r - 1) % n ))]}"); done
  for v in "${ordered[@]}"; do
    echo "round $r variant $v $(date +%T)"
    java -cp "overrides/$v.jar:target/benchmarks-parquet-1.18.2.jar" org.openjdk.jmh.Main \
      PageReadBenchmark -f "$FORKS" -rf json -rff "$OUT/r$r-$v.json" "$@" \
      > "$OUT/r$r-$v.log" 2>&1
    grep -h '\[variant\]' "$OUT/r$r-$v.log" | sort -u
  done
done
echo done $(date +%T)
