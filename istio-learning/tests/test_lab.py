"""Real traffic assertions; each case resets only this lab's named policies."""
import json
import time
import uuid
from collections import Counter
from lab import NS, ROOT, inspect, istio, kube, request, save, select, timestamp


def test(number):
    report = {"lab": number, "recorded_at": timestamp(), "passed": False, "checks": []}

    def check(name, probe, predicate, seconds=60):
        deadline = time.monotonic() + seconds
        while True:
            value = probe()
            if predicate(value):
                report["checks"].append({"name": name, "passed": True, "evidence": value})
                print("PASS:", name, flush=True)
                return value
            if time.monotonic() >= deadline:
                report["checks"].append({"name": name, "passed": False, "evidence": value})
                raise AssertionError(name + ": " + str(value)[:1000])
            time.sleep(2)

    def ok_version(v):
        return lambda rows: all(r["status"] == 200 and isinstance(r["body"], dict)
                                and r["body"]["version"] == v for r in rows)

    try:
        select("01")
        check("baseline: meshed request goes to v1", lambda: request(count=3), ok_version("v1"))
        check("baseline: permissive accepts plaintext", lambda: request("plain"),
              lambda rows: rows[0]["status"] == 200)
        if number != "01":
            select(number)
        if number == "01":
            def containers():
                pods = json.loads(kube("-n", NS, "get", "pods", "-o", "json", capture=True))["items"]
                return {p["metadata"]["labels"]["app"] + "-" + p["metadata"]["labels"].get("version", ""):
                        [c["name"] for c in p["spec"]["containers"] +
                         [c for c in p["spec"].get("initContainers", []) if c.get("restartPolicy") == "Always"]]
                        for p in pods}
            check("four injected workloads; plain has no proxy", containers,
                  lambda d: sum("istio-proxy" in cs for cs in d.values()) == 4
                  and "istio-proxy" not in d["plain-"])
        elif number == "02":
            check("x-canary=yes selects v2", lambda: request(headers={"x-canary": "yes"}, count=5), ok_version("v2"))
            check("no header selects v1", lambda: request(count=5), ok_version("v1"))
            check("nonmatching header selects v1", lambda: request(headers={"x-canary": "no"}), ok_version("v1"))
        elif number == "03":
            # Poll only for config convergence; sample assertion itself is evaluated once.
            check("weighted route includes v2", lambda: request(count=20),
                  lambda rows: any(isinstance(r["body"], dict) and r["body"].get("version") == "v2" for r in rows))
            rows = request(count=300)
            counts = Counter(r["body"].get("version") if isinstance(r["body"], dict) else "error" for r in rows)
            passed = all(r["status"] == 200 for r in rows) and 20 <= counts["v2"] <= 110 and sum(counts.values()) == 300
            report["checks"].append({"name": "300 requests: broad statistical smoke bound (not exact 80/20)",
                                     "passed": passed, "evidence": dict(counts)})
            assert passed, counts
        elif number == "04":
            check("slow upstream yields 504", lambda: request(path="/delay?seconds=0.5"),
                  lambda rows: rows[0]["status"] == 504 and rows[0]["elapsed"] < 2)
            check("fast upstream still works", request, ok_version("v1"))
        elif number == "05":
            check("two failures then success: three backend attempts",
                  lambda: request(path="/flaky?fail=2&id=" + str(uuid.uuid4())),
                  lambda rows: rows[0]["status"] == 200 and rows[0]["body"].get("attempt") == 3)
            check("retry budget exhausted: 503 at third attempt",
                  lambda: request(path="/flaky?fail=5&id=" + str(uuid.uuid4())),
                  lambda rows: rows[0]["status"] == 503 and rows[0]["body"].get("attempt") == 3)
        elif number == "06":
            check("STRICT rejects plaintext", lambda: request("plain"),
                  lambda rows: rows[0]["status"] == 0)
            check("STRICT accepts meshed client", request, ok_version("v1"))
            check("mTLS alone does not deny intruder identity", lambda: request("intruder"), ok_version("v1"))
        elif number == "07":
            check("ALLOW accepts client service account", request, ok_version("v1"))
            check("ALLOW denies other meshed service account", lambda: request("intruder"),
                  lambda rows: rows[0]["status"] == 403)
            check("forged header cannot change workload identity",
                  lambda: request("intruder", headers={"x-user": "client"}),
                  lambda rows: rows[0]["status"] == 403)
            check("plaintext still rejected", lambda: request("plain"),
                  lambda rows: rows[0]["status"] == 0)
        elif number == "08":
            details = inspect()
            check("client has service cluster", lambda: details["clusters"],
                  lambda text: "outbound|8080|v1|echo.mesh-lab.svc.cluster.local" in text, seconds=0)
            check("client has route to echo", lambda: details["routes"],
                  lambda text: "echo.mesh-lab.svc.cluster.local" in text, seconds=0)
            def sync_status():
                data = json.loads(istio("proxy-status", "-o", "json", capture=True))
                return {p["node"]["id"]: {c["typeUrl"].rsplit(".", 1)[-1]: c.get("configStatus")
                                         for c in p.get("genericXdsConfigs", [])}
                        for p in data["resources"]
                        if p.get("node", {}).get("metadata", {}).get("NAMESPACE") == NS}
            expected = {"Cluster", "ClusterLoadAssignment", "Listener", "RouteConfiguration"}
            check("all four proxies ACK CDS/EDS/LDS/RDS", sync_status,
                  lambda proxies: len(proxies) == 4 and all(
                      expected.issubset(configs) and all(configs[k] == "SYNCED" for k in expected)
                      for configs in proxies.values()))
        else:
            raise ValueError("Unknown test " + number)
        report["passed"] = True
        return report
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        save(number + ".json", report)
