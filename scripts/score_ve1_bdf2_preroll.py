#!/usr/bin/env python3
"""Formal readout for V-E-1: libuipc 8-step BDF2 pre-roll verification."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import numpy as np

PREROLL_NPZ = Path("/nas/xiaoyingwang/Neural-IPC/outputs/intermediate/verify_1228/E_bdf2_preroll/out/per_frame_trajectories.npz")
OLD_NPZ = Path("/nas/xiaoyingwang/Neural-IPC/outputs/final/dyn_matrix_canonical_1219/or029_baseline/out/per_frame_trajectories.npz")
OUT_JSON = Path("/nas/xiaoyingwang/Neural-IPC/outputs/intermediate/verify_1228/E_bdf2_preroll/ve1_preroll_verdict.json")


def _rel_l2_pct(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(b - b[0]))
    if denom < 1e-12:
        return float("nan")
    return float(100.0 * np.linalg.norm(a - b) / denom)


def main() -> int:
    d_new = np.load(PREROLL_NPZ)
    d_old = np.load(OLD_NPZ)

    ref_new = np.asarray(d_new["reference_solution_com_a"], dtype=np.float64)
    ref_old = np.asarray(d_old["reference_solution_com_a"], dtype=np.float64)

    # Adjacent frame displacements in mm along y (and 3D norm)
    step_mm = np.linalg.norm(np.diff(ref_new[:15], axis=0), axis=1) * 1000.0
    step_dy_mm = np.diff(ref_new[:15, 1]) * 1000.0
    # V-E-1 criterion: frames 9..12 (indices 8->9, 9->10, 10->11, 11->12) within 22.5 +- 0.05 mm
    f9_12_mm = [float(step_mm[i]) for i in range(8, 12)]
    f9_12_ok = all(abs(x - 22.5) <= 0.05 for x in f9_12_mm)

    # Frame 8 distance to old run frame 0
    dist_f8_to_old0_mm = float(np.linalg.norm(ref_new[8] - ref_old[0]) * 1000.0)
    f8_align_ok = dist_f8_to_old0_mm < 1.0

    # Compare all methods on [8:53] (45 steps after 8-step pre-roll) shifted to common frame-8 origin
    methods = [
        "halfspace_plus_surface_modes_with_network_correction",
        "halfspace_plus_surface_modes",
        "hydroelastic_contact",
        "winkler_foundation",
        "libuipc_affine_body",
    ]
    post_preroll_45 = {}
    ref_45 = ref_new[8:53]
    for m in methods:
        k = f"{m}_com_a"
        if k in d_new:
            arr_45 = np.asarray(d_new[k], dtype=np.float64)[8:53]
            # Raw vs ref_45 (note: non-libuipc methods had no startup lag so they are 11.25 mm ahead at frame 8)
            raw_pct = _rel_l2_pct(arr_45, ref_45)
            # Zero-aligned at frame 8 (drop pre-roll and align initial state at t=0 of the 45-step window)
            aligned_pct = _rel_l2_pct(arr_45 - arr_45[0], ref_45 - ref_45[0])
            post_preroll_45[m] = {
                "raw_45step_com_l2_pct": round(raw_pct, 4),
                "frame8_aligned_45step_com_l2_pct": round(aligned_pct, 4),
                "frame8_offset_mm": round(float(np.linalg.norm(arr_45[0] - ref_45[0]) * 1000.0), 4),
            }

    payload = {
        "generated_at": dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"),
        "script": str(Path(__file__).resolve()),
        "preroll_npz": str(PREROLL_NPZ),
        "old_npz": str(OLD_NPZ),
        "ref_step_disp_mm_0_to_13": [round(float(x), 4) for x in step_mm[:14]],
        "ref_step_dy_mm_0_to_13": [round(float(x), 4) for x in step_dy_mm[:14]],
        "frames_9_to_12_mm": [round(x, 4) for x in f9_12_mm],
        "frames_9_to_12_within_22p5_pm_0p05": f9_12_ok,
        "dist_frame8_to_old_frame0_mm": round(dist_f8_to_old0_mm, 4),
        "frame8_align_lt_1mm": f8_align_ok,
        "ve1_verdict": "CONFIRMED" if (f9_12_ok and f8_align_ok) else "REFUTED",
        "post_preroll_45step_methods": post_preroll_45,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
