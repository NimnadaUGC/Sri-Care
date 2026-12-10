# Development verification

Verified on 27 November 2026. This records development checks, not the assignment
report or submission evidence pack.

| Check | Observed result |
| --- | --- |
| TypeScript and Vite build | Passed; static portal built in the Docker image |
| Complete Compose image build | Passed for shared backend, PostgreSQL and web |
| Fresh database/bootstrap | Passed; seven restricted DB roles/databases created |
| Compose integration suite | **12 passed** using real services/PostgreSQL/RabbitMQ |
| Notification-worker outage | Payment settled during outage; alerts arrived after restart |
| RabbitMQ outage | Gateway result committed to outbox; billing/alerts recovered after broker restart |
| Burst demonstration | 30 new invoices produced alerts without blocking bill generation |
| Kubernetes deployment | All application and infrastructure pods reached Ready in a dedicated kind cluster |
| Kubernetes integration Job | **12 passed** with the corrected service DNS configuration |
| Kubernetes scaling | Two notification-worker replicas reached Ready |
| Kubernetes pod replacement | Deleted payment pod was recreated and became Ready |
| Browser | Sign-in, dashboard, payment submission/recovery result and service controls inspected |
| Mobile viewport | 390px viewport and 390px document width; navigation opened correctly |

The 12 integration cases cover authentication/origin boundaries and revocation,
resource ownership, successful payment idempotency and authoritative amounts,
declines and retries, lost provider responses, concurrent checkout, provisioning
rejection/recovery and activation billing, notification preferences/read state and
SMTP delivery, event deduplication, service-issue advisories, registration/password
recovery/change, and malformed-message dead-lettering.

The Kubernetes run used a separate kubeconfig in ignored `local-data/` and separate
persistent data. Its initial verification exposed short-name DNS resolution and
probe timing issues; both were corrected before the successful final Job.
The temporary kind cluster was removed after verification to free local resources.
The Docker stack was returned to clean seeded demo data and left running.

These checks establish prototype behavior in a local environment. They are not
production load testing, a security audit or an infrastructure HA demonstration.
Use the README commands to repeat them; the integration suite adds demo records.
