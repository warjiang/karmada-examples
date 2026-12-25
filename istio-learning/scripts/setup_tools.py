"""Prepare project-local macOS ARM64 tools; verify pinned official SHA256."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".tools"
DOWNLOADS = [
    ("kind", "https://github.com/kubernetes-sigs/kind/releases/download/v0.30.0/kind-darwin-arm64",
     "ceaf40df1d1551c481fb50e3deb5c3deecad5fd599df5469626b70ddf52a1518"),
    ("istioctl.tar.gz", "https://github.com/istio/istio/releases/download/1.32.1/istioctl-1.32.1-osx-arm64.tar.gz",
     "f4d6748e7f01dca0317dc1af9c37bbc00132006637829ea450ce9132ba68b92c"),
]


def main():
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        raise SystemExit("This bootstrap is pinned to macOS ARM64. Select official platform artifacts explicitly.")
    TOOLS.mkdir(exist_ok=True)
    report = []
    for name, url, expected in DOWNLOADS:
        path = TOOLS / name
        if not path.exists():
            subprocess.run(["curl", "-fL", "--max-time", "300", url, "-o", str(path)], check=True)
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise SystemExit(f"Checksum mismatch: {path}; inspect the file, do not execute it.")
        report.append({"artifact": name, "url": url, "sha256": actual, "verified": True})
    with tarfile.open(TOOLS / "istioctl.tar.gz") as archive:
        member = archive.getmember("istioctl")
        if not member.isfile():
            raise SystemExit("Unexpected archive member")
        archive.extract(member, TOOLS, filter="data")
    for name in ("kind", "istioctl"):
        os.chmod(TOOLS / name, 0o755)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/tool-checksums.json").write_text(json.dumps(report, indent=2) + "\n")
    print("PASS: kind and istioctl official artifact checksums; project-local tools ready.")


if __name__ == "__main__":
    main()
