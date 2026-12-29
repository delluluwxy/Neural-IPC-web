#!/usr/bin/env python3
"""Auto-generate the unified cross-baseline master table from authoritative JSON registries (#4295 / E-17).

Reads:
  - outputs/final/hard_diff_4280/baseline_manifest.json
  - outputs/final/hard_diff_4280/metric_registry.json
  - outputs/final/hard_diff_4280/over10_ledger.json
  - outputs/final/hard_diff_4280/not_top2.json
  - outputs/demos/official/hard_diff_demos_4280/scene*_quant.json

Writes:
  - outputs/final/hard_diff_4280/all_baselines_master_table.md
  - outputs/final/hard_diff_4280/all_baselines_master_table.json
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

FINAL_DIR = Path("/nas/xiaoyingwang/Neural-IPC/outputs/final/hard_diff_4280")
DEMO_DIR = Path("/nas/xiaoyingwang/Neural-IPC/outputs/demos/official/hard_diff_demos_4280")

SCENE_QUANTS = [
    ("Scene 1 (Sharp Gear)", DEMO_DIR / "scene1_sharp_gear_25baselines_quant.json"),
    ("Scene 2 (High-Fric 1000x N=8)", DEMO_DIR / "scene2_highfric_1000x_38baselines_quant.json"),
    ("Scene 3 (Soft Gripper)", DEMO_DIR / "scene3_soft_gripper_18baselines_quant.json"),
    ("Scene 4 (Oblique Thin-Plate)", DEMO_DIR / "scene4_oblique_plate_24baselines_quant.json"),
    ("Scene 5 (591k Duck-Bunny)", DEMO_DIR / "scene5_or029_25baselines_quant.json"),
    ("Scene 6 (LBS Skinned Limb)", DEMO_DIR / "scene6_lbs_limb_16baselines_quant.json"),
]


def _extract_solvers(data: dict[str, Any]) -> list[dict[str, Any]]:
    cand = (
        data.get("comparable_methods")
        or data.get("methods")
        or data.get("solvers")
        or data.get("results")
    )
    if cand is None:
        for k, v in data.items():
            if k.startswith("solvers_3d_rendered_") and isinstance(v, list):
                cand = v
                break
    if isinstance(cand, list):
        return [x for x in cand if isinstance(x, dict)]
    if isinstance(cand, dict):
        out = []
        for k, v in cand.items():
            if isinstance(v, dict):
                row = dict(v)
                row.setdefault("method", k)
                out.append(row)
        return out
    return []


def main() -> int:
    manifest = json.loads((FINAL_DIR / "baseline_manifest.json").read_text(encoding="utf-8"))
    metrics = json.loads((FINAL_DIR / "metric_registry.json").read_text(encoding="utf-8"))
    over10 = json.loads((FINAL_DIR / "over10_ledger.json").read_text(encoding="utf-8"))
    not_top2 = json.loads((FINAL_DIR / "not_top2.json").read_text(encoding="utf-8"))

    scene_summaries: list[dict[str, Any]] = []
    for label, path in SCENE_QUANTS:
        data = json.loads(path.read_text(encoding="utf-8"))
        solvers = _extract_solvers(data)
        scene_summaries.append(
            {
                "scene": label,
                "quant_json": str(path),
                "n_rendered_solvers": len(solvers),
                "solver_names": [
                    str(s.get("method") or s.get("name") or s.get("solver") or s.get("label") or "?")
                    for s in solvers
                ],
            }
        )

    now_str = dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    payload = {
        "schema_version": 1,
        "generated_at": now_str,
        "script": str(Path(__file__).resolve()),
        "baseline_counts": manifest.get("counts"),
        "metric_count": len(metrics.get("metrics") or []),
        "over10_count": len(over10.get("items") or over10.get("entries") or []),
        "not_top2_count": len(not_top2.get("items") or not_top2.get("entries") or []),
        "baselines": manifest.get("baselines") or [],
        "scenes": scene_summaries,
    }
    (FINAL_DIR / "all_baselines_master_table.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    lines = [
        "# Unified Cross-Baseline Master Table (`#4295 / E-17`)",
        "",
        f"- **Generated**: `{now_str}`",
        f"- **Script**: `{Path(__file__).resolve()}`",
        f"- **Manifest Totals**: `{manifest.get('counts')}`",
        f"- **Honest Ledgers**: `over10_ledger.json` ({payload['over10_count']} items), `not_top2.json` ({payload['not_top2_count']} items), `metric_registry.json` ({payload['metric_count']} metrics)",
        "",
        "## 1. Canonical 23-Baseline Registry",
        "",
        "| # | Baseline | Group | Reference | Implementation | Status | Note |",
        "|---:|---|---|---|---|---|---|",
    ]
    for idx, b in enumerate(manifest.get("baselines") or [], 1):
        lines.append(
            f"| {idx} | {b.get('name', '')} | `{b.get('group', '')}` | {b.get('ref', '')} | "
            f"`{b.get('impl', '')}` | `{b.get('status', '')}` | {b.get('note', '')} |"
        )
    lines += [
        "",
        "## 2. Per-Scene Real 3D Rendered Solver Coverage (All 6 Official Scenes)",
        "",
        "| Scene | Rendered Real Solvers | Quant JSON |",
        "|---|---:|---|",
    ]
    for s in scene_summaries:
        lines.append(f"| {s['scene']} | {s['n_rendered_solvers']} | `{Path(s['quant_json']).name}` |")

    four_way_path = Path("/nas/xiaoyingwang/Neural-IPC/outputs/final/stage3_4way_soft_rigid_r7c_1220/stage3_4way_soft_rigid_r7c_summary.json")
    if four_way_path.exists():
        fw = json.loads(four_way_path.read_text(encoding="utf-8"))
        lines += [
            "",
            "## 3. 2×2 Soft/Rigid Combination Matrix (`E-19`, 120 steps, `R7c` vs Physics-Only)",
            "",
            "| Quadrant | Body A | Body B | Physics-Only CoM L2 (%) | Neural+Physics CoM L2 (%) | Energy Drift (%) | min det(A) |",
            "|---|---|---|---:|---:|---:|---:|",
        ]
        for qk, qv in (fw.get("quadrants") or {}).items():
            ph = qv.get("ours_k80_physics") or {}
            nn = qv.get("ours_k80_r7c_final") or {}
            ba = "Rigid" if qv.get("rigid_a") else "Soft"
            bb = "Rigid" if qv.get("rigid_b") else "Soft"
            lines.append(
                f"| `{qk}` | {ba} | {bb} | {ph.get('com_l2_pct', '')} | {nn.get('com_l2_pct', '')} | "
                f"{nn.get('energy_drift_pct', '')} | {nn.get('min_det_A', '')} |"
            )

    lines.append("")
    (FINAL_DIR / "all_baselines_master_table.md").write_text("\n".join(lines), encoding="utf-8")
    print(
        f"MASTER_TABLE_OK: baselines={len(payload['baselines'])} scenes={len(scene_summaries)} "
        f"over10={payload['over10_count']} not_top2={payload['not_top2_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
