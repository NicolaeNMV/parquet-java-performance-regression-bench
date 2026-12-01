#!/usr/bin/env bash
# Builds three variants of the parquet-hadoop classes involved, with the same JDK:
#   overrides/base.jar    parquet-java 1.18.2
#   overrides/gh3150.jar  1.18.2 + PR #3801 (the corruption fix, commit f045e39b)
#   overrides/optA.jar    1.18.2 + PR #3801 + PR #3968 (the fix from the post)
# Each jar goes first on the classpath, so runs differ only in these classes.
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
UP=${UPSTREAM:-$HERE/upstream}
MVN_FLAGS="-q -B -pl parquet-hadoop package -DskipTests -Dmaven.javadoc.skip -Drat.skip -Dspotless.check.skip -Djapicmp.skip -Denforcer.skip"
mkdir -p "$UP" "$HERE/overrides"
[ -d "$UP/parquet-java" ] || git clone --filter=blob:none https://github.com/apache/parquet-java.git "$UP/parquet-java"
cd "$UP/parquet-java"
for v in base gh3150 optA; do
  D=$UP/parquet-1.18.2-$v
  if [ ! -d "$D" ]; then
    git worktree add --detach "$D" apache-parquet-1.18.2
    [ $v = base ] || (cd "$D" && git -c user.name=bench -c user.email=bench@localhost cherry-pick f045e39b)
    [ $v = optA ] && (cd "$D" && git apply "$HERE/patches/pr3968-on-1.18.2.patch")
  fi
  (cd "$D" && mvn $MVN_FLAGS)
  tmp=$(mktemp -d)
  (cd "$tmp" && unzip -q "$D/parquet-hadoop/target/parquet-hadoop-1.18.2.jar" \
      'org/apache/parquet/hadoop/ColumnChunkPageReadStore*.class' \
      'org/apache/parquet/hadoop/DirectCodecFactory*.class' \
      'org/apache/parquet/hadoop/CodecFactory*.class' && jar cf "$HERE/overrides/$v.jar" org)
  rm -rf "$tmp"
  echo "built overrides/$v.jar"
done
