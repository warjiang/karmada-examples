"""Project-scoped kind/Istio lab. Never uses the user's current kube context."""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = json.loads((ROOT / "versions.json").read_text())
STATE = ROOT / ".state"
KUBECONFIG = STATE / "kubeconfig"
OWNER = STATE / "owner"
CLUSTER = VERSIONS["cluster"]
NS = VERSIONS["namespace"]
KIND = str(ROOT / ".tools/kind")
ISTIO = str(ROOT / ".tools/istioctl")
LABS = {
    "01": "baseline", "02": "headers", "03": "weights", "04": "timeout",
    "05": "retries", "06": "mtls", "07": "authorization", "08": "inspect",
}
ENV = {**os.environ, "KUBECONFIG": str(KUBECONFIG)}


def run(args, *, capture=False, data=None, timeout=600):
    result = subprocess.run([str(a) for a in args], input=data, text=True,
                            capture_output=capture, env=ENV, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"Command failed: {' '.join(map(str, args))}\n"
                           f"{result.stderr or ''}\n{result.stdout or ''}")
    return result.stdout if capture else ""


def kube(*args, **kwargs):
    return run(["kubectl", "--kubeconfig", KUBECONFIG,
                "--context", "kind-" + CLUSTER, *args], **kwargs)


def istio(*args, **kwargs):
    return run([ISTIO, "--kubeconfig", KUBECONFIG,
                "--context", "kind-" + CLUSTER, *args], **kwargs)


def save(name, value):
    directory = ROOT / "results"
    directory.mkdir(exist_ok=True)
    (directory / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def timestamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def owned():
    if not OWNER.exists() or not KUBECONFIG.exists():
        raise RuntimeError("Missing project ownership files; refusing cluster operations.")
    node = json.loads(kube("get", "node", CLUSTER + "-control-plane", "-o", "json", capture=True))
    if node["metadata"].get("annotations", {}).get("learning.local/owner") != OWNER.read_text().strip():
        raise RuntimeError("Cluster ownership token mismatch; refusing operation.")


def apply_obj(obj):
    kube("apply", "-f", "-", data=json.dumps(obj))


def deploy():
    apply_obj({"apiVersion": "v1", "kind": "Namespace",
               "metadata": {"name": NS, "labels": {"istio-injection": "enabled"}}})
    apply_obj({"apiVersion": "v1", "kind": "ConfigMap",
               "metadata": {"name": "echo-code", "namespace": NS},
               "data": {"server.py": (ROOT / "backend/server.py").read_text()}})
    for name in ("client", "intruder", "plain", "echo"):
        apply_obj({"apiVersion": "v1", "kind": "ServiceAccount",
                   "metadata": {"name": name, "namespace": NS}})
    for name in ("echo-v1", "echo-v2", "client", "intruder", "plain"):
        echo = name.startswith("echo-")
        labels = {"app": "echo" if echo else name}
        if echo:
            labels["version"] = name[-2:]
        container = {
            "name": "app", "image": VERSIONS["python_image"], "imagePullPolicy": "IfNotPresent",
            "command": ["python", "/code/server.py"] if echo else ["python", "-c", "import time; time.sleep(10**8)"],
            "resources": {"requests": {"cpu": "10m", "memory": "24Mi"},
                          "limits": {"memory": "128Mi"}},
        }
        podspec = {"serviceAccountName": "echo" if echo else name, "containers": [container]}
        if echo:
            container.update({
                "env": [{"name": "APP_VERSION", "value": name[-2:]}],
                "ports": [{"containerPort": 8080}],
                "volumeMounts": [{"name": "code", "mountPath": "/code", "readOnly": True}],
                "readinessProbe": {"httpGet": {"path": "/", "port": 8080}},
            })
            podspec["volumes"] = [{"name": "code", "configMap": {"name": "echo-code"}}]
        annotations = {"sidecar.istio.io/proxyCPU": "10m", "sidecar.istio.io/proxyMemory": "64Mi",
                       "sidecar.istio.io/proxyMemoryLimit": "256Mi"}
        pod_labels = {**labels}
        if name == "plain":
            pod_labels["sidecar.istio.io/inject"] = "false"
        apply_obj({"apiVersion": "apps/v1", "kind": "Deployment",
                   "metadata": {"name": name, "namespace": NS},
                   "spec": {"replicas": 1, "selector": {"matchLabels": labels},
                            "template": {"metadata": {"labels": pod_labels, "annotations": annotations},
                                         "spec": podspec}}})
    apply_obj({"apiVersion": "v1", "kind": "Service", "metadata": {"name": "echo", "namespace": NS},
               "spec": {"selector": {"app": "echo"},
                        "ports": [{"name": "http", "port": 8080, "targetPort": 8080}]}})
    for name in ("echo-v1", "echo-v2", "client", "intruder", "plain"):
        kube("-n", NS, "rollout", "status", "deployment/" + name, "--timeout=300s")


def start():
    STATE.mkdir(exist_ok=True)
    for tool in (KIND, ISTIO):
        if not Path(tool).is_file():
            raise RuntimeError("Missing local tool; see docs/setup.md: " + tool)
    clusters = run([KIND, "get", "clusters"], capture=True).split()
    if CLUSTER in clusters:
        owned()
        print("Existing owned cluster; reconciling lab namespace.")
    else:
        # Refuse unnoticed reuse of stale credentials.
        if OWNER.exists():
            raise RuntimeError("Stale owner file found. Inspect prior results/cleanup before recovering.")
        token = str(uuid.uuid4())
        run([KIND, "create", "cluster", "--name", CLUSTER,
             "--image", VERSIONS["node_image"], "--config", ROOT / "kind.yaml",
             "--kubeconfig", KUBECONFIG, "--wait", "180s"], timeout=900)
        kube("annotate", "node", CLUSTER + "-control-plane", "learning.local/owner=" + token)
        OWNER.write_text(token + "\n")
        os.chmod(KUBECONFIG, 0o600)
    istio("install", "--set", "profile=minimal", "--set", "hub=docker.io/istio",
          "--set", "tag=" + VERSIONS["istio"], "-y", timeout=600)
    deploy()
    select("01")
    info = {
        "recorded_at": timestamp(), "versions": VERSIONS,
        "docker": json.loads(run(["docker", "info", "--format",
                                 '{"version":"{{.ServerVersion}}","cpus":{{.NCPU}},"memory":{{.MemTotal}}}'], capture=True)),
        "kubernetes": json.loads(kube("version", "-o", "json", capture=True)),
        "istio": istio("version", capture=True),
        "pods": json.loads(kube("-n", NS, "get", "pods", "-o", "json", capture=True))["items"],
    }
    # Keep only non-secret runtime evidence, not full pod specs or credentials.
    info["pods"] = [{"name": p["metadata"]["name"], "containers":
                    [{"name": c["name"], "image": c["image"], "imageID": c.get("imageID")}
                     for c in p["status"].get("containerStatuses", []) +
                     p["status"].get("initContainerStatuses", [])]} for p in info["pods"]]
    save("environment.json", info)


def select(number):
    owned()
    if number not in LABS:
        raise ValueError("Unknown lab " + number)
    kube("-n", NS, "delete", "authorizationpolicy", "echo-allow-client", "--ignore-not-found")
    kube("-n", NS, "delete", "peerauthentication", "echo-strict", "--ignore-not-found")
    kube("apply", "-f", ROOT / "labs/01-baseline.yaml")
    if number not in ("01", "08"):
        kube("apply", "-f", ROOT / f"labs/{number}-{LABS[number]}.yaml")
    print("Applied lab", number, "(xDS is asynchronous; tests poll convergence).")


CLIENT = r"""
import json,sys,time,urllib.request,urllib.error
options=json.loads(sys.argv[1]); results=[]
for _ in range(options["count"]):
    start=time.monotonic()
    req=urllib.request.Request("http://echo.mesh-lab.svc.cluster.local:8080"+options["path"],headers=options["headers"])
    try:
        with urllib.request.urlopen(req,timeout=6) as r: status,body=r.status,r.read().decode()
    except urllib.error.HTTPError as e: status,body=e.code,e.read().decode()
    except (urllib.error.URLError,ConnectionError,TimeoutError) as e: status,body=0,str(e)
    try: body=json.loads(body)
    except ValueError: pass
    results.append({"status":status,"body":body,"elapsed":round(time.monotonic()-start,3)})
print(json.dumps(results))
"""


def request(client="client", path="/", headers=None, count=1):
    owned()
    options = json.dumps({"path": path, "headers": headers or {}, "count": count})
    return json.loads(kube("-n", NS, "exec", "deployment/" + client, "-c", "app", "--",
                           "python", "-c", CLIENT, options, capture=True, timeout=max(60, count * 7)))


def inspect():
    owned()
    pods = json.loads(kube("-n", NS, "get", "pods", "-l", "app=client", "-o", "json", capture=True))
    pod = pods["items"][0]["metadata"]["name"]
    result = {"recorded_at": timestamp(), "proxy_status": istio("proxy-status", "--verbosity", "1", capture=True),
              "proxy_status_json": json.loads(istio("proxy-status", "-o", "json", capture=True)),
              "analyze": istio("analyze", "-n", NS, capture=True)}
    for resource in ("listeners", "routes", "clusters", "endpoints"):
        result[resource] = istio("proxy-config", resource, pod, "-n", NS, "-o", "json", capture=True)
    save("proxy-inspect.json", result)
    print(result["proxy_status"])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["start", "select", "test", "test-all", "request", "inspect", "status", "stop", "list"])
    parser.add_argument("lab", nargs="?", default="01")
    parser.add_argument("--client", choices=["client", "intruder", "plain"], default="client")
    parser.add_argument("--path", default="/")
    parser.add_argument("--canary", action="store_true")
    args = parser.parse_args()
    if args.command == "list":
        print(json.dumps(LABS, indent=2))
    elif args.command == "start":
        start()
    elif args.command == "select":
        select(args.lab)
    elif args.command in ("test", "test-all"):
        sys.path.insert(0, str(ROOT / "tests"))
        from test_lab import test
        numbers = list(LABS) if args.command == "test-all" else [args.lab]
        reports = []
        try:
            for number in numbers:
                reports.append(test(number))
        finally:
            save("summary.json", {"recorded_at": timestamp(), "requested": numbers,
                                 "completed": reports, "all_passed":
                                 len(reports) == len(numbers) and all(r["passed"] for r in reports)})
    elif args.command == "request":
        print(json.dumps(request(args.client, args.path, {"x-canary": "yes"} if args.canary else {}),
                         indent=2))
    elif args.command == "inspect":
        inspect()
    elif args.command == "status":
        owned()
        kube("-n", NS, "get", "pods,svc,virtualservice,destinationrule,peerauthentication,authorizationpolicy")
    elif args.command == "stop":
        owned()
        run([KIND, "delete", "cluster", "--name", CLUSTER, "--kubeconfig", KUBECONFIG])
        OWNER.unlink()
        KUBECONFIG.unlink(missing_ok=True)
        save("cleanup.json", {"recorded_at": timestamp(), "deleted_cluster": CLUSTER,
                              "remaining_kind_clusters": run([KIND, "get", "clusters"], capture=True).split(),
                              "images_retained": True})


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired, ValueError) as exc:
        sys.exit(str(exc))
