#!/usr/bin/env python3
"""Formal Demo Video QA & Per-Video Quantitative Mini-Table Generator (E-22, E-26 / #4295).

Inspects official demo MP4 videos using ffprobe + ffmpeg frame luma/motion sampling,
pairs each video with its authoritative quant JSON, writes per-video `*_qa.json`
reports, and generates consolidated `demo_video_mini_tables.{md,json}` for web/paper use.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

OFFICIAL_DIR = Path("/nas/xiaoyingwang/Neural-IPC/outputs/demos/official/hard_diff_demos_4280")
WEB_MEDIA_DIR = Path("/nas/xiaoyingwang/Neural-IPC/web_work/publish_1221/assets/videos")

VIDEO_SPECS: list[dict[str, Any]] = [
    {
        "scene_id": "scene1",
        "title": "Scene 1 · Sharp Gear High-Speed Impact into 591k Soft Body",
        "video": OFFICIAL_DIR / "scene1_sharp_gear_25baselines_3dgrid.mp4",
        "quant_json": OFFICIAL_DIR / "scene1_sharp_gear_25baselines_quant.json",
    },
    {
        "scene_id": "scene2",
        "title": "Scene 2 · High-Friction 1000x Stiffness Multi-Body Stack (N=8)",
        "video": OFFICIAL_DIR / "scene2_highfric_1000x_18baselines_3dgrid.mp4",
        "quant_json": OFFICIAL_DIR / "scene2_highfric_1000x_38baselines_quant.json",
    },
    {
        "scene_id": "scene3",
        "title": "Scene 3 · Articulated Soft-Pad Gripper Lift & Shake",
        "video": OFFICIAL_DIR / "scene3_soft_gripper_18baselines_3dgrid.mp4",
        "quant_json": OFFICIAL_DIR / "scene3_soft_gripper_18baselines_quant.json",
    },
    {
        "scene_id": "scene4",
        "title": "Scene 4 · High-Speed Oblique Spin Impact on Thin Plate",
        "video": OFFICIAL_DIR / "scene4_oblique_plate_24baselines_3dgrid.mp4",
        "quant_json": OFFICIAL_DIR / "scene4_oblique_plate_24baselines_quant.json",
    },
    {
        "scene_id": "scene5",
        "title": "Scene 5 · 591k-Tet Duck-Bunny Volumetric Collision",
        "video": OFFICIAL_DIR / "scene5_or029_590k_25baselines_3dgrid.mp4",
        "quant_json": OFFICIAL_DIR / "scene5_or029_25baselines_quant.json",
    },
    {
        "scene_id": "scene6",
        "title": "Scene 6 · LBS Skinned Soft Limb (16-Baseline Cantilever)",
        "video": OFFICIAL_DIR / "scene6_lbs_limb_16baselines_3dgrid.mp4",
        "quant_json": OFFICIAL_DIR / "scene6_lbs_limb_16baselines_quant.json",
    },
    {
        "scene_id": "scene6_web_selfcoll",
        "title": "Scene 6B · LBS Skinned Limb (4-Bone Self-Collision Web Demo)",
        "video": WEB_MEDIA_DIR / "demo_skinned_limb.mp4",
        "quant_json": Path("/nas/xiaoyingwang/Neural-IPC/outputs/final/skinned_limb_benchmark/skinned_limb_benchmark.json"),
    },
]


def _ffprobe_info(video_path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,nb_frames,duration:format=size,duration",
        "-of",
        "json",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    raw = json.loads(res.stdout)
    stream = (raw.get("streams") or [{}])[0]
    fmt = raw.get("format") or {}
    fps_str = str(stream.get("r_frame_rate") or "0/1")
    if "/" in fps_str:
        num, den = fps_str.split("/", 1)
        fps = float(num) / max(float(den), 1.0)
    else:
        fps = float(fps_str)
    dur = float(stream.get("duration") or fmt.get("duration") or 0.0)
    nb_frames_raw = stream.get("nb_frames")
    nb_frames = int(nb_frames_raw) if (nb_frames_raw and str(nb_frames_raw).isdigit()) else int(round(dur * fps))
    return {
        "codec": stream.get("codec_name", "unknown"),
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "fps": round(fps, 3),
        "duration_s": round(dur, 3),
        "nb_frames": nb_frames,
        "size_bytes": int(fmt.get("size") or video_path.stat().st_size),
    }


def _sample_frame_stats(video_path: Path, duration_s: float) -> dict[str, Any]:
    """Decode 3 tiny grayscale thumbnails (10%, 50%, 90%) via ffmpeg pipe to detect black/frozen videos."""
    fracs = [0.1, 0.5, 0.9]
    frames: list[bytes] = []
    for frac in fracs:
        t = max(0.0, min(duration_s * frac, max(duration_s - 0.05, 0.0)))
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            f"{t:.3f}",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-vf",
            "scale=64:36,format=gray",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode == 0 and res.stdout:
            frames.append(res.stdout)
    if not frames:
        return {"sampled": 0, "mean_luma": 0.0, "non_black": False, "non_frozen": False, "mean_frame_diff": 0.0}
    means = [sum(f) / len(f) for f in frames]
    diffs: list[float] = []
    for a, b in zip(frames, frames[1:]):
        n = min(len(a), len(b))
        if n > 0:
            diffs.append(sum(abs(a[i] - b[i]) for i in range(n)) / n)
    mean_diff = sum(diffs) / len(diffs) if diffs else 0.0
    return {
        "sampled": len(frames),
        "mean_luma": round(sum(means) / len(means), 2),
        "min_luma": round(min(means), 2),
        "max_luma": round(max(means), 2),
        "mean_frame_diff": round(mean_diff, 3),
        "non_black": max(means) > 10.0,
        "non_frozen": mean_diff > 0.25 if len(frames) >= 2 else True,
    }


def _extract_quant_rows(quant_path: Path) -> list[dict[str, Any]]:
    if not quant_path.exists():
        return []
    data = json.loads(quant_path.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    # Check common keys used across scene1..6 quant jsons
    candidates = (
        data.get("comparable_methods")
        or data.get("methods")
        or data.get("solvers")
        or data.get("results")
    )
    if candidates is None:
        for k, v in data.items():
            if k.startswith("solvers_3d_rendered_") and isinstance(v, list):
                candidates = v
                break
    if candidates is None:
        for k, v in data.items():
            if k.startswith("solvers_3d_rendered") and isinstance(v, list):
                candidates = v
                break
    if isinstance(candidates, list):
        for item in candidates:
            if isinstance(item, dict):
                rows.append(item)
    elif isinstance(candidates, dict):
        for name, item in candidates.items():
            if isinstance(item, dict):
                row = dict(item)
                row.setdefault("method", name)
                rows.append(row)
    return rows


def check_one(spec: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    video_path = Path(spec["video"])
    quant_path = Path(spec["quant_json"])
    issues: list[str] = []
    if not video_path.exists():
        issues.append(f"MISSING_VIDEO: {video_path}")
        probe = {}
        motion = {}
    else:
        probe = _ffprobe_info(video_path)
        motion = _sample_frame_stats(video_path, probe.get("duration_s", 0.0))
        if probe.get("width", 0) < 640 or probe.get("height", 0) < 360:
            issues.append(f"LOW_RESOLUTION: {probe.get('width')}x{probe.get('height')}")
        if probe.get("duration_s", 0.0) < 1.5:
            issues.append(f"TOO_SHORT: {probe.get('duration_s')}s")
        if probe.get("fps", 0.0) < 10.0:
            issues.append(f"LOW_FPS: {probe.get('fps')}")
        if not motion.get("non_black", False):
            issues.append("BLACK_VIDEO")
        if not motion.get("non_frozen", False):
            issues.append("FROZEN_VIDEO")

    quant_rows = _extract_quant_rows(quant_path)
    if not quant_path.exists():
        issues.append(f"MISSING_QUANT_JSON: {quant_path}")

    qa_record = {
        "schema_version": 1,
        "generated_at": dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"),
        "script": str(Path(__file__).resolve()),
        "scene_id": spec["scene_id"],
        "title": spec["title"],
        "video_path": str(video_path),
        "quant_json": str(quant_path),
        "quant_method_count": len(quant_rows),
        "probe": probe,
        "motion": motion,
        "issues": issues,
        "pass": len(issues) == 0,
    }
    qa_out = out_dir / f"{video_path.stem}_qa.json"
    qa_out.write_text(json.dumps(qa_record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return qa_record


def _format_mini_tables(qa_records: list[dict[str, Any]]) -> str:
    lines = [
        "# Official Demo Video QA & Per-Video Quantitative Mini-Tables (`#4295 / E-22, E-26`)",
        "",
        f"- **Generated**: `{dt.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}`",
        f"- **Script**: `{Path(__file__).resolve()}`",
        "",
        "## Video QA Gate Summary",
        "",
        "| Scene | Video | Resolution | FPS | Duration (s) | Mean Diff | Quant Solvers | Status |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for r in qa_records:
        p = r.get("probe") or {}
        m = r.get("motion") or {}
        res = f"{p.get('width', 0)}×{p.get('height', 0)}"
        status = "PASS" if r["pass"] else "FAIL: " + ", ".join(r["issues"])
        lines.append(
            f"| {r['scene_id']} | `{Path(r['video_path']).name}` | {res} | {p.get('fps', 0)} | "
            f"{p.get('duration_s', 0)} | {m.get('mean_frame_diff', 0)} | {r['quant_method_count']} | {status} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Demo video QA gate and mini-table generator")
    ap.add_argument("--out-dir", type=Path, default=OFFICIAL_DIR)
    ap.add_argument("--summary-dir", type=Path, default=Path("/nas/xiaoyingwang/Neural-IPC/outputs/final/hard_diff_4280"))
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.summary_dir.mkdir(parents=True, exist_ok=True)

    records = [check_one(spec, args.out_dir) for spec in VIDEO_SPECS]
    md = _format_mini_tables(records)
    (args.summary_dir / "demo_video_mini_tables.md").write_text(md, encoding="utf-8")
    (args.summary_dir / "demo_video_mini_tables.json").write_text(
        json.dumps({"generated_at": dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"), "videos": records}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    failed = [r for r in records if not r["pass"]]
    print(f"DEMO_VIDEO_QA: total={len(records)} pass={len(records) - len(failed)} fail={len(failed)}")
    for r in failed:
        print(f"  FAIL {r['scene_id']}: {r['issues']}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
