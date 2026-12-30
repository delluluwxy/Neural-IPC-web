#!/usr/bin/env python3
"""Provenance gate: every number on a report page must trace back to code.

Chain checked for each registry entry:
    page number -> registry entry -> result file (hash + field) -> commit + script + checkpoint

Registry format (web_numbers.json, schema_version >= 3), one entry per reported number:
    "<key>": {
        "value": 1.08,                      # the number as reported
        "display": "1.08%",                 # exact text shown on the page
        "source_file": "results/e1b/summary.json",   # relative to --results-root, committed (no machine paths)
        "source_sha256": "<64 hex>",
        "field_path": "arms.per_cell.com_l2_pct",    # dotted path inside the result file ([i] for lists)
        "commit": "<clean-repo commit that produced the result>",
        "script": "scripts/demos/run_xxx.py",        # path inside the clean repo at that commit
        "command": "python scripts/demos/run_xxx.py --config ...",
        "checkpoint_sha256": "<hex or 'none' when no network is used>"
    }

Page format: wrap every reported number as  <span data-num="<key>">1.08%</span>.

Checks (exit code 0 only if all pass):
  A. every entry has all required fields;
  B. the result file exists under --results-root, its SHA-256 matches, the field resolves,
     and the value in the file equals the registry value to the displayed precision;
  C. the commit exists in the clean repo and is an ancestor of --main-ref;
  D. the script exists in the clean repo at that commit;
  E. every data-num on the page names a registry entry and shows that entry's display text;
  F. decimal numbers on the page that are NOT inside a data-num element are counted
     (formulas, references, headings, navigation and <code> are skipped) and must not exceed --max-untracked.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
import sys
from pathlib import Path

REQUIRED = ("value", "display", "source_file", "source_sha256", "field_path", "commit", "script", "command", "checkpoint_sha256")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve(obj, dotted: str):
    cur = obj
    for tok in re.findall(r"[^.\[\]]+|\[\d+\]", dotted):
        cur = cur[int(tok[1:-1])] if tok.startswith("[") else cur[tok]
    return cur


def decimals_shown(display: str) -> int:
    m = re.search(r"-?\d+(?:\.(\d+))?", display.replace(",", ""))
    return len(m.group(1)) if (m and m.group(1)) else 0


def git_ok(repo: Path, *args: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True).returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", type=Path, required=True)
    ap.add_argument("--html", type=Path, required=True)
    ap.add_argument("--results-root", type=Path, required=True)
    ap.add_argument("--clean-repo", type=Path, required=True)
    ap.add_argument("--main-ref", default="origin/main")
    ap.add_argument("--max-untracked", type=int, default=0)
    args = ap.parse_args()

    entries = json.loads(args.registry.read_text(encoding="utf-8"))["entries"]
    errors: list[str] = []

    for key, e in entries.items():
        missing = [k for k in REQUIRED if k not in e or e[k] in ("", None)]
        if missing:
            errors.append(f"A [{key}] missing fields: {missing}")
            continue
        src = Path(e["source_file"])
        if src.is_absolute():
            errors.append(f"B [{key}] source_file must be relative to the results root, got {src}")
        else:
            p = args.results_root / src
            if not p.is_file():
                errors.append(f"B [{key}] result file not found: {src}")
            elif sha256(p) != e["source_sha256"]:
                errors.append(f"B [{key}] result file hash differs from registry: {src}")
            else:
                try:
                    got = float(resolve(json.loads(p.read_text(encoding="utf-8")), e["field_path"]))
                    nd = decimals_shown(str(e["display"]))
                    if round(got, nd) != round(float(e["value"]), nd):
                        errors.append(f"B [{key}] file has {got}, registry has {e['value']} (compared to {nd} decimals)")
                except (KeyError, IndexError, TypeError, ValueError) as exc:
                    errors.append(f"B [{key}] cannot read field '{e['field_path']}' in {src}: {exc!r}")
        c = str(e["commit"])
        if not git_ok(args.clean_repo, "cat-file", "-e", f"{c}^{{commit}}"):
            errors.append(f"C [{key}] commit {c} not found in the clean repo")
        else:
            if not git_ok(args.clean_repo, "merge-base", "--is-ancestor", c, args.main_ref):
                errors.append(f"C [{key}] commit {c} is not on {args.main_ref}")
            if not git_ok(args.clean_repo, "cat-file", "-e", f"{c}:{e['script']}"):
                errors.append(f"D [{key}] script {e['script']} does not exist at commit {c}")

    page = args.html.read_text(encoding="utf-8")
    for m in re.finditer(r'<span[^>]*\bdata-num="([^"]+)"[^>]*>(.*?)</span>', page, flags=re.S):
        key, shown = m.group(1), html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
        if key not in entries:
            errors.append(f"E page cites unknown registry key '{key}'")
        elif str(entries[key].get("display", "")) != shown:
            errors.append(f"E [{key}] page shows '{shown}', registry display is '{entries[key].get('display')}'")

    body = re.sub(r'<span[^>]*\bdata-num="[^"]+"[^>]*>.*?</span>', " ", page, flags=re.S)
    body = re.sub(r"<(script|style|code|pre|nav|aside|h1|h2|h3|h4|h5|h6|summary)\b.*?</\1>", " ", body, flags=re.S)
    body = re.sub(r'<section[^>]*id="references".*?</section>', " ", body, flags=re.S)
    body = re.sub(r"\\\(.*?\\\)|\\\[.*?\\\]", " ", body, flags=re.S)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    untracked = re.findall(r"(?<![\w.])\d+\.\d+(?![\w.])", body)
    if len(untracked) > args.max_untracked:
        errors.append(f"F {len(untracked)} numbers on the page have no data-num (limit {args.max_untracked}); first: {untracked[:15]}")

    for line in errors:
        print("FAIL", line)
    print(f"entries={len(entries)} untracked_numbers={len(untracked)}")
    print("ALL PASS" if not errors else f"{len(errors)} CHECK(S) FAILED")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
