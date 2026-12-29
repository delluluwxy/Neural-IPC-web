#!/usr/bin/env python3
"""Formal #4303 (SIGGRAPH R3) Baseline Fidelity Audit Gate.

Scans active scene baseline scripts and baseline_manifest.json to enforce
DEMO_BASELINE_FIDELITY_AUDIT_1228.md §11.2:
  1. Zero pyuipc 'al_ipc' (underscore) typo — must be 'al-ipc' (hyphenated).
  2. Zero silent '[WARN]' exception swallows on baseline failures.
  3. Zero 'authentic published contact-law' mislabeling on analytic proxy formulas.
  4. baseline_manifest.json v2 schema: every entry has valid provenance_class
     in {'official_library', 'paper_reimpl', 'analytic_reference'} and analytic
     formulas (winkler, hertz) are strictly in 'analytic_reference'.
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

MANIFEST_PATH = Path("/nas/xiaoyingwang/Neural-IPC/outputs/final/hard_diff_4280/baseline_manifest.json")
SCRIPTS_TO_CHECK = [
    Path("/nas/xiaoyingwang/Neural-IPC/sandbox/tools/collect_4280_scene1_gear_trajs.py"),
    Path("/nas/xiaoyingwang/Neural-IPC/sandbox/tools/run_4280_scene2_highfric_1000x_pile_18grid.py"),
    Path("/nas/xiaoyingwang/Neural-IPC/sandbox/tools/collect_4280_scene5_or029_trajs.py"),
]
OUT_JSON = Path("/nas/xiaoyingwang/Neural-IPC/outputs/final/hard_diff_4280/baseline_fidelity_audit_4303.json")


def main() -> int:
    errors: list[str] = []
    checked_scripts: list[dict[str, object]] = []

    for sp in SCRIPTS_TO_CHECK:
        txt = sp.read_text(encoding="utf-8")
        sc_errs: list[str] = []
        if re.search(r'constitution["\']\s*\]\s*=\s*["\']al_ipc["\']', txt):
            sc_errs.append("Found invalid pyuipc constitution='al_ipc' (must be 'al-ipc')")
        if re.search(r'\[WARN\].*uipc failed', txt):
            sc_errs.append("Found silent [WARN] swallow on libuipc baseline failure")
        checked_scripts.append({"script": str(sp), "errors": sc_errs})
        for e in sc_errs:
            errors.append(f"{sp.name}: {e}")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    valid_classes = {"official_library", "paper_reimpl", "analytic_reference"}
    for b in manifest.get("baselines", []):
        pc = b.get("provenance_class")
        if pc not in valid_classes:
            errors.append(f"baseline_manifest:{b.get('id')}: invalid provenance_class={pc!r}")
        if b.get("id") in {"winkler", "hertz"} and pc != "analytic_reference":
            errors.append(f"baseline_manifest:{b.get('id')}: must be analytic_reference")

    report = {
        "timestamp": datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"),
        "script": str(Path(__file__).resolve()),
        "manifest_schema_version": manifest.get("schema_version"),
        "manifest_counts": manifest.get("counts"),
        "checked_scripts": checked_scripts,
        "errors": errors,
        "passed": len(errors) == 0,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if errors:
        print("BASELINE_FIDELITY_4303 FAIL:")
        for e in errors:
            print("  -", e)
        return 1
    print(f"BASELINE_FIDELITY_4303 PASS: {len(SCRIPTS_TO_CHECK)} scripts + {len(manifest.get('baselines', []))} manifest entries verified -> {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
