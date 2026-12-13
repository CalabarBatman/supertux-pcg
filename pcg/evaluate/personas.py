"""
Persona agents (obstacle generator evaluation).

Four simulated players play every level in the grid on its tile graph (rules in
agents.py) and record what happened.

    python -m pcg.evaluate.personas [--budget SECONDS]

Writes evaluation/obstacle_gen/persona_agents/:
    agents.csv                        one row per level and persona
    summary.md                        tables for the report
    Evaluation_Briefing.md            what the evaluation is and how to rerun it
    figures/persona_*.png             enjoyment, risky jumps, damage and coins by difficulty
"""
import argparse
import statistics as st

from pcg.evaluate.agents import PERSONAS
from pcg.evaluate.common import DIFFS, THEMES, level_grid, out_dir, write_csv


def rows_from(records):
    rows = []
    for rec in records:
        for a in rec["agents"]:
            rows.append({"level": rec["level"], "theme": rec["theme"],
                         "difficulty": rec["difficulty"], "seed": rec["seed"], **a})
    return rows


def balance(records):
    """Per level: mean enjoyment and how much the personas disagree (population sd)."""
    out = []
    for rec in records:
        joys = [a["enjoyment"] for a in rec["agents"]]
        out.append({"difficulty": rec["difficulty"], "mean": st.mean(joys), "sd": st.pstdev(joys)})
    return out


def plots(rows, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figs = out / "figures"
    figs.mkdir(exist_ok=True)
    charts = (("enjoyment", "enjoyment (0 to 1)"), ("risky_jumps", "risky jumps per level"),
              ("damage", "damage taken per level"), ("coins_pct", "coins collected (%)"))
    for metric, label in charts:
        fig, ax = plt.subplots(figsize=(6.5, 4.5))
        for name in PERSONAS:
            ys = [st.mean(r[metric] for r in rows if r["persona"] == name and r["difficulty"] == d)
                  for d in DIFFS]
            ax.plot(DIFFS, ys, marker="o", label=name)
        ax.set_xlabel("requested difficulty")
        ax.set_ylabel(label)
        ax.set_title(f"Persona agents: {label}")
        ax.legend()
        fig.savefig(figs / f"persona_{metric}.png", dpi=140, bbox_inches="tight")
        plt.close(fig)


def summary(records, rows, failures, out):
    L = ["# Persona agents (obstacle generator)\n",
         f"{len(records)} levels ({len(THEMES)} themes x {len(DIFFS)} difficulties), "
         f"{len(rows)} agent runs, {len(failures)} levels failed validation.\n",
         "| persona | difficulty | finished % | survives % | damage | risky jumps | coins % | enemies defeated % | enjoyment |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name in PERSONAS:
        for d in DIFFS:
            rs = [r for r in rows if r["persona"] == name and r["difficulty"] == d]
            f = lambda k: st.mean(r[k] for r in rs)
            L.append(f"| {name} | {d} | {100 * f('finished'):.0f} | {100 * f('survives'):.0f} | "
                     f"{f('damage'):.2f} | {f('risky_jumps'):.1f} | {f('coins_pct'):.0f} | "
                     f"{f('enemies_defeated_pct'):.0f} | {f('enjoyment'):.2f} |")
    L += ["\n## Balance\n",
          "Disagreement is the standard deviation of enjoyment across the four personas on a level. "
          "Lower means the level suits all play styles about equally.\n",
          "| difficulty | mean enjoyment | disagreement |", "|---|---|---|"]
    b = balance(records)
    for d in DIFFS:
        bs = [x for x in b if x["difficulty"] == d]
        L.append(f"| {d} | {st.mean(x['mean'] for x in bs):.3f} | {st.mean(x['sd'] for x in bs):.3f} |")
    if failures:
        L.append("\n## Failed levels\n")
        L += [f"* {x['theme']} d{x['difficulty']} seed {x['seed']}: {x['error']}" for x in failures]
    text = "\n".join(L) + "\n"
    (out / "summary.md").write_text(text)
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pcg.evaluate.personas")
    ap.add_argument("--budget", type=float, default=1e9, help="stop after this many seconds")
    a = ap.parse_args(argv)
    records, failures, left = level_grid(a.budget)
    if left:
        return
    out = out_dir("obstacle_gen", "persona_agents")
    rows = rows_from(records)
    write_csv(out / "agents.csv", rows)
    plots(rows, out)
    print(summary(records, rows, failures, out))
    print(f"Results in {out}")


if __name__ == "__main__":
    main()
