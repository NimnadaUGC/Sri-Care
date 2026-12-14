"""Final v2 report content."""
PAGES = [('1 Introduction and requirements',
  [('p',
    'Sri Tel Ltd seeks to improve customer experience in a competitive Sri Lankan telecommunications market. '
    'Its Sri-Care initiative gives existing subscribers a common online channel for account access, bills, '
    'payments and service configuration. We implemented a local prototype that combines independently '
    'runnable business services with asynchronous messaging. The solution emphasises middleware design and '
    'correct failure handling within a university project scope [1]. The implementation uses open-source '
    'technologies: React, TypeScript, Python, FastAPI, PostgreSQL, RabbitMQ, NGINX, Docker tooling and '
    'Kubernetes.'),
   ('h', '1.1 Scope and requirement coverage'),
   ('table',
    ['Scenario requirement', 'Implemented response', 'Scope'],
    [['Existing customer account creation',
      'Code sent to the contact already in the subscriber registry; no staff approval step',
      'Implemented'],
     ['Password recovery and change',
      'Expiring one-use challenges and revocation of existing sessions',
      'Implemented'],
     ['Service activation and deactivation',
      'Roaming, data, voice and VAS catalogue with a separate REST provisioning mock',
      'Implemented'],
     ['Current and previous bills',
      'Customer-owned invoices, overdue state and balance summaries',
      'Implemented'],
     ['Card bill payments',
      'Separate mock card gateway; success, decline and response-loss scenarios',
      'Mock integration'],
     ['Email SMS and push alerts',
      'Queued account events; captured SMTP email and simulated SMS/push delivery',
      'Implemented with simulations'],
     ['Long-lived customer care chat',
      'Authenticated WebSocket architecture and durable message design',
      'Proposed only'],
     ['Web and smartphone reuse',
      'Responsive web UI and shared REST business APIs',
      'Native apps proposed']]),
   ('h', '1.2 Quality objectives'),
   ('p',
    'We prioritised data ownership, payment consistency, non-blocking account alerts and reproducible '
    'deployment. Services must not mark a bill paid before gateway confirmation, or show a network change as '
    'active before provisioning confirmation. Notification provider failures should not prevent core '
    'self-care operations. The evaluation therefore considers failure behaviour as well as visible portal '
    'features.')]),
 ('2 Conceptual architecture',
  [('p',
    'The conceptual design separates customer access, business capabilities, external-system integration and '
    'event delivery. Figure 1 shows the chosen hybrid: synchronous request/reply for immediate queries and '
    'commands, with publish/subscribe for cross-service facts and best-effort notifications.'),
   ('fig', '01_conceptual', 'Figure 1  Conceptual architecture of Sri Care', 6.75, 5.4),
   ('p',
    'The common API entry point keeps customer-facing routes stable. Identity controls account access; '
    'Billing owns invoices; Payments manages gateway results; Subscriptions manages telecom service state; '
    'and Notifications owns alert delivery. A provider adapter keeps vendor-facing REST calls separate from '
    'portal logic.'),
   ('p',
    'A dashed event flow represents eventual propagation rather than a synchronous call. For example, '
    'successful payment is committed first and billing applies the resulting event later. Future smartphone '
    'clients reuse these business APIs. Native client authentication would need an appropriate secure '
    'token/session integration; native applications are not claimed as implemented.')]),
 ('3 Implementation architecture',
  [('p',
    'The local deployment contains twelve normal runtime containers: five business services, two provider '
    'mocks, a static web server, an API gateway, PostgreSQL, RabbitMQ and Mailpit. Figure 2 maps the '
    'conceptual responsibilities to these processes and their principal communication links.'),
   ('fig', '02_implementation', 'Figure 2  Docker implementation and data ownership', 6.75, 5.05),
   ('p',
    'The web container serves React assets and proxies /api requests to the gateway. The gateway permits '
    'only the five public route groups. It attaches to both Docker networks; business and provider '
    'containers attach to the backend network. Database and AMQP ports are not published to the host. These '
    'network placements reduce exposure but do not implement per-service firewall policies.'),
   ('p',
    'Seven logical databases and roles share one PostgreSQL instance. The database mapping identifies each '
    'service’s owned schema boundary; it does not permit cross-service table access. The lower panels list '
    'infrastructure dependencies to avoid crossing connector lines. Session validation and the authoritative '
    'bill lookup are REST calls. Docker volumes preserve database, broker and captured-email state.')]),
 ('4 Services data and API contracts',
  [('table',
    ['Service', 'Owned records', 'Public route group'],
    [['Identity', 'Customers, account hashes, challenges, sessions, attempt budgets', '/api/auth'],
     ['Billing', 'Bills, settlement references, reminder keys, event inbox/outbox', '/api/bills'],
     ['Payments', 'Payment attempts, per-bill locks, event outbox', '/api/payments'],
     ['Subscriptions', 'Service catalogue, subscription states, durable operation jobs', '/api/services'],
     ['Notifications', 'Portal notices, preferences, delivery attempts, event inbox', '/api/notifications'],
     ['Provider mocks',
      'Idempotent charge results and provisioning operations, in separate databases',
      'Internal REST only']]),
   ('h', '4.1 Data ownership and consistency'),
   ('p',
    'Each process receives its own DATABASE_URL and restricted database credentials. Shared infrastructure '
    'code implements connection management, session checks and messaging, while domain tables remain within '
    'their owning service. The shared backend image simplifies building the project; it does not merge '
    'services into one running application.'),
   ('p',
    'Amounts are integer cents in LKR. Payments fetch the invoice amount and customer ownership from Billing '
    'instead of trusting a browser price. Cross-service identifiers are references rather than database '
    'foreign keys. A local transaction protects each service’s updates; there is no distributed ACID '
    'transaction or shared-table join.'),
   ('h', '4.2 Representative interface contracts'),
   ('p',
    'POST /api/payments accepts a bill ID, a request UUID and a demonstration scenario. It returns HTTP 202 '
    'with a payment record; acceptance is distinct from settlement. PUT /api/services/{code} similarly '
    'accepts a target state and returns an operation identifier while provisioning runs in a worker. GET '
    'routes expose the customer’s current state.'),
   ('p',
    'The payment mock accepts POST /charges with payment_id, amount_cents, currency and scenario. The '
    'provisioning mock accepts POST /operations with operation_id, user_id, service_code, target and '
    'scenario. Both require the internal key. Reusing a provider identifier with different material inputs '
    'is rejected. The selected external payment component is this standalone REST mock, as allowed by the '
    'brief; no commercial processor integration is asserted.')]),
 ('5 Alternative architectures',
  [('h', '5.1 Modular monolith with a notification worker'),
   ('p',
    'A single application could contain modules for accounts, bills, payments and subscriptions, with one '
    'relational database. A separate broker-backed notification worker would still prevent email delivery '
    'from blocking requests. This is a credible lower-complexity choice for two students or a small initial '
    'product.'),
   ('fig', '03_monolith', 'Figure 3  Alternative one modular monolith', 6.75, 2.05),
   ('p',
    'Its main strengths are fewer network calls, simpler deployment and easier local transactions. Its '
    'limitations are a shared release unit, coarser scaling and a larger application failure boundary. '
    'Module boundaries require discipline even when all code and data are colocated.'),
   ('h', '5.2 Service oriented architecture with an ESB'),
   ('p',
    'An SOA solution could place customer care services and vendor adapters behind an enterprise service '
    'bus. The ESB would route messages, transform incompatible formats and orchestrate operations across '
    'billing, payments and provisioning. Notifications could remain a separate publish/subscribe branch.'),
   ('fig', '04_esb', 'Figure 4  Alternative two service oriented architecture', 6.75, 2.05),
   ('p',
    'This option is attractive where legacy telecom systems require heterogeneous protocols and centrally '
    'governed integration. Here the brief assumes simple REST interfaces, so a full ESB would add '
    'configuration, deployment and operational overhead with limited additional value. A single ESB instance '
    'could also become an availability bottleneck; clustering would require further design.')]),
 ('6 Architecture selection and rationale',
  [('table',
    ['Criterion', 'Modular monolith', 'SOA with ESB', 'Selected microservices'],
    [['Deployment effort',
      'Lowest; one main release',
      'Higher; bus plus services',
      'Higher than monolith; managed with Compose'],
     ['Vendor integration',
      'In-process adapters',
      'Central routing and transformation',
      'Explicit REST adapters in domain services'],
     ['Notification burst',
      'Separate worker required',
      'Broker integration required',
      'Broker and workers built into design'],
     ['Independent scaling',
      'Limited beyond worker',
      'Depends on service decomposition',
      'Per-service processes and worker replicas'],
     ['Consistency burden',
      'Simpler local transactions',
      'Orchestration and distributed state',
      'Outbox, inbox and eventual consistency'],
     ['Assignment learning value',
      'Clear layering; fewer distributed concerns',
      'Strong integration governance example',
      'Direct demonstration of services and messaging']]),
   ('h', '6.1 Why this combination was selected'),
   ('p',
    'We selected microservices with event-driven integration because the scenario contains distinct business '
    'ownership and uneven workloads. Reading bills, confirming a payment, provisioning roaming and sending '
    'monthly alerts have different latency and failure characteristics. The selected design lets '
    'notification work queue independently and lets the two vendor mocks be replaced through defined '
    'interfaces.'),
   ('p',
    'The API gateway and REST services support the thin web client and future mobile clients. RabbitMQ '
    'handles event distribution, while PostgreSQL transactions protect domain changes and their outbox '
    'records. Docker Compose makes this multi-process structure repeatable on a single computer. Kubernetes '
    'adds a separately verifiable deployment and recovery model rather than serving as the definition of '
    'microservices.'),
   ('h', '6.2 Costs accepted by the group'),
   ('p',
    'This choice creates more processes and more network failure cases than a modular monolith. Identity '
    'availability becomes a runtime dependency for authenticated requests; bill status may lag a confirmed '
    'payment; and duplicate events must be handled. We accept these costs to demonstrate the relevant '
    'middleware concepts, while keeping one database server, one broker and a modest service count. For a '
    'small commercial MVP, the modular alternative could still be the more economical starting point.')]),
 ('7 Architectural patterns applied',
  [('h', '7.1 Microservices and separation of concerns'),
   ('p',
    'Services are separated by business responsibility and data ownership, not by splitting every function '
    'into its own container. Identity, Billing, Payments, Subscriptions and Notifications have separate '
    'entry points and can restart independently. Provider mocks are separate processes because they '
    'represent external systems. The common infrastructure package reduces duplication without exposing '
    'shared business tables.'),
   ('h', '7.2 Client server and layered presentation'),
   ('p',
    'React provides a thin interactive presentation. The server performs ownership checks, amount lookup and '
    'business-state transitions. The user interface polls changing state approximately every four seconds '
    'while visible; it does not decide whether a payment succeeded or a service was activated. Reusing '
    'server-side rules prevents different clients from maintaining incompatible business logic.'),
   ('h', '7.3 API gateway'),
   ('p',
    'NGINX provides a stable route boundary for /api/auth, /api/bills, /api/payments, /api/services and '
    '/api/notifications. Internal provider, fixture and contact endpoints are absent from this public '
    'allow-list. The gateway routes requests but does not perform domain orchestration. Dynamic DNS '
    'resolution supports backend container replacement.'),
   ('h', '7.4 Event driven architecture'),
   ('p',
    'Domain facts are published after local commitment. Independent Billing and Notifications subscriptions '
    'receive the facts relevant to their responsibilities. The producer does not call every downstream '
    'action synchronously. This reduces timing dependence and allows alert processing to continue after '
    'temporary outages.'),
   ('h', '7.5 Database per service and container deployment'),
   ('p',
    'Logical databases isolate business ownership while sharing one local PostgreSQL server. This is '
    'database-per-service at the logical boundary, not seven independent database servers. Containers '
    'package runtime dependencies; Compose defines the local application topology [5]. Kubernetes '
    'Deployments manage replaceable application pods and StatefulSets preserve identity/storage '
    'relationships for the stateful components [6]. Neither tool automatically supplies business idempotency '
    'or database high availability.')]),
 ('8 Integration and messaging patterns',
  [('p',
    'REST request/reply is used where an immediate result is required: sign-in, invoice queries, session '
    'checks and provider requests. AMQP publish/subscribe is used for facts that can be applied later. The '
    'durable topic exchange is sricare.events; the two service queues are sricare.billing and '
    'sricare.notifications.'),
   ('table',
    ['Topic or subscription', 'Producer', 'Consumer effect'],
    [['payment.succeeded', 'Payments', 'Billing settles the invoice; Notifications creates an alert'],
     ['payment.failed', 'Payments', 'Notifications explains the known decline'],
     ['subscription.changed',
      'Subscriptions',
      'Billing creates a paid-package activation invoice; Notifications reports state'],
     ['subscription.failed', 'Subscriptions', 'Notifications reports the preserved previous state'],
     ['bill.created and bill.paid', 'Billing', 'Notifications reports invoice creation or settlement'],
     ['bill.reminder and bill.disconnection_warning',
      'Billing',
      'Notifications sends due-date or overdue warnings'],
     ['service.issue', 'Private demo advisory endpoint', 'Notifications reports a service issue']]),
   ('h', '8.1 Transactional outbox and idempotent inbox'),
   ('p',
    'A producer commits its domain update and an Outbox row in the same database transaction. A publisher '
    'sends the event with a persistent message and waits for a broker confirmation before marking the row '
    'published. A crash after publication can replay the event. Billing and Notifications therefore record '
    'the event ID in an Inbox table in the same transaction as their domain update. This gives repeatable '
    'processing without claiming exactly-once transport.'),
   ('h', '8.2 Routing acknowledgements and failed messages'),
   ('p',
    'Each event carries id, topic and payload, including user_id. Queue bindings filter relevant topics. '
    'Consumers acknowledge only after successful processing; publisher confirms and consumer '
    'acknowledgements protect different stages [2]. Handlers retry three times before rejection to '
    'sricare.dead. A dead-letter exchange receives rejected messages [3]; inspection and controlled replay '
    'are operator tasks, not an implemented automatic redrive service.'),
   ('p',
    'Publisher and job workers use row locks with SKIP LOCKED so replicas can share work. Separate copies of '
    'an event reach separate service queues; workers within one queue compete. Session validation and '
    'database access remain synchronous dependencies even though business notifications are asynchronous.')]),
 ('9 Secure customer account lifecycle',
  [('p',
    'An existing customer starts registration using a mobile number. Identity looks up the seeded subscriber '
    'record and sends a random six-digit code only to its existing email destination. A customer cannot '
    'supply a new address to claim another subscriber. Figure 5 shows registration and the reusable '
    'verification stage for password recovery.'),
   ('fig', '05_accounts', 'Figure 5  Registration and password recovery workflow', 6.75, 4.5),
   ('p',
    'Challenge responses are generic to reduce account enumeration. Codes expire after ten minutes, allow '
    'five attempts and are stored as keyed hashes. Successful completion consumes outstanding challenges and '
    'revokes previous sessions. Passwords have a minimum length of ten characters and are stored with Argon2 '
    'through pwdlib; plaintext passwords are not persisted [4].'),
   ('p',
    'Login creates a signed JWT and a corresponding revocable session record for 30 minutes. Services verify '
    'signature, issuer, audience and expiry, then consult Identity for session activity. Logout, reset and '
    'password change therefore invalidate access across services. Attempt budgets are stored centrally in '
    'Identity’s database.'),
   ('p',
    'Verification email is sent directly to local SMTP during the challenge request; this deliberate '
    'exception is not part of the asynchronous account-alert pipeline. If SMTP is unavailable the request '
    'returns a delivery error and the customer can request another code. The prototype does not provide '
    'account recovery when the pre-existing contact itself is inaccessible.')]),
 ('10 Payment workflow and consistency',
  [('p',
    'Figure 6 separates payment acceptance, provider confirmation and invoice settlement. The browser '
    'supplies a bill reference and request UUID. The amount and customer ownership come from Billing. A '
    'unique per-bill lock prevents parallel active checkouts for the same bill. Proxy and API gateway hops '
    'are omitted from Figure 6 for clarity; all portal API calls pass through the common route boundary.'),
   ('fig', '06_payment', 'Figure 6  Payment confirmation and asynchronous settlement', 6.75, 4.6),
   ('p',
    'A worker calls the mock gateway with a stable payment ID. On confirmation, Payments commits its result '
    'and outbox fact together. Billing verifies customer and amount, settles the invoice and records the '
    'inbox ID atomically, then emits bill.paid. The portal may briefly show a confirmed payment while '
    'settlement is pending.'),
   ('p',
    'A known decline leaves the bill unpaid and releases its lock for a new attempt. An unknown result '
    'retains the lock and retries with the same provider ID, with delay capped at 30 seconds. In the '
    'recovery simulation, the provider stores success before returning an error once; retry retrieves that '
    'result without another charge.'),
   ('p',
    'The prototype supports full-invoice payments only. Card details are never requested or stored. The '
    'separate REST mock is the selected demonstration payment gateway; this is not a claim that a commercial '
    'payment processor or real credit/debit transaction has been integrated.')]),
 ('11 Provisioning and best effort notifications',
  [('h', '11.1 Confirmed network state'),
   ('p',
    'A service-change command stores the requested target, previous confirmed state and operation ID. The '
    'customer sees pending while a worker calls the provisioning mock. Confirmation changes the subscription '
    'to active or inactive; a known rejection preserves its previous state. Lost responses retry using the '
    'same operation ID. The application never implements GSM/3G/4G/LTE switching itself: the provisioning '
    'boundary represents the vendor system described in the scenario.'),
   ('p',
    'A confirmed activation emits subscription.changed. Billing creates one activation invoice for a '
    'non-zero package price, protected by the event inbox and operation-derived invoice ID. Deactivation '
    'does not erase an existing bill or imply a refund. Automatic renewals, usage charging and package '
    'expiry are outside the implemented prototype.'),
   ('h', '11.2 Queueing alerts without blocking primary work'),
   ('p',
    'Notification consumption persists a portal notice and the enabled channel delivery rows, then '
    'acknowledges the event. Separate delivery work calls SMTP or the simulated SMS/push adapters. Monthly '
    'billing can therefore commit invoices and outbox rows without waiting for each delivery provider. This '
    'preserves the primary functions while allowing best-effort account alerts.'),
   ('table',
    ['Delivery stage', 'Failure handling', 'Customer visible result'],
    [['Event consumption',
      'Three handler attempts then dead-letter queue',
      'Delayed or absent notice until repaired'],
     ['Email delivery',
      'Three delivery attempts then failed status',
      'Captured Mailpit email or failed indicator'],
     ['SMS and push adapters', 'Simulated delivery only', 'Explicit simulated status in portal'],
     ['Broker unavailable', 'Unpublished events remain in outbox', 'Alerts catch up after recovery']]),
   ('p',
    'The billing worker scans once per minute and creates at most one reminder of a given kind per bill per '
    'Sri Lankan calendar day. Bills within three days of due date are eligible for reminders; those more '
    'than seven days overdue receive disconnection warnings. Warnings do not actually disconnect a line. '
    'Preferences affect future delivery jobs, while the portal inbox remains available.'),
   ('p',
    'Best effort does not mean guaranteed arrival, global ordering or exactly-once email. A worker crash '
    'after SMTP acceptance can duplicate an email. Payment and bill alerts can also arrive in different '
    'orders, so the authoritative status remains the owning service’s current record.')]),
 ('12 Information security considerations',
  [('table',
    ['Risk', 'Control implemented', 'Remaining boundary'],
    [['Unauthorised account claim',
      'Code to pre-existing contact; expiry, attempt limit and one-use challenge',
      'Trusts the seeded registry and access to that contact'],
     ['Password disclosure or guessing',
      'Argon2 hashes, length validation and database-backed attempt budgets',
      'No MFA or public abuse-monitoring service'],
     ['Stolen or stale session',
      'HttpOnly SameSite cookie, signed JWT and authoritative revocation checks',
      'Shared signing key; Identity is an availability dependency'],
     ['Another customer’s records',
      'Ownership checks on bills, payments and alerts; 404 for foreign IDs',
      'No care-agent or administrator role model'],
     ['Browser request forgery and injection',
      'Mutation-origin checks, SameSite cookies, escaped React text and security headers',
      'No claim of complete CSRF/XSS prevention or formal audit'],
     ['Price tampering or duplicate charge',
      'Billing-owned amount, UUID request key, unique bill lock and stable provider ID',
      'No real gateway signature/webhook validation'],
     ['Exposed infrastructure or secrets',
      'Loopback host ports, private route allow-list, restricted DB roles and ignored local secrets',
      'Shared backend network and shared internal key']]),
   ('h', '12.1 Transport secrets and trust boundaries'),
   ('p',
    'The classroom deployment uses plain HTTP on loopback with COOKIE_SECURE=false. Public deployment would '
    'require HTTPS, secure cookies, stronger workload identity and appropriate certificate management. '
    'Kubernetes Secrets separate configuration from images but do not by themselves prove encryption at '
    'rest. Provider mock APIs require an internal key and are not routed through the public gateway.'),
   ('p',
    'The internal key and symmetric signing secret are shared by backend processes. This is a prototype '
    'trust simplification: compromise of one service can affect others. Per-service credentials, asymmetric '
    'token verification and authenticated service identities would reduce that trust. No raw card data, real '
    'subscriber identity data or paid-provider credentials are used.'),
   ('h', '12.2 Logging and operational limitations'),
   ('p',
    'Request IDs and normal application/container logs assist diagnosis. The project has no central audit '
    'ledger, log redaction pipeline or security monitoring platform. Logs can include internal request '
    'identifiers, so access and retention would need review before public use. Generated local secrets are '
    'not reproduced in this report. The source-IP attempt limit is conservative behind the gateway and is '
    'not a production client-IP rate-limit design.')]),
 ('13 Customer care chat architecture',
  [('p',
    'The brief makes chat implementation optional but requires a design for long-lived customer-agent '
    'messaging [1]. Figure 7 proposes a dedicated Chat Service behind a WebSocket-capable gateway. All '
    'elements in this figure are extensions; the current NGINX configuration does not expose a live chat '
    'route.'),
   ('fig', '07_chat', 'Figure 7  Proposed persistent customer care chat architecture', 6.75, 4.3),
   ('p',
    'A conversation record identifies the customer and authorised agent. Each incoming message carries a '
    'unique ID; the server verifies participation, persists the message and sequence number, then '
    'acknowledges it. The client reconnects with its last acknowledged sequence and fetches missed messages. '
    'Delivery/read receipts are separate state changes, preventing a temporary socket loss from destroying '
    'the conversation.'),
   ('p',
    'Multiple instances require shared event routing so an agent connected to instance B can receive a '
    'message accepted by instance A. Durable conversation history is stored independently of socket memory. '
    'Sticky routing may reduce reconnect churn but cannot replace persistence. Heartbeats, reconnect backoff '
    'and connection draining support long conversations during network loss or deployments.'),
   ('p',
    'Agent authentication, assignment, history access, retention and abuse controls must be defined before '
    'implementation. WebSocket upgrades would use TLS in a hosted deployment and enforce origin and '
    'conversation-level authorisation. The shared REST self-care business services remain reusable; chat '
    'becomes a separate capability rather than adding long-lived sessions to Billing or Payments.')]),
 ('14 Deployment and operation',
  [('h', '14.1 Docker Compose development environment'),
   ('p',
    'From Assignment_04/Sri_Care, generate configuration and start the complete system. Python 3 is needed '
    'for setup; Docker Desktop or Docker Engine with Compose v2 builds the runtime images. Node is needed '
    'locally only when running the frontend development server. The following commands match the delivered '
    'project [5].'),
   ('code', 'python3 scripts/setup.py\ndocker compose up -d --build --wait\ndocker compose ps'),
   ('table',
    ['Surface', 'Local address', 'Purpose'],
    [['Portal', 'http://localhost:8080', 'Customer self-care UI'],
     ['Demo inbox', 'http://localhost:18025', 'Verification codes and account emails'],
     ['Broker management', 'http://localhost:15672', 'Queue and dead-letter inspection']]),
   ('p',
    'The initial demo login is 0771234567 with password SriCare!2026. These are public sample credentials, '
    'not generated deployment secrets. Use 0777654321 or 0779876543 for fresh registration. The setup script '
    'does not overwrite an existing .env. Named volumes preserve state; normal stop/start keeps the '
    'demonstration history.'),
   ('h', '14.2 Kubernetes learning deployment'),
   ('p',
    'scripts/kubernetes.py generates Deployments, Services, ConfigMaps, per-service Secrets, StatefulSets '
    'and persistent-volume claims. A dedicated kind kubeconfig avoids changing the global cluster context. '
    'Application deployments have startup, readiness and liveness probes and resource limits. Non-root '
    'execution is explicitly enforced for backend service deployments; web and gateway containers use image '
    'defaults. Readiness checks database access; they do not certify that all downstream providers are '
    'available. Probe roles are described in the Kubernetes documentation [7].'),
   ('code',
    'python3 scripts/kubernetes.py check\n'
    'python3 scripts/kubernetes.py apply --kubeconfig local-data/kubeconfig\n'
    'python3 scripts/kubernetes.py test --kubeconfig local-data/kubeconfig'),
   ('p',
    'Build and load the three local images into kind before applying resources, as described in '
    'infra/kubernetes/README.md. Start with one replica for initial schema/seed creation, then scale '
    'workers. StatefulSets use single instances and persistent claims [6]. There is no automatic database '
    'failover, broker replication, public ingress, autoscaler or cluster-wide HA claim.')]),
 ('15 Validation and observed results',
  [('p',
    'The saved development logs record twelve integration tests passing in Docker Compose in 29.06 seconds '
    'and the same twelve passing as a Kubernetes Job in 32.62 seconds. These are the recorded '
    'implementation-validation results, not a new load or security test conducted for this report. The test '
    'code uses real local services, PostgreSQL and RabbitMQ; external telecom and payment providers remain '
    'mocks.'),
   ('table',
    ['Integration case', 'Main assertion', 'Compose and K8s'],
    [['Authentication boundaries',
      'Unauthenticated access, origin rejection, cookie flags and logout revocation',
      'Passed'],
     ['Customer ownership', 'Another customer’s bills/payments/alerts are inaccessible', 'Passed'],
     ['Successful checkout', 'Authoritative price, repeated request ID and invoice settlement', 'Passed'],
     ['Decline then retry', 'Decline leaves bill unpaid and permits a new attempt', 'Passed'],
     ['Lost gateway response', 'Same payment recovers with more than one provider attempt', 'Passed'],
     ['Concurrent checkout', 'Four concurrent requests yield one active payment', 'Passed'],
     ['Provisioning recovery', 'Rejection preserves state; recovery creates one activation bill', 'Passed'],
     ['Notification behaviour', 'Preferences, simulated channels, SMTP and read state', 'Passed'],
     ['Event deduplication', 'Replayed event does not create a duplicate portal notice', 'Passed'],
     ['Service advisory', 'Private advisory command produces an account alert', 'Passed'],
     ['Account lifecycle', 'Registration, one-use code, recovery, change and revocation', 'Passed'],
     ['Malformed event', 'Failed message reaches the dead-letter queue', 'Passed']]),
   ('h', '15.1 Additional resilience observations'),
   ('p',
    'The development record also reports a successful payment with Notifications stopped, a committed outbox '
    'event with RabbitMQ stopped followed by settlement after recovery, and a burst of 30 invoice alerts. '
    'Kubernetes notification workers were scaled to two replicas and a deleted payment pod was recreated. '
    'Browser checks covered sign-in, payment recovery and a 390-pixel mobile viewport without document '
    'overflow.'),
   ('p',
    'These checks demonstrate local functional and recovery behaviour. They do not establish throughput '
    'targets, chaos tolerance, complete security coverage or infrastructure HA. The temporary kind cluster '
    'was removed after validation. Evidence filenames are listed in section 18. The UI review in Appendix A '
    'is dated separately from the historical integration results.')]),
 ('16 Customer and evaluator guide',
  [('fig', 'dashboard', 'Figure 8  Final Sri-Care dashboard captured on 14 December 2026', 6.75, 3.25),
   ('p',
    'Figure 8 records the final UI at the reviewed application revision. Dashboard balances and alert counts '
    'are synthetic and time-dependent; they are not fixed test expectations. The demo subscriber is Nimnada '
    'Kavishwara. Appendix A shows further customer screens.'),
   ('steps',
    ['Sign in using 0771234567 / SriCare!2026. Alternatively, register an unused seeded number and retrieve '
     'its code from Mailpit. Password recovery uses the registered contact.',
     'Open My bills and an unpaid invoice. Expand Demo payment options to select success, decline or '
     'lost-response recovery. Submit once and observe Payment history until the bill settles.',
     'Open My services; search or filter the catalogue. The UI calls VAS packages Extras. Expand Demo '
     'network options in a service dialog to demonstrate rejection or recovery. Paid activation creates a '
     'new bill.',
     'Open Notifications. Use Unread only or Show more updates. Change a channel switch to enable Save '
     'preferences; changes affect future events. Account & security provides password change.',
     'Use scripts/demo.py for repeatable notification-outage, broker-outage and burst demonstrations. Run '
     'them separately from integration tests because they stop project services or add invoices.']),
   ('p',
    'The prototype help page labels live chat as planned. For repeatable outage or burst demonstrations use '
    'scripts/demo.py; run these separately from the integration suite because they stop project services or '
    'add test invoices.')]),
 ('17 Assumptions limitations and evaluation',
  [('h', '17.1 Business and functional assumptions'),
   ('p',
    'The initial registry contains three synthetic existing subscribers and a small invoice history. The '
    'demonstration centres on postpaid-style invoices; the brief’s monthly high-volume alert requirement is '
    'interpreted as a workload requirement independent of prepaid/postpaid wording. It does not implement a '
    'complete telecom charging platform or a monthly billing engine.'),
   ('p',
    'All payment and provisioning operations are mocked through REST boundaries. Credit/debit card success '
    'and decline are simulated without a real card form. Service packages generate an initial activation '
    'bill but have no metering, automatic renewal, expiry or pro-rata refund. Ring-in tone activation is '
    'represented; media upload and song selection are not implemented. No actual network disconnection '
    'occurs.'),
   ('h', '17.2 Delivery deployment and security limitations'),
   ('p',
    'SMTP is captured locally and SMS/push are simulations. Channel delivery is best effort, with finite '
    'retries and failed statuses. Persistent queues and outbox rows protect recoverable work but do not '
    'ensure exactly-once delivery. The portal exposes the latest 100 notices. Message retention, event '
    'schemas/versioning, automatic dead-letter replay and historical archival need further work.'),
   ('p',
    'The prototype has a single database server, broker and local Kubernetes node, so persistent '
    'infrastructure remains a failure domain. Database migrations are initial create/seed operations rather '
    'than a production migration system. Payment and provisioning workers run within their owning service '
    'process and make synchronous database operations; resource scaling and blocking behaviour need measured '
    'optimisation before high-load use.'),
   ('p',
    'Identity is consulted for revocation on authenticated requests, trading availability and latency for '
    'immediate session control. Shared keys, plain local transport, no MFA and no formal security audit '
    'limit deployment scope. Native mobile apps and live agent chat remain designs. Local tests show '
    'correctness for the exercised scenarios, not a blanket guarantee.'),
   ('h', '17.3 Conclusion'),
   ('p',
    'Sri-Care realises the core customer self-care scenario through a working thin web client and reusable '
    'business APIs. The selected architecture combines domain services, REST adapters, durable '
    'publish/subscribe, transactional outbox/inbox processing and container deployment. It demonstrates why '
    'non-blocking notifications and explicit pending states matter in distributed applications, while making '
    'the remaining simulations and deployment limits clear. The modular monolith and SOA/ESB alternatives '
    'remain credible choices under different operational constraints.')])]
