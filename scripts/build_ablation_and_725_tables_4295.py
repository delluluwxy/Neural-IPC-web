#!/usr/bin/env python3
"""Generate formal 725-weight axis breakdown and 2x2 architecture/combination tables (#4295 / E-19, E-20).

Reads authoritative JSONs:
  - outputs/final/p0_4214_neural_gate_1222/p0_4214_ablation_summary_1222.json
  - outputs/final/p0_4214_neural_gate_1222/p0_4214_production_path_all6_1222.json
  - outputs/final/p0h_final_single_model_master_1221/p0h_master_results_1221.json

Writes:
  - outputs/final/hard_diff_4280/axis_725_breakdown.{md,json}
  - outputs/final/hard_diff_4280/combination_2x2_table.{md,json}
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

FINAL_DIR = Path("/nas/xiaoyingwang/Neural-IPC/outputs/final")
OUT_DIR = FINAL_DIR / "hard_diff_4280"

P0_4214_ABL = FINAL_DIR / "p0_4214_neural_gate_1222/p0_4214_ablation_summary_1222.json"
P0_4214_PROD = FINAL_DIR / "p0_4214_neural_gate_1222/p0_4214_production_path_all6_1222.json"
P0H_MASTER = FINAL_DIR / "p0h_final_single_model_master_1221/p0h_master_results_1221.json"


def main() -> int:
    abl = json.loads(P0_4214_ABL.read_text(encoding="utf-8"))
    prod = json.loads(P0_4214_PROD.read_text(encoding="utf-8"))
    master = json.loads(P0H_MASTER.read_text(encoding="utf-8"))
    now_str = dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")

    base = abl["baseline_ref_906e0806"]
    ng = abl["arms"]["neural_gate_7d"]["static"]
    st = abl["arms"]["single_trunk_7d"]["static"]

    # 1. 725-weight axis breakdown (E-20)
    axis_rows = [
        ("All (725 LOPO med)", base["All_med"], ng["lopo"]["All_med"], st["lopo"]["All_med"]),
        ("Bulky (med)", base["Bulky_med"], ng["lopo"]["Bulky_med"], st["lopo"]["Bulky_med"]),
        ("Transition (med)", base["Transition_med"], ng["lopo"]["Transition_med"], st["lopo"]["Transition_med"]),
        ("Slender (med)", base["Slender_med"], ng["lopo"]["Slender_med"], st["lopo"]["Slender_med"]),
        ("Multi-Zone (med)", base["MultiZ_med"], ng["lopo"]["MultiZ_med"], st["lopo"]["MultiZ_med"]),
        ("N-Body (med)", base["NBody_med"], ng["lopo"]["NBody_med"], st["lopo"]["NBody_med"]),
        ("OOD-14 (med)", base["OOD14_med"], ng["ood14_med"], st["ood14_med"]),
    ]
    axis_payload = {
        "schema_version": 1,
        "generated_at": now_str,
        "script": str(Path(__file__).resolve()),
        "sources": [str(P0_4214_ABL), str(P0_4214_PROD)],
        "rows": [
            {"axis": a, "baseline_1d_sigmoid_pct": b, "neural_gate_7d_pct": n, "single_trunk_7d_pct": s}
            for a, b, n, s in axis_rows
        ],
    }
    (OUT_DIR / "axis_725_breakdown.json").write_text(
        json.dumps(axis_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    md_axis = [
        "# 725-Sample Static Weight Axis Breakdown (`#4295 / E-20`)",
        "",
        f"- **Generated**: `{now_str}`",
        f"- **Source**: `{P0_4214_ABL}`",
        "",
        "| Axis / Group | 1D Sigmoid Gate (Prod `906e0806`) | 7D Neural Gate | 7D Single Trunk (Static-only; regresses 3.7× on dynamics) |",
        "|---|---:|---:|---:|",
    ]
    for a, b, n, s in axis_rows:
        md_axis.append(f"| {a} | {b:.3f}% | {n:.3f}% | {s:.3f}% |")
    md_axis.append("")
    (OUT_DIR / "axis_725_breakdown.md").write_text("\n".join(md_axis), encoding="utf-8")

    # 2. 2x2 Combination Table: Soft-Soft / Soft-Rigid / Rigid-Soft / Rigid-Rigid (Four-Way Q1..Q4) & Prod Path (E-19)
    fw = master.get("four_way") or {}
    comb_rows = []
    for key in ("Q1_soft_soft", "Q2_soft_rigid", "Q3_rigid_soft", "Q4_rigid_rigid"):
        if key in fw:
            r = fw[key]
            comb_rows.append(
                {
                    "quadrant": key,
                    "steps": r.get("steps"),
                    "com_l2_pct": r.get("com_l2_pct"),
                    "rot_err_a_max_deg": r.get("rot_err_a_max_deg"),
                    "energy_drift_pct": r.get("energy_drift_pct"),
                    "min_det_A": r.get("min_det_A"),
                }
            )
    prod_arms = prod.get("arms") or {}
    comb_payload = {
        "schema_version": 1,
        "generated_at": now_str,
        "script": str(Path(__file__).resolve()),
        "sources": [str(P0H_MASTER), str(P0_4214_PROD)],
        "four_way_2x2": comb_rows,
        "production_path_arms": list(prod_arms.keys()),
    }
    (OUT_DIR / "combination_2x2_table.json").write_text(
        json.dumps(comb_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    md_comb = [
        "# 2×2 Soft/Rigid Combination Table (Q1–Q4 Four-Way) (`#4295 / E-19`)",
        "",
        f"- **Generated**: `{now_str}`",
        f"- **Source**: `{P0H_MASTER}`",
        "",
        "| Quadrant (2×2) | Steps | CoM L2 (%) | Max Rot Err A (°) | Energy Drift (%) | min det(A) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in comb_rows:
        md_comb.append(
            f"| `{r['quadrant']}` | {r['steps']} | {r['com_l2_pct']} | {r['rot_err_a_max_deg']} | "
            f"{r['energy_drift_pct']} | {r['min_det_A']} |"
        )
    md_comb.append("")
    (OUT_DIR / "combination_2x2_table.md").write_text("\n".join(md_comb), encoding="utf-8")

    print(f"ABLATION_725_OK: axis_rows={len(axis_rows)} four_way_rows={len(comb_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
