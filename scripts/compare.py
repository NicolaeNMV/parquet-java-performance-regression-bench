#!/usr/bin/env python3
"""Compare base vs gh3150 from run-ab.sh JSON output.

Each JMH fork is one sample (iterations within a fork share JIT/GC/heap state, so they are not
independent). Reports per-variant mean of fork means, the ratio gh3150/base, and a 95% bootstrap
CI of that ratio, resampling forks within each variant. Also reports allocation per op.
Usage: compare.py <outdir>
"""
import glob, json, random, statistics, sys, os

out = sys.argv[1]
forks = {}   # (codec, variant) -> [fork mean ms]
alloc = {}   # (codec, variant) -> B/op
for path in sorted(glob.glob(os.path.join(out, "r*-*.json"))):
    variant = __import__("re").match(r"r\d+-(base|gh3150|fix|optA)", os.path.basename(path)).group(1)
    for b in json.load(open(path)):
        codec = b["params"]["codec"]
        for fork in b["primaryMetric"]["rawData"]:
            forks.setdefault((codec, variant), []).append(statistics.fmean(fork))
        sec = b.get("secondaryMetrics", {}).get("gc.alloc.rate.norm")
        if sec:
            alloc.setdefault((codec, variant), []).append(sec["score"])

def boot_ratio(a, b, n=20000, seed=1):
    rnd = random.Random(seed)
    rs = sorted(statistics.fmean(rnd.choices(b, k=len(b))) / statistics.fmean(rnd.choices(a, k=len(a)))
                for _ in range(n))
    return rs[int(0.025 * n)], rs[int(0.975 * n)]

variants = [v for v in ["base", "gh3150", "fix", "optA"] if any(k[1] == v for k in forks)]
print(f"{'codec':<13}{'variant':<8}{'mean ms':>9}{'vs base':>9}{'95% CI':>18}{'forks':>6}{'alloc MB/op':>13}")
for codec in ["UNCOMPRESSED", "SNAPPY", "ZSTD"]:
    a = forks.get((codec, "base"))
    if not a:
        continue
    for v in variants:
        b = forks.get((codec, v))
        if not b:
            continue
        mb = statistics.fmean(b)
        ratio = ci = ""
        if v != "base":
            lo, hi = boot_ratio(a, b)
            ratio, ci = f"{mb / statistics.fmean(a):.3f}", f"[{lo:.3f}, {hi:.3f}]"
        al = f"{statistics.fmean(alloc[(codec, v)]) / 1e6:.1f}" if (codec, v) in alloc else ""
        print(f"{codec if v == 'base' else '':<13}{v:<8}{mb:>9.1f}{ratio:>9}{ci:>18}{len(b):>6}{al:>13}")
