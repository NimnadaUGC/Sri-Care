#!/bin/sh
set -eu
create_service_db() {
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres --set=service="$1" --set=secret="$2" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'service', :'secret') \gexec
SELECT format('CREATE DATABASE %I OWNER %I', :'service', :'service') \gexec
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'service') \gexec
SQL
}
create_service_db identity "$IDENTITY_DB_PASSWORD"
create_service_db billing "$BILLING_DB_PASSWORD"
create_service_db payments "$PAYMENTS_DB_PASSWORD"
create_service_db subscriptions "$SUBSCRIPTIONS_DB_PASSWORD"
create_service_db notifications "$NOTIFICATIONS_DB_PASSWORD"
create_service_db mock_payment "$MOCK_PAYMENT_DB_PASSWORD"
create_service_db mock_provisioning "$MOCK_PROVISIONING_DB_PASSWORD"
