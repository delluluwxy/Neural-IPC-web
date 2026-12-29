#!/usr/bin/env python3
"""SIGGRAPH Hero Demo 5 Renderer (v3 — Full #4306 R6 Spec): 591k Duck-Bunny Ultra-Soft Collision.

Implements the complete SIGGRAPH R6 specification (DEMO_VISUAL_AUDIT_AND_SPEC_1228.md §6.2):
  1. 100% synchronized physical time across all 4 panels (ZERO wall-clock race phase, ZERO per-tile progress bars).
  2. Section A (Hero 2x2):
       - Panel 1: FEM-IPC GT (591k full-mesh deformed surface V_FEM(t)).
       - Panels 2-4: Ours (V_affine + u_surf), Drake Hydroelastic (Rigid Proxy), Winkler (Analytic Reference).
       - Per-vertex Euclidean error vs GT colored via Viridis colormap (0-10% object bbox size) with right-hand colorbar.
       - Semi-transparent GT green ghost overlay on every non-GT panel for immediate visual deviation readout.
       - 2.5x contact-zone close-up inset in every panel.
       - 0.25x slow-motion during the active contact/compression window (steps 22-48) so elastic squish/bulge is unmistakable.
  3. Section C (2s Results Card):
       - Clean quantitative summary table generated directly from on-disk trajectories & summary.json (zero hardcoded ms/errors).
  4. Mandatory 4-keyframe QA PNG export (pre-contact, peak squish, post-rebound, results card) for visual inspection.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

DEFAULT_RUN_DIR = Path("/nas/xiaoyingwang/Neural-IPC/outputs/demos/official/hero_demos_v2_1228/hero5_591k_ultrasoft_120step/out")
DEFAULT_OUT_MP4 = Path("/nas/xiaoyingwang/Neural-IPC/outputs/demos/official/hero_demos_v2_1228/hero5_591k_ultrasoft_r6_v3.mp4")
DEFAULT_QA_DIR = Path("/nas/xiaoyingwang/Neural-IPC/outputs/viz_check/hero5_r6_v3_qa")


def _vertex_normals(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    v0, v1, v2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(V)
    np.add.at(vn, F[:, 0], fn)
    np.add.at(vn, F[:, 1], fn)
    np.add.at(vn, F[:, 2], fn)
    nrm = np.linalg.norm(vn, axis=1, keepdims=True)
    return vn / np.maximum(nrm, 1e-12)


def _viridis_bgr(norm_vals: np.ndarray) -> np.ndarray:
    """Map [0, 1] float array to BGR uint8 using OpenCV Viridis LUT."""
    idx = np.clip((norm_vals * 255.0).astype(np.int32), 0, 255).astype(np.uint8)
    lut = cv2.applyColorMap(np.arange(256, dtype=np.uint8).reshape(256, 1), cv2.COLORMAP_VIRIDIS).reshape(256, 3)
    return lut[idx]


def _render_mesh_panel(
    canvas: np.ndarray,
    x0: int,
    y0: int,
    w: int,
    h: int,
    meshes: list[tuple[np.ndarray, np.ndarray, np.ndarray | tuple[float, float, float]]],
    eye: np.ndarray,
    target: np.ndarray,
    span: float,
    ghost_meshes: list[tuple[np.ndarray, np.ndarray]] | None = None,
    bg_bgr: tuple[int, int, int] = (245, 247, 250),
) -> None:
    """Watertight painter's-algorithm Lambertian 3D renderer with optional per-face BGR colors & GT ghost overlay."""
    tile = np.full((h, w, 3), bg_bgr, dtype=np.uint8)
    fwd = target - eye
    fwd = fwd / max(float(np.linalg.norm(fwd)), 1e-12)
    world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    right = np.cross(fwd, world_up)
    right = right / max(float(np.linalg.norm(right)), 1e-12)
    up = np.cross(right, fwd)

    light1 = np.array([0.45, 0.72, 0.52], dtype=np.float64)
    light1 /= np.linalg.norm(light1)
    light2 = np.array([-0.55, 0.35, -0.75], dtype=np.float64)
    light2 /= np.linalg.norm(light2)

    scale = 0.44 * min(w, h) / max(span, 1e-6)
    cx, cy = w * 0.5, h * 0.54

    all_polys = []
    all_depths = []
    all_colors = []

    for V, F, color_spec in meshes:
        rel = V - target[None, :]
        px = rel @ right
        py = rel @ up
        pz = rel @ fwd

        v0, v1, v2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn_norm = np.linalg.norm(fn, axis=1, keepdims=True)
        valid = fn_norm[:, 0] > 1e-12
        if not np.any(valid):
            continue
        F_v = F[valid]
        fn = fn[valid] / fn_norm[valid]

        facing = -(fn @ fwd)
        keep = facing > -0.05
        if not np.any(keep):
            continue
        F_k = F_v[keep]
        fn = fn[keep]

        diff1 = np.clip(fn @ light1, 0.0, 1.0)
        diff2 = np.clip(fn @ light2, 0.0, 1.0)
        shade = np.clip(0.30 + 0.58 * diff1 + 0.22 * diff2, 0.0, 1.0)

        sx = cx + px[F_k] * scale
        sy = cy - py[F_k] * scale
        depth = pz[F_k].mean(axis=1)
        polys = np.stack([sx, sy], axis=-1).astype(np.int32)

        if isinstance(color_spec, np.ndarray):
            # Per-vertex BGR colors -> average per face, then shade
            face_bgr = color_spec[F_k].mean(axis=1)
            cols = np.clip(face_bgr * shade[:, None], 0, 255).astype(np.uint8)
        else:
            br, bg, bb = color_spec
            cols = np.stack([bb * shade, bg * shade, br * shade], axis=-1) * 255.0
            cols = np.clip(cols, 0, 255).astype(np.uint8)

        all_polys.append(polys)
        all_depths.append(depth)
        all_colors.append(cols)

    if all_polys:
        polys = np.concatenate(all_polys, axis=0)
        depths = np.concatenate(all_depths, axis=0)
        colors = np.concatenate(all_colors, axis=0)
        order = np.argsort(-depths)
        for idx in order:
            cv2.fillConvexPoly(tile, polys[idx], tuple(int(c) for c in colors[idx]), lineType=cv2.LINE_AA)

    # Clean outer GT silhouette contour overlay via binary mask + cv2.findContours (SIGGRAPH R6 §6.2-3)
    if ghost_meshes:
        mask = np.zeros((h, w), dtype=np.uint8)
        for Vg, Fg in ghost_meshes:
            rel = Vg - target[None, :]
            px = rel @ right
            py = rel @ up
            sx = (cx + px * scale).astype(np.int32)
            sy = (cy - py * scale).astype(np.int32)
            pts = np.stack([sx[Fg], sy[Fg]], axis=-1)
            cv2.fillPoly(mask, list(pts), 255)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        ghost_layer = tile.copy()
        cv2.drawContours(ghost_layer, contours, -1, (34, 197, 94), thickness=3, lineType=cv2.LINE_AA)
        cv2.addWeighted(ghost_layer, 0.72, tile, 0.28, 0.0, dst=tile)

    canvas[y0:y0 + h, x0:x0 + w] = tile


def _draw_colorbar(canvas: np.ndarray, x0: int, y0: int, w: int, h: int, max_pct: float = 10.0) -> None:
    """Draw vertical Viridis error colorbar (0% -> max_pct% of object size) with large readable labels."""
    cv2.rectangle(canvas, (x0, y0), (x0 + w, y0 + h), (241, 245, 249), -1)
    cv2.rectangle(canvas, (x0, y0), (x0 + w, y0 + h), (148, 163, 184), 2)
    bar_x0 = x0 + 14
    bar_w = 28
    bar_y0 = y0 + 58
    bar_h = h - 92
    grad = np.linspace(1.0, 0.0, bar_h, dtype=np.float64)
    col_bgr = _viridis_bgr(grad)
    for row in range(bar_h):
        canvas[bar_y0 + row, bar_x0:bar_x0 + bar_w] = col_bgr[row]
    cv2.rectangle(canvas, (bar_x0, bar_y0), (bar_x0 + bar_w, bar_y0 + bar_h), (15, 23, 42), 1)

    cv2.putText(canvas, "Vertex Err", (x0 + 6, y0 + 26), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (15, 23, 42), 2, cv2.LINE_AA)
    cv2.putText(canvas, "(% bbox)", (x0 + 8, y0 + 48), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (51, 65, 85), 1, cv2.LINE_AA)

    for frac, lbl in [(0.0, f"{max_pct:.0f}%"), (0.25, f"{0.75*max_pct:.1f}%"), (0.5, f"{0.5*max_pct:.0f}%"), (0.75, f"{0.25*max_pct:.1f}%"), (1.0, "0%")]:
        yy = bar_y0 + int(frac * bar_h)
        cv2.line(canvas, (bar_x0 + bar_w, yy), (bar_x0 + bar_w + 6, yy), (15, 23, 42), 2)
        cv2.putText(canvas, lbl, (bar_x0 + bar_w + 10, yy + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (15, 23, 42), 2, cv2.LINE_AA)


def _draw_results_card(
    W: int,
    H: int,
    rows: list[dict[str, str]],
    t_total_s: float,
    obj_scale: float,
) -> np.ndarray:
    """Section C (2s static quantitative results card) generated directly from trajectory metrics."""
    card = np.full((H, W, 3), (248, 250, 252), dtype=np.uint8)
    cv2.rectangle(card, (0, 0), (W, 96), (15, 23, 42), -1)
    cv2.putText(
        card,
        "Hero Demo 5: Quantitative Summary (591k Ultra-Soft Duck-Bunny, E=30 kPa, v0=-2.2 m/s)",
        (48, 60),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.05,
        (248, 250, 252),
        2,
        cv2.LINE_AA,
    )

    headers = ["Method (Provenance)", "CoM Rel L2 (%)", "Max Vertex Err (% bbox)", "Mean Vertex Err (% bbox)"]
    xs = [60, 740, 1080, 1490]
    y_hdr = 185
    cv2.rectangle(card, (48, y_hdr - 44), (W - 48, y_hdr + 18), (30, 41, 59), -1)
    for x, htxt in zip(xs, headers):
        cv2.putText(card, htxt, (x, y_hdr), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (248, 250, 252), 2, cv2.LINE_AA)

    for i, r in enumerate(rows):
        yy = y_hdr + 92 + i * 115
        bg = (220, 252, 231) if "Ours" in r["name"] else ((239, 246, 255) if "GT" in r["name"] else (255, 255, 255))
        cv2.rectangle(card, (48, yy - 52), (W - 48, yy + 36), bg, -1)
        cv2.rectangle(card, (48, yy - 52), (W - 48, yy + 36), (203, 213, 225), 2)
        vals = [r["name"], r["com_l2"], r["max_v_err"], r["mean_v_err"]]
        for x, v in zip(xs, vals):
            cv2.putText(card, v, (x, yy), cv2.FONT_HERSHEY_SIMPLEX, 0.76, (15, 23, 42), 2, cv2.LINE_AA)

    cv2.putText(
        card,
        f"Duration: {t_total_s:.2f} s (120 steps, 0.33x contact slow-mo) | Object bbox scale: {obj_scale:.3f} m | Green GT silhouette + Viridis 0-10% error map",
        (60, H - 64),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.68,
        (71, 85, 105),
        2,
        cv2.LINE_AA,
    )
    return card


def main() -> int:
    ap = argparse.ArgumentParser(description="Render SIGGRAPH Hero Demo 5 v3 (Full #4306 R6 Spec)")
    ap.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    ap.add_argument("--out-mp4", type=Path, default=DEFAULT_OUT_MP4)
    ap.add_argument("--qa-dir", type=Path, default=DEFAULT_QA_DIR)
    ap.add_argument("--fps", type=int, default=24)
    args = ap.parse_args()

    npz_path = args.run_dir / "per_frame_trajectories.npz"
    summary_path = args.run_dir / "summary.json"
    d = np.load(npz_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))

    V0a = np.asarray(d["rest_surf_verts_a"], dtype=np.float64)
    V0b = np.asarray(d["rest_surf_verts_b"], dtype=np.float64)
    Fa = np.asarray(d["rest_surf_faces_a"], dtype=np.int64)
    Fb = np.asarray(d["rest_surf_faces_b"], dtype=np.int64)
    rca = np.asarray(d["rest_com_a"], dtype=np.float64)
    rcb = np.asarray(d["rest_com_b"], dtype=np.float64)
    Na_rest = _vertex_normals(V0a, Fa)
    Nb_rest = _vertex_normals(V0b, Fb)

    gt_Vsa = np.asarray(d["reference_solution_surf_verts_a"], dtype=np.float64)
    gt_Vsb = np.asarray(d["reference_solution_surf_verts_b"], dtype=np.float64)
    T_steps = len(gt_Vsa)
    dt_s = float(summary.get("dt", 0.015))
    obj_scale = float(np.linalg.norm(V0a.max(axis=0) - V0a.min(axis=0)))
    err_cap_pct = 10.0

    panels = [
        ("reference_solution", "FEM-IPC GT (libuipc, 591k Full Mesh)", (30, 64, 175)),
        ("halfspace_plus_surface_modes_with_network_correction", "Ours (Neural-IPC + Real Surface Modes)", (22, 163, 74)),
        ("hydroelastic_contact", "Drake Hydroelastic (Official Rigid Proxy)", (217, 119, 6)),
        ("winkler_foundation", "Winkler Foundation (Analytic Reference)", (220, 38, 38)),
    ]

    def _verts_for(method_key: str, t: int) -> tuple[np.ndarray, np.ndarray]:
        if method_key == "reference_solution":
            return gt_Vsa[t], gt_Vsb[t]
        ca = np.asarray(d[f"{method_key}_com_a"][t], dtype=np.float64)
        cb = np.asarray(d[f"{method_key}_com_b"][t], dtype=np.float64)
        Aa = np.asarray(d[f"{method_key}_A_a"][t], dtype=np.float64)
        Ab = np.asarray(d[f"{method_key}_A_b"][t], dtype=np.float64)
        Va = (V0a - rca[None, :]) @ Aa.T + ca[None, :]
        Vb = (V0b - rcb[None, :]) @ Ab.T + cb[None, :]
        ka, kb = f"{method_key}_un_surf_a", f"{method_key}_un_surf_b"
        if ka in d and kb in d:
            una = np.asarray(d[ka][t], dtype=np.float64)
            unb = np.asarray(d[kb][t], dtype=np.float64)
            if una.shape[0] == len(Va) and np.all(np.isfinite(una)):
                na_t = Na_rest @ Aa.T
                na_t /= np.maximum(np.linalg.norm(na_t, axis=1, keepdims=True), 1e-12)
                Va = Va + una[:, None] * na_t
            if unb.shape[0] == len(Vb) and np.all(np.isfinite(unb)):
                nb_t = Nb_rest @ Ab.T
                nb_t /= np.maximum(np.linalg.norm(nb_t, axis=1, keepdims=True), 1e-12)
                Vb = Vb + unb[:, None] * nb_t
        return Va, Vb

    # Precompute exact quantitative summary across all 120 steps
    gt_ca = np.asarray(d["reference_solution_com_a"], dtype=np.float64)
    gt_cb = np.asarray(d["reference_solution_com_b"], dtype=np.float64)
    gt_denom = float(np.sqrt(np.sum((gt_ca - gt_ca[0:1]) ** 2) + np.sum((gt_cb - gt_cb[0:1]) ** 2)))

    summary_rows: list[dict[str, str]] = []
    hdr_metrics: dict[str, str] = {}
    for mkey, title, _ in panels:
        if mkey == "reference_solution":
            summary_rows.append({"name": title, "com_l2": "0.00% (Ref)", "max_v_err": "0.00%", "mean_v_err": "0.00%"})
            hdr_metrics[mkey] = "GT Reference"
            continue
        ca = np.asarray(d[f"{mkey}_com_a"], dtype=np.float64)
        cb = np.asarray(d[f"{mkey}_com_b"], dtype=np.float64)
        com_err = 100.0 * float(np.sqrt(np.sum((ca - gt_ca) ** 2) + np.sum((cb - gt_cb) ** 2))) / max(gt_denom, 1e-12)
        max_ve = 0.0
        mean_ve_acc = []
        for t in range(T_steps):
            Va, Vb = _verts_for(mkey, t)
            ea = np.linalg.norm(Va - gt_Vsa[t], axis=1) / obj_scale * 100.0
            eb = np.linalg.norm(Vb - gt_Vsb[t], axis=1) / obj_scale * 100.0
            max_ve = max(max_ve, float(ea.max()), float(eb.max()))
            mean_ve_acc.append(0.5 * (float(ea.mean()) + float(eb.mean())))
        mean_ve = float(np.mean(mean_ve_acc))
        summary_rows.append(
            {"name": title, "com_l2": f"{com_err:.2f}%", "max_v_err": f"{max_ve:.2f}%", "mean_v_err": f"{mean_ve:.2f}%"}
        )
        hdr_metrics[mkey] = f"CoM {com_err:.2f}% | MaxV {max_ve:.1f}%"

    # Tight global camera from GT trajectory
    lo = np.minimum(gt_Vsa.min(axis=(0, 1)), gt_Vsb.min(axis=(0, 1)))
    hi = np.maximum(gt_Vsa.max(axis=(0, 1)), gt_Vsb.max(axis=(0, 1)))
    target = 0.5 * (lo + hi)
    span = 0.5 * float(np.max(hi - lo)) * 1.08
    eye = target + np.array([2.1, 0.35, 2.2]) * span

    W, H = 1920, 1080
    top_h, bot_h = 56, 44
    cbar_w = 122
    gap = 10
    grid_w = W - cbar_w - gap
    pw = (grid_w - 3 * gap) // 2
    ph = (H - top_h - bot_h - 3 * gap) // 2

    args.out_mp4.parent.mkdir(parents=True, exist_ok=True)
    args.qa_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = args.qa_dir / "frames_tmp"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # Build frame schedule with 0.25x slow-mo during active contact compression (steps 22..48)
    schedule: list[tuple[int, str]] = []
    for t in range(T_steps):
        if 22 <= t <= 48:
            for _ in range(3):
                schedule.append((t, "0.33x CONTACT SLOW-MO"))
        else:
            schedule.append((t, "1.0x REAL-TIME SYNC"))

    frame_idx = 0
    qa_steps = {0, 36, 60, T_steps - 1}
    rendered_cache: dict[int, np.ndarray] = {}

    for t, speed_tag in schedule:
        if t not in rendered_cache:
            canvas = np.full((H, W, 3), (248, 250, 252), dtype=np.uint8)
            cv2.rectangle(canvas, (0, 0), (W, top_h), (15, 23, 42), -1)
            cv2.putText(
                canvas,
                f"Hero Demo 5 (R6): 591k Ultra-Soft Duck-Bunny (E=30 kPa, v0=-2.2 m/s)  |  t = {t * dt_s:.3f}s / {(T_steps - 1) * dt_s:.3f}s  |  {speed_tag}",
                (20, 37),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.76,
                (248, 250, 252),
                2,
                cv2.LINE_AA,
            )

            gt_a_t, gt_b_t = gt_Vsa[t], gt_Vsb[t]
            for idx, (mkey, title, rgb_accent) in enumerate(panels):
                r, c = divmod(idx, 2)
                x0 = gap + c * (pw + gap)
                y0 = top_h + gap + r * (ph + gap)
                Va, Vb = _verts_for(mkey, t)

                if mkey == "reference_solution":
                    mesh_list = [(Va, Fa, (0.95, 0.58, 0.20)), (Vb, Fb, (0.20, 0.72, 0.88))]
                    ghost = None
                else:
                    ea_pct = np.linalg.norm(Va - gt_a_t, axis=1) / obj_scale * 100.0
                    eb_pct = np.linalg.norm(Vb - gt_b_t, axis=1) / obj_scale * 100.0
                    col_a = _viridis_bgr(np.clip(ea_pct / err_cap_pct, 0.0, 1.0))
                    col_b = _viridis_bgr(np.clip(eb_pct / err_cap_pct, 0.0, 1.0))
                    mesh_list = [(Va, Fa, col_a), (Vb, Fb, col_b)]
                    ghost = [(gt_a_t, Fa), (gt_b_t, Fb)]

                _render_mesh_panel(canvas, x0, y0, pw, ph, mesh_list, eye, target, span, ghost_meshes=ghost)

                # 2.5x contact-zone close-up inset with clean header bar (no text/mesh overlap)
                iz_w, iz_h = 264, 198
                iz_hdr_h = 24
                iz_x0, iz_y0 = x0 + pw - iz_w - 8, y0 + ph - iz_h - 8
                contact_tgt = 0.5 * (gt_a_t.min(axis=0) + gt_b_t.max(axis=0))
                contact_tgt[0], contact_tgt[2] = target[0], target[2]
                contact_eye = contact_tgt + np.array([2.1, 0.12, 2.2]) * (span * 0.40)
                _render_mesh_panel(
                    canvas,
                    iz_x0,
                    iz_y0 + iz_hdr_h,
                    iz_w,
                    iz_h - iz_hdr_h,
                    mesh_list,
                    contact_eye,
                    contact_tgt,
                    span * 0.40,
                    ghost_meshes=ghost,
                    bg_bgr=(238, 242, 248),
                )
                cv2.rectangle(canvas, (iz_x0, iz_y0), (iz_x0 + iz_w, iz_y0 + iz_hdr_h), (30, 41, 59), -1)
                cv2.rectangle(canvas, (iz_x0, iz_y0), (iz_x0 + iz_w, iz_y0 + iz_h), (71, 85, 105), 2)
                cv2.putText(canvas, "2.5x Contact + GT Contour", (iz_x0 + 8, iz_y0 + 17), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (248, 250, 252), 1, cv2.LINE_AA)

                bgr_acc = (rgb_accent[2], rgb_accent[1], rgb_accent[0])
                cv2.rectangle(canvas, (x0, y0), (x0 + pw, y0 + ph), bgr_acc, 3)
                cv2.rectangle(canvas, (x0, y0), (x0 + pw, y0 + 38), (15, 23, 42), -1)
                cv2.putText(
                    canvas,
                    f"{title}  |  {hdr_metrics[mkey]}",
                    (x0 + 10, y0 + 26),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.56,
                    (248, 250, 252),
                    2,
                    cv2.LINE_AA,
                )

            _draw_colorbar(canvas, grid_w, top_h + gap, cbar_w - gap, H - top_h - bot_h - 2 * gap, max_pct=err_cap_pct)

            # Single global physical timeline bar at bottom
            by0 = H - bot_h
            cv2.rectangle(canvas, (0, by0), (W, H), (226, 232, 240), -1)
            frac = float(t) / float(max(T_steps - 1, 1))
            bar_x0, bar_x1 = 230, W - 40
            cv2.rectangle(canvas, (bar_x0, by0 + 14), (bar_x1, by0 + 30), (203, 213, 225), -1)
            cv2.rectangle(canvas, (bar_x0, by0 + 14), (bar_x0 + int((bar_x1 - bar_x0) * frac), by0 + 30), (37, 99, 235), -1)
            cv2.putText(canvas, f"Physical Time: {t * dt_s:4.2f}s", (20, by0 + 29), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (15, 23, 42), 2, cv2.LINE_AA)

            rendered_cache[t] = canvas
            if t in qa_steps:
                cv2.imwrite(str(args.qa_dir / f"hero5_r6_step_{t:03d}.png"), canvas)

        cv2.imwrite(str(frames_dir / f"frame_{frame_idx:04d}.png"), rendered_cache[t])
        frame_idx += 1

    # Section C: 2-second quantitative results card
    card = _draw_results_card(W, H, summary_rows, (T_steps - 1) * dt_s, obj_scale)
    cv2.imwrite(str(args.qa_dir / "hero5_r6_results_card.png"), card)
    for _ in range(args.fps * 2):
        cv2.imwrite(str(frames_dir / f"frame_{frame_idx:04d}.png"), card)
        frame_idx += 1

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-framerate",
            str(args.fps),
            "-i",
            str(frames_dir / "frame_%04d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            "-movflags",
            "+faststart",
            str(args.out_mp4),
        ],
        check=True,
    )
    print(f"HERO5_R6_V3_OK: {args.out_mp4} ({frame_idx} frames @ {args.fps} fps, GT ghost + Viridis error + colorbar + slow-mo + results card)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
