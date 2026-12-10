import os
import time
import uuid
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import Column, Float, Integer, String, select
from sqlalchemy.exc import IntegrityError

from common.platform import Base, Session, application, call, emit, user, worker_loop

PROVISIONING_URL = os.getenv("PROVISIONING_URL", "http://mock-provisioning:8000")
CATALOGUE = [
    {"code": "roaming", "name": "International Roaming", "category": "Voice", "price_cents": 0, "allowance": "Stay connected overseas", "description": "Use your Sri Tel number when travelling. Usage charges apply."},
    {"code": "data-10gb", "name": "Everyday 10 GB", "category": "Data", "price_cents": 99000, "allowance": "10 GB · 30 days", "description": "An additional data package for browsing, streaming and more."},
    {"code": "data-25gb", "name": "More Data 25 GB", "category": "Data", "price_cents": 179000, "allowance": "25 GB · 30 days", "description": "A larger data package for your connected days."},
    {"code": "ring-tone", "name": "Personal Ring-in Tone", "category": "VAS", "price_cents": 9900, "allowance": "Your sound, every call", "description": "Replace the standard caller ring with a personalised tone."},
    {"code": "voice-300", "name": "Talk More 300", "category": "Voice", "price_cents": 45000, "allowance": "300 minutes · 30 days", "description": "Extra local voice minutes for your Sri Tel connection."},
]


class Subscription(Base):
    __tablename__ = "subscriptions"
    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    code = Column(String, nullable=False)
    status = Column(String, default="inactive")
    previous_status = Column(String, default="inactive")
    target = Column(String)
    operation_id = Column(String)
    scenario = Column(String, default="success")
    attempts = Column(Integer, default=0)
    next_attempt = Column(Float, default=time.time)
    message = Column(String, default="")


async def process():
    with Session() as db:
        row = db.scalar(select(Subscription).where(Subscription.status == "pending", Subscription.next_attempt <= time.time()).with_for_update(skip_locked=True))
        if not row:
            return
        row.attempts += 1
        try:
            result = await call("POST", PROVISIONING_URL + "/operations", json={"operation_id": row.operation_id, "user_id": row.user_id,
                                 "service_code": row.code, "target": row.target, "scenario": row.scenario})
            if result["status"] not in ("completed", "rejected"):
                raise ValueError("Unknown provisioning state")
            success = result["status"] == "completed"
            row.status = row.target if success else row.previous_status
            row.message = ("Service activated" if row.target == "active" else "Service deactivated") if success else "Provisioning rejected the change. Your previous service state was preserved"
            item = next(s for s in CATALOGUE if s["code"] == row.code)
            emit(db, "subscription.changed" if success else "subscription.failed", row.user_id, service_code=row.code, status=row.status, operation_id=row.operation_id,
                 price_cents=item["price_cents"], service_name=item["name"])
        except (HTTPException, KeyError, ValueError):
            row.next_attempt = time.time() + min(30, 2 ** min(row.attempts, 5))
            row.message = "Network provisioning is unavailable. Your request will be retried automatically"
        db.commit()


async def worker():
    await worker_loop(process)


app = application(worker=worker)


@app.get("/services")
def catalogue(customer=Depends(user)):
    with Session() as db:
        current = {s.code: s for s in db.scalars(select(Subscription).where(Subscription.user_id == customer))}
        return [{**item, "status": current[item["code"]].status if item["code"] in current else "inactive",
                 "target": current[item["code"]].target if item["code"] in current else None,
                 "message": current[item["code"]].message if item["code"] in current else ""} for item in CATALOGUE]


class Change(BaseModel):
    target: Literal["active", "inactive"]
    scenario: Literal["success", "rejected", "retry"] = "success"


@app.put("/services/{code}", status_code=202)
def change(code: str, data: Change, customer=Depends(user)):
    if code not in {s["code"] for s in CATALOGUE}:
        raise HTTPException(404, "Service not found")
    try:
        with Session() as db:
            id_ = f"{customer}:{code}"
            row = db.get(Subscription, id_, with_for_update=True)
            if not row:
                row = Subscription(id=id_, user_id=customer, code=code, status="inactive", previous_status="inactive")
                db.add(row)
            if row.status == "pending":
                raise HTTPException(409, "A change for this service is already being processed")
            if row.status == data.target:
                return {"message": "This service is already " + data.target}
            row.previous_status, row.target = row.status, data.target
            row.status, row.operation_id = "pending", str(uuid.uuid4())
            row.attempts, row.next_attempt, row.scenario = 0, time.time(), data.scenario
            row.message = "Waiting for network provisioning confirmation"
            db.commit()
            return {"message": row.message, "operation_id": row.operation_id}
    except IntegrityError:
        raise HTTPException(409, "A service change is already being processed. Please refresh")
