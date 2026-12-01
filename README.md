# Benchmarks behind "Preventing a 28% regression in the parquet-java library"

Needs JDK 25, Maven, git, Python 3; async-profiler 4.6 for the flame graph. Run from this folder.

```bash
scripts/build-overrides.sh                 # clones parquet-java, builds the three variants
mvn -q package -DskipTests                 # builds the JMH benchmark jar
java -cp target/benchmarks-parquet-1.18.2.jar bench.GenerateFiles data 2000000
(cd spark && mvn -q compile dependency:build-classpath -Dmdep.outputFile=target/cp.txt)
```

Then run the command shown under each chart in [the post](https://namolovan.com/blog/parquet-java-performance-regression/). `results/raw/` has the data behind the
published charts; `python3 make_figures.py` redraws them from it. Memory numbers in the memory
chart are typed into `fig_alloc()` from `compare.py` output and the Spark logs.

Variants: `base` (1.18.2), `gh3150` (+ PR #3801), `optA` (+ PR #3968). The published runs replaced
`CodecFactory` only in `optA`; this kit replaces it in all three, so the variants are built alike.

| What | Where |
|---|---|
| JMH benchmark, test-file generator | `src/main/java/bench/` |
| Builds the three parquet-java variants | `scripts/build-overrides.sh` |
| Interleaved benchmark runner, comparison with confidence intervals | `scripts/run-ab.sh`, `scripts/compare.py` |
| async-profiler flame graph | `scripts/profile.sh` |
| Spark end-to-end test | `spark/` |
| PR #3968 applied to 1.18.2 | `patches/` |
| Raw results and chart generator | `results/raw/`, `make_figures.py` |

One Spark process out of ten allocated far more than the rest when these steps were re-tested (ZSTD,
519 MB instead of about 295 MB), cause unknown, so run more than one.

Licensed under Apache-2.0. `patches/` is a change to Apache parquet-java, also Apache-2.0.
