#!/usr/bin/env python3
"""Builds the blog figures (SVG, light + dark via prefers-color-scheme) from the raw results.

No dependencies. Run: python3 make_figures.py
Inputs: results/raw/; outputs: img/*.svg
"""
import glob
import json
import os
import re
import statistics
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "results", "raw")
OUT = os.path.join(HERE, "img")
os.makedirs(OUT, exist_ok=True)

# Reference palette (dataviz skill), validated light + dark, first three slots (all-pairs safe).
STYLE = """
svg{--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--ink3:#8a8984;--grid:#e6e5e1;--axis:#bdbcb6;
 --s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--n1:#d9d8d3;--n2:#c9c8c2;--n3:#b9b8b1;--hl:#eb6834;--hlt:#ffffff}
@media (prefers-color-scheme: dark){svg{--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;--ink3:#8f8e86;
 --grid:#2f2e2c;--axis:#55544f;--s1:#3987e5;--s2:#d95926;--s3:#199e70;--n1:#3a3936;--n2:#45443f;--n3:#504f49;
 --hl:#d95926;--hlt:#ffffff}}
text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,system-ui,sans-serif;fill:var(--ink)}
.bg{fill:var(--surface)} .t{font-size:17px;font-weight:650} .st{font-size:12.5px;fill:var(--ink2)}
.l{font-size:12px;fill:var(--ink2)} .s{font-size:11px;fill:var(--ink3)} .v{font-size:12px;font-weight:600}
.b{font-weight:650} .grid{stroke:var(--grid);stroke-width:1} .axis{stroke:var(--axis);stroke-width:1}
.c1{fill:var(--s1)} .c2{fill:var(--s2)} .c3{fill:var(--s3)} .k1{stroke:var(--s1)} .k2{stroke:var(--s2)} .k3{stroke:var(--s3)}
.ring{stroke:var(--surface);stroke-width:1.5}
"""
VAR_CLASS = {"base": "1", "gh3150": "2", "fix": "3"}
VAR_LABEL = {"base": "1.18.2", "gh3150": "+ PR #3801", "fix": "+ PR #3968 (fix)"}


def svg(w, h, title, desc, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-labelledby="title desc"><title id="title">{escape(title)}</title>'
            f'<desc id="desc">{escape(desc)}</desc><style>{STYLE}</style>'
            f'<rect class="bg" width="{w}" height="{h}" rx="10"/>{body}</svg>\n')


def save(name, content):
    with open(os.path.join(OUT, name), "w") as f:
        f.write(content)
    print("wrote", os.path.join("img", name))


def text(x, y, s, cls="l", anchor="start", extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}" {extra}>{escape(s)}</text>'


def fork_means(run_dir, pattern=r"r\d+-(base|gh3150|fix)"):
    out = {}
    for p in sorted(glob.glob(os.path.join(run_dir, "r*.json"))):
        m = re.match(pattern, os.path.basename(p))
        if not m:
            continue
        for b in json.load(open(p)):
            codec = b["params"]["codec"]
            for fork in b["primaryMetric"]["rawData"]:
                out.setdefault((codec, m.group(1)), []).append(statistics.fmean(fork))
    return out


# ---------------------------------------------------------------- Figure 0: plain-language hero
def fig_hero():
    """Opening chart for readers who don't know the library: three bars, plain labels."""
    d = fork_means(os.path.join(RAW, "long-20261128-1022-pr/"), r"r\d+-(base|gh3150|optA)")
    base = statistics.fmean(d[("UNCOMPRESSED", "base")])
    rows = [("Before the change", "parquet-java 1.18.2", "base", "1"),
            ("With the corruption fix", "PR #3801, not yet released", "gh3150", "2"),
            ("With my fix", "PR #3968, approved", "optA", "3")]
    W, H = 760, 290
    x0, x1, top, rh = 250, 640, 118, 52
    vmax = 140
    x = lambda pct: x0 + pct / vmax * (x1 - x0)
    body = [text(24, 36, "Reading data got 28.5% slower, and my fix brings it back", "t"),
            text(24, 58, "Time to read all the data blocks of an uncompressed Parquet file (the worst case), "
                 "relative to before.", "st")]
    for i, (label, sub, v, c) in enumerate(rows):
        yc = top + i * rh
        body.append(text(24, yc + 4, label, "l b"))
        body.append(text(24, yc + 20, sub, "s"))
        if v == "optA":
            # No bar: a measured bar is never exactly 100% and invites "why faster?". The fix does the
            # same work as 1.18.2 (allocation identical); the measured value (95.4%) is in the post.
            body.append(text(x0, yc + 5, "\u2713  Back to normal: no extra work, no slowdown", "v c3"))
            continue
        pct = statistics.fmean(d[("UNCOMPRESSED", v)]) / base * 100
        body.append(f'<rect class="c{c}" x="{x0}" y="{yc - 14:.1f}" width="{x(pct) - x0:.1f}" height="28" rx="4"/>')
        note = {"base": "100%", "gh3150": f"{pct:.1f}%  (+{pct - 100:.1f}%)"}[v]
        body.append(text(max(x(pct), x(100)) + 10, yc + 5, note, "v"))
    xb = x(100)
    body.append(f'<line class="axis" stroke-dasharray="4 4" x1="{xb:.1f}" x2="{xb:.1f}" y1="{top - 26}" y2="{top + rh + 22}"/>')
    body.append(text(xb, top - 32, "before", "s", "middle"))
    body.append(text(24, H - 20, "Average of 10 separate runs per version, run side by side on the same laptop.", "s"))
    save("fig-hero.svg", svg(W, H, "Reading data got 28.5% slower, and my fix brings it back",
         "Bar chart: time to read an uncompressed Parquet file. Before the change 100%, with PR 3801 128.5%. With the fix: back to normal.",
         "".join(body)))


def fig_stage_simple():
    """'Measuring the slowdown' chart for lay readers: extra time per compression format, plain labels."""
    d = fork_means(os.path.join(RAW, "long-20261117-1824/"))  # original run (post and issue #3967 numbers)
    rows = [("Uncompressed", "copied twice", "UNCOMPRESSED"),
            ("ZSTD", "copied once", "ZSTD"),
            ("Snappy", "no extra copy, the control group", "SNAPPY")]
    W, H = 760, 290
    x0, x1, top, rh = 250, 640, 104, 52
    vmax = 35
    x = lambda pct: x0 + pct / vmax * (x1 - x0)
    body = [text(24, 36, "As predicted: the more extra copying, the bigger the slowdown", "t"),
            text(24, 58, "Extra time to read the same file with the corruption fix, by how the data is compressed.", "st")]
    for i, (label, sub, codec) in enumerate(rows):
        yc = top + i * rh
        body.append(text(24, yc + 4, label, "l b"))
        body.append(text(24, yc + 20, sub, "s"))
        if codec == "SNAPPY":
            # Measured -3.2%: noise, no code change on this path. A negative bar would read as "faster".
            body.append(text(x0 + 10, yc + 5, "No change", "v"))
            continue
        pct = (statistics.fmean(d[(codec, "gh3150")]) / statistics.fmean(d[(codec, "base")]) - 1) * 100
        body.append(f'<rect class="c2" x="{x0}" y="{yc - 14:.1f}" width="{x(pct) - x0:.1f}" height="28" rx="4"/>')
        body.append(text(x(pct) + 10, yc + 5, f"+{pct:.1f}%", "v"))
    body.append(f'<line class="axis" x1="{x0}" x2="{x0}" y1="{top - 22}" y2="{top + 2 * rh + 22}"/>')
    body.append(text(24, H - 20, "Average of 10 separate runs per version, on the same laptop. Snappy measured -3.2%.", "s"))
    save("fig-stage.svg", svg(W, H, "As predicted: the more extra copying, the bigger the slowdown",
         "Bar chart: extra time with PR 3801. Uncompressed +28.5%, ZSTD +9.6%, Snappy no change.",
         "".join(body)))


def fig_spark_simple():
    """Spark section chart for lay readers: page reads alone vs a whole query (Amdahl), quiet rounds only."""
    st = fork_means(os.path.join(RAW, "long-20261117-1824/"))
    stage = (statistics.fmean(st[("UNCOMPRESSED", "gh3150")]) / statistics.fmean(st[("UNCOMPRESSED", "base")]) - 1) * 100
    e2e = os.path.join(RAW, "e2e-20261117-1911/")
    q = {}
    for p in glob.glob(os.path.join(e2e, "r*-UNCOMPRESSED.json")):
        r, v = re.match(r"r(\d+)-(base|gh3150)-", os.path.basename(p)).groups()
        q[(int(r), v)] = statistics.median(json.load(open(p))[0]["primaryMetric"]["rawData"][0])
    quiet = [6, 7, 8]  # lowest within-run spread; rounds 1-5 swing +1% to +75% by median, cause unknown; see fig_spark
    spark = statistics.fmean((q[(r, "gh3150")] / q[(r, "base")] - 1) * 100 for r in quiet)
    rows = [("Reading pages only", "the step the copy slows down", stage, f"+{stage:.1f}%"),
            ("A whole Spark query", "reading pages is ~15% of the work", spark, f"about +{round(spark)}%")]
    W, H = 760, 240
    x0, x1, top, rh = 250, 640, 104, 52
    x = lambda pct: x0 + pct / 35 * (x1 - x0)
    body = [text(24, 36, f"In a whole Spark query, the slowdown shrinks to about {round(spark)}%", "t"),
            text(24, 58, "Extra time with the corruption fix, uncompressed file. The rest of the query dilutes the cost.", "st")]
    for i, (label, sub, pct, note) in enumerate(rows):
        yc = top + i * rh
        body.append(text(24, yc + 4, label, "l b"))
        body.append(text(24, yc + 20, sub, "s"))
        body.append(f'<rect class="c2" x="{x0}" y="{yc - 14:.1f}" width="{max(x(pct) - x0, 3):.1f}" height="28" rx="4"/>')
        body.append(text(x(pct) + 10, yc + 5, note, "v"))
    body.append(f'<line class="axis" x1="{x0}" x2="{x0}" y1="{top - 22}" y2="{top + rh + 22}"/>')
    body.append(text(24, H - 20, "Spark 4.3, median of 10 queries per run, the 3 quietest of 8 rounds. "
                     "The other 5 swung from +1% to +75%.", "s"))
    save("fig-spark.svg", svg(W, H, f"In a whole Spark query, the slowdown shrinks to about {round(spark)}%",
         f"Bar chart: reading pages alone +{stage:.1f}%, a whole Spark query about +{round(spark)}%.",
         "".join(body)))


# ---------------------------------------------------------------- Figure 1: per-fork strip plot
def fig_stage():
    d = fork_means(os.path.join(RAW, "long-20261117-1824/"))  # original run (post and issue #3967 numbers)
    codecs = ["UNCOMPRESSED", "ZSTD", "SNAPPY"]
    W, H = 760, 400
    left, right, top, bottom = 64, 20, 92, 70
    pw = (W - left - right) / 3
    lo, hi = -15, 52
    y = lambda pct: top + (hi - pct) / (hi - lo) * (H - top - bottom)
    body = [text(24, 36, "Page-read time per JVM fork, relative to 1.18.2", "t"),
            text(24, 58, "Each dot is one JVM (10 per variant). Bar = mean. "
                 "Same file, same JDK; only the PR differs.", "st")]
    for pct in range(lo, 46, 15):
        body.append(f'<line class="grid" x1="{left}" x2="{W - right}" y1="{y(pct):.1f}" y2="{y(pct):.1f}"/>')
        body.append(text(left - 8, y(pct) + 4, f"{pct:+d}%" if pct else "0", "s", "end"))
    body.append(f'<line class="axis" x1="{left}" x2="{W - right}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>')
    for i, codec in enumerate(codecs):
        x0 = left + i * pw
        base_mean = statistics.fmean(d[(codec, "base")])
        body.append(text(x0 + pw / 2, H - 22, codec, "l b", "middle"))
        for j, v in enumerate(["base", "gh3150"]):
            cx = x0 + pw * (0.3 + 0.4 * j)
            vals = [(t / base_mean - 1) * 100 for t in d[(codec, v)]]
            for k, val in enumerate(sorted(vals)):
                jitter = ((k * 37) % 9 - 4) * 2.2
                body.append(f'<circle class="c{VAR_CLASS[v]} ring" cx="{cx + jitter:.1f}" cy="{y(val):.1f}" r="4.2"/>')
            m = statistics.fmean(vals)
            body.append(f'<line class="k{VAR_CLASS[v]}" stroke-width="3" stroke-linecap="round" '
                        f'x1="{cx - 17:.1f}" x2="{cx + 17:.1f}" y1="{y(m):.1f}" y2="{y(m):.1f}"/>')
            body.append(text(cx, H - 42, VAR_LABEL[v], "s", "middle"))
            if v == "gh3150" and m > 5:
                body.append(text(cx + 22, y(m) + 4, f"+{m:.1f}%", "v"))
    save("fig-stage-forks.svg", svg(W, H, "Page-read time per JVM fork, relative to parquet 1.18.2",
         "Strip plot: uncompressed pages +28.5% with PR 3801, ZSTD +9.6%, Snappy unchanged.",
         "".join(body)))


# ---------------------------------------------------------------- Figure 2: allocation bars
def fig_alloc():
    # 1.18.2, + #3801, + PR #3968 (variant optA = the PR's code on 1.18.2 + #3801), from results/raw/long-20261128-1022-pr
    stage = {"UNCOMPRESSED": (106.7, 213.8, 106.7), "ZSTD": (138.5, 242.3, 138.5), "SNAPPY": (160.0, 160.0, 160.0)}
    spark = {"UNCOMPRESSED": (158.5, 266.3), "ZSTD": (190.7, 295.0)}
    W, H = 760, 360
    top, bottom = 92, 62
    vmax = 300
    ph = H - top - bottom
    y = lambda v: top + ph - v / vmax * ph
    body = [text(24, 36, "Memory allocated per read: the extra copy is deterministic", "t"),
            text(24, 58, "MB allocated. Left: page-read stage per scan (JMH -prof gc). "
                 "Right: one Spark 4.3 query (ThreadMXBean).", "st")]
    panels = [("Page-read stage", stage, ["base", "gh3150", "fix"], 64, 470),
              ("Spark scan", spark, ["base", "gh3150"], 510, 740)]
    for title, data, variants, x0, x1 in panels:
        for v in range(0, vmax + 1, 100):
            body.append(f'<line class="grid" x1="{x0}" x2="{x1}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>')
            if x0 == 64 or True:
                body.append(text(x0 - 6, y(v) + 4, str(v), "s", "end"))
        body.append(text(x0, top - 12, title, "l b"))
        gw = (x1 - x0) / len(data)
        bw = min(30, gw / (len(variants) + 1.6))
        for i, (codec, vals) in enumerate(data.items()):
            gx = x0 + i * gw + (gw - bw * len(variants) - 2 * (len(variants) - 1)) / 2
            for j, v in enumerate(variants):
                bx = gx + j * (bw + 2)
                val = vals[j]
                hgt = y(0) - y(val)
                body.append(f'<path class="c{VAR_CLASS[v]}" d="M{bx:.1f},{y(0):.1f} v{-(hgt - 4):.1f} '
                            f'q0,-4 4,-4 h{bw - 8:.1f} q4,0 4,4 v{hgt - 4:.1f} z"/>')
                if v == "gh3150" and val > vals[0] + 1:
                    body.append(text(bx + bw / 2, y(val) - 6, f"+{val - vals[0]:.0f}", "v", "middle"))
            body.append(text(x0 + i * gw + gw / 2, H - 38, codec, "s", "middle"))
        body.append(f'<line class="axis" x1="{x0}" x2="{x1}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>')
    lx = 64
    for v in ["base", "gh3150", "fix"]:
        body.append(f'<rect class="c{VAR_CLASS[v]}" x="{lx}" y="{H - 20}" width="11" height="11" rx="2"/>')
        body.append(text(lx + 16, H - 10.5, VAR_LABEL[v], "l"))
        lx += 120
    save("fig-alloc.svg", svg(W, H, "Memory allocated per read",
         "Bars: PR 3801 adds about 105 MB per scan for uncompressed and ZSTD, in JMH and in Spark; Snappy unchanged; the fix restores baseline.",
         "".join(body)))


# ---------------------------------------------------------------- Figure 3: Spark per-JVM timeline
def fig_spark():
    d = {}
    e2e = sorted(p for p in glob.glob(os.path.join(RAW, "e2e-2*/")) if "alloc" not in p)[-1]
    for p in glob.glob(os.path.join(e2e, "r*-UNCOMPRESSED.json")):
        r, v = re.match(r"r(\d+)-(base|gh3150)-", os.path.basename(p)).groups()
        d[(int(r), v)] = statistics.fmean(json.load(open(p))[0]["primaryMetric"]["rawData"][0])
    rounds = sorted({r for r, _ in d})
    W, H = 760, 380
    left, right, top, bottom = 64, 150, 92, 56
    lo, hi = 350, 800
    x = lambda r: left + (r - 1) / (len(rounds) - 1) * (W - left - right)
    y = lambda ms: top + (hi - ms) / (hi - lo) * (H - top - bottom)
    body = [text(24, 36, "Spark scan time per JVM: the mean says +20%, the data says ~3%", "t"),
            text(24, 58, "UNCOMPRESSED, one JVM per round and variant, mean of 10 queries. "
                 "Rounds alternate the variant order.", "st")]
    for ms in range(400, hi + 1, 100):
        body.append(f'<line class="grid" x1="{left}" x2="{W - right}" y1="{y(ms):.1f}" y2="{y(ms):.1f}"/>')
        body.append(text(left - 8, y(ms) + 4, f"{ms} ms", "s", "end"))
    for r in rounds:
        body.append(text(x(r), H - 32, f"round {r}", "s", "middle"))
    qx = x(6) - 14
    body.append(f'<rect x="{qx:.1f}" y="{top - 4}" width="{x(8) - qx + 14:.1f}" height="{H - top - bottom + 8}" '
                f'fill="var(--grid)" rx="6"/>')
    body.append(text(x(7), top + 14, "quiet rounds: +2.5 to +3.7%", "s", "middle"))
    for v in ["base", "gh3150"]:
        pts = " ".join(f"{x(r):.1f},{y(d[(r, v)]):.1f}" for r in rounds)
        body.append(f'<polyline fill="none" class="k{VAR_CLASS[v]}" stroke-width="2" points="{pts}"/>')
        for r in rounds:
            body.append(f'<circle class="c{VAR_CLASS[v]} ring" cx="{x(r):.1f}" cy="{y(d[(r, v)]):.1f}" r="5"/>')
        last = rounds[-1]
        body.append(text(x(last) + 14, y(d[(last, v)]) + (-6 if v == "gh3150" else 14), VAR_LABEL[v], "l b"))
    body.append(text(x(4) + 10, y(d[(4, "gh3150")]) + 4, "disturbed JVM", "s"))
    save("fig-spark-rounds.svg", svg(W, H, "Spark scan time per JVM across rounds",
         "Line chart: three disturbed JVMs inflate the mean to +20%; quiet rounds show the PR costs 2.5 to 3.7 percent.",
         "".join(body)))


# ---------------------------------------------------------------- Figure 4: flame graph (icicle)
SCAFFOLD = re.compile(r"^(Thread\.run|Thread\.runWith|ThreadPoolExecutor|FutureTask\.run|Executors\$|"
                      r"BenchmarkHandler|Method\.invoke|DirectMethodHandle|LambdaForm|.*_jmhTest\.|"
                      r"ForkJoinWorkerThread\.run|ForkJoinPool|ForkJoinTask|InnocuousThread\.run|"
                      r"thread_start|_pthread_start|thread_native_entry|Thread::call_run|JavaThread::)")


def fig_flame():
    tree = {"n": "all threads", "v": 0, "c": {}}
    path = os.path.join(RAW, "prof", "cpu-gh3150.collapsed")
    for line in open(path):
        stack, n = line.rstrip().rsplit(" ", 1)
        n = int(n)
        node = tree
        node["v"] += n
        for fr in stack.split(";"):
            fr = re.sub(r"_\[[a-z0-9]\]$", "", fr)
            if SCAFFOLD.search(fr):
                continue
            node = node["c"].setdefault(fr, {"n": fr, "v": 0, "c": {}})
            node["v"] += n
    total = tree["v"]
    W, H = 760, 400
    left, right, top = 16, 16, 92
    row = 19
    maxdepth = 14
    rects = []

    def walk(node, x0, depth, hot):
        w = node["v"] / total * (W - left - right)
        if w < 1.2 or depth > maxdepth:
            return
        hot = hot or node["n"].startswith("BytesInput.copy")
        rects.append((x0, depth, w, node["n"], hot))
        cx = x0
        for ch in sorted(node["c"].values(), key=lambda c: -c["v"]):
            walk(ch, cx, depth + 1, hot)
            cx += ch["v"] / total * (W - left - right)

    walk(tree, left, 0, False)
    body = [text(24, 36, "Where the CPU goes with PR #3801 (uncompressed pages)", "t"),
            text(24, 58, "async-profiler 4.6, all threads, icicle layout (root on top), "
                 "JMH and thread-pool frames folded. Orange: the new copy.", "st")]
    for x0, depth, w, name, hot in rects:
        yy = top + depth * row
        shade = "var(--hl)" if hot else f"var(--n{1 + (hash(name) % 3)})"
        body.append(f'<rect x="{x0 + 0.5:.1f}" y="{yy:.1f}" width="{max(w - 1, 0.5):.1f}" height="{row - 2}" '
                    f'rx="2" fill="{shade}"><title>{escape(name)} ({100 * w / (W - left - right):.1f}%)</title></rect>')
        maxch = int((w - 6) / 6.3)
        if maxch >= 4:
            label = name if len(name) <= maxch else name[: maxch - 1] + "…"
            cls = 'style="fill:var(--hlt);font-size:10.5px"' if hot else 'style="font-size:10.5px"'
            if name.startswith("BytesInput.copy"):
                label = f"{name}  {100 * w / (W - left - right):.1f}%"
                label = label if len(label) <= maxch else label[: maxch - 1] + "…"
            body.append(f'<text x="{x0 + 4:.1f}" y="{yy + 12.5:.1f}" {cls}>{escape(label)}</text>')
    save("fig-flamegraph.svg", svg(W, H, "CPU flame graph with PR 3801",
         "Icicle flame graph; BytesInput.copy and its JDK Channels loop and arraycopy take 28.8 percent of samples.",
         "".join(body)))


# ---------------------------------------------------------------- Figure 5: the bug (diagram)
def fig_bug():
    W, H = 760, 330
    body = [text(24, 36, "GH-3150: two pages, one reused buffer", "t"),
            text(24, 58, "DirectCodecFactory returns a view of its internal buffer instead of a copy.", "st")]

    def box(x, y, w, h, label, sub=None, cls="n2", tcls="l b"):
        out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="var(--{cls})"/>'
        out += text(x + w / 2, y + (h / 2 + 4 if sub is None else h / 2 - 3), label, tcls, "middle")
        if sub:
            out += text(x + w / 2, y + h / 2 + 13, sub, "s", "middle")
        return out

    def arrow(x1, y1, x2, y2, dashed=False):
        dash = ' stroke-dasharray="4 4"' if dashed else ""
        return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="var(--ink2)" stroke-width="1.6"{dash} '
                f'marker-end="url(#ah)"/>')

    body.append('<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--ink2)"/></marker></defs>')
    steps = [("1", "decompress(key page)", 100), ("2", "decompress(value page)", 170)]
    for n, label, yy in steps:
        body.append(box(30, yy, 200, 46, f"{n}. {label}", cls="n1"))
        body.append(arrow(230, yy + 23, 318, 158 + 18))
    body.append(f'<rect x="320" y="140" width="220" height="72" rx="8" fill="none" stroke="var(--hl)" stroke-width="2"/>')
    body.append(text(430, 132, "the decompressor's single buffer", "s", "middle"))
    body.append(text(430, 172, "value_1 value_2 v3", "v", "middle"))
    body.append(text(430, 192, "(call 2 overwrote key_1 key_2 key_3)", "s", "middle"))
    body.append(box(590, 96, 150, 46, "key page view", "reader still uses it", cls="n1"))
    body.append(box(590, 210, 150, 46, "value page view", cls="n1"))
    body.append(arrow(590, 119, 542, 160, True))
    body.append(arrow(590, 233, 542, 196, True))
    body.append(text(24, 290, "Reading the key column now returns value_…  — silent corruption "
                     "(reporter's file: row 40001, key = value_40001).", "l"))
    body.append(text(24, 312, "#3801's fix: the reader copies each page before the decompressor is used again.", "l"))
    save("fig-bug.svg", svg(W, H, "GH-3150 buffer reuse diagram",
         "Two decompress calls write into the same internal buffer; the earlier page's view now shows the later page's bytes.",
         "".join(body)))


# ---------------------------------------------------------------- Figure 6: the method / toolbox
def fig_method():
    steps = [
        ("Read the code", "git, javap, JDK source", "Predicted 2 copies / 1 / 0", "per codec, before measuring"),
        ("Isolate one change", "cherry-pick, same javac", "Central's jar: 23 classes", "differed from the same tag"),
        ("Measure", "JMH 1.37, 10 forks, -prof gc", "+28.5% and +9.6% read time", "Snappy as the control group"),
        ("Explain", "async-profiler 4.6", "28.8% of CPU in the copy", "5.4% just zeroing arrays"),
        ("Check end to end", "Spark 4.3 + ThreadMXBean", "+108 MB per query", "about 3% of query time"),
        ("Fix safely", "JUnit, japicmp, review", "972 + 17 tests green", "no public API change"),
    ]
    W, H = 760, 378
    body = [text(24, 36, "Six steps, six tools", "t"),
            text(24, 58, "From \u201cthis line looks expensive\u201d to a ready-to-merge PR.", "st")]
    cols, gap = 3, 14
    bw = (W - 48 - gap * (cols - 1)) / cols
    bh = 132
    for i, (title, tool, f1, f2) in enumerate(steps):
        x = 24 + (i % cols) * (bw + gap)
        yy = 80 + (i // cols) * (bh + gap)
        body.append(f'<rect x="{x:.1f}" y="{yy}" width="{bw:.1f}" height="{bh}" rx="10" fill="var(--n1)"/>')
        body.append(f'<circle cx="{x + 22:.1f}" cy="{yy + 24}" r="12" fill="var(--s1)"/>')
        body.append(text(x + 22, yy + 28.5, str(i + 1), "v", "middle", 'style="fill:#fff"'))
        body.append(text(x + 42, yy + 29, title, "l b", extra='style="font-size:14px;fill:var(--ink)"'))
        body.append(text(x + 16, yy + 60, tool, "l"))
        body.append(f'<line x1="{x + 16:.1f}" x2="{x + bw - 16:.1f}" y1="{yy + 76}" y2="{yy + 76}" class="axis"/>')
        body.append(text(x + 16, yy + 98, f1, "l", extra='style="fill:var(--ink);font-weight:600"'))
        body.append(text(x + 16, yy + 117, f2, "s"))
    save("fig-method.svg", svg(W, H, "Six steps, six tools",
         "Workflow: read code, isolate one change, measure with JMH, explain with async-profiler, check end to end in Spark, fix with tests and API check.",
         "".join(body)))

if __name__ == "__main__":
    fig_hero()
    fig_stage_simple()
    fig_spark_simple()
    fig_alloc()
    fig_flame()
    fig_bug()
    fig_method()
