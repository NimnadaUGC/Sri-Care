# Implementation notes

These are development notes for the working application, not the final assignment
report. They describe what is implemented and the boundaries of the prototype.

## Components and ownership

```mermaid
flowchart TD
  W[React web portal] --> G[NGINX API gateway]
  M[Future iOS and Android clients] -.-> G
  G --> I[Identity and customers]
  G --> B[Billing]
  G --> P[Payments]
  G --> S[Subscriptions]
  G --> N[Notifications]
  P -->|REST| PG[Mock external card gateway]
  P -->|REST ownership and amount lookup| B
  S -->|REST| PS[Mock external provisioning]
  B -->|Transactional outbox| R[RabbitMQ topic exchange]
  P -->|Transactional outbox| R
  S -->|Transactional outbox| R
  R -->|Payment and activation events| B
  R -->|Account events| N
  N --> E[Local SMTP inbox]
  N --> A[Simulated SMS and push adapters]
```

Five business services plus two external provider mocks are separate processes.
NGINX performs request routing; it holds no customer business logic. Each service
has a distinct PostgreSQL database owned by a restricted role. They share one
physical database server for local resource efficiency, a deliberate remaining
single failure domain. `backend/common` contains infrastructure helpers only.

Both gateway and web-server DNS resolution is dynamic so backend container
replacement does not require restarting the portal. Private endpoints and
provider APIs are absent from the public gateway route allow-list.

## Patterns applied

| Pattern | Concrete use |
| --- | --- |
| Microservices | Separate domain entry points, APIs, jobs and data ownership |
| API gateway | Stable REST entry point for web and future mobile clients |
| Request/reply | Customer requests, session validation, provider adapters |
| Publish/subscribe | Billing and subscription events reach separate consumers |
| Competing consumers | Multiple instances consume a shared durable service queue |
| Transactional outbox | Domain updates and outbound events commit atomically |
| Idempotent consumer/inbox | Event ID recorded atomically with the domain update |
| Retry with backoff | Unconfirmed provider work remains durable and retries |
| Dead-letter channel | Malformed/unprocessable events are rejected after retries |
| Eventual consistency | Gateway confirmation precedes asynchronous bill settlement |

## Event contracts

All events use `{id, topic, payload}`. `id` is a UUID and `payload.user_id` is the
customer identifier. The durable topic exchange is `sricare.events`.

| Topic | Producer | Payload in addition to user_id | Consumer |
| --- | --- | --- | --- |
| bill.created | Billing | bill_id, amount_cents, due_date | Notifications |
| bill.reminder | Billing | bill_id, amount_cents, due_date | Notifications |
| bill.disconnection_warning | Billing | bill_id, amount_cents, due_date | Notifications |
| bill.paid | Billing | bill_id, amount_cents | Notifications |
| payment.succeeded | Payments | payment_id, bill_id, amount_cents | Billing, Notifications |
| payment.failed | Payments | payment_id, bill_id, amount_cents | Notifications |
| subscription.changed | Subscriptions | operation_id, service_code, service_name, status, price_cents | Billing, Notifications |
| subscription.failed | Subscriptions | operation_id, service_code, service_name, status, price_cents | Notifications |
| service.issue | Private demo advisory endpoint | message | Notifications |

Durable queues: `sricare.billing` and `sricare.notifications`. Topology is declared
by publishers as well as consumers, so events are queued when workers are offline.
Persistent messages and publisher confirms protect accepted events. Rows are marked
published only after broker confirmation. A crash between publish and marking can
replay an event; domain inbox tables deduplicate it. Worker rows/outbox rows are
claimed using PostgreSQL `FOR UPDATE SKIP LOCKED`.

Consumers retry three times with bounded backoff before routing failed messages
to `sricare.dead`. The local management UI exposes failed messages for inspection;
automatic DLQ redrive is not implemented. Notification channel delivery is retried
three times, then marked failed without blocking payments, bills or subscriptions.
Payment/provider confirmation retries have capped delay but no fixed attempt
limit: an unknown result must not be treated as a confirmed decline.

## Payment consistency

1. Validate the session and fetch the bill from billing using the customer ID.
2. Use billing's authoritative integer amount and currency; ignore browser prices.
3. In the payment database, atomically create a durable payment job and a unique
   per-bill lock. Request UUIDs enforce idempotency; concurrent requests cannot
   create two active payments for the same bill.
4. Worker sends the stable payment ID to the external REST mock. The mock persists
   its result keyed by that ID. Its lost-response scenario commits a successful
   charge and returns 503 once; a retry returns the same stored reference.
5. Commit the confirmed result and `payment.succeeded` event in one transaction.
6. Billing verifies amount and customer, locks the bill, marks it paid, and records
   the inbox ID in one transaction. `bill.paid` triggers a final notification.

A known decline releases the bill lock and allows a new attempt. An unknown
result keeps it locked until reconciliation succeeds. The UI distinguishes
pending payment, provider confirmation and settled bill. No distributed DB
transaction is assumed.

## Provisioning consistency

Subscription states are `inactive`, `pending` and `active`. Commands store the
previous confirmed state, desired target and operation ID before requesting the
provider. The UI shows pending until the provider confirms. A known rejection
preserves the previous state; a lost response is reconciled using the same ID.
The confirmed event creates an initial activation invoice for non-zero packages.
Duplicate events cannot create duplicate package invoices. Deactivation does not
delete invoices or refund an existing charge.

## Security implemented

- Subscriber contact destinations are seeded and authoritative for registration
  and recovery. Generic challenge responses reduce account enumeration.
- Cryptographically random six-digit codes are stored as keyed hashes, expire
  after 10 minutes, allow five attempts and become unusable after completion.
- Passwords use Argon2; API validation limits lengths. Attempt budgets are stored
  in identity's database, shared by replicas. There is also a per-source budget;
  the simple gateway collapses public source IPs, so this is conservative for a
  classroom prototype rather than a production reverse-proxy rate-limit design.
- JWTs are signed and check issuer/audience/expiry. Sessions are stored in
  identity and checked by the other services, allowing immediate logout and
  password-reset revocation. Password change invalidates every active session.
- Customer ownership is checked on bills, payments and alerts, including 404s
  for another customer's IDs. Prices and customer IDs are never browser authority.
- HttpOnly/SameSite cookies and mutation-origin checks protect browser requests.
  No token is placed in localStorage. NGINX supplies content-security, framing
  and content-type headers. The portal uses normal escaped React text rendering.
- External mocks and internal endpoints require a shared internal key and are
  absent from the public gateway. Database and AMQP ports are not host-published.
- Locally generated `.env` secrets are ignored and file permissions are restricted.
  Kubernetes configuration pipes Secrets to kubectl without saving credentials.
- No raw card information is collected; all provider operations are simulations.

Plain HTTP with `COOKIE_SECURE=false` is chosen for loopback classroom use.
Public hosting would require HTTPS and secure cookies, provider verification,
stronger per-service identity and key isolation, backups, managed migrations and
more complete abuse controls. These are limitations, not claims of production
readiness.

## Chat architecture (optional implementation in the brief)

A future Chat Service would expose authenticated WebSockets through the gateway.
Each conversation would have an authorised customer and assigned care agent;
every message would be persisted with a unique ID before acknowledging it.
Clients reconnect with their last acknowledged sequence to fetch missed messages.
Delivery receipts and duplicate IDs handle reconnect/retry. An agent interface
would show assigned conversations and customer availability.

With several Chat Service replicas, a shared broker routes conversation events
to the instances holding the relevant sockets. Persistent conversation storage
supports long-lived interactions and reconnects; in-memory socket state alone
does not. Agent authentication and assignment rules remain separate from the
customer self-care APIs. Kubernetes readiness and connection draining would
preserve orderly reconnects during deployments. Live chat is not implemented.

## Deployment boundaries

Compose supports the normal local demo. Kubernetes resources add service DNS,
health probes, resource limits, persistent claims, replica scaling and pod
replacement. These configurations use a single DB server and single broker;
they do not claim cluster-wide or database HA. Initial schema creation and seed
startup run with one replica before any scale demonstration.

Architecture alternatives for the later report can compare this implementation
against a modular monolith and an SOA/ESB design. Those alternatives are not
implemented as parallel applications.

## Technical references

- [FastAPI security](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [SQLAlchemy sessions](https://docs.sqlalchemy.org/en/20/orm/session_basics.html)
- [RabbitMQ publish/subscribe](https://www.rabbitmq.com/tutorials/tutorial-three-python)
- [aio-pika tutorials](https://docs.aio-pika.com/rabbitmq-tutorial/index.html)
- [Docker Compose](https://docs.docker.com/compose/)
- [Kubernetes probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [kind quick start](https://kind.sigs.k8s.io/docs/user/quick-start/)
