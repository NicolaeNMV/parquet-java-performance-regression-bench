#!/usr/bin/env bash
# CPU profile of one variant with async-profiler, as a flame graph and as collapsed stacks.
# Usage: AP=/path/to/async-profiler-4.6 scripts/profile.sh [variant]
set -euo pipefail
cd "$(dirname "$0")/.."
V=${1:-gh3150}; AP=${AP:?set AP to the async-profiler directory}
LIB=$(ls "$AP"/lib/libasyncProfiler.* | head -1); P=${OUT:-results/raw/prof-mine}
export BENCH_DATA=${BENCH_DATA:-$PWD/data}
mkdir -p "$P"; rm -rf "${P:?}/$V"
java -cp "overrides/$V.jar:target/benchmarks-parquet-1.18.2.jar" org.openjdk.jmh.Main \
  PageReadBenchmark -p codec=UNCOMPRESSED -f 1 -wi 5 -w 1 -i 10 -r 1 \
  -prof "async:libPath=$LIB;output=jfr;event=cpu;alloc=262144;interval=1000000;dir=$P/$V"
JFR=$(ls "$P/$V"/*/jfr-cpu.jfr)
"$AP/bin/jfrconv" --cpu --simple --norm --title "CPU, UNCOMPRESSED, $V" "$JFR" "$P/cpu-$V.html"
"$AP/bin/jfrconv" --cpu --simple --norm -o collapsed "$JFR" "$P/cpu-$V.collapsed"
awk '{n=$NF; t+=n} /BytesInput.copy/{c+=n} END{printf "BytesInput.copy: %.1f%% of CPU samples\n", 100*c/t}' "$P/cpu-$V.collapsed"
