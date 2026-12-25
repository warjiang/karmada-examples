"""Safe, project-scoped Docker Compose runner; Python standard library only."""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from build_configs import LABS, discovery_response

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
RESULTS = ROOT / "results"
COMPOSE = ["docker", "compose", "--project-directory", str(ROOT),
           "-f", str(ROOT / "compose.yaml"), "-p", "envoy-learning-lab"]


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def lab_config(number):
    return ROOT / "labs" / (number + "-" + LABS[number]) / "envoy.yaml"


def compose(args, number=None, **kwargs):
    env = os.environ.copy()
    if number:
        env["LAB_CONFIG"] = str(lab_config(number))
    elif (RUNTIME / "active-lab").exists():
        env["LAB_CONFIG"] = str(lab_config((RUNTIME / "active-lab").read_text().strip()))
    return run(COMPOSE + args, env=env, **kwargs)


def publish(version):
    RUNTIME.mkdir(exist_ok=True)
    temp = RUNTIME / "routes.next"
    temp.write_text(json.dumps(discovery_response(version), indent=2) + "\n")
    # Atomic rename is important for Envoy's filesystem subscription.
    temp.replace(RUNTIME / "routes.json")


def validate(number):
    compose(["run", "--rm", "--no-deps", "envoy", "--mode", "validate",
             "-c", "/etc/envoy/envoy.yaml"], number)


def start(number):
    if not lab_config(number).exists():
        raise RuntimeError("Missing lab fixture; run python3 scripts/build_configs.py first.")
    if number == "12":
        publish("v1")
    validate(number)
    compose(["up", "-d", "--force-recreate", "--wait", "--wait-timeout", "45",
             "users", "orders-a", "orders-b", "orders-v2", "envoy"], number)
    (RUNTIME / "active-lab").write_text(number)
    compose(["run", "--rm", "--no-deps", "tester", "--probe"], number)
    print(f"\nLab {number}: {LABS[number]} is ready.", flush=True)
    print("Proxy: http://127.0.0.1:" + os.environ.get("PROXY_PORT", read_env("PROXY_PORT")), flush=True)
    print("Admin: http://127.0.0.1:" + os.environ.get("ADMIN_PORT", read_env("ADMIN_PORT")), flush=True)


def read_env(key):
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1]
    raise RuntimeError("Missing configuration: " + key)


def test(number):
    # A new container set makes rate-limit tokens and counters repeatable.
    start(number)
    compose(["run", "--rm", "--no-deps", "tester", "--lab", number,
             "--report", "/results/" + number + ".json"], number)


def main():
    parser = argparse.ArgumentParser(description="Envoy learning lab")
    parser.add_argument("action", choices=[
        "list", "start", "test", "test-all", "validate", "status", "logs",
        "stop", "switch", "control", "evidence",
    ])
    parser.add_argument("target", nargs="?")
    parser.add_argument("extra", nargs="?")
    args = parser.parse_args()
    RUNTIME.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    if args.action in ("start", "test", "validate"):
        if args.target not in LABS and not (args.action == "validate" and args.target == "all"):
            parser.error("Choose a two-digit lab ID, e.g. 01; validate also accepts all.")
        if args.action == "validate":
            for number in LABS if args.target == "all" else [args.target]:
                if number == "12" and not (RUNTIME / "routes.json").exists():
                    publish("v1")
                validate(number)
        elif args.action == "start":
            start(args.target)
        else:
            test(args.target)
    elif args.action == "list":
        for number, name in LABS.items():
            print(number, name)
    elif args.action == "test-all":
        summary = {"started_at": datetime.now(timezone.utc).isoformat(), "labs": []}
        try:
            for number in LABS:
                try:
                    test(number)
                    report = json.loads((RESULTS / (number + ".json")).read_text())
                    summary["labs"].append({"lab": number, "status": "passed",
                                            "checks": len(report["checks"])})
                except (subprocess.CalledProcessError, RuntimeError) as exc:
                    summary["labs"].append({"lab": number, "status": "failed", "error": str(exc)})
                    raise
        finally:
            summary["finished_at"] = datetime.now(timezone.utc).isoformat()
            summary["complete"] = len(summary["labs"]) == len(LABS)
            summary["passed"] = summary["complete"] and all(
                item["status"] == "passed" for item in summary["labs"])
            (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print("\nAll 12 labs passed. Evidence: results/summary.json")
    elif args.action == "status":
        compose(["ps"])
    elif args.action == "logs":
        compose(["logs", "--tail", "100", "envoy"])
    elif args.action == "stop":
        # Only this fixed Compose project; no volume or image deletion, no prune.
        compose(["down", "--timeout", "10"])
    elif args.action == "switch":
        if args.target not in ("v1", "v2"):
            parser.error("switch requires v1 or v2")
        if not (RUNTIME / "active-lab").exists() or (RUNTIME / "active-lab").read_text() != "12":
            parser.error("Start lab 12 before switching routes.")
        # Publish inside Docker: host-side rename events did not reach Envoy
        # reliably through this Mac's Docker Desktop bind mount.
        compose(["run", "--rm", "--no-deps", "tester", "--switch", args.target])
        print("Published", args.target, "and verified proxy convergence.")
    elif args.action == "control":
        if args.target not in ("users", "orders-a", "orders-b", "orders-v2"):
            parser.error("control requires a backend service name")
        if args.extra not in ("reset", "unhealthy", "failure"):
            parser.error("control SERVICE reset|unhealthy|failure")
        compose(["run", "--rm", "--no-deps", "tester", "--control", args.target, args.extra])
    elif args.action == "evidence":
        commands = [
            ["docker", "version"], ["docker", "compose", "version"],
            ["docker", "image", "inspect", read_env("ENVOY_IMAGE"),
             "--format", "{{.Id}} {{json .RepoDigests}} {{.Architecture}}"],
            ["docker", "image", "inspect", read_env("PYTHON_IMAGE"),
             "--format", "{{.Id}} {{json .RepoDigests}} {{.Architecture}}"],
        ]
        outputs = []
        for command in commands:
            result = run(command, capture_output=True, text=True)
            outputs.append("$ " + " ".join(command) + "\n" + result.stdout)
        (RESULTS / "environment.txt").write_text(
            datetime.now(timezone.utc).isoformat() + "\n\n" + "\n".join(outputs))


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, RuntimeError, OSError) as error:
        print(f"\nERROR: {error}\nInspect: bash lab.sh logs", file=sys.stderr)
        sys.exit(1)
