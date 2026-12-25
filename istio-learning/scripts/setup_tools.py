"""Prepare project-local tools for macOS ARM64 or Linux x86_64; verify pinned official SHA256."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".tools"

# Official artifacts pinned per platform. Set GITHUB_PROXY (e.g. https://gh-proxy.com/)
# to prefix GitHub URLs when github.com itself is slow or unreachable.
DOWNLOADS = {
    ("Darwin", "arm64"): [
        ("kind", "https://github.com/kubernetes-sigs/kind/releases/download/v0.30.0/kind-darwin-arm64",
         "ceaf40df1d1551c481fb50e3deb5c3deecad5fd599df5469626b70ddf52a1518"),
        ("istioctl.tar.gz", "https://github.com/istio/istio/releases/download/1.32.1/istioctl-1.32.1-osx-arm64.tar.gz",
         "f4d6748e7f01dca0317dc1af9c37bbc00132006637829ea450ce9132ba68b92c"),
    ],
    ("Linux", "x86_64"): [
        ("kind", "https://github.com/kubernetes-sigs/kind/releases/download/v0.30.0/kind-linux-amd64",
         "517ab7fc89ddeed5fa65abf71530d90648d9638ef0c4cde22c2c11f8097b8889"),
        ("istioctl.tar.gz", "https://github.com/istio/istio/releases/download/1.32.1/istioctl-1.32.1-linux-amd64.tar.gz",
         "a658dc3b11cfcf765f4c7511a4be6783330825d19c16c2d518cdba6d7d9575ad"),
    ],
}


def extract_member(archive, name, destination):
    member = archive.getmember(name)
    if not member.isfile():
        raise SystemExit("Unexpected archive member")
    try:
        archive.extract(member, destination, filter="data")
    except TypeError:
        # Python < 3.12 has no extraction filter argument.
        archive.extract(member, destination)


def main():
    target = (platform.system(), platform.machine())
    downloads = DOWNLOADS.get(target)
    if downloads is None:
        raise SystemExit(
            "Unsupported platform %s/%s. Select official kind v0.30.0 and istioctl 1.32.1 "
            "artifacts for your platform and pin their SHA256." % target)
    proxy = os.environ.get("GITHUB_PROXY", "")
    if proxy and not proxy.endswith("/"):
        proxy += "/"
    TOOLS.mkdir(exist_ok=True)
    report = []
    for name, url, expected in downloads:
        path = TOOLS / name
        if not path.exists():
            subprocess.run(["curl", "-fL", "--max-time", "300", proxy + url, "-o", str(path)], check=True)
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise SystemExit(f"Checksum mismatch: {path}; inspect the file, do not execute it.")
        report.append({"artifact": name, "url": url, "sha256": actual, "verified": True})
    with tarfile.open(TOOLS / "istioctl.tar.gz") as archive:
        extract_member(archive, "istioctl", TOOLS)
    for name in ("kind", "istioctl"):
        os.chmod(TOOLS / name, 0o755)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/tool-checksums.json").write_text(json.dumps(report, indent=2) + "\n")
    print("PASS: kind and istioctl official artifact checksums; project-local tools ready.")


if __name__ == "__main__":
    main()
