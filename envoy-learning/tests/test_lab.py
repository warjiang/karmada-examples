"""Black-box assertions over real Envoy and backend containers (no dependencies)."""
import argparse
import concurrent.futures
import json
import threading
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PROXY = "http://envoy:10000"
ADMIN = "http://envoy:9901"
CHECKS = []


def request(path="/", base=PROXY, headers=None, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    headers = dict(headers or {})
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(base + path, data=body, headers=headers)
    try:
        response = urlopen(req, timeout=timeout)
    except HTTPError as error:
        response = error
    with response:
        text = response.read().decode()
        try:
            payload = json.loads(text)
        except ValueError:
            payload = text
        return response.status, payload, dict(response.headers)


def check(condition, description, evidence=None):
    record = {"description": description, "passed": bool(condition), "evidence": evidence}
    CHECKS.append(record)
    print(("PASS " if condition else "FAIL ") + description, evidence if evidence is not None else "")
    if not condition:
        raise AssertionError(description)


def eventually(predicate, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            value = predicate()
            if value:
                return value
        except (URLError, ConnectionError, TimeoutError, OSError):
            pass
        time.sleep(0.2)
    raise AssertionError("Condition did not converge within " + str(timeout) + " seconds")


def ready():
    eventually(lambda: request("/ready", ADMIN)[0] == 200, timeout=30)
    for service in ("users", "orders-a", "orders-b", "orders-v2"):
        eventually(lambda s=service: request("/health", "http://" + s + ":8080")[0] == 200)


def control(service, action):
    data = {"reset": True} if action == "reset" else {
        "healthy": False} if action == "unhealthy" else {"failure": True}
    status, body, _ = request("/control", "http://" + service + ":8080", data=data)
    if status != 200:
        raise AssertionError("Backend control failed: " + str(body))
    return body


def stats():
    return {item["name"]: item["value"] for item in request("/stats?format=json", ADMIN)[1]["stats"]
            if "value" in item}


def instances(count=20):
    results = [request() for _ in range(count)]
    check(all(code == 200 for code, _, _ in results), "all sampled requests succeed")
    return Counter(body["instance"] for _, body, _ in results)


def replace_routes(resource):
    path = Path("/runtime/routes.json")
    temporary = path.with_name("routes.next")
    temporary.write_text(json.dumps(resource, indent=2) + "\n")
    temporary.replace(path)


def publish_route(version):
    resource = json.loads(Path("/runtime/routes.json").read_text())
    resource["version_info"] = version
    resource["resources"][0]["virtual_hosts"][0]["routes"][0]["route"]["cluster"] = (
        "orders_v2" if version == "v2" else "orders_v1")
    replace_routes(resource)

    def converged():
        status, body, _ = request()
        return status == 200 and isinstance(body, dict) and body.get("version") == version

    eventually(converged)


def run_lab(number):
    ready()
    check(request("/server_info", ADMIN)[0] == 200, "Envoy admin is reachable")
    if number == "01":
        code, body, _ = request("/hello?name=envoy")
        check(code == 200 and body["instance"] == "orders-a", "minimal proxy selects orders-a", body)
        check(body["path"] == "/hello?name=envoy", "path and query preserved")
        check(bool(body["request_id"]), "Envoy supplies a request ID")
        dump = request("/config_dump", ADMIN)[1]
        check("http_listener" in json.dumps(dump), "running listener visible in config_dump")
    elif number == "02":
        check(request("/users")[1]["instance"] == "users-1", "/users selects users")
        check(request("/orders")[1]["instance"] == "orders-a", "/orders selects orders")
        check(request("/missing")[0] == 404, "unmatched path returns 404")
    elif number == "03":
        check(request(headers={"Host": "users.local"})[1]["instance"] == "users-1",
              "users.local selects users")
        check(request(headers={"Host": "orders.local"})[1]["instance"] == "orders-a",
              "orders.local selects orders")
        check(request(headers={"Host": "unknown.local"})[0] == 404, "unknown host returns 404")
    elif number == "04":
        counts = instances(40)
        check(set(counts) == {"orders-a", "orders-b"}, "both endpoints receive traffic", dict(counts))
        check(all(10 <= value <= 30 for value in counts.values()), "round-robin is broadly balanced")
    elif number == "05":
        counts = instances(400)
        ratio = counts["orders-v2"] / 400
        check(set(counts) == {"orders-a", "orders-v2"}, "both version clusters receive traffic",
              dict(counts))
        # Distribution is probabilistic; never require exactly 80/20.
        check(0.10 <= ratio <= 0.30, "v2 share is consistent with a 20% weight", ratio)
    elif number == "06":
        check(request("/")[0] == 200, "fast request succeeds")
        before = time.monotonic()
        code, body, _ = request("/slow?ms=1200")
        elapsed = time.monotonic() - before
        check(code == 504, "slow request times out with 504", {"code": code, "body": body})
        check(0.10 <= elapsed < 1.1, "timeout occurs before backend completes", elapsed)
        check(stats().get("cluster.orders.upstream_rq_timeout", 0) >= 1, "timeout counter increases")
    elif number == "07":
        key = str(uuid.uuid4())
        code, body, _ = request("/flaky?fail_first=1", headers={"X-Test-Id": key})
        check(code == 200 and body["attempt"] == 2, "one failed attempt is retried successfully", body)
        check(body["envoy_attempt"] == "2", "upstream sees Envoy attempt count")
        code, body, _ = request("/flaky?fail_first=99", headers={"X-Test-Id": str(uuid.uuid4())})
        check(code == 503 and body["attempt"] == 3, "two retries cap attempts at three", body)
        check(stats().get("cluster.orders.upstream_rq_retry", 0) >= 3, "retry counter increases")
    elif number == "08":
        counts = instances()
        check(len(counts) == 2, "both instances initially healthy", dict(counts))
        try:
            control("orders-a", "unhealthy")
            eventually(lambda: stats().get("cluster.orders.membership_healthy") == 1)
            counts = instances()
            check(set(counts) == {"orders-b"}, "active health check removes unhealthy endpoint",
                  dict(counts))
            # Backend can still serve real traffic: this is specifically a failed health probe.
            check(request("/", "http://orders-a:8080")[0] == 200,
                  "application endpoint can succeed while its health endpoint fails")
        finally:
            control("orders-a", "reset")
        eventually(lambda: stats().get("cluster.orders.membership_healthy") == 2)
        check(len(instances()) == 2, "recovered endpoint rejoins")
    elif number == "09":
        try:
            control("orders-a", "failure")
            for _ in range(12):
                request()
            eventually(lambda: stats().get("cluster.orders.outlier_detection.ejections_active", 0) >= 1)
            counts = instances()
            check(set(counts) == {"orders-b"}, "passive failures eject the bad endpoint", dict(counts))
            check(stats().get("cluster.orders.outlier_detection.ejections_total", 0) >= 1,
                  "ejection counter provides evidence")
        finally:
            control("orders-a", "reset")
        eventually(lambda: stats().get("cluster.orders.outlier_detection.ejections_active", 0) == 0,
                   timeout=22)
        check(len(instances()) == 2, "endpoint rejoins after ejection period")
    elif number == "10":
        barrier = threading.Barrier(8)

        def slow_request(_):
            barrier.wait(timeout=5)
            return request("/slow?ms=1000")[0]

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            codes = list(pool.map(slow_request, range(8)))
        check(200 in codes and 503 in codes, "overflow rejects some requests while others succeed", codes)
        snapshot = stats()
        evidence = {name: value for name, value in snapshot.items()
                    if name.startswith("cluster.orders.") and "overflow" in name and value > 0}
        check(bool(evidence), "resource overflow counters increase", evidence)
        check(request()[0] == 200, "new requests succeed after resources are released")
    elif number == "11":
        responses = [request() for _ in range(8)]
        codes = [item[0] for item in responses]
        check(codes.count(200) == 5 and codes.count(429) == 3,
              "five tokens allow five requests; remaining three are limited", codes)
        headers = {key.lower(): value for key, value in responses[-1][2].items()}
        check(headers.get("x-local-rate-limit") == "true", "429 identifies local rate limiter")
    elif number == "12":
        check(request()[1]["version"] == "v1", "initial filesystem RDS targets v1")
        initial_start = request("/server_info", ADMIN)[1]["uptime_all_epochs"]
        path = Path("/runtime/routes.json")
        old = json.loads(path.read_text())
        try:
            publish_route("v2")
            check(request()[1]["instance"] == "orders-v2", "atomic RDS update changes destination")
            dump = json.dumps(request("/config_dump", ADMIN)[1])
            check('"version_info": "v2"' in dump, "config_dump records dynamic version v2")
            later_start = request("/server_info", ADMIN)[1]["uptime_all_epochs"]
            check(float(later_start.rstrip("s")) >= float(initial_start.rstrip("s")),
                  "Envoy uptime does not reset during update",
                  {"before": initial_start, "after": later_start})
        finally:
            replace_routes(old)
        eventually(lambda: request()[1].get("version") == "v1")
        check(True, "route is restored to v1 after test")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lab")
    parser.add_argument("--report")
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--control", nargs=2)
    parser.add_argument("--switch", choices=["v1", "v2"])
    args = parser.parse_args()
    if args.probe:
        ready()
        print("Envoy and all four backends are ready.")
        return
    if args.control:
        print(json.dumps(control(*args.control)))
        return
    if args.switch:
        publish_route(args.switch)
        print("Dynamic route converged to", args.switch)
        return
    if args.lab not in {f"{i:02}" for i in range(1, 13)}:
        parser.error("--lab requires 01 through 12")
    report = {"lab": args.lab, "started_at": datetime.now(timezone.utc).isoformat(),
              "checks": CHECKS, "passed": False}
    try:
        run_lab(args.lab)
        report["passed"] = True
    except Exception as error:
        report["error"] = repr(error)
        raise
    finally:
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        if args.report:
            Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
