"""Authoring tool: emit readable YAML fixtures, without third-party dependencies.

Existing lab files are NEVER overwritten. Learners edit those files directly;
lab.py does not regenerate them on start.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABS = {
    "01": "basics", "02": "routing", "03": "hosts", "04": "load-balancing",
    "05": "weighted-routing", "06": "timeouts", "07": "retries",
    "08": "health-checks", "09": "outlier-detection",
    "10": "circuit-breaking", "11": "rate-limiting", "12": "dynamic-routing",
}
PREFIX = "type.googleapis.com/"


def endpoint(host):
    return {"endpoint": {"address": {"socket_address": {"address": host, "port_value": 8080}}}}


def cluster(name, *hosts):
    return {
        "name": name, "type": "STRICT_DNS", "connect_timeout": "1s",
        "lb_policy": "ROUND_ROBIN",
        "load_assignment": {"cluster_name": name,
                            "endpoints": [{"lb_endpoints": [endpoint(h) for h in hosts]}]},
    }


def route(prefix="/", target="orders", **options):
    return {"match": {"prefix": prefix}, "route": {"cluster": target, **options}}


def route_config(target="orders"):
    return {"name": "local_route", "virtual_hosts": [
        {"name": "default", "domains": ["*"], "routes": [route(target=target)]}
    ]}


def base():
    hcm = {
        "@type": PREFIX + "envoy.extensions.filters.network.http_connection_manager.v3.HttpConnectionManager",
        "stat_prefix": "ingress_http",
        "route_config": route_config(),
        "access_log": [{
            "name": "envoy.access_loggers.stdout",
            "typed_config": {
                "@type": PREFIX + "envoy.extensions.access_loggers.stream.v3.StdoutAccessLog",
                "log_format": {"json_format": {
                    "method": "%REQ(:METHOD)%", "path": "%REQ(:PATH)%",
                    "code": "%RESPONSE_CODE%", "flags": "%RESPONSE_FLAGS%",
                    "details": "%RESPONSE_CODE_DETAILS%", "upstream": "%UPSTREAM_HOST%",
                    "cluster": "%UPSTREAM_CLUSTER%", "duration_ms": "%DURATION%",
                    "request_id": "%REQ(X-REQUEST-ID)%",
                }},
            },
        }],
        "http_filters": [{
            "name": "envoy.filters.http.router",
            "typed_config": {"@type": PREFIX + "envoy.extensions.filters.http.router.v3.Router"},
        }],
    }
    return {
        "node": {"id": "envoy-learning", "cluster": "local-lab"},
        "admin": {"address": {"socket_address": {"address": "0.0.0.0", "port_value": 9901}}},
        "static_resources": {
            "listeners": [{
                "name": "http_listener",
                "address": {"socket_address": {"address": "0.0.0.0", "port_value": 10000}},
                "filter_chains": [{"filters": [{
                    "name": "envoy.filters.network.http_connection_manager", "typed_config": hcm,
                }]}],
            }],
            "clusters": [cluster("orders", "orders-a")],
        },
    }


def configs():
    result = {}
    for number in LABS:
        config = base()
        resources = config["static_resources"]
        hcm = resources["listeners"][0]["filter_chains"][0]["filters"][0]["typed_config"]
        routes = hcm["route_config"]["virtual_hosts"][0]["routes"]
        upstream = resources["clusters"][0]
        if number == "02":
            resources["clusters"].append(cluster("users", "users"))
            routes[:] = [route("/users", "users"), route("/orders", "orders")]
        elif number == "03":
            resources["clusters"].append(cluster("users", "users"))
            hcm["route_config"]["virtual_hosts"] = [
                {"name": "users", "domains": ["users.local"],
                 "routes": [route(target="users")]},
                {"name": "orders", "domains": ["orders.local"],
                 "routes": [route(target="orders")]},
            ]
        elif number in ("04", "08", "09"):
            upstream = cluster("orders", "orders-a", "orders-b")
            # No panic fallback to unhealthy/ejected hosts in this teaching lab.
            upstream["common_lb_config"] = {"healthy_panic_threshold": {"value": 0}}
            resources["clusters"] = [upstream]
            if number == "08":
                upstream["health_checks"] = [{
                    "timeout": "0.3s", "interval": "0.5s",
                    "no_traffic_interval": "0.5s",
                    "unhealthy_threshold": 1, "healthy_threshold": 1,
                    "http_health_check": {"path": "/health"},
                }]
            elif number == "09":
                upstream["outlier_detection"] = {
                    "consecutive_5xx": 2, "interval": "1s", "base_ejection_time": "15s",
                    "max_ejection_percent": 100, "enforcing_consecutive_5xx": 100,
                }
        elif number == "05":
            resources["clusters"] = [cluster("orders_v1", "orders-a"),
                                     cluster("orders_v2", "orders-v2")]
            routes[0]["route"] = {"weighted_clusters": {"clusters": [
                {"name": "orders_v1", "weight": 80},
                {"name": "orders_v2", "weight": 20},
            ]}}
        elif number == "06":
            routes[0]["route"]["timeout"] = "0.2s"
        elif number == "07":
            hcm["route_config"]["virtual_hosts"][0]["include_request_attempt_count"] = True
            routes[0]["route"].update(
                timeout="2s",
                retry_policy={"retry_on": "5xx", "num_retries": 2, "per_try_timeout": "0.5s"},
            )
        elif number == "10":
            upstream["circuit_breakers"] = {"thresholds": [{
                "priority": "DEFAULT", "max_connections": 1,
                "max_pending_requests": 1, "max_requests": 1, "max_retries": 1,
            }]}
            routes[0]["route"]["timeout"] = "5s"
        elif number == "11":
            hcm["http_filters"].insert(0, {
                "name": "envoy.filters.http.local_ratelimit",
                "typed_config": {
                    "@type": PREFIX + "envoy.extensions.filters.http.local_ratelimit.v3.LocalRateLimit",
                    "stat_prefix": "local_rate_limit",
                    "token_bucket": {"max_tokens": 5, "tokens_per_fill": 5, "fill_interval": "60s"},
                    "filter_enabled": {"runtime_key": "local_rate_limit_enabled",
                                       "default_value": {"numerator": 100, "denominator": "HUNDRED"}},
                    "filter_enforced": {"runtime_key": "local_rate_limit_enforced",
                                        "default_value": {"numerator": 100, "denominator": "HUNDRED"}},
                    "response_headers_to_add": [{
                        "append_action": "OVERWRITE_IF_EXISTS_OR_ADD",
                        "header": {"key": "x-local-rate-limit", "value": "true"},
                    }],
                },
            })
        elif number == "12":
            resources["clusters"] = [cluster("orders_v1", "orders-a"),
                                     cluster("orders_v2", "orders-v2")]
            del hcm["route_config"]
            hcm["rds"] = {
                "route_config_name": "local_route",
                "config_source": {
                    "resource_api_version": "V3",
                    "path_config_source": {
                        "path": "/runtime/routes.json",
                        "watched_directory": {"path": "/runtime"},
                    },
                },
            }
        result[number] = config
    return result


def yaml_lines(value, indent=0):
    """Render only the JSON-compatible YAML subset used by these fixtures."""
    pad = " " * indent
    if isinstance(value, dict) and value:
        for key, item in value.items():
            key = json.dumps(key) if key.startswith("@") else key
            if isinstance(item, (dict, list)) and item:
                yield pad + key + ":"
                yield from yaml_lines(item, indent + 2)
            else:
                yield pad + key + ": " + json.dumps(item)
    elif isinstance(value, list) and value:
        for item in value:
            if isinstance(item, (dict, list)) and item:
                yield pad + "-"
                yield from yaml_lines(item, indent + 2)
            else:
                yield pad + "- " + json.dumps(item)
    else:
        yield pad + json.dumps(value)


def discovery_response(version):
    config = route_config("orders_v1" if version == "v1" else "orders_v2")
    config["@type"] = PREFIX + "envoy.config.route.v3.RouteConfiguration"
    return {"version_info": version, "resources": [config],
            "type_url": PREFIX + "envoy.config.route.v3.RouteConfiguration"}


if __name__ == "__main__":
    for number, config in configs().items():
        directory = ROOT / "labs" / (number + "-" + LABS[number])
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "envoy.yaml"
        if path.exists():
            print("Preserved:", path.relative_to(ROOT))
            continue
        content = (
            "# Read alongside lessons/ and docs/concepts.md.\n"
            "# Host 127.0.0.1:18080 -> container :10000; admin 127.0.0.1:19000 -> :9901.\n"
            "# Edit this file directly; start/test never regenerate your changes.\n"
            + "\n".join(yaml_lines(config)) + "\n"
        )
        path.write_text(content)
        print("Created:", path.relative_to(ROOT))
