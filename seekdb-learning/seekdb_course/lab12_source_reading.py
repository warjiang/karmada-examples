"""Chapter 12: verify pinned package evidence and inspect the two query paths."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pylibseekdb

from seekdb_course.runtime import open_lab

EXPECTED = {
    "bindings_commit": "0d1cd473db05b37f51496116ca4b7187545f5eb6",
    "seekdb_commit": "ab58f3d233bc77481ef409cef7c42abc59326902",
    "engine_version": "1.4.1.0",
}

CALL_CHAINS = """
Current course path:
  Python lab
    |- pylibseekdb.open()/close() -> C/C++ binding -> manages local seekdb runtime
    |- PyMySQL -> local Unix socket / MySQL protocol -> seekdb engine

Optional native path (for source reading only):
  instance.connect() -> C++ Connection / Cursor -> C driver -> local seekdb
""".strip()


def find_build_info() -> Path:
    spec = importlib.util.find_spec("pylibseekdb")
    if spec is None or spec.origin is None:
        raise RuntimeError("pylibseekdb is not installed in this environment")
    path = Path(spec.origin).resolve().parent / "BUILD-INFO.json"
    if not path.exists():
        raise RuntimeError(f"BUILD-INFO.json not found at {path}")
    return path


def verify_installed_evidence() -> dict:
    build_info = json.loads(find_build_info().read_text(encoding="utf-8"))
    mismatches = {
        key: (EXPECTED[key], build_info.get(key))
        for key in EXPECTED
        if build_info.get(key) != EXPECTED[key]
    }
    if mismatches:
        raise RuntimeError(f"Installed package evidence mismatch: {mismatches}")
    return build_info


def verify_sources_md() -> None:
    sources = Path(__file__).resolve().parents[1] / "SOURCES.md"
    text = sources.read_text(encoding="utf-8")
    for key, value in EXPECTED.items():
        if value not in text:
            raise RuntimeError(f"SOURCES.md does not mention {key}={value}")


def check_runtime_api():
    required = ["open", "close", "SeekdbInstance", "Connection", "Cursor", "connection_options"]
    missing = [name for name in required if not hasattr(pylibseekdb, name)]
    if missing:
        raise RuntimeError(f"pylibseekdb missing expected attributes: {missing}")
    return required


def run_lab():
    build_info = verify_installed_evidence()
    verify_sources_md()
    required = check_runtime_api()
    print("Pinned package evidence:")
    for key, value in EXPECTED.items():
        print(f"  {key}: {value}")
    print("Package version:", build_info.get("package_versions", {}).get("python"))
    print("Engine platform:", build_info.get("engine_platform"))
    print("pylibseekdb attributes checked:", ", ".join(required))
    print(CALL_CHAINS)
    with open_lab("lab12") as db:
        with db.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT VERSION()")
                version = cursor.fetchone()[0]
        options = db.instance.connection_options()
        print("Runtime engine version:", version)
        print("connection_options keys:", sorted(options.keys()))
        if "seekdb-v1.4.1.0" not in version:
            raise RuntimeError(f"Unexpected engine version: {version}")
        if "unix_socket" not in options and "host" not in options:
            raise RuntimeError(f"Unexpected connection options: {options}")
    print("PASS: pinned evidence, SOURCES.md, runtime API and both query paths were checked.")
    return {"build_info": build_info, "engine_version": version}


if __name__ == "__main__":
    run_lab()
