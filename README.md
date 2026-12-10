# Sri-Care

Sri Tel customer self-care prototype for **CSC 4222 — Assignment 04**.
React + TypeScript portal, five FastAPI business services, PostgreSQL, RabbitMQ,
NGINX API gateway, and separate REST mocks for payments and telecom provisioning.
Designed for a university demonstration rather than public production use.

## Run the complete application

Requirements: Docker Desktop/Engine with Compose v2, and Python 3 to generate
local configuration. Node is needed only for frontend development outside Docker.

From this directory:

```sh
python3 scripts/setup.py
docker compose up -d --build --wait
```

The first build downloads images and dependencies. Later starts reuse them.

| Surface | Address |
| --- | --- |
| Customer portal | http://localhost:8080 |
| Local email inbox | http://localhost:18025 |
| RabbitMQ management | http://localhost:15672 |

**Demo login:** `0771234567` / `SriCare!2026`.
The password can be changed in `.env` before the first database initialisation.
RabbitMQ login is `sricare`; its generated password is in your local `.env`.
Only loopback addresses are exposed. No SMS, push or real email is sent externally.

For self-registration, use `0777654321` or `0779876543`. Retrieve the verification
code from the local inbox. The registered email destination comes from the seeded
telco customer registry; customers cannot choose another destination to claim an
existing subscriber. Codes expire after 10 minutes and allow five attempts.

## Working functionality

- Existing-customer self-registration, login/logout, password recovery/change.
- Revocable 30-minute sessions in HttpOnly, SameSite cookies; Argon2 hashes,
  shared database-backed attempt limits and request-origin checks.
- Current and previous bills, overdue balances, and payment history in LKR.
- Card-payment simulation: success, decline, and a lost response followed by
  automatic reconciliation. No card number or CVV is requested or stored.
- Service activation/deactivation with a separate REST provisioning mock;
  roaming, data packages, voice minutes and ring-in tones.
- Paid activation generates a new bill only after provisioning is confirmed.
- Asynchronous bill/payment/service alerts, due-date reminders and overdue
  disconnection warnings; portal inbox, captured email and simulated SMS/push.
- Notification preferences, read/unread state, delivery attempts and status.
- Docker persistence, health checks, outage demonstrations, and Kubernetes
  deployment, scaling and recovery configuration.

Chat architecture is specified in `docs/architecture.md`; live chat and native
iOS/Android clients are outside the required implementation. Both future mobile
clients can consume the same REST business APIs as the portal.

## Project layout

```text
backend/
  common/                 Infrastructure, auth checks, outbox and messaging
  services/
    identity/             Subscriber registry, accounts, verification, sessions
    billing/              Invoices, balances, reminders, event-driven settlement
    payments/             Durable checkout jobs and gateway adapter
    subscriptions/        Catalogue, subscription states and provisioning adapter
    notifications/        Inbox, channel preferences and delivery workers
    mock_payment/         External REST card-gateway simulator
    mock_provisioning/    External REST telecom-provisioning simulator
  tests/                  Integration checks using the actual running services
frontend/                 React application and its static web server
infra/                    NGINX, PostgreSQL image and Kubernetes instructions
scripts/                  Setup, repeatable demos and Kubernetes resource generator
docs/                     Implementation notes, requirement mapping and validation
compose.yaml              Complete local deployment
```

The backend image is shared to simplify the build. Each container runs one
service entry point and receives its own database URL and database role.
Business data is never read by directly joining another service's tables.

## Verify and demonstrate

Run integration checks after the stack is healthy:

```sh
docker compose --profile test run --rm tests
```

Tests generate additional demo bills and register/reset `0777654321` to
`IntegrationPass!2026`. Use the untouched `0779876543` for a fresh registration
after testing, or demonstrate recovery for the test account.

Repeatable resilience demonstrations:

```sh
python3 scripts/demo.py notification-outage
python3 scripts/demo.py broker-outage
python3 scripts/demo.py burst --count 30
```

The first two stop ONLY a project service, execute a payment, restore the
service in a `finally` block and verify recovery. The burst adds actual demo
invoices, so the displayed account balance increases. These commands should not
run simultaneously with each other or the test suite.

For Kubernetes, see [the deployment guide](infra/kubernetes/README.md). The
generator keeps secrets out of tracked manifest files, and a dedicated kind
kubeconfig keeps this demonstration separate from other cluster contexts.

## Development and operations

```sh
docker compose ps
docker compose logs -f payments billing notifications
docker compose stop
docker compose start
```

For frontend hot reload while Docker runs the APIs:

```sh
cd frontend
npm ci
npm run dev
```

Open the Vite URL, normally `http://localhost:5173`; `/api` is proxied to the
Docker portal. `npm run build` performs TypeScript checking and a static build.

Backend service endpoints are described by each service's FastAPI-generated
`/docs` and `/openapi.json` inside the private Docker network. The public gateway
only routes `/api/auth`, `/api/bills`, `/api/payments`, `/api/services` and
`/api/notifications`. Internal fixture/provider routes are deliberately absent
from its route list.

Named volumes retain accounts, bills, sessions, broker queues and captured mail.
`docker compose down` keeps them. `docker compose down --volumes` deletes this
project's demo data and returns to a fresh seed on the next start; do not use it
when you want to preserve your demonstration history. Keep `.env` with an
existing database: changing its DB passwords does not rotate database roles.

## Scope and assumptions

- Three synthetic existing subscribers and initial invoice history are seeded.
  Customer-001 has an optional pre-created demonstration account.
- The standalone mock card gateway is the external payment component for this
  prototype. Its small REST contract is not a claimed integration with a named
  commercial provider. Payment scenarios stand in for hosted card checkout.
- Full-bill payments only; no partial payments, refunds or real bank settlement.
  Amounts use integer minor units (100 cents per LKR), set by billing.
- Paid service activation creates one initial bill. Automatic renewals, data
  usage accounting, expiry and pro-rata refunds are outside scope.
- Unpaid bills within three days of their due date receive daily reminders;
  those more than seven days overdue receive daily warnings. No actual line is
  disconnected. Billing dates use Sri Lankan time.
- SMS/push use explicitly simulated adapters; email is real SMTP delivery to
  Mailpit on the private network. The portal displays the most recent 100 alerts.
- Application events use at-least-once delivery. Inbox IDs deduplicate domain
  updates. Email can repeat if SMTP succeeds just before a worker crashes.
- No dependency on cloud accounts, paid providers, or real subscriber data.

Architecture and security decisions are in [the implementation notes](docs/architecture.md).
Formal assignment reporting, presentation recording and submission are separate
later tasks.
