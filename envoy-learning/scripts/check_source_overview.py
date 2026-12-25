"""Check pinned source navigation; does not compile or run Envoy C++ tests."""
import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, help="Existing checkout, relative to the current directory")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "docs/source-reading-map.json").read_text())
    source = (args.source_dir or ROOT / manifest["source_directory"]).resolve()
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "mode": "static-source-navigation-check",
        "source_directory": manifest["source_directory"],
        "expected_commit": manifest["commit"],
        "compiled": False,
        "cpp_tests_executed": False,
        "passed": False,
        "files_checked": 0,
        "symbols_checked": 0,
        "errors": [],
    }
    try:
        actual = subprocess.run(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        report["actual_commit"] = actual
        if actual != manifest["commit"]:
            report["errors"].append("Source commit differs from overview baseline.")
        dirty = subprocess.run(
            ["git", "-C", str(source), "status", "--porcelain", "--untracked-files=no"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        if dirty:
            report["errors"].append("Source has tracked modifications; baseline is not pristine.")
        for entry in manifest["entries"]:
            path = source / entry["path"]
            if not path.is_file():
                report["errors"].append("Missing source file: " + entry["path"])
                continue
            text = path.read_text()
            report["files_checked"] += 1
            for symbol in entry["symbols"]:
                report["symbols_checked"] += 1
                if symbol not in text:
                    report["errors"].append(entry["path"] + ": missing " + symbol)
        report["passed"] = not report["errors"]
    except (OSError, subprocess.CalledProcessError) as error:
        report["errors"].append(str(error))
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    (results / "source-overview-check.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    if not report["passed"]:
        raise SystemExit("\n".join(report["errors"]))
    print(f"PASS: pinned commit, clean source, {report['files_checked']} files, "
          f"{report['symbols_checked']} source anchors. No compilation or C++ tests performed.")


if __name__ == "__main__":
    main()
