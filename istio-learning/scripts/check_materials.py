"""Read-only checks plus an explicit local verification report."""
import argparse
import ast
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-source", action="store_true", help="Also verify the pinned upstream checkout")
    parser.add_argument("--source-dir", type=Path, help="Existing checkout; also enables source verification")
    args = parser.parse_args()
    errors = []
    lessons = sorted((ROOT / "lessons").glob("*.md"))
    if len(lessons) != 14:
        errors.append("Expected 14 lessons")
    for path in lessons:
        for section in ("## 学习", "## 练习", "## 测试"):
            if section not in path.read_text():
                errors.append(f"{path.name}: missing {section}")
    for path in ROOT.rglob("*.md"):
        if any(p in (".state", ".tools") for p in path.parts):
            continue
        for link in re.findall(r"\[[^\]]*\]\(([^)]+)\)", path.read_text()):
            if link.startswith(("https://", "http://", "#")):
                continue
            target = link.split("#", 1)[0]
            if target and not (path.parent / target).exists():
                errors.append(f"{path.relative_to(ROOT)}: broken link {target}")
    for path in ROOT.rglob("*.py"):
        if "__pycache__" not in path.parts:
            ast.parse(path.read_text(), str(path))
    for number in range(1, 8):
        if len(list((ROOT / "labs").glob(f"{number:02}-*.yaml"))) != 1:
            errors.append("Missing or duplicate lab fixture " + str(number))
    spec = json.loads((ROOT / "docs/source-reading-map.json").read_text())
    source_checked = args.with_source or args.source_dir is not None
    source = (args.source_dir or ROOT / spec["source_directory"]).resolve()
    commit, dirty = None, None
    entries = []
    if source_checked:
        try:
            commit = subprocess.check_output(
                ["git", "-C", str(source), "rev-parse", "HEAD"], text=True, stderr=subprocess.PIPE).strip()
            dirty = subprocess.check_output(
                ["git", "-C", str(source), "status", "--porcelain"], text=True, stderr=subprocess.PIPE).strip()
            if commit != spec["commit"] or dirty:
                errors.append("Source commit mismatch or dirty upstream tree")
            for entry in spec["entries"]:
                path = source / entry["path"]
                if not path.is_file():
                    errors.append("Missing source " + entry["path"])
                    continue
                lines = path.read_text().splitlines()
                symbols = {}
                for symbol in entry["symbols"]:
                    found = [i for i, line in enumerate(lines, 1) if symbol in line]
                    if not found:
                        errors.append(f"{entry['path']}: missing {symbol}")
                    symbols[symbol] = found[:5]
                entries.append({"path": entry["path"], "symbols": symbols})
        except (OSError, subprocess.CalledProcessError):
            errors.append("Cannot read upstream checkout; see LEARNING.md for source setup.")
    report = {
        "passed": not errors, "lessons": len(lessons), "lab_scenarios": 8,
        "policy_fixtures": 7, "source_checked": source_checked,
        "source_commit": commit, "source_clean": None if dirty is None else not dirty,
        "source_files": len(entries), "symbol_anchors": sum(len(e["symbols"]) for e in entries),
        "compiled": False, "upstream_go_tests_executed": False,
        "errors": errors, "entries": entries,
    }
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/materials-check.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    if errors:
        sys.exit("\n".join(errors))
    print("PASS: 14 lessons, 7 policy fixtures, local links, Python syntax.")
    if source_checked:
        print(f"PASS: {report['source_files']} source files / {report['symbol_anchors']} anchors.")
    else:
        print("SKIP: upstream source verification (use --with-source or --source-dir).")


if __name__ == "__main__":
    main()
