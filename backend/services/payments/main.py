import os
import time
import uuid
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Column, Float, Integer, String, select
from sqlalchemy.exc import IntegrityError

from common.platform import Base, Session, application, call, emit, user, worker_loop

BILLING_URL = os.getenv("BILLING_URL", "http://billing:8000")
GATEWAY_URL = os.getenv("PAYMENT_GATEWAY_URL", "http://mock-payment:8000")


class Payment(Base):
    __tablename__ = "payments"
    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    bill_id = Column(String, nullable=False)
    idempotency_key = Column(String, unique=True, nullable=False)
    amount_cents = Column(Integer, nullable=False)
    scenario = Column(String, nullable=False)
    status = Column(String, default="pending")
    message = Column(String, default="Waiting for payment gateway confirmation")
    gateway_reference = Column(String)
    attempts = Column(Integer, default=0)
    next_attempt = Column(Float, default=time.time)
    created_at = Column(Float, default=time.time)


class BillLock(Base):
    __tablename__ = "bill_payment_locks"
    bill_id = Column(String, primary_key=True)
    payment_id = Column(String, nullable=False)


def view(row):
    return {key: getattr(row, key) for key in ("id", "bill_id", "amount_cents", "status", "message", "gateway_reference", "attempts", "created_at")}


async def process():
    with Session() as db:
        row = db.scalar(select(Payment).where(Payment.status == "pending", Payment.next_attempt <= time.time()).order_by(Payment.created_at).with_for_update(skip_locked=True))
        if not row:
            return
        row.attempts += 1
        try:
            result = await call("POST", GATEWAY_URL + "/charges", json={"payment_id": row.id, "amount_cents": row.amount_cents, "currency": "LKR", "scenario": row.scenario})
            if result["status"] not in ("succeeded", "declined"):
                raise ValueError("Unknown gateway state")
            row.status = "succeeded" if result["status"] == "succeeded" else "failed"
            row.gateway_reference = result["reference"]
            row.message = "Payment confirmed. Your bill is being updated" if row.status == "succeeded" else "The mock gateway declined this payment. You can try again"
            emit(db, "payment." + row.status, row.user_id, payment_id=row.id, bill_id=row.bill_id, amount_cents=row.amount_cents)
            if row.status == "failed":
                lock = db.get(BillLock, row.bill_id)
                if lock:
                    db.delete(lock)
        except (HTTPException, ValueError, KeyError):
            # A timeout is an UNKNOWN result, not proof that a card was declined.
            # Keep the bill locked and reconcile using the SAME gateway key.
            row.next_attempt = time.time() + min(30, 2 ** min(row.attempts, 5))
            row.message = "Gateway temporarily unavailable. Confirmation will be retried automatically"
        db.commit()


async def worker():
    await worker_loop(process)


app = application(worker=worker)


class Checkout(BaseModel):
    bill_id: str = Field(max_length=64)
    idempotency_key: uuid.UUID
    scenario: Literal["success", "declined", "retry"] = "success"


@app.post("/payments", status_code=202)
async def checkout(data: Checkout, customer=Depends(user)):
    key = f"{customer}:{data.idempotency_key}"
    with Session() as db:
        previous = db.scalar(select(Payment).where(Payment.idempotency_key == key))
        if previous:
            if previous.bill_id != data.bill_id or previous.scenario != data.scenario:
                raise HTTPException(409, "This request identifier was already used for a different payment")
            return view(previous)
    # Price and ownership come from billing, never from browser form fields.
    bill = await call("GET", BILLING_URL + "/internal/bills/" + data.bill_id, params={"user_id": customer})
    if bill["status"] == "paid":
        raise HTTPException(409, "This bill is already paid")
    try:
        with Session() as db:
            lock = db.get(BillLock, data.bill_id)
            if lock:
                previous = db.get(Payment, lock.payment_id)
                if previous.user_id != customer:
                    raise HTTPException(404, "Bill not found")
                return view(previous)
            row = Payment(id=str(uuid.uuid4()), user_id=customer, bill_id=data.bill_id, idempotency_key=key,
                          amount_cents=bill["amount_cents"], scenario=data.scenario)
            db.add(row)
            db.add(BillLock(bill_id=data.bill_id, payment_id=row.id))
            db.commit()
            return view(row)
    except IntegrityError:
        raise HTTPException(409, "A payment is already being processed. Refresh your payment history")


@app.get("/payments")
def history(customer=Depends(user)):
    with Session() as db:
        return [view(row) for row in db.scalars(select(Payment).where(Payment.user_id == customer).order_by(Payment.created_at.desc()))]


@app.get("/payments/{payment_id}")
def payment(payment_id: str, customer=Depends(user)):
    with Session() as db:
        row = db.get(Payment, payment_id)
        if not row or row.user_id != customer:
            raise HTTPException(404, "Payment not found")
        return view(row)
