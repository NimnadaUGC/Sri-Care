# Kubernetes demonstration

`scripts/kubernetes.py` generates the Deployments, StatefulSets, Services,
ConfigMaps, Secrets and persistent-volume claims from the same source/config as
Compose. Credentials are piped directly to kubectl; no secret manifest is saved.
Requires a cluster with a default dynamic StorageClass (kind provides one).

## Build and deploy to a dedicated kind cluster

Install [kind](https://kind.sigs.k8s.io/docs/user/quick-start/) and kubectl.
Keep at least 6–8 GB available to Docker. From the project root:

```sh
python3 scripts/setup.py
docker compose build identity web postgres
mkdir -p local-data
kind create cluster --name sri-care --kubeconfig local-data/kubeconfig
kind load docker-image sri-care-backend:local sri-care-web:local sri-care-postgres:local --name sri-care
python3 scripts/kubernetes.py check
python3 scripts/kubernetes.py apply --kubeconfig local-data/kubeconfig
kubectl --kubeconfig local-data/kubeconfig -n sri-care get pods
kubectl --kubeconfig local-data/kubeconfig -n sri-care rollout status deployment/web
kubectl --kubeconfig local-data/kubeconfig -n sri-care port-forward service/web 18080:80
```

Open <http://localhost:18080>. This cluster has its own seeded data, separate from
Compose. For email, port-forward `service/mailpit 18025:8025`; stop Compose's
mailpit first if its host port is in use, or use a different host port.

Run the integration suite inside the cluster (a temporary Job reads credentials
from the existing Secrets):

```sh
python3 scripts/kubernetes.py test --kubeconfig local-data/kubeconfig
```

All backend Deployments have startup, liveness and readiness probes, resource
requests/limits and service-specific database credentials. PostgreSQL, RabbitMQ
and Mailpit have persistent storage. Stateless services can be scaled:

```sh
kubectl --kubeconfig local-data/kubeconfig -n sri-care scale deployment/notifications --replicas=2
kubectl --kubeconfig local-data/kubeconfig -n sri-care delete pod -l app=payments
kubectl --kubeconfig local-data/kubeconfig -n sri-care get pods -w
```

Run the scale demonstration only after the first instance is ready (schema
creation/seed bootstrapping is designed for initial single-replica startup).
Outbox publishers and job/delivery workers use PostgreSQL row locks with
`SKIP LOCKED`; consumers use inbox deduplication. In-flight duplicated events may
be retried if competing consumers race on an inbox insert.

## Scope

This is a local learning deployment. A single PostgreSQL instance, broker and
Kubernetes node remain failure domains. Replica scaling demonstrates application
recovery and work distribution; it does not establish infrastructure HA.
No public ingress, TLS termination, provider credentials, automated DB migrations,
autoscaler or metrics stack is assumed. Do not scale the StatefulSets.

Kubernetes Secrets are not a claim of encryption at rest. The shared signing and
internal-service keys are a prototype simplification, and would be replaced with
asymmetric identity tokens and stronger workload identity in a public deployment.

To remove ONLY this demonstration cluster and its data:

```sh
kind delete cluster --name sri-care --kubeconfig local-data/kubeconfig
```
