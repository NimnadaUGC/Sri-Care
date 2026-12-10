import time
import uuid
from datetime import date, timedelta

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, select

from common.platform import Base, Inbox, Session, application, business_today, emit, internal, user


class Bill(Base):
    __tablename__ = "bills"
    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    period = Column(String, nullable=False)
    amount_cents = Column(Integer, nullable=False)
    due_date = Column(String, nullable=False)
    status = Column(String, default="unpaid")
    payment_id = Column(String, unique=True)


class Reminder(Base):
    __tablename__ = "reminders"
    id = Column(String, primary_key=True)


def view(row):
    return {"id": row.id, "period": row.period, "amount_cents": row.amount_cents, "currency": "LKR", "due_date": row.due_date,
            "status": "overdue" if row.status == "unpaid" and row.due_date < business_today().isoformat() else row.status, "payment_id": row.payment_id}


def seed():
    today = business_today()
    with Session() as db:
        for customer in ("customer-001", "customer-002", "customer-003"):
            for n, days, cents, status, period in [(1, 7, 245000, "unpaid", "Current bill"), (2, -25, 189000, "paid", "Previous bill"), (3, -55, 65000, "unpaid", "Earlier balance")]:
                id_ = f"BILL-{customer[-3:]}-{n:03}"
                if not db.get(Bill, id_):
                    row = Bill(id=id_, user_id=customer, amount_cents=cents, due_date=(today + timedelta(days=days)).isoformat(), status=status,
                               period=f"{period} · {(today + timedelta(days=days - 14)).strftime('%B %Y')}")
                    db.add(row)
                    if status == "unpaid":
                        emit(db, "bill.created", customer, bill_id=id_, amount_cents=cents, due_date=row.due_date)
        db.commit()


async def receive(event):
    p = event["payload"]
    with Session() as db:
        if db.get(Inbox, event["id"]):
            return
        if event["topic"] == "subscription.changed":
            if p["status"] == "active" and p["price_cents"] > 0:
                # Activation is confirmed before its initial package charge is billed.
                bill_id = "SVC-" + p["operation_id"]
                due = (business_today() + timedelta(days=14)).isoformat()
                db.add(Bill(id=bill_id, user_id=p["user_id"], period=p["service_name"] + " · activation", amount_cents=p["price_cents"], due_date=due))
                emit(db, "bill.created", p["user_id"], bill_id=bill_id, amount_cents=p["price_cents"], due_date=due)
            db.add(Inbox(id=event["id"]))
            db.commit()
            return
        row = db.get(Bill, p["bill_id"], with_for_update=True)
        if not row or row.user_id != p["user_id"] or row.amount_cents != p["amount_cents"]:
            raise ValueError("Payment event does not match bill")
        if row.status == "paid" and row.payment_id != p["payment_id"]:
            raise ValueError("Bill already settled by another payment")
        row.status, row.payment_id = "paid", p["payment_id"]
        db.add(Inbox(id=event["id"]))
        emit(db, "bill.paid", row.user_id, bill_id=row.id, amount_cents=row.amount_cents)
        db.commit()


async def remind():
    today = business_today()
    with Session() as db:
        bills = db.scalars(select(Bill).where(Bill.status == "unpaid").with_for_update(skip_locked=True)).all()
        for bill in bills:
            days = (date.fromisoformat(bill.due_date) - today).days
            if days > 3:
                continue
            kind = "disconnection_warning" if days < -7 else "reminder"
            key = f"{bill.id}:{today}:{kind}"
            if not db.get(Reminder, key):
                emit(db, "bill." + kind, bill.user_id, bill_id=bill.id, amount_cents=bill.amount_cents, due_date=bill.due_date)
                db.add(Reminder(id=key))
        db.commit()


async def worker():
    # Once per minute; persisted daily keys avoid reminder floods after restart.
    import asyncio
    while True:
        await remind()
        await asyncio.sleep(60)


app = application(seed=seed, handler=receive, worker=worker)


@app.get("/bills")
def bills(customer=Depends(user)):
    with Session() as db:
        return [view(row) for row in db.scalars(select(Bill).where(Bill.user_id == customer).order_by(Bill.due_date.desc()))]


@app.get("/bills/{bill_id}")
def bill(bill_id: str, customer=Depends(user)):
    return lookup(bill_id, customer)


def lookup(bill_id, customer):
    with Session() as db:
        row = db.get(Bill, bill_id)
        if not row or row.user_id != customer:
            raise HTTPException(404, "Bill not found")
        return view(row)


@app.get("/internal/bills/{bill_id}", dependencies=[Depends(internal)])
def internal_bill(bill_id: str, user_id: str):
    return lookup(bill_id, user_id)


class DemoBatch(BaseModel):
    user_id: str = "customer-001"
    count: int = Field(default=1, ge=1, le=100)


@app.post("/internal/demo/bills", dependencies=[Depends(internal)], status_code=201)
def demo_batch(data: DemoBatch):
    """Private fixture generator for repeatable demos; never routed publicly."""
    if data.user_id not in ("customer-001", "customer-002", "customer-003"):
        raise HTTPException(404, "Demo customer not found")
    ids = []
    with Session() as db:
        for _ in range(data.count):
            id_ = "DEMO-" + uuid.uuid4().hex[:12].upper()
            row = Bill(id=id_, user_id=data.user_id, period="Demo bill", amount_cents=125000,
                       due_date=(business_today() + timedelta(days=7)).isoformat(), status="unpaid")
            db.add(row)
            emit(db, "bill.created", data.user_id, bill_id=id_, amount_cents=row.amount_cents, due_date=row.due_date)
            ids.append(id_)
        db.commit()
    return {"bill_ids": ids}


class Advisory(BaseModel):
    message: str = Field(min_length=5, max_length=300)


@app.post("/internal/demo/advisory", dependencies=[Depends(internal)], status_code=202)
def advisory(data: Advisory):
    with Session() as db:
        for customer in ("customer-001", "customer-002", "customer-003"):
            emit(db, "service.issue", customer, message=data.message)
        db.commit()
    return {"message": "Service advisory queued for three demo customers"}
