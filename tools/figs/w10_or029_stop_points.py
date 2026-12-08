"""Week 10 figure: total potential Pi of every or029 stop point of the stop-rule runs, saddle vs stable minimum.

Reads only NAS run outputs and writes the figure and the numbers it plotted (json) into <out_dir>:
- runs without escape (E0, code 1e31f98): Pi from the final record of job.log; saddle / stable from the C2 second-order check of E0b
  (eval_summary.json case_details: c2_verdict, c2_n_neg, c2_lam0);
- runs with --stability escape (E0c / E0d, code 6ffad36): Pi from the final-target record; verdict = the last escape line of the final
  target if it escaped, else the first check stored in the record (stability.checks[0]).
Usage: python w10_or029_stop_points.py <out_dir>
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

A = "/nas/xiaoyingwang/Neural-IPC/outputs/week9_1201/analysis"
E0 = f"{A}/stop_rule_e0_1e31f98"
ESC = f"{A}/stop_rule_e0c_escape_6ffad36"
E0B = [f"{A}/stop_rule_e0b_stability/U1_c1e-8_r2/out/eval_summary.json", f"{A}/stop_rule_e0b_stability/rest/out/eval_summary.json"]
NO_ESCAPE = ["c1e-5", "c1e-6", "c1e-8", "c1e-12"]
WITH_ESCAPE = ["c1e-5", "c1e-6", "c1e-6_repeat1", "c1e-6_repeat2", "c1e-6_repeat3", "c1e-6_repeat4", "c1e-7", "c1e-7_repeat", "c1e-8"]


def final_line(job_log, key):
    rec = None
    for line in open(job_log, errors="replace"):
        if line.startswith("{") and key in line:
            rec = json.loads(line)
    return rec


def escape_run(name):
    d = f"{ESC}/U1_or029_{name}"
    fin, esc = None, []
    for line in open(f"{d}/job.log", errors="replace"):
        if line.startswith("escape {"):
            esc.append(json.loads(line[len("escape "):]))
        elif '"final_target": true' in line:
            fin = json.loads(line)
    last = fin["index"]
    esc = [e for e in esc if e["index"] == last and e["escape"] > 0]
    first = fin["stability"]["checks"][0]
    return dict(run=name, exit=open(f"{d}/job.exit").read().strip(), Pi=fin["Pi"], first_check=first["verdict"],
                first_n_neg=first["n_neg"], n_escapes=len(esc), verdict=esc[-1]["verdict"] if esc else first["verdict"])


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    c2 = {c["case_id"]: c for f in E0B for c in json.load(open(f))["case_details"]}
    no_esc = []
    for name in NO_ESCAPE:
        d = f"{E0}/U1_or029_{name}"
        c = c2[f"U1_or029_{name}"]
        no_esc.append(dict(run=name, exit=open(f"{d}/job.exit").read().strip(), Pi=final_line(f"{d}/job.log", '"Pi"')["Pi"],
                           verdict=c["c2_verdict"], n_neg=c["c2_n_neg"], lam_min=c["c2_lam0"]))
    esc = [escape_run(n) for n in WITH_ESCAPE]
    json.dump(dict(no_escape=no_esc, with_escape=esc), open(f"{out_dir}/w10_or029_stop_points.json", "w"), indent=1)

    from matplotlib import font_manager
    font_manager.fontManager.addfont("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf")   # Chinese; DejaVu first: Droid draws digits as boxes
    plt.rcParams.update({"font.size": 15, "font.family": ["DejaVu Sans", "Droid Sans Fallback"]})
    fig, ax = plt.subplots(figsize=(11, 5.2))
    base = 529000.0
    xs1 = range(len(no_esc))
    ax.scatter(xs1, [r["Pi"] - base for r in no_esc], marker="X", s=160, color="#c0392b", label="停在鞍点（不逃逸）", zorder=3)
    xs2 = [len(no_esc) + 1 + i for i in range(len(esc))]
    ax.scatter(xs2, [r["Pi"] - base for r in esc], marker="o", s=130, color="#2c6fbb", label="负曲率逃逸后：稳定极小", zorder=3)
    ax.set_xticks(list(xs1) + xs2)
    ax.set_xticklabels([r["run"].replace("c1e-", "c=1e-").replace("_repeat", " 重复") for r in no_esc + esc], rotation=40, ha="right")
    ax.set_ylabel(r"$\Pi - 529000$")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(loc="upper left", frameon=False)
    fig.tight_layout()
    fig.savefig(f"{out_dir}/w10_fig01_or029_stop_points.png", dpi=150)
    for r in no_esc + esc:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1])
