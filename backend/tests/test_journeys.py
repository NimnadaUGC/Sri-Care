"""Black-box integration checks against the running, real container stack.

Tests create extra demo bills and register/reset customer-002; no real providers.
"""
import asyncio
import json
import os
import re
import time
import uuid

import aio_pika
import httpx
import pytest

BASE = os.getenv("BASE_URL", "http://gateway:8080")
KEY = os.environ["INTERNAL_KEY"]
PASSWORD = os.getenv("DEMO_PASSWORD", "SriCare!2026")


def wait_for(check, timeout=35):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(.5)
    raise AssertionError("Timed out waiting for asynchronous result")


@pytest.fixture
def client():
    with httpx.Client(base_url=BASE, timeout=10) as client:
        response = client.post("/api/auth/login", json={"phone": "0771234567", "password": PASSWORD})
        assert response.status_code == 200, response.text
        yield client


def new_bill(customer="customer-001", count=1):
    response = httpx.post("http://billing:8000/internal/demo/bills", headers={"X-Internal-Key": KEY}, json={"user_id": customer, "count": count})
    assert response.status_code == 201, response.text
    return response.json()["bill_ids"]


def checkout(client, bill, scenario="success", key=None):
    response = client.post("/api/payments", json={"bill_id": bill, "scenario": scenario, "idempotency_key": key or str(uuid.uuid4()), "amount_cents": 1})
    assert response.status_code == 202, response.text
    return response.json()


def test_public_boundary_and_authentication():
    with httpx.Client(base_url=BASE) as c:
        assert c.get("/api/bills").status_code == 401
        assert c.get("/api/internal/customers/customer-001").status_code == 404
        assert c.get("/internal/demo/bills").status_code == 404
        assert c.post("/api/auth/login", json={"phone": "0771234567", "password": PASSWORD}, headers={"Origin": "https://untrusted.example"}).status_code == 403
        assert c.post("/api/auth/login", json={"phone": "0771234567", "password": "incorrect"}).status_code == 401
        result = c.post("/api/auth/login", json={"phone": "0771234567", "password": PASSWORD})
        assert "HttpOnly" in result.headers["set-cookie"]
        assert "SameSite=strict" in result.headers["set-cookie"]
        cookie = c.cookies.get("sricare_session")
        assert c.post("/api/auth/logout").status_code == 200
        c.cookies.set("sricare_session", cookie)
        assert c.get("/api/bills").status_code == 401  # Revoked at identity, checked by billing.


def test_resource_ownership(client):
    assert client.get("/api/bills/BILL-002-001").status_code == 404
    assert client.post("/api/payments", json={"bill_id": "BILL-002-001", "idempotency_key": str(uuid.uuid4())}).status_code == 404
    assert client.get("/api/payments/not-owned").status_code == 404
    assert client.patch("/api/notifications/not-owned/read").status_code == 404


def test_successful_payment_is_idempotent_and_settles_bill(client):
    bill = new_bill()[0]
    key = str(uuid.uuid4())
    result = checkout(client, bill, key=key)
    assert result["amount_cents"] == 125000  # Browser-supplied 1 cent is ignored.
    repeated = checkout(client, bill, key=key)
    assert repeated["id"] == result["id"]
    wait_for(lambda: client.get(f"/api/bills/{bill}").json()["status"] == "paid")
    history = client.get("/api/payments").json()
    assert len([p for p in history if p["bill_id"] == bill]) == 1
    assert next(p for p in history if p["bill_id"] == bill)["status"] == "succeeded"
    assert client.post("/api/payments", json={"bill_id": bill, "idempotency_key": str(uuid.uuid4())}).status_code == 409


def test_declined_payment_leaves_bill_unpaid_and_allows_retry(client):
    bill = new_bill()[0]
    failed = checkout(client, bill, scenario="declined")
    wait_for(lambda: client.get("/api/payments/" + failed["id"]).json()["status"] == "failed")
    assert client.get(f"/api/bills/{bill}").json()["status"] == "unpaid"
    checkout(client, bill)
    wait_for(lambda: client.get(f"/api/bills/{bill}").json()["status"] == "paid")


def test_lost_gateway_response_reconciles_without_second_charge(client):
    bill = new_bill()[0]
    payment = checkout(client, bill, scenario="retry")
    wait_for(lambda: client.get("/api/payments/" + payment["id"]).json()["status"] == "succeeded")
    final = client.get("/api/payments/" + payment["id"]).json()
    assert final["attempts"] >= 2
    wait_for(lambda: client.get(f"/api/bills/{bill}").json()["status"] == "paid")


def test_concurrent_checkout_keeps_one_active_payment(client):
    from concurrent.futures import ThreadPoolExecutor
    bill = new_bill()[0]
    cookie = client.cookies.get("sricare_session")
    def submit(_):
        return httpx.post(BASE + "/api/payments", cookies={"sricare_session": cookie}, json={"bill_id": bill, "idempotency_key": str(uuid.uuid4())})
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit, range(4)))
    assert all(r.status_code in (202, 409) for r in results)
    wait_for(lambda: client.get(f"/api/bills/{bill}").json()["status"] == "paid")
    assert len([p for p in client.get('/api/payments').json() if p['bill_id'] == bill]) == 1


def test_provisioning_success_rejection_recovery_and_activation_bill(client):
    def state():
        return next(s for s in client.get("/api/services").json() if s["code"] == "data-10gb")
    if state()["status"] == "active":
        assert client.put("/api/services/data-10gb", json={"target": "inactive"}).status_code == 202
        wait_for(lambda: state()["status"] == "inactive")
    result = client.put("/api/services/data-10gb", json={"target": "active", "scenario": "rejected"})
    assert result.status_code == 202
    wait_for(lambda: state()["status"] == "inactive" and "rejected" in state()["message"])
    result = client.put("/api/services/data-10gb", json={"target": "active", "scenario": "retry"})
    operation = result.json()["operation_id"]
    wait_for(lambda: state()["status"] == "active")
    bill = wait_for(lambda: next((b for b in client.get("/api/bills").json() if b["id"] == "SVC-" + operation), None))
    assert bill["amount_cents"] == 99000
    assert client.put("/api/services/data-10gb", json={"target": "inactive"}).status_code == 202
    wait_for(lambda: state()["status"] == "inactive")
    assert client.get("/api/bills/" + bill["id"]).json()["status"] == "unpaid"


def test_notification_delivery_preferences_and_read_state(client):
    assert client.put("/api/notifications/preferences", json={"email": False, "sms": True, "push": False}).status_code == 200
    bill = new_bill()[0]
    notice = wait_for(lambda: next((n for n in client.get("/api/notifications").json() if bill in n["body"] and n["topic"] == "bill.created"), None))
    assert {d["channel"] for d in notice["deliveries"]} == {"sms"}
    wait_for(lambda: next(n for n in client.get("/api/notifications").json() if n["id"] == notice["id"])["deliveries"][0]["status"] == "simulated")
    assert client.patch("/api/notifications/" + notice["id"] + "/read").status_code == 200
    assert next(n for n in client.get("/api/notifications").json() if n["id"] == notice["id"])["read"] is True
    assert client.put("/api/notifications/preferences", json={"email": True, "sms": True, "push": True}).status_code == 200
    bill = new_bill()[0]
    wait_for(lambda: next((n for n in client.get("/api/notifications").json() if bill in n["body"] and any(d["channel"] == "email" and d["status"] == "sent" for d in n["deliveries"])), None))


def test_duplicate_events_do_not_repeat_notifications(client):
    bill = new_bill()[0]
    original = wait_for(lambda: next((n for n in client.get("/api/notifications").json() if n["topic"] == "bill.created" and bill in n["body"]), None))
    event = {"id": original["id"], "topic": "bill.created", "payload": {"user_id": "customer-001", "bill_id": bill, "amount_cents": 125000, "due_date": "2026-12-01"}}
    async def replay():
        conn = await aio_pika.connect_robust(os.environ["RABBITMQ_URL"])
        async with conn:
            channel = await conn.channel()
            exchange = await channel.get_exchange("sricare.events")
            for _ in range(2):
                await exchange.publish(aio_pika.Message(body=json.dumps(event).encode()), routing_key=event["topic"])
    asyncio.run(replay())
    time.sleep(2)
    assert len([n for n in client.get("/api/notifications").json() if n["id"] == original["id"]]) == 1


def test_service_issue_advisory_is_asynchronous(client):
    message = "Demo network maintenance advisory " + uuid.uuid4().hex[:8]
    response = httpx.post("http://billing:8000/internal/demo/advisory", headers={"X-Internal-Key": KEY}, json={"message": message})
    assert response.status_code == 202
    wait_for(lambda: any(n["topic"] == "service.issue" and n["body"] == message for n in client.get("/api/notifications").json()))


def verify_code(phone, purpose):
    messages_url = "http://mailpit:8025/api/v1/messages"
    previous = {m["ID"] for m in httpx.get(messages_url).json()["messages"]}
    result = httpx.post(BASE + "/api/auth/challenges", json={"phone": phone, "purpose": purpose})
    assert result.status_code == 202
    def find():
        messages = httpx.get(messages_url).json()["messages"]
        for message in messages:
            if message["ID"] not in previous and message["Subject"] == "Your Sri-Care verification code":
                text = httpx.get("http://mailpit:8025/api/v1/message/" + message["ID"]).json()["Text"]
                code = re.search(r"code is (\d{6})", text)
                if code:
                    return result.json()["challenge_id"], code[1]
        return None
    return wait_for(find, timeout=15)


def test_registration_recovery_password_change_and_revocation():
    phone, password = "0777654321", "IntegrationPass!2026"
    # A prior test run may have already registered this seeded customer.
    challenge, code = verify_code(phone, "reset" if httpx.post(BASE + "/api/auth/login", json={"phone": phone, "password": password}).status_code == 200 else "register")
    body = {"challenge_id": challenge, "code": code, "password": password}
    assert httpx.post(BASE + "/api/auth/complete", json={**body, "code": "999999" if code != "999999" else "888888"}).status_code == 400
    assert httpx.post(BASE + "/api/auth/complete", json=body).status_code == 200
    assert httpx.post(BASE + "/api/auth/complete", json=body).status_code == 400  # One-use OTP.
    with httpx.Client(base_url=BASE) as c:
        assert c.post("/api/auth/login", json={"phone": phone, "password": password}).status_code == 200
        original = c.cookies.get("sricare_session")
        assert c.get("/api/auth/me").json()["id"] == "customer-002"
        assert c.get("/api/bills/BILL-001-001").status_code == 404
        challenge, code = verify_code(phone, "reset")
        assert httpx.post(BASE + "/api/auth/complete", json={"challenge_id": challenge, "code": code, "password": password}).status_code == 200
        assert c.get("/api/bills").status_code == 401
        assert c.post("/api/auth/login", json={"phone": phone, "password": password}).status_code == 200
        changed = "ChangedPassword!2026"
        assert c.post("/api/auth/password", json={"current_password": password, "new_password": changed}).status_code == 200
        assert c.get("/api/auth/me").status_code == 401
        assert c.post("/api/auth/login", json={"phone": phone, "password": changed}).status_code == 200
        assert c.post("/api/auth/password", json={"current_password": changed, "new_password": password}).status_code == 200


def test_malformed_event_is_dead_lettered(client):
    async def poison():
        connection = await aio_pika.connect_robust(os.environ["RABBITMQ_URL"])
        async with connection:
            channel = await connection.channel()
            exchange = await channel.get_exchange("sricare.events")
            await exchange.publish(aio_pika.Message(body=b'{"id":"invalid-demo-event","topic":"payment.succeeded","payload":{}}'), routing_key="payment.succeeded")
    asyncio.run(poison())
    def dead_count():
        response = httpx.get("http://rabbitmq:15672/api/queues/%2F/sricare.dead", auth=("sricare", os.environ["RABBITMQ_PASSWORD"]))
        return response.status_code == 200 and response.json().get("messages", 0) >= 1
    wait_for(dead_count)
    assert client.get("/api/bills").status_code == 200
