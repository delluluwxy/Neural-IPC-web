"""Week 9-10 page: the four figures of the problem-geometry section, drawn from results that already exist on NAS (no physics is recomputed).

  gallery        9 pairs of the dataset overview, same-name pairs numbered (一)(二), the pressing location marked red on both bodies.
  contact_patch  dragon-presses-bunny, deepest packet step: reference contact patch and QP loaded cells on the bunny surface, thin protrusion enlarged.
  local_rotation per-tet local rotation angle (0-70 deg) of the reference final deformation, next to the linear-elastic energy inflation factor.
  collapse       dragon-presses-bunny (or003): non-affine displacement of the online solve with the old constraint, with the strict elimination, and the reference.

Usage: python w9_10_problem_cases.py <gallery|contact_patch|local_rotation|collapse> <out_dir>
Every figure is written to <out_dir> together with a json holding the numbers it plots and the files it read.
Interpreter: /data/xiaoyingwang/projects/Neural-IPC-sandbox/.conda/genesis/bin/python (CPU only).

Files read per subcommand (all under /nas/xiaoyingwang/Neural-IPC/outputs):
  gallery        week8_1127/labels/<pair>_eq_d{12,8,6}/{config.json,final.npz}; the two tet meshes named in config.json (+ their .json: source object, edge).
  contact_patch  week9_1201/final/dynamic_duck_dragon_330steps_main_332d62c/dragon_presses_bunny_or003/{summary.json,per_frame_trajectories.npz};
                 tasks/jobs/mini_exp2_qp_packet_1210/dragon_*/m2_shard_dragon_presses_bunny_or003.npz and
                 tasks/impl_3853_1210/fault_a_active_set_split_dragon_c_offdiag3/shard_dragon_presses_bunny_or003_210_218_*.npz (QP packets, coarse poses);
                 the or003 tet meshes.
  local_rotation week8_1127/readout/{or009_eq_d8,or004_eq_d12}/result.json (+ the final positions and meshes it names);
                 tasks/impl_3854_1210/rotation_ratio/rotation_ratio.json (recorded ratios, cross-check).
  collapse       week8_1127/readout/or003_eq_d12/result.json (+ final positions and meshes);
                 tasks/impl_3854_1210/c2_on_state/or003_eq_d12/union_basis_online2_diag_projected_exact.json (recorded numbers, cross-check);
                 SOLUTION_FIELDS_DIR/{energy_fit,projected_solve}_{A,B}.npz (the two solved position fields; NOT on NAS yet, see collapse()).
"""
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.dont_write_bytecode = True
OUTPUTS = Path("/nas/xiaoyingwang/Neural-IPC/outputs")
TASKS = OUTPUTS / "tasks"
TASKS_ROTATION = TASKS / "impl_3854_1210"
FROZEN_CODE_ROOT = "/nas/xiaoyingwang/Neural-IPC/worktrees/frozen_integ_321e37e"   # code of the recorded rotation / union-basis runs
UPSTREAM_ROOT = "/data/xiaoyingwang/projects/NeuralIPC"                              # provides nipc, imported by the code above
sys.path[:0] = [FROZEN_CODE_ROOT, UPSTREAM_ROOT, str(TASKS_ROTATION)]

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.colors import Normalize  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

from neural_ipc_contact.core.geometry import affine_map_points, lumped_masses, surface_of_tets  # noqa: E402
from neural_ipc_contact.mesh.spatial_queries import near_contact_mask  # noqa: E402

LABELS = OUTPUTS / "week8_1127/labels"
READOUTS = OUTPUTS / "week8_1127/readout"
CN_OBJECT = {"duck": "鸭", "bunny": "兔", "dragon": "龙"}
CN_NUMBER = "一二三四五六七八九"
GALLERY_PAIRS = ["or002", "or003", "or007", "or008", "or009", "or012", "or013", "or014", "or029"]   # order of the existing overview figure
NAMED_PAIRS = GALLERY_PAIRS + ["or004"]   # all pairs the page names; or004 (兔压龙（一）) is outside the overview but fixes the (一)(二) numbering
DEPTH_TAGS = ("d12", "d8", "d6")          # label depth tags, deepest first; the first one with a final.npz is used
MARK_RADIUS_IN_EDGES = 1.0                # gallery: a surface vertex is "pressed" if within this many mesh edges of the other body's final surface
GRAY = np.array([0.78, 0.78, 0.80])
BODY_COLORS = {"A": np.array([0.20, 0.45, 0.88]), "B": np.array([0.98, 0.66, 0.30])}   # A (upper) blue, B (lower) orange, as in the overview figure
RED = np.array([0.90, 0.0, 0.0])
GREEN = np.array([0.10, 0.70, 0.20])
BLUE = np.array([0.10, 0.30, 0.95])


# ---------------------------------------------------------------------------------------------------------------- pair data
@lru_cache(maxsize=None)
def pair_inputs(pair):
    """Label run of one pair (deepest tag with a final state): mesh paths, source objects, mesh edge, barrier distance, final positions."""
    for tag in DEPTH_TAGS:
        run = LABELS / f"{pair}_eq_{tag}"
        if (run / "final.npz").is_file():
            break
    else:
        raise FileNotFoundError(f"{pair}: no final.npz under {LABELS}/{pair}_eq_{{{','.join(DEPTH_TAGS)}}}")
    cfg = json.loads((run / "config.json").read_text())
    meshes = [Path(cfg["mesh_a"]), Path(cfg["mesh_b"])]
    info = [json.loads(m.with_suffix(".json").read_text()) for m in meshes]
    assert info[0]["edge"] == info[1]["edge"], f"{pair}: the two bodies have different mesh edges"
    return dict(run=run, tag=tag, meshes=meshes, src=[i["src"] for i in info], edge=float(info[0]["edge"]), dhat=float(cfg["dhat"]), final=run / "final.npz")


def pair_name(pair):
    a, b = pair_inputs(pair)["src"]
    return f"{CN_OBJECT[a]}压{CN_OBJECT[b]}"


def pair_label(pair):
    """Pair name, numbered (一)(二)... in id order when several named pairs share the name."""
    same = sorted(p for p in NAMED_PAIRS if pair_name(p) == pair_name(pair))
    return pair_name(pair) if len(same) == 1 else f"{pair_name(pair)}（{CN_NUMBER[same.index(pair)]}）"


def load_mesh(path):
    z = np.load(path)
    return np.asarray(z["V"], np.float64), np.asarray(z["T"], np.int64)


# --------------------------------------------------------------------------------------------- orthographic surface painter
def unit(v):
    v = np.asarray(v, np.float64)
    return v / np.linalg.norm(v)


def direction_from_angles(azimuth_deg, elevation_deg):
    """Unit vector from the scene towards the camera, y up."""
    a, e = np.radians(azimuth_deg), np.radians(elevation_deg)
    return np.array([np.cos(e) * np.sin(a), np.sin(e), np.cos(e) * np.cos(a)])


def view_basis(direction, up=(0.0, 1.0, 0.0)):
    """Rows: screen x, screen y, depth axis (towards the camera). A larger depth is nearer."""
    d, up = unit(direction), unit(up)
    if abs(d @ up) > 0.999:
        up = np.array([1.0, 0.0, 0.0])
    right = unit(np.cross(up, d))
    return np.stack([right, np.cross(d, right), d])


def triangle_normals(tri):
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-300)


def surface_layer(vertices, faces, face_rgb, basis):
    """Front-facing triangles, lambert-shaded; faces are outward oriented. face_rgb: (3,) or (n_faces, 3)."""
    tri = vertices[faces]
    normal = triangle_normals(tri)
    keep = np.flatnonzero(normal @ basis[2] > 0)
    light = unit(basis[2] + 0.5 * basis[0] + 0.7 * basis[1])
    shade = 0.35 + 0.65 * np.clip(normal[keep] @ light, 0.0, 1.0)
    rgb = np.clip(np.broadcast_to(face_rgb, (len(faces), 3))[keep] * shade[:, None], 0.0, 1.0)
    rgba = np.c_[rgb, np.ones(len(keep))]
    return dict(xy=tri[keep] @ basis[:2].T, face=rgba, edge=rgba, depth=tri[keep].mean(1) @ basis[2])


def quad_layer(centers, normals, tangents, size, rgb, alpha, basis, bias):
    """Small squares lying on the surface (side `size`, in the plane given by normal and tangent), drawn just in front of it."""
    keep = normals @ basis[2] > 0
    c, n, t, s = centers[keep], normals[keep], tangents[keep], np.broadcast_to(size, (len(centers),))[keep]
    t2 = np.cross(n, t)
    sign = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], np.float64)
    corners = c[:, None, :] + 0.5 * s[:, None, None] * (sign[None, :, 0, None] * t[:, None, :] + sign[None, :, 1, None] * t2[:, None, :])
    face = np.tile(np.r_[rgb, alpha], (len(c), 1))
    return dict(xy=corners @ basis[:2].T, face=face, edge=face * np.array([1, 1, 1, 0]), depth=c @ basis[2] + bias)


def render(ax, layers, window=None):
    """Painter's algorithm over the layers (far to near) in one PolyCollection; window = (x0, x1, y0, y1) in screen units."""
    n_corner = max(l["xy"].shape[1] for l in layers)  # triangles and squares share one array: repeat the last corner of the shorter polygons
    xy = np.concatenate([np.concatenate([l["xy"]] + [l["xy"][:, -1:]] * (n_corner - l["xy"].shape[1]), axis=1) for l in layers])
    face = np.concatenate([l["face"] for l in layers])
    edge = np.concatenate([l["edge"] for l in layers])
    depth = np.concatenate([l["depth"] for l in layers])
    if window is not None:
        c = xy.mean(1)
        pad = 0.05 * max(window[1] - window[0], window[3] - window[2])
        inside = (c[:, 0] > window[0] - pad) & (c[:, 0] < window[1] + pad) & (c[:, 1] > window[2] - pad) & (c[:, 1] < window[3] + pad)
        xy, face, edge, depth = xy[inside], face[inside], edge[inside], depth[inside]
    order = np.argsort(depth, kind="stable")
    ax.add_collection(PolyCollection(xy[order], facecolors=face[order], edgecolors=edge[order], linewidths=0.25))
    if window is None:
        window = (xy[:, :, 0].min(), xy[:, :, 0].max(), xy[:, :, 1].min(), xy[:, :, 1].max())
    ax.set_xlim(window[0], window[1])
    ax.set_ylim(window[2], window[3])
    ax.set_aspect("equal")
    ax.axis("off")


def screen_bounds(points, basis, margin=0.03):
    xy = points @ basis[:2].T
    lo, hi = xy.min(0), xy.max(0)
    pad = margin * (hi - lo).max()
    return lo[0] - pad, hi[0] + pad, lo[1] - pad, hi[1] + pad


def setup_font(size):
    font_manager.fontManager.addfont("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf")   # Chinese; DejaVu first, Droid draws digits as boxes
    plt.rcParams.update({"font.size": size, "font.family": ["DejaVu Sans", "Droid Sans Fallback"]})


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n", encoding="utf-8")


def boundary_faces_with_owner(V, T):
    """Boundary triangles of a tet mesh, outward oriented, and the tet each belongs to."""
    T = np.asarray(T, np.int64)
    faces = T[:, [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]]].reshape(-1, 3)
    owner = np.repeat(np.arange(len(T)), 4)
    s = np.sort(faces, axis=1)
    n = int(s.max()) + 1
    _, first, count = np.unique((s[:, 0] * n + s[:, 1]) * n + s[:, 2], return_index=True, return_counts=True)
    first = first[count == 1]
    faces, owner = faces[first], owner[first]
    out = V[faces].mean(1) - V[T[owner]].mean(1)
    flip = np.einsum("ij,ij->i", triangle_normals(V[faces]), out) < 0
    faces[flip] = faces[flip][:, [0, 2, 1]]
    return faces, owner


# --------------------------------------------------------------------------------------------------------------- 1. gallery
def gallery(out_dir):
    setup_font(17)
    basis = view_basis(direction_from_angles(35.0, 22.0))
    fig, axes = plt.subplots(3, 3, figsize=(13.0, 12.0))
    report = []
    for ax, pair in zip(axes.ravel(), GALLERY_PAIRS):
        inp = pair_inputs(pair)
        pos = np.load(inp["final"])
        layers, bounds, row = [], [], dict(pair=pair, label=pair_label(pair), source_objects=inp["src"], depth_tag=inp["tag"], mesh_edge=inp["edge"],
                                           mark_radius=MARK_RADIUS_IN_EDGES * inp["edge"], final_positions=str(inp["final"]))
        meshes = [load_mesh(m) for m in inp["meshes"]]
        final = [np.asarray(pos["X_A"], np.float64), np.asarray(pos["X_B"], np.float64)]
        faces = [surface_of_tets(T) for _, T in meshes]
        for k, side in enumerate("AB"):
            other = 1 - k
            surf = np.unique(faces[k])
            pressed = np.zeros(len(meshes[k][0]), bool)
            pressed[surf] = near_contact_mask(final[k][surf], final[other], faces[other], MARK_RADIUS_IN_EDGES * inp["edge"])
            frac = pressed[faces[k]].mean(1)[:, None]
            color = (1.0 - frac) * BODY_COLORS[side] + frac * RED
            layers.append(surface_layer(meshes[k][0], faces[k], color, basis))
            bounds.append(meshes[k][0][surf])
            row[f"pressed_surface_vertices_{side}"] = int(pressed.sum())
        render(ax, layers, screen_bounds(np.concatenate(bounds), basis))
        ax.set_title(row["label"], fontsize=21, pad=2)
        report.append(row)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.95, bottom=0.07, wspace=0.02, hspace=0.12)
    fig.legend(handles=[Patch(color=BODY_COLORS["A"], label="压下的物体（上）"), Patch(color=BODY_COLORS["B"], label="被压的物体（下）"),
                        Patch(color=RED, label=f"压入位置（终态两体相距不到 {MARK_RADIUS_IN_EDGES:g} 个网格边长的表面）")], loc="lower center", ncol=3, frameon=False, fontsize=16)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "w9_10_fig_dataset_gallery.png", dpi=150)
    write_json(out_dir / "w9_10_fig_dataset_gallery.json", dict(pairs=report, view="azimuth 35 deg, elevation 22 deg", pose="rest placement of the meshes"))


# ---------------------------------------------------------------------------------------------------------- 2. contact_patch
SCENE_DIR = OUTPUTS / "week9_1201/final/dynamic_duck_dragon_330steps_main_332d62c/dragon_presses_bunny_or003"
SCENE_PAIR = "or003"
PACKET_SHARDS = sorted((TASKS / "jobs/mini_exp2_qp_packet_1210").glob("dragon_*/m2_shard_dragon_presses_bunny_or003.npz")) + [
    TASKS / "impl_3853_1210/fault_a_active_set_split_dragon_c_offdiag3/shard_dragon_presses_bunny_or003_210_218_dragon_presses_bunny_or003.npz"]
SAMPLES_PER_EDGE = 8       # barycentric subdivision used to sample the surface for the reference contact patch (spacing ~ the lattice cell size)
ZOOM_FACTOR = 1.8          # half-width of the enlarged window = this many times the half-extent of the marked region


def shard_first_step(path):
    """First trajectory step of a packet shard: from the m2_shard.json next to it, else from the _<first>_<last>_ in its file name."""
    meta = path.with_name("m2_shard.json")
    if meta.is_file():
        for sc in json.loads(meta.read_text())["scenes"]:
            if Path(sc["shard_npz"]) == path:
                return int(sc["step_range"][0])
    match = re.search(r"_(\d+)_(\d+)_", path.name)
    if match is None:
        raise ValueError(f"cannot tell the first step of {path}")
    return int(match.group(1))


def packet_steps():
    """(step, shard path, row slice) of every step that has a QP packet in some shard."""
    found = []
    for path in PACKET_SHARDS:
        z = np.load(path)
        offsets, has = z["S3_ref_qp_offsets"], z["S3_ref_has_pkt"]
        assert len(offsets) == len(has) + 1, f"{path}: offsets and has_pkt disagree"
        first = shard_first_step(path)
        found += [(first + i, path, slice(int(offsets[i]), int(offsets[i + 1]))) for i in range(len(has)) if has[i] and offsets[i + 1] > offsets[i]]
    steps = [f[0] for f in found]
    assert len(steps) == len(set(steps)), "a step has packets in two shards"
    return found


def surface_rows(faces_full, surface_ids):
    """Faces given in full-mesh vertex ids -> rows of the surface-vertex arrays of the trajectory file."""
    assert np.array_equal(surface_ids, np.unique(faces_full)), "surface_ids are not the sorted surface vertex ids"
    return np.searchsorted(surface_ids, faces_full)


def longest_edge(vertices, faces):
    tri = vertices[faces]
    return float(np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2).max())


def barycentric_grid(n):
    ij = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]
    return np.array([[i / n, j / n, (n - i - j) / n] for i, j in ij])


def reference_contact_samples(gt_self, faces_self, gt_other, faces_other, d_hat):
    """Material points (triangle id, barycentric coordinates) of the surface `self` that lie within d_hat of the other surface in the reference state.
    Same query as the contact mask of the benchmark (near_contact_mask), applied to a barycentric sampling of the triangles near the other body."""
    reach = d_hat + longest_edge(gt_self, faces_self) + longest_edge(gt_other, faces_other)
    near_vertex = cKDTree(gt_other[np.unique(faces_other)]).query(gt_self)[0] <= reach
    tri_ids = np.flatnonzero(near_vertex[faces_self].any(1))
    bary = barycentric_grid(SAMPLES_PER_EDGE)
    points = np.einsum("mk,tkc->tmc", bary, gt_self[faces_self[tri_ids]]).reshape(-1, 3)
    mask = near_contact_mask(points, gt_other, faces_other, d_hat).reshape(len(tri_ids), len(bary))
    t_index, b_index = np.nonzero(mask)
    return tri_ids[t_index], bary[b_index], len(bary), int(len(tri_ids))


def contact_patch(out_dir):
    setup_font(17)
    inp = pair_inputs(SCENE_PAIR)
    assert inp["src"] == ["dragon", "bunny"], f"{SCENE_PAIR} is not dragon-presses-bunny: {inp['src']}"
    d_hat = float(json.loads((SCENE_DIR / "summary.json").read_text())["contact_d_hat"])
    traj = np.load(SCENE_DIR / "per_frame_trajectories.npz")
    depth = np.asarray(traj["reference_solution_indentation_depth"])
    found = packet_steps()
    step, shard_path, rows = max(found, key=lambda f: depth[f[0]])   # the deepest reference indentation among the steps with a QP packet
    shard = np.load(shard_path)
    meshes = [load_mesh(m) for m in inp["meshes"]]
    ids = [np.asarray(traj["surface_ids_a"], np.int64), np.asarray(traj["surface_ids_b"], np.int64)]
    faces = [surface_rows(surface_of_tets(T), i) for (_, T), i in zip(meshes, ids)]
    gt = [np.asarray(traj["reference_solution_surf_verts_a"][step], np.float64), np.asarray(traj["reference_solution_surf_verts_b"][step], np.float64)]
    rest_b, rest_com_b = np.asarray(traj["rest_surf_verts_b"], np.float64), np.asarray(traj["rest_com_b"], np.float64)
    assert np.allclose(rest_b, meshes[1][0][ids[1]]), "bunny rest surface of the trajectory differs from the mesh"
    # coarse (affine) pose of the bunny at this step: the state the QP sees; x = com + A (X - com0)
    A_b, com_b = shard["S3_ref_A_b_full"][step], shard["S3_ref_com_b_full"][step]
    assert np.allclose(A_b, traj["reference_solution_A_b"][step], atol=1e-9) and np.allclose(com_b, traj["reference_solution_com_b"][step], atol=1e-9)
    posed = affine_map_points(com_b - A_b @ rest_com_b, A_b, rest_b)
    tri_posed = posed[faces[1]]
    normals = triangle_normals(tri_posed)
    tangents = unit_rows(tri_posed[:, 1] - tri_posed[:, 0])
    area = 0.5 * np.linalg.norm(np.cross(tri_posed[:, 1] - tri_posed[:, 0], tri_posed[:, 2] - tri_posed[:, 0]), axis=1)

    # reference contact patch (bunny material points within d_hat of the dragon in the reference state), shown on the coarse-pose bunny
    t_ref, b_ref, n_per_tri, n_tri_tested = reference_contact_samples(gt[1], faces[1], gt[0], faces[0], d_hat)
    ref_center = np.einsum("nk,nkc->nc", b_ref, tri_posed[t_ref])
    ref_size = 1.2 * np.sqrt(area[t_ref] / n_per_tri)
    # QP loaded cells: lattice points of the packet with pressure, projected to the closest point of the coarse-pose bunny surface
    pts, h, pf = (np.asarray(shard[f"S3_ref_qp_{k}"][rows], np.float64) for k in ("pts", "h", "pf"))
    loaded = pf > 0
    closest, dist, qp_tri = trimesh.Trimesh(posed, faces[1], process=False).nearest.on_surface(pts[loaded])
    qp_size = h[loaded]

    # view: from outside the pressed surface, tilted 35 deg away from the mean normal towards the world axis least aligned with it
    mean_normal = unit(normals[np.r_[t_ref, qp_tri]].sum(0))
    side = np.eye(3)[np.argmin(np.abs(mean_normal))]
    side = unit(side - (side @ mean_normal) * mean_normal)
    basis = view_basis(np.cos(np.radians(35)) * mean_normal + np.sin(np.radians(35)) * side)
    extent = float(np.ptp(posed @ basis[2]))
    marks = [quad_layer(ref_center, normals[t_ref], tangents[t_ref], ref_size, GREEN, 0.95, basis, 1e-3 * extent),
             quad_layer(closest, normals[qp_tri], tangents[qp_tri], qp_size, BLUE, 0.6, basis, 2e-3 * extent)]
    base = surface_layer(posed, faces[1], GRAY, basis)
    mark_xy = np.concatenate([closest, ref_center]) @ basis[:2].T
    lo, hi = mark_xy.min(0), mark_xy.max(0)
    centre, half = (lo + hi) / 2, ZOOM_FACTOR * max(hi - lo) / 2
    zoom = (centre[0] - half, centre[0] + half, centre[1] - half, centre[1] + half)

    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(15.5, 8.0), gridspec_kw=dict(width_ratios=[1, 1.15]))
    render(ax0, [base] + marks, screen_bounds(posed, basis))
    ax0.add_patch(Rectangle((zoom[0], zoom[2]), zoom[1] - zoom[0], zoom[3] - zoom[2], fill=False, edgecolor="black", linewidth=2.0))
    ax0.set_title("兔整体（粗模型位姿）", fontsize=20)
    render(ax1, [base] + marks, zoom)
    ax1.set_title("受压处的薄突出部（上图方框，放大）", fontsize=20)
    area_ref = float((area[t_ref] / n_per_tri).sum())
    area_qp = float((qp_size ** 2).sum())
    fig.suptitle(f"龙撞兔（{pair_label(SCENE_PAIR)}的动态算例）第 {step} 步，标准答案压深 {depth[step]:.2f}：兔表面的接触斑与 QP 受压格", fontsize=21)
    legend = [Patch(color=GREEN, label=f"标准答案接触斑（间距 < {d_hat:g}），面积 {area_ref:.3f}"),
              Patch(color=BLUE, label=f"QP 受压格 {int(loaded.sum())} 个，面积 {area_qp:.3f}（标准答案的 {area_qp / area_ref:.2f} 倍）")]
    fig.legend(handles=legend, loc="lower center", ncol=2, frameon=False, fontsize=17)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.07, wspace=0.03)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "w9_10_fig_contact_patch.png", dpi=150)
    write_json(out_dir / "w9_10_fig_contact_patch.json", dict(
        scene=SCENE_DIR.name, step=step, step_rule="deepest reference_solution_indentation_depth among the steps that have a QP packet",
        packet_steps_and_depth={int(s): float(depth[s]) for s, _, _ in found}, d_hat=d_hat, shard=str(shard_path),
        reference_patch=dict(n_samples=int(len(t_ref)), n_triangles_tested=n_tri_tested, samples_per_triangle=n_per_tri, area=area_ref),
        qp=dict(n_packet_cells=int(len(pts)), n_loaded_cells=int(loaded.sum()), cell_side_median=float(np.median(qp_size)), area=area_qp,
                distance_to_coarse_surface_median=float(np.median(dist)), distance_to_coarse_surface_p90=float(np.percentile(dist, 90))),
        qp_area_over_reference_area=area_qp / area_ref, pose="coarse affine pose of the bunny; reference patch carried over by material point"))


def unit_rows(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-300)


# ---------------------------------------------------------------------------------------------------------- 3. local_rotation
ROTATION_CASES = [("or009_eq_d8", "A"), ("or004_eq_d12", "B")]   # 兔压兔 (the pressing rabbit), 兔压龙（一） (the dragon)
ROTATION_MAX_DEGREES = 70.0


def readout_inputs(case):
    inp = json.loads((READOUTS / case / "result.json").read_text())["inputs"]
    return inp, np.load(inp["positions"])


def local_rotation(out_dir):
    import local_rotation_energy_ratio as lre   # the one definition of the per-tet rotation angle (angle of polar(F) against the global rotation)
    setup_font(17)
    recorded = {(r["case"], r["body"]): r for r in json.loads((TASKS_ROTATION / "rotation_ratio/rotation_ratio.json").read_text())}
    cmap = matplotlib.colormaps["YlOrRd"]   # light at 0 so the low-rotation part of the body keeps its shape
    norm = Normalize(0.0, ROTATION_MAX_DEGREES)
    fig, axes = plt.subplots(len(ROTATION_CASES), 2, figsize=(14.0, 7.6 * len(ROTATION_CASES)))
    report = []
    for row_axes, (case, side) in zip(axes, ROTATION_CASES):
        inp, pos = readout_inputs(case)
        k = "AB".index(side)
        V, T = load_mesh(inp[("mesh_a", "mesh_b")[k]])
        X = np.asarray(pos[("X_A", "X_B")[k]], np.float64)
        E, nu = inp["materials"][k]
        Dm_inv, vol = lre.bench._precompute_tet_rest(V, T)
        e_snh, e_lin, e_cor, angle = lre._energies(X, V, T, Dm_inv, vol, E, nu)
        rec = recorded[(case, side)]
        assert abs(e_lin / e_snh - rec["r_lin"]) < 1e-6 * rec["r_lin"] and abs(angle.max() - rec["rot_deg_max"]) < 1e-6 * rec["rot_deg_max"], \
            f"{case} {side}: recomputed ratios differ from rotation_ratio.json"
        pair = case.split("_")[0]
        object_name = CN_OBJECT[pair_inputs(pair)["src"][k]]
        title = f"{pair_label(pair)}中{'压下' if side == 'A' else '被压'}的{object_name}"
        rgb = cmap(norm(angle))[:, :3]
        # exterior
        faces, owner = boundary_faces_with_owner(X, T)
        basis = view_basis(direction_from_angles(35.0, 20.0))
        render(row_axes[0], [surface_layer(X, faces, rgb[owner], basis)], screen_bounds(X, basis))
        # cut-away: remove the half-space behind the plane through the tet of the largest angle, normal along the world axis closest to the body middle there
        centroid = X[T].mean(1)
        c_max = centroid[np.argmax(angle)]
        mid, span = (X.max(0) + X.min(0)) / 2, X.max(0) - X.min(0)
        axis = int(np.argmin(np.abs(c_max - mid) / span))
        keep = np.flatnonzero(centroid[:, axis] <= c_max[axis])
        faces_cut, owner_cut = boundary_faces_with_owner(X, T[keep])
        look = np.eye(3)[axis] + 0.35 * np.eye(3)[2 if axis == 1 else 1]
        basis_cut = view_basis(look)
        render(row_axes[1], [surface_layer(X, faces_cut, rgb[keep][owner_cut], basis_cut)], screen_bounds(X, basis_cut))
        row_axes[0].set_title(f"{title}\n线弹性能量 {rec['r_lin']:.1f} 倍，共旋 {rec['r_corot']:.2f} 倍\n最大局部转角 {rec['rot_deg_max']:.0f}°", fontsize=16)
        row_axes[1].set_title(f"同一形变，沿 {'xyz'[axis]} 轴切开\n（保留 {'xyz'[axis]} ≤ {c_max[axis]:.2f}，露出内部四面体）", fontsize=16)
        report.append(dict(case=case, body=side, title=title, r_lin=rec["r_lin"], r_corot=rec["r_corot"], rot_deg_median=rec["rot_deg_median"], rot_deg_p90=rec["rot_deg_p90"],
                           rot_deg_max=rec["rot_deg_max"], n_tets=int(len(T)), n_tets_above_scale_max=int((angle > ROTATION_MAX_DEGREES).sum()),
                           cut_axis="xyz"[axis], cut_position=float(c_max[axis]), positions=inp["positions"]))
    fig.subplots_adjust(left=0.01, right=0.88, top=0.92, bottom=0.02, wspace=0.03, hspace=0.14)
    cax = fig.add_axes([0.91, 0.25, 0.018, 0.5])
    fig.colorbar(ScalarMappable(norm, cmap), cax=cax).set_label("每个四面体的局部转角（度）", fontsize=18)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "w9_10_fig_local_rotation.png", dpi=150)
    write_json(out_dir / "w9_10_fig_local_rotation.json", dict(rows=report, scale=[0.0, ROTATION_MAX_DEGREES], recorded_from=str(TASKS_ROTATION / "rotation_ratio/rotation_ratio.json")))


# ------------------------------------------------------------------------------------------------------------------ 4. collapse
COLLAPSE_CASE = "or003_eq_d12"
COLLAPSE_RECORD = TASKS_ROTATION / "c2_on_state/or003_eq_d12/union_basis_online2_diag_projected_exact_fields_rerun.json"   # the 20-round run that saved the fields
SOLUTION_FIELDS_DIR = TASKS_ROTATION / "c2_on_state/or003_eq_d12/union_basis_online2_diag_projected_exact_fields_rerun_fields"
SOLUTION_KINDS = [("energy_fit", "在线求解\n（原约束：固定仿射列系数）"), ("projected_solve", "严格消元后\n（仿射投影精确等于已知值）")]


def mass_weighted_affine_fit(V, T, X):
    """Positions of the mass-weighted least-squares affine fit of X on the rest positions V (the fit that defines the non-affine part in the union-basis run)."""
    sw = np.sqrt(np.asarray(lumped_masses(V, T, 1.0), np.float64))[:, None]
    Vh = np.hstack([V, np.ones((len(V), 1))])
    return Vh @ np.linalg.lstsq(sw * Vh, sw * X, rcond=None)[0]


def rms(D):
    return float(np.sqrt(np.mean(np.sum(D ** 2, axis=1))))


def check_recorded(name, got, recorded, rel=1e-4, floor=1e-9):
    if abs(got - recorded) > max(rel * abs(recorded), floor):
        raise RuntimeError(f"{name}: recomputed {got:.6g} differs from the recorded {recorded:.6g}; the solution fields are not those of {COLLAPSE_RECORD.name}")


def collapse(out_dir):
    missing = [str(SOLUTION_FIELDS_DIR / f"{kind}_{side}.npz") for kind, _ in SOLUTION_KINDS for side in "AB" if not (SOLUTION_FIELDS_DIR / f"{kind}_{side}.npz").is_file()]
    if missing:
        raise SystemExit("collapse: the solved position fields of the two online solves are not saved on NAS (the run json holds scalars only). Missing:\n  "
                         + "\n  ".join(missing) + "\nEach npz needs the key X: (n_vertices, 3) positions of that body, i.e. X_f (energy_fit) and X_p (projected_solve) "
                         "of union_basis_check.py for the case, saved by re-running that job once.")
    setup_font(16)
    recorded = {r["body"]: r for r in json.loads(COLLAPSE_RECORD.read_text())}
    inp, pos = readout_inputs(COLLAPSE_CASE)
    pair = COLLAPSE_CASE.split("_")[0]
    cmap = matplotlib.colormaps["inferno"]
    basis = view_basis(direction_from_angles(35.0, 20.0))
    fig, axes = plt.subplots(2, 3, figsize=(17.0, 12.0))
    report = []
    for row, side in zip(axes, "AB"):
        k = "AB".index(side)
        V, T = load_mesh(inp[("mesh_a", "mesh_b")[k]])
        X_gt = np.asarray(pos[("X_A", "X_B")[k]], np.float64)
        faces = surface_of_tets(T)
        affine_gt = mass_weighted_affine_fit(V, T, X_gt)
        fields = [(label, np.asarray(np.load(SOLUTION_FIELDS_DIR / f"{kind}_{side}.npz")["X"], np.float64), kind) for kind, label in SOLUTION_KINDS] + [("标准答案", X_gt, None)]
        scale = float(np.percentile(np.linalg.norm(X_gt - affine_gt, axis=1), 99.5))
        norm = Normalize(0.0, scale)
        rec = recorded[side]["energy_fit"]["diag"]
        check_recorded(f"{side} reference non-affine rms", rms(X_gt - affine_gt), rec["nonaffine_rms"]["gt"]["rms_all"])
        info = dict(body=side, object=pair_inputs(pair)["src"][k], color_scale_max=scale, panels=[])
        bounds = []
        for ax, (label, X, kind) in zip(row, fields):
            own = X - mass_weighted_affine_fit(V, T, X)
            offset = rms(mass_weighted_affine_fit(V, T, X) - affine_gt)
            if kind is not None:
                ap = rec["affine_projection"]
                check_recorded(f"{side} {kind} affine offset rms", offset, ap["energy_fit" if kind == "energy_fit" else "projected_solve"]["affine_offset_rms"])
                check_recorded(f"{side} {kind} non-affine rms", rms(own), ap["energy_fit"]["nonaffine_rms_own_fit"]["rms_all"] if kind == "energy_fit"
                               else ap["projected_solve"]["nonaffine_rms"]["rms_all"])
            vertex_value = np.linalg.norm(own, axis=1)
            render(ax, [surface_layer(X, faces, cmap(norm(vertex_value[faces].mean(1)))[:, :3], basis)])
            bounds.append(X[np.unique(faces)])
            ax.set_title(label, fontsize=18)
            ax.text(0.5, -0.02, f"非仿射位移均方根 {rms(own):.4f}\n仿射部分偏离标准答案 {offset:.3g}", transform=ax.transAxes, ha="center", va="top", fontsize=14)
            info["panels"].append(dict(panel=label, nonaffine_rms=rms(own), affine_offset_rms=offset))
        lim = screen_bounds(np.concatenate(bounds), basis)
        for ax in row:
            ax.set_xlim(lim[0], lim[1])
            ax.set_ylim(lim[2], lim[3])
        row[0].text(-0.02, 0.5, CN_OBJECT[info["object"]], transform=row[0].transAxes, rotation=90, ha="right", va="center", fontsize=24)
        fig.colorbar(ScalarMappable(norm, cmap), ax=list(row), shrink=0.8, pad=0.01).set_label("非仿射位移大小（相对自身的仿射拟合）", fontsize=15)
        report.append(info)
    fig.suptitle(f"{pair_label(pair)}：在线求解与标准答案的非仿射位移", fontsize=22)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "w9_10_fig_collapse.png", dpi=150, bbox_inches="tight")
    write_json(out_dir / "w9_10_fig_collapse.json", dict(case=COLLAPSE_CASE, bodies=report, solution_fields=str(SOLUTION_FIELDS_DIR), recorded_from=str(COLLAPSE_RECORD)))


SUBCOMMANDS = dict(gallery=gallery, contact_patch=contact_patch, local_rotation=local_rotation, collapse=collapse)

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in SUBCOMMANDS:
        raise SystemExit(f"usage: python w9_10_problem_cases.py <{'|'.join(SUBCOMMANDS)}> <out_dir>")
    SUBCOMMANDS[sys.argv[1]](Path(sys.argv[2]))
