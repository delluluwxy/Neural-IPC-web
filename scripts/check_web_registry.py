#!/usr/bin/env python3
"""Single-source-of-truth web_numbers.json registry validator (W-01 / #4287)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def check_registry(registry_path: Path, html_path: Path | None) -> int:
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    entries = data.get("entries")
    if not isinstance(entries, dict) or not entries:
        print(f"REGISTRY_CHECK FAIL: missing or empty 'entries' in {registry_path}")
        return 1
    html_text = html_path.read_text(encoding="utf-8") if html_path is not None else ""
    errors: list[str] = []
    sources_checked = 0
    ratios_checked = 0
    tokens_checked = 0

    for key, entry in entries.items():
        if not isinstance(entry, dict):
            continue
        src = entry.get("source_file")
        if isinstance(src, str) and src.strip():
            parts = [p.strip() for p in src.split("+") if p.strip()]
            base_dir = Path(parts[0]).parent if parts else Path(".")
            for idx, part in enumerate(parts):
                p = Path(part)
                if not p.is_absolute() and idx > 0:
                    p = base_dir / p
                sources_checked += 1
                if not p.exists():
                    errors.append(f"MISSING_SOURCE [{key}]: {p}")

        ours = entry.get("ours_ms_median")
        gt = entry.get("gt_ms_median")
        spd = entry.get("speedup")
        if all(isinstance(v, (int, float)) for v in (ours, gt, spd)) and ours > 0:
            ratios_checked += 1
            exp = gt / ours
            if abs(exp - spd) > max(0.05, 0.015 * exp):
                errors.append(f"RATIO_MISMATCH [{key}]: gt/ours={exp:.4f} vs speedup={spd}")

        if (
            isinstance(entry.get("ours_median_ms"), list)
            and isinstance(entry.get("libuipc_median_ms"), list)
            and isinstance(entry.get("speedup_median"), list)
        ):
            for idx, (o_v, g_v, s_v) in enumerate(
                zip(entry["ours_median_ms"], entry["libuipc_median_ms"], entry["speedup_median"])
            ):
                if o_v > 0:
                    ratios_checked += 1
                    exp = g_v / o_v
                    if abs(exp - s_v) > max(0.02, 0.01 * exp):
                        errors.append(f"RATIO_MISMATCH [{key}[{idx}]]: {g_v}/{o_v}={exp:.4f} vs {s_v}")

        if html_path is not None:
            tokens = entry.get("required_tokens")
            if isinstance(tokens, list):
                for tok in tokens:
                    tokens_checked += 1
                    if str(tok) not in html_text:
                        errors.append(f"MISSING_TOKEN [{key}]: {tok!r} not in {html_path.name}")
            elif isinstance(entry.get("display"), str):
                tokens_checked += 1
                if entry["display"] not in html_text:
                    errors.append(f"MISSING_TOKEN [{key}]: {entry['display']!r} not in {html_path.name}")
            elif isinstance(entry.get("display_wan"), str):
                tokens_checked += 1
                if entry["display_wan"] not in html_text:
                    errors.append(f"MISSING_TOKEN [{key}]: {entry['display_wan']!r} not in {html_path.name}")

    if errors:
        for err in errors:
            print(err)
        print(
            f"REGISTRY_CHECK FAIL: errors={len(errors)} sources={sources_checked} "
            f"ratios={ratios_checked} tokens={tokens_checked}"
        )
        return 1
    print(
        f"REGISTRY_CHECK PASS: entries={len(entries)} sources={sources_checked} "
        f"ratios={ratios_checked} tokens={tokens_checked}"
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate web_numbers.json registry against sources and HTML")
    ap.add_argument("--registry", type=Path, required=True)
    ap.add_argument("--html", type=Path, default=None)
    args = ap.parse_args()
    return check_registry(args.registry, args.html)


if __name__ == "__main__":
    raise SystemExit(main())
