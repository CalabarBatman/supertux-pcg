"""
Expressive range analysis (level generator evaluation).

Measures every level in the grid and shows what kinds of levels the generator
produces (Smith and Whitehead 2010, Horn et al. 2014). Metrics are in metrics.py.

    python -m pcg.evaluate.expressive_range [--budget SECONDS]

Writes evaluation/level_gen/expressive_range/:
    levels.csv                        one row per level with every metric
    summary.md                        tables for the report
    Evaluation_Briefing.md            what the evaluation is and how to rerun it
    figures/heatmap_leniency_linearity.png   expressive range per theme
    figures/scatter_leniency_density.png     expressive range coloured by difficulty
"""
import argparse
import statistics as st

from pcg.evaluate.common import DIFFS, THEMES, level_grid, out_dir, write_csv
from pcg.evaluate.metrics import ncd

METRICS = ("leniency", "linearity", "density", "novelty", "pattern_variety", "height_range")


def rows_from(records):
    rows = [{"level": r["level"], "theme": r["theme"], "difficulty": r["difficulty"],
             "seed": r["seed"], **r["metrics"]} for r in records]
    # novelty: mean compression distance to the other seeds with the same settings
    for row, rec in zip(rows, records):
        others = [o["profile"] for o in records if o is not rec and o["theme"] == rec["theme"]
                  and o["difficulty"] == rec["difficulty"]]
        row["novelty"] = round(st.mean(ncd(rec["profile"], o) for o in others), 4) if others else 0.0
    # leniency scaled to 0..1 over the whole dataset
    lo = min(r["leniency_raw"] for r in rows)
    hi = max(r["leniency_raw"] for r in rows)
    for r in rows:
        r["leniency"] = round((r["leniency_raw"] - lo) / ((hi - lo) or 1), 4)
    return rows


def plots(rows, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figs = out / "figures"
    figs.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for ax, theme in zip(axes, THEMES):
        rs = [r for r in rows if r["theme"] == theme]
        h = ax.hist2d([r["leniency"] for r in rs], [r["linearity"] for r in rs],
                      bins=12, range=[[0, 1], [0.5, 1]], cmap="Blues")
        ax.set_title(f"{theme} (n={len(rs)})")
        ax.set_xlabel("leniency (0 harsh, 1 forgiving)")
    axes[0].set_ylabel("linearity")
    fig.colorbar(h[3], ax=axes, label="levels")
    fig.suptitle("Expressive range: leniency vs linearity")
    fig.savefig(figs / "heatmap_leniency_linearity.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4.5))
    sc = ax.scatter([r["leniency"] for r in rows], [r["density"] for r in rows],
                    c=[r["difficulty"] for r in rows], cmap="viridis", s=18)
    fig.colorbar(sc, label="requested difficulty")
    ax.set_xlabel("leniency")
    ax.set_ylabel("density (platforms per 100 tiles)")
    ax.set_title("Expressive range by difficulty")
    fig.savefig(figs / "scatter_leniency_density.png", dpi=140, bbox_inches="tight")
    plt.close(fig)


def summary(rows, failures, out):
    L = ["# Expressive range (level generator)\n",
         f"{len(rows)} levels ({len(THEMES)} themes x {len(DIFFS)} difficulties x "
         f"{len(rows) // (len(THEMES) * len(DIFFS))} seeds), {len(failures)} failed validation.\n",
         "## All levels\n", "| metric | min | mean | max | sd |", "|---|---|---|---|---|"]
    for k in METRICS:
        v = [r[k] for r in rows]
        L.append(f"| {k} | {min(v):.3f} | {st.mean(v):.3f} | {max(v):.3f} | {st.pstdev(v):.3f} |")
    L += ["\n## By theme and difficulty (means)\n",
          "| theme | difficulty | leniency | linearity | density | enemies/100 | pits/100 | spikes/100 | coins/100 | novelty |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for theme in THEMES:
        for d in DIFFS:
            rs = [r for r in rows if r["theme"] == theme and r["difficulty"] == d]
            f = lambda k: st.mean(r[k] for r in rs)
            L.append(f"| {theme} | {d} | {f('leniency'):.2f} | {f('linearity'):.2f} | {f('density'):.2f} | "
                     f"{f('enemies_per100'):.1f} | {f('pits_per100'):.1f} | {f('spikes_per100'):.1f} | "
                     f"{f('coins_per100'):.1f} | {f('novelty'):.2f} |")
    text = "\n".join(L) + "\n"
    (out / "summary.md").write_text(text)
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pcg.evaluate.expressive_range")
    ap.add_argument("--budget", type=float, default=1e9, help="stop after this many seconds")
    a = ap.parse_args(argv)
    records, failures, left = level_grid(a.budget)
    if left:
        return
    out = out_dir("level_gen", "expressive_range")
    rows = rows_from(records)
    write_csv(out / "levels.csv", rows)
    plots(rows, out)
    print(summary(rows, failures, out))
    print(f"Results in {out}")


if __name__ == "__main__":
    main()
