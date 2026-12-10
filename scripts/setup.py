#!/usr/bin/env python3
"""Create local secrets once. Existing configuration is never overwritten."""
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists():
    print(".env already exists; keeping existing settings")
else:
    lines = ["# Local university prototype. Never commit this file.", "COMPOSE_PROJECT_NAME=sri-care", "DEMO_PASSWORD=SriCare!2026", "COOKIE_SECURE=false", "PUBLIC_ORIGINS=http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173"]
    for name in ["JWT_SECRET", "INTERNAL_KEY", "POSTGRES_PASSWORD", "RABBITMQ_PASSWORD", "IDENTITY_DB_PASSWORD", "BILLING_DB_PASSWORD", "PAYMENTS_DB_PASSWORD", "SUBSCRIPTIONS_DB_PASSWORD", "NOTIFICATIONS_DB_PASSWORD", "MOCK_PAYMENT_DB_PASSWORD", "MOCK_PROVISIONING_DB_PASSWORD"]:
        lines.append(f"{name}={secrets.token_hex(24)}")
    target.write_text("\n".join(lines) + "\n")
    target.chmod(0o600)
    print("Created .env with generated secrets. Demo login: 0771234567 / SriCare!2026")
