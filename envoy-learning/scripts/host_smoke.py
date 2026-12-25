"""Verify the learner-facing host ports and CLI switch command on running lab 12."""
import json
import subprocess
import time
from datetime import datetime, timezone
from urllib.request import urlopen

from lab import ROOT, RUNTIME, RESULTS, compose


def main():
    if not (RUNTIME / "active-lab").exists() or (RUNTIME / "active-lab").read_text() != "12":
        raise SystemExit("Run bash lab.sh start 12 first.")
    RESULTS.mkdir(exist_ok=True)
    report = {"started_at": datetime.now(timezone.utc).isoformat(),
              "passed": False, "checks": []}

    def check(value, description, evidence=None):
        report["checks"].append({"description": description, "passed": bool(value),
                                 "evidence": evidence})
        if not value:
            raise AssertionError(description)
        print("PASS:", description)

    def inspect():
        container = compose(["ps", "-q", "envoy"], capture_output=True, text=True).stdout.strip()
        return json.loads(subprocess.run(["docker", "inspect", container], check=True,
                                         capture_output=True, text=True).stdout)[0]

    before = inspect()
    bindings = before["NetworkSettings"]["Ports"]
    proxy = "http://" + bindings["10000/tcp"][0]["HostIp"] + ":" + bindings["10000/tcp"][0]["HostPort"]
    admin = "http://" + bindings["9901/tcp"][0]["HostIp"] + ":" + bindings["9901/tcp"][0]["HostPort"]

    def get(url):
        with urlopen(url, timeout=3) as response:
            return json.loads(response.read())

    def switch(version):
        subprocess.run(["bash", str(ROOT / "lab.sh"), "switch", version], check=True)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            body = get(proxy + "/")
            if body["version"] == version:
                return body
            time.sleep(0.1)
        raise AssertionError("Host request did not converge to " + version)

    try:
        check(all(binding["HostIp"] == "127.0.0.1"
                  for entries in bindings.values() if entries for binding in entries),
              "all published ports are bound to loopback", bindings)
        check(bool(get(admin + "/server_info")["version"]), "admin reachable from the Mac")
        check(switch("v1")["instance"] == "orders-a", "host proxy reaches v1")
        check(switch("v2")["instance"] == "orders-v2", "CLI switch changes host traffic to v2")
        dump = get(admin + "/config_dump")
        check('"version_info": "v2"' in json.dumps(dump), "host config_dump exposes v2")
        after = inspect()
        identity = {"before_id": before["Id"], "after_id": after["Id"],
                    "before_started_at": before["State"]["StartedAt"],
                    "after_started_at": after["State"]["StartedAt"],
                    "before_restart_count": before["RestartCount"],
                    "after_restart_count": after["RestartCount"]}
        check(before["Id"] == after["Id"]
              and before["State"]["StartedAt"] == after["State"]["StartedAt"]
              and before["RestartCount"] == after["RestartCount"],
              "container identity and start time unchanged by route update", identity)
        check(switch("v1")["instance"] == "orders-a", "host traffic restored to v1")
        report["passed"] = True
    except Exception as error:
        report["error"] = repr(error)
        raise
    finally:
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        (RESULTS / "host-smoke.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
