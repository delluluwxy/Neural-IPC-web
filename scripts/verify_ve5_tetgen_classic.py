#!/usr/bin/env python3
"""Formal CPU verification for V-E-5: tetrahedralize classic spot & armadillo meshes."""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

REPO = Path("/nas/xiaoyingwang/Neural-IPC/worktrees/neuralipc_clean_main")
sys.path.insert(0, str(REPO))

from neural_ipc_contact.mesh.uniform_mesh import DEFAULTS, tetrahedralize  # noqa: E402

OUT_DIR = Path("/nas/xiaoyingwang/Neural-IPC/outputs/intermediate/verify_1228/E_tetgen")
OUT_DIR.mkdir(parents=True, exist_ok=True)

CANDIDATES = [
    ("spot", Path("/nas/xiaoyingwang/Neural-IPC/data/classic/spot/spot/spot_triangulated.obj")),
    ("armadillo", Path("/nas/xiaoyingwang/Neural-IPC/data/classic/armadillo/Armadillo.ply")),
]


def main() -> int:
    results = []
    tg = DEFAULTS["tetgen"]
    for name, mesh_path in CANDIDATES:
        rec = {
            "name": name,
            "input_path": str(mesh_path),
            "exists": mesh_path.exists(),
            "tetgen_params": tg,
        }
        if not mesh_path.exists():
            rec["status"] = "missing_input"
            results.append(rec)
            continue
        t0 = time.perf_counter()
        try:
            import numpy as np
            import trimesh
            from neural_ipc_contact.core.geometry import surface_of_tets

            mesh = trimesh.load(str(mesh_path), force="mesh", process=False)
            V = np.asarray(mesh.vertices, dtype=np.float64)
            F = np.asarray(mesh.faces, dtype=np.int64)
            Vt, T, cfg = tetrahedralize(
                V,
                F,
                mindihedral=tg["mindihedral"],
                minratio=tg["minratio"],
                maxvolume=tg["maxvolume"],
            )
            Fb = surface_of_tets(T)
            rec["status"] = "ok"
            rec["wall_s"] = round(time.perf_counter() - t0, 3)
            rec["n_input_verts"] = int(len(V))
            rec["n_input_faces"] = int(len(F))
            rec["n_tet_verts"] = int(len(Vt))
            rec["n_tets"] = int(len(T))
            rec["n_boundary_faces"] = int(len(Fb))
            rec["boundary_matches_input_faces"] = bool(len(Fb) == len(F))
        except Exception as exc:
            rec["status"] = "failed"
            rec["wall_s"] = round(time.perf_counter() - t0, 3)
            rec["error"] = f"{type(exc).__name__}: {exc}"
        results.append(rec)

    payload = {
        "generated_at": dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"),
        "script": str(Path(__file__).resolve()),
        "results": results,
    }
    out_json = OUT_DIR / "ve5_tetgen_results.json"
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
