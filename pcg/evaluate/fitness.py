"""
GA fitness convergence (obstacle generator evaluation).

The obstacle GA is run for every theme and difficulty with 10 seeds (0, 10 ... 90)
and the best, average and worst fitness of every generation is recorded.
Generation 0 is the best of 80 random chromosomes, so it doubles as a random
search baseline the GA has to beat.

    python -m pcg.evaluate.fitness [--budget SECONDS]

Writes evaluation/obstacle_gen/fitness_convergence/:
    fitness_runs.csv                  one row per run and generation
    summary.md                        tables for the report
    Evaluation_Briefing.md            what the evaluation is and how to rerun it
    figures/fitness_convergence.png   best fitness per generation (mean and sd) per difficulty
    figures/fitness_by_theme.png      final best fitness per theme and difficulty
"""
import argparse
import csv
import pickle
import statistics as st
import time

from pcg.evaluate.common import CACHE, DIFFS, THEMES, out_dir
from pcg.generators import obstacles
from pcg.model import LevelParams

SEEDS = tuple(range(0, 100, 10))


def run(budget, length):
    cache = CACHE / "fitness"
    cache.mkdir(parents=True, exist_ok=True)
    start, left = time.time(), 0
    jobs = [(t, d, s) for t in THEMES for d in DIFFS for s in SEEDS]
    for theme, d, seed in jobs:
        f = cache / f"{theme}_{d}_{seed}_{length}.pkl"
        if f.exists():
            continue
        if time.time() - start > budget:
            left += 1
            continue
        lay = obstacles.generate_obstacles(
            LevelParams(difficulty=d, length=length, theme=theme, seed=seed), theme)
        f.write_bytes(pickle.dumps({"log": obstacles.LAST_LOGBOOK, "final": lay.fitness,
                                    "measured": lay.difficulty}))
    if left:
        print(f"{len(jobs) - left} GA runs done, {left} left. Run the same command again to resume.")
        return None
    return {j: pickle.loads((cache / f"{j[0]}_{j[1]}_{j[2]}_{length}.pkl").read_bytes())
            for j in jobs}


def report(res, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figs = out / "figures"
    figs.mkdir(exist_ok=True)
    rows = []
    for (theme, d, seed), r in res.items():
        for g in r["log"]:
            rows.append({"theme": theme, "difficulty": d, "seed": seed, "gen": g["gen"],
                         "best": round(g["max"], 5), "avg": round(g["avg"], 5),
                         "worst": round(g["min"], 5)})
    with open(out / "fitness_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    gens = sorted({r["gen"] for r in rows})
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for d in DIFFS:
        m = [st.mean(r["best"] for r in rows if r["difficulty"] == d and r["gen"] == g) for g in gens]
        s = [st.pstdev([r["best"] for r in rows if r["difficulty"] == d and r["gen"] == g]) for g in gens]
        ax.plot(gens, m, label=f"difficulty {d}")
        ax.fill_between(gens, [a - b for a, b in zip(m, s)], [a + b for a, b in zip(m, s)], alpha=0.15)
    avg = [st.mean(r["avg"] for r in rows if r["gen"] == g) for g in gens]
    ax.plot(gens, avg, "k--", lw=1, label="population average (all)")
    ax.set_xlabel("generation")
    ax.set_ylabel("fitness")
    ax.set_title(f"GA convergence: best fitness per generation ({len(SEEDS)} seeds x {len(THEMES)} themes)")
    ax.legend(fontsize=8)
    fig.savefig(figs / "fitness_convergence.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    w = 0.25
    for i, theme in enumerate(THEMES):
        vals = [st.mean(res[(theme, d, s)]["final"] for s in SEEDS) for d in DIFFS]
        errs = [st.pstdev([res[(theme, d, s)]["final"] for s in SEEDS]) for d in DIFFS]
        ax.bar([k + (i - 1) * w for k in range(len(DIFFS))], vals, w, yerr=errs, capsize=3, label=theme)
    ax.set_xticks(range(len(DIFFS)), [str(d) for d in DIFFS])
    ax.set_xlabel("requested difficulty")
    ax.set_ylabel("final best fitness (mean and sd)")
    ax.set_title("Final GA fitness by theme and difficulty")
    ax.legend()
    fig.savefig(figs / "fitness_by_theme.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    last = gens[-1]
    L = ["# GA fitness convergence (obstacle generator)\n",
         f"{len(res)} GA runs ({len(THEMES)} themes x {len(DIFFS)} difficulties x seeds {SEEDS[0]} to {SEEDS[-1]}), "
         f"population {obstacles.POPULATION}, {obstacles.GENERATIONS} generations.\n",
         "Fitness is the negative weighted error between measured and requested features, plus a "
         "variety bonus, minus pacing and block penalties. Higher is better; the variety bonus can "
         "push it above 0.\n",
         "| difficulty | gen 0 best (random baseline) | final best (mean ± sd) | improvement | "
         "gen reaching 95% of final | final avg of population |",
         "|---|---|---|---|---|---|"]
    for d in DIFFS:
        runs = [res[(t, d, s)] for t in THEMES for s in SEEDS]
        g0 = [r["log"][0]["max"] for r in runs]
        fin = [r["log"][-1]["max"] for r in runs]
        reach = []
        for r in runs:
            b0, bf = r["log"][0]["max"], r["log"][-1]["max"]
            target = b0 + 0.95 * (bf - b0)
            reach.append(next(g["gen"] for g in r["log"] if g["max"] >= target))
        favg = [r["log"][-1]["avg"] for r in runs]
        L.append(f"| {d} | {st.mean(g0):.3f} | {st.mean(fin):.3f} ± {st.pstdev(fin):.3f} | "
                 f"{st.mean(fin) - st.mean(g0):+.3f} | {st.mean(reach):.1f} | {st.mean(favg):.3f} |")
    L.append("\n| theme | final best (mean ± sd) |")
    L.append("|---|---|")
    for t in THEMES:
        runs = [(d, res[(t, d, s)]) for d in DIFFS for s in SEEDS]
        fin = [r["final"] for _, r in runs]
        L.append(f"| {t} | {st.mean(fin):.3f} ± {st.pstdev(fin):.3f} |")
    (out / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pcg.evaluate.fitness")
    ap.add_argument("--budget", type=float, default=1e9)
    ap.add_argument("--length", type=int, default=300)
    a = ap.parse_args(argv)
    res = run(a.budget, a.length)
    if res:
        out = out_dir("obstacle_gen", "fitness_convergence")
        report(res, out)
        print(f"Results in {out}")


if __name__ == "__main__":
    main()
