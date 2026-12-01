#!/usr/bin/env bash
# End-to-end A/B/C with Spark 4.3.0 from Maven Central, parquet pinned to 1.18.2 (spark/pom.xml).
# Build first: (cd spark && mvn -q compile dependency:build-classpath -Dmdep.outputFile=target/cp.txt)
# One spark-submit JVM per (round, variant, codec); variant order rotates each round.
# Usage: spark/run-e2e.sh <outdir>   env: ROUNDS (5) WARMUP (8) RUNS (10) CODECS VARIANTS
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?outdir}
# JVM flags spark-submit would add (Spark 4.3.0 launcher/JavaModuleOptions.java)
JOPTS=(-XX:+IgnoreUnrecognizedVMOptions --add-modules=jdk.incubator.vector
  --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.lang.invoke=ALL-UNNAMED
  --add-opens=java.base/java.lang.reflect=ALL-UNNAMED --add-opens=java.base/java.io=ALL-UNNAMED
  --add-opens=java.base/java.net=ALL-UNNAMED --add-opens=java.base/java.nio=ALL-UNNAMED
  --add-opens=java.base/java.util=ALL-UNNAMED --add-opens=java.base/java.util.concurrent=ALL-UNNAMED
  --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens=java.base/jdk.internal.ref=ALL-UNNAMED
  --add-opens=java.base/sun.nio.ch=ALL-UNNAMED --add-opens=java.base/sun.nio.cs=ALL-UNNAMED
  --add-opens=java.base/sun.security.action=ALL-UNNAMED --add-opens=java.base/sun.util.calendar=ALL-UNNAMED
  --add-opens=java.security.jgss/sun.security.krb5=ALL-UNNAMED -Dio.netty.tryReflectionSetAccessible=true
  --sun-misc-unsafe-memory-access=allow --enable-native-access=ALL-UNNAMED
  -Xms4g -Xmx4g -XX:+AlwaysPreTouch)
CP="spark/target/classes:$(cat spark/target/cp.txt)"
ROUNDS=${ROUNDS:-5}; WARMUP=${WARMUP:-8}; RUNS=${RUNS:-10}
read -r -a codecs <<< "${CODECS:-UNCOMPRESSED ZSTD SNAPPY}"
read -r -a vs <<< "${VARIANTS:-base gh3150 optA}"
mkdir -p "$OUT"
for r in $(seq 1 "$ROUNDS"); do
  n=${#vs[@]}
  for i in $(seq 0 $((n - 1))); do
    v=${vs[$(( (i + r - 1) % n ))]}
    for codec in "${codecs[@]}"; do
      echo "round $r variant $v codec $codec $(date +%T)"
      java "${JOPTS[@]}" -cp "overrides/$v.jar:$CP" bench.SparkScan \
        "$PWD/data" "$codec" "$WARMUP" "$RUNS" "$OUT/r$r-$v-$codec.json" \
        > "$OUT/r$r-$v-$codec.log" 2>&1
      grep -h '\[variant\]' "$OUT/r$r-$v-$codec.log" | sed 's#.*overrides/#  loaded #'
    done
  done
done
echo done $(date +%T)
