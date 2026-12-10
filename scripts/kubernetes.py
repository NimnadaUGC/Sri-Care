#!/usr/bin/env python3
"""Build/apply Kubernetes resources; generated secrets stay in process memory.

Uses only Python's standard library and kubectl. No global context is changed.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "sri-care"
SERVICES = ["identity", "billing", "payments", "subscriptions", "notifications", "mock-payment", "mock-provisioning"]


def config():
    path = ROOT / ".env"
    if not path.exists():
        raise SystemExit("Run python3 scripts/setup.py first")
    return dict(line.split("=", 1) for line in path.read_text().splitlines() if line and not line.startswith("#"))


def resource(kind, name, spec=None, **kwargs):
    versions = {"Deployment": "apps/v1", "StatefulSet": "apps/v1"}
    result = {"apiVersion": versions.get(kind, "v1"), "kind": kind, "metadata": {"name": name, "namespace": NAMESPACE}, **kwargs}
    if spec is not None:
        result["spec"] = spec
    return result


def deployment(name, image, port, *, env=None, env_from=None, volumes=None, mounts=None, health=None):
    container = {"name": name, "image": image, "imagePullPolicy": "IfNotPresent", "ports": [{"containerPort": port}],
                 "resources": {"requests": {"cpu": "50m", "memory": "96Mi"}, "limits": {"cpu": "500m", "memory": "256Mi"}}}
    if env:
        container["env"] = [{"name": k, "value": str(v)} for k, v in env.items()]
    if env_from:
        container["envFrom"] = env_from
    if mounts:
        container["volumeMounts"] = mounts
    check = {"httpGet": {"path": health or "/health", "port": port}, "periodSeconds": 5}
    container["startupProbe"] = {**check, "failureThreshold": 60}
    container["readinessProbe"] = {"httpGet": {"path": "/ready" if port == 8000 else health or "/health", "port": port}, "periodSeconds": 5}
    container["livenessProbe"] = {**check, "failureThreshold": 6}
    pod = {"containers": [container], "terminationGracePeriodSeconds": 20}
    if volumes:
        pod["volumes"] = volumes
    if port == 8000:
        pod["securityContext"] = {"runAsNonRoot": True, "runAsUser": 1000}
    return resource("Deployment", name, {"replicas": 1, "selector": {"matchLabels": {"app": name}},
                    "template": {"metadata": {"labels": {"app": name}}, "spec": pod}})


def service(name, port, target=None, extras=None):
    return resource("Service", name, {"selector": {"app": name}, "ports": [{"name": "main", "port": port, "targetPort": target or port}] + (extras or [])})


def stateful(name, image, ports, env, mount, probe, memory):
    container = {"name": name, "image": image, "imagePullPolicy": "IfNotPresent", "ports": [{"containerPort": p} for p in ports],
                 "env": [{"name": k, "value": v} for k, v in env.items()], "envFrom": [{"secretRef": {"name": "sricare-" + name}}],
                 "volumeMounts": [{"name": "data", "mountPath": mount}],
                 "resources": {"requests": {"cpu": "100m", "memory": "128Mi"}, "limits": {"cpu": "1", "memory": memory}},
                 "startupProbe": {**probe, "timeoutSeconds": 10, "periodSeconds": 5, "failureThreshold": 60},
                 "readinessProbe": {**probe, "timeoutSeconds": 10, "periodSeconds": 15}, "livenessProbe": {**probe, "timeoutSeconds": 10, "periodSeconds": 30, "failureThreshold": 6}}
    return resource("StatefulSet", name, {"serviceName": name, "replicas": 1, "selector": {"matchLabels": {"app": name}},
                    "template": {"metadata": {"labels": {"app": name}}, "spec": {"containers": [container]}},
                    "volumeClaimTemplates": [{"metadata": {"name": "data"}, "spec": {"accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": "1Gi"}}}}]})


def resources():
    settings = config()
    backend = os.getenv("BACKEND_IMAGE", "sri-care-backend:local")
    web = os.getenv("WEB_IMAGE", "sri-care-web:local")
    dbimage = os.getenv("POSTGRES_IMAGE", "sri-care-postgres:local")
    items = [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": NAMESPACE}}]
    items.append(resource("ConfigMap", "sricare-config", data={"IDENTITY_URL": "http://identity:8000", "SMTP_HOST": "mailpit", "SMTP_PORT": "1025", "COOKIE_SECURE": "false", "TZ": "Asia/Colombo", "PUBLIC_ORIGINS": "http://localhost:18080,http://127.0.0.1:18080,http://localhost:8080,http://localhost:5173"}))
    for name in SERVICES:
        module = name.replace("-", "_")
        password = settings[module.upper() + "_DB_PASSWORD"]
        secrets = {"JWT_SECRET": settings["JWT_SECRET"], "INTERNAL_KEY": settings["INTERNAL_KEY"],
                   "DATABASE_URL": f"postgresql+psycopg://{module}:{password}@postgres/{module}",
                   "RABBITMQ_URL": f"amqp://sricare:{settings['RABBITMQ_PASSWORD']}@rabbitmq:5672/"}
        if name == "identity":
            secrets["DEMO_PASSWORD"] = settings["DEMO_PASSWORD"]
        items.append(resource("Secret", "sricare-" + name, type="Opaque", stringData=secrets))
        items.append(service(name, 8000))
        items.append(deployment(name, backend, 8000, env={"SERVICE": module}, env_from=[{"configMapRef": {"name": "sricare-config"}}, {"secretRef": {"name": "sricare-" + name}}]))
    dbsecrets = {k: v for k, v in settings.items() if k.endswith("_DB_PASSWORD") or k == "POSTGRES_PASSWORD"}
    dbsecrets["POSTGRES_USER"] = "postgres"
    items.append(resource("Secret", "sricare-postgres", type="Opaque", stringData=dbsecrets))
    items.append(service("postgres", 5432))
    items.append(stateful("postgres", dbimage, [5432], {"PGDATA": "/var/lib/postgresql/data/pgdata"}, "/var/lib/postgresql/data", {"exec": {"command": ["pg_isready", "-U", "postgres"]}}, "512Mi"))
    items.append(resource("Secret", "sricare-rabbitmq", type="Opaque", stringData={"RABBITMQ_DEFAULT_USER": "sricare", "RABBITMQ_DEFAULT_PASS": settings["RABBITMQ_PASSWORD"]}))
    items.append(service("rabbitmq", 5672, extras=[{"name": "management", "port": 15672, "targetPort": 15672}]))
    items.append(stateful("rabbitmq", "rabbitmq:4.1-management-alpine", [5672, 15672], {"RABBITMQ_NODENAME": "rabbit@rabbitmq-0"}, "/var/lib/rabbitmq", {"exec": {"command": ["rabbitmq-diagnostics", "-q", "ping"]}}, "768Mi"))
    items.append(resource("Secret", "sricare-mailpit", type="Opaque", stringData={}))
    items.append(service("mailpit", 1025, extras=[{"name": "inbox", "port": 8025, "targetPort": 8025}]))
    items.append(stateful("mailpit", "axllent/mailpit:v1.27", [1025, 8025], {"MP_DATABASE": "/data/mailpit.db"}, "/data", {"httpGet": {"path": "/livez", "port": 8025}}, "128Mi"))
    for name, filename, image, port, health in [("gateway", "infra/nginx/gateway.conf", "nginx:1.28-alpine", 8080, "/health"), ("web", "frontend/nginx.conf", web, 80, "/")]:
        conf = (ROOT / filename).read_text().replace("resolver 127.0.0.11 valid=5s ipv6=off;", "resolver kube-dns.kube-system.svc.cluster.local valid=5s ipv6=off;")
        # NGINX's async resolver does not apply /etc/resolv.conf search domains.
        for upstream in [*SERVICES, "gateway"]:
            conf = conf.replace("http://" + upstream + ":", "http://" + upstream + ".sri-care.svc.cluster.local:")
        items.append(resource("ConfigMap", name + "-nginx", data={"default.conf": conf}))
        items.append(service(name, port))
        items.append(deployment(name, image, port, volumes=[{"name": "config", "configMap": {"name": name + "-nginx"}}],
                                mounts=[{"name": "config", "mountPath": "/etc/nginx/conf.d/default.conf", "subPath": "default.conf"}], health=health))
    # Create all Services before nginx starts, so DNS names exist immediately.
    return sorted(items, key=lambda item: {"Namespace": 0, "Secret": 1, "ConfigMap": 1, "Service": 2}.get(item["kind"], 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "apply", "test"])
    parser.add_argument("--kubeconfig", help="Use a dedicated kubeconfig instead of changing your global context")
    args = parser.parse_args()
    items = resources()
    identities = [(i["kind"], i["metadata"]["name"]) for i in items]
    assert len(identities) == len(set(identities))
    if args.action == "check":
        print(f"Validated structure: {len(items)} resources, seven service-specific secrets, three persistent workloads")
    else:
        command = ["kubectl"]
        if args.kubeconfig:
            command += ["--kubeconfig", args.kubeconfig]
        if args.action == "test":
            for kind, name in [("statefulset", n) for n in ("postgres", "rabbitmq", "mailpit")] + [("deployment", n) for n in [*SERVICES, "gateway", "web"]]:
                subprocess.run(command + ["-n", NAMESPACE, "rollout", "status", f"{kind}/{name}", "--timeout=120s"], check=True)
            name = "integration-" + str(int(time.time()))
            variables = [{"name": "BASE_URL", "value": "http://gateway:8080"}]
            for key, secret, secret_key in [("INTERNAL_KEY", "sricare-payments", "INTERNAL_KEY"), ("RABBITMQ_URL", "sricare-payments", "RABBITMQ_URL"),
                                             ("RABBITMQ_PASSWORD", "sricare-rabbitmq", "RABBITMQ_DEFAULT_PASS"), ("DEMO_PASSWORD", "sricare-identity", "DEMO_PASSWORD")]:
                variables.append({"name": key, "valueFrom": {"secretKeyRef": {"name": secret, "key": secret_key}}})
            job = resource("Job", name, {"backoffLimit": 0, "ttlSecondsAfterFinished": 3600, "template": {"spec": {"restartPolicy": "Never", "containers": [
                {"name": "tests", "image": os.getenv("BACKEND_IMAGE", "sri-care-backend:local"), "imagePullPolicy": "IfNotPresent", "env": variables,
                 "command": ["python", "-m", "pytest", "tests", "-v", "--tb=short"]}]}}})
            job["apiVersion"] = "batch/v1"
            subprocess.run(command + ["apply", "-f", "-"], input=json.dumps(job), text=True, check=True)
            deadline, succeeded = time.monotonic() + 120, False
            while time.monotonic() < deadline:
                status = json.loads(subprocess.check_output(command + ["-n", NAMESPACE, "get", "job/" + name, "-o", "json"]))["status"]
                if status.get("succeeded") or status.get("failed"):
                    succeeded = bool(status.get("succeeded"))
                    break
                time.sleep(2)
            subprocess.run(command + ["-n", NAMESPACE, "logs", "job/" + name], check=True)
            raise SystemExit(0 if succeeded else 1)
        # Do not print or persist the List: it contains local credentials.
        subprocess.run(command + ["apply", "-f", "-"], input=json.dumps({"apiVersion": "v1", "kind": "List", "items": items}), text=True, check=True)


if __name__ == "__main__":
    main()
