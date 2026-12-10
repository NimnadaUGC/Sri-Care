#!/usr/bin/env python3
"""Repeatable local demonstrations using real Compose services, no extra packages."""
import argparse
import http.cookiejar
import json
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://localhost:8080/api"
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def request(path, method="GET", data=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"}, method=method)
    with opener.open(req, timeout=10) as response:
        return json.load(response)


def compose(*args):
    subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True)


def fixture(count=1):
    code = "import httpx,os,sys,json; r=httpx.post('http://127.0.0.1:8000/internal/demo/bills',headers={'X-Internal-Key':os.environ['INTERNAL_KEY']},json=json.load(sys.stdin)); r.raise_for_status(); print(r.text)"
    result = subprocess.run(["docker", "compose", "exec", "-T", "billing", "python", "-c", code], input=json.dumps({"count": count}), text=True, capture_output=True, cwd=ROOT, check=True)
    return json.loads(result.stdout)["bill_ids"]


def wait(check, seconds=45):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            value = check()
            if value:
                return value
        except (urllib.error.URLError, urllib.error.HTTPError):
            pass
        time.sleep(.5)
    raise RuntimeError("The expected state did not arrive in time")


def payment(bill):
    result = request("/payments", "POST", {"bill_id": bill, "idempotency_key": str(uuid.uuid4()), "scenario": "retry"})
    wait(lambda: request("/payments/" + result["id"])["status"] == "succeeded")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=["burst", "notification-outage", "broker-outage"])
    parser.add_argument("--count", type=int, default=30)
    args = parser.parse_args()
    settings = dict(line.split("=", 1) for line in (ROOT / ".env").read_text().splitlines() if line and not line.startswith("#"))
    request("/auth/login", "POST", {"phone": "0771234567", "password": settings["DEMO_PASSWORD"]})
    if args.scenario == "burst":
        if not 1 <= args.count <= 100:
            raise SystemExit("Choose --count between 1 and 100")
        ids = fixture(args.count)
        print(f"Created {len(ids)} demo invoices and committed their notification events")
        wait(lambda: all(any(id_ in n["body"] for n in request("/notifications")) for id_ in ids))
        print("PASS: the burst reached the customer inbox without blocking bill generation")
        return
    stopped = "notifications" if args.scenario == "notification-outage" else "rabbitmq"
    compose("stop", stopped)
    try:
        bill = fixture()[0]
        result = payment(bill)
        print("PASS: payment gateway confirmation completed during the outage")
        if stopped == "notifications":
            wait(lambda: request("/bills/" + bill)["status"] == "paid")
            print("PASS: billing settled the payment while notification workers were stopped")
        else:
            assert request("/bills/" + bill)["status"] == "unpaid"
            print("PASS: committed payment is awaiting event publication in its outbox")
    finally:
        compose("start", stopped)
    wait(lambda: request("/bills/" + bill)["status"] == "paid")
    wait(lambda: any(bill in n["body"] and n["topic"] == "bill.paid" for n in request("/notifications")), seconds=60)
    print("PASS: event processing resumed and the settled-bill notification arrived")


if __name__ == "__main__":
    main()
