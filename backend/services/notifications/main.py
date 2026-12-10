import asyncio
import time

from fastapi import Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import Boolean, Column, Float, Integer, String, select

from common.platform import Base, IDENTITY_URL, Inbox, Session, application, call, send_mail, user, worker_loop


class Preference(Base):
    __tablename__ = "preferences"
    user_id = Column(String, primary_key=True)
    email = Column(Boolean, default=True)
    sms = Column(Boolean, default=True)
    push = Column(Boolean, default=True)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    topic = Column(String, nullable=False)
    title = Column(String, nullable=False)
    body = Column(String, nullable=False)
    read = Column(Boolean, default=False)
    created_at = Column(Float, default=time.time)


class Delivery(Base):
    __tablename__ = "deliveries"
    id = Column(String, primary_key=True)
    notification_id = Column(String, nullable=False, index=True)
    channel = Column(String, nullable=False)
    status = Column(String, default="queued")
    attempts = Column(Integer, default=0)
    next_attempt = Column(Float, default=time.time)
    error = Column(String, default="")


def content(topic, payload):
    bill = payload.get("bill_id", "")
    amount = f"LKR {payload.get('amount_cents', 0) / 100:,.2f}"
    mapping = {
        "bill.created": ("Your bill is ready", f"{bill}: {amount}. Payment due {payload.get('due_date', '')}."),
        "bill.reminder": ("A quick bill reminder", f"Please pay {amount} for {bill} by {payload.get('due_date', '')}."),
        "bill.disconnection_warning": ("Avoid a service interruption", f"{bill} is overdue. Please pay {amount} to avoid a possible disconnection. This prototype does not disconnect your line."),
        "bill.paid": ("Bill settled", f"{bill} has been marked paid. Thank you for your payment of {amount}."),
        "payment.succeeded": ("Payment received", f"We received {amount} for {bill}. Your bill balance will update shortly."),
        "payment.failed": ("Payment was declined", f"Your payment for {bill} was declined. Your bill remains unpaid."),
        "subscription.changed": ("Your service has been updated", f"{payload.get('service_code', '')} is now {payload.get('status', '')}."),
        "subscription.failed": ("Service change unsuccessful", f"The change to {payload.get('service_code', '')} could not be completed. Your previous service state was preserved."),
        "service.issue": ("Service advisory", str(payload.get("message", "Our team is investigating a service issue."))),
    }
    return mapping.get(topic, ("Account update", "There is an update to your Sri Tel account."))


async def receive(event):
    payload, event_id = event["payload"], event["id"]
    with Session() as db:
        if db.get(Inbox, event_id):
            return
        title, body = content(event["topic"], payload)
        customer = payload["user_id"]
        db.add(Notification(id=event_id, user_id=customer, topic=event["topic"], title=title, body=body))
        pref = db.get(Preference, customer)
        for channel in ("email", "sms", "push"):
            if pref is None or getattr(pref, channel):
                db.add(Delivery(id=event_id + ":" + channel, notification_id=event_id, channel=channel))
        db.add(Inbox(id=event_id))
        db.commit()


async def deliver():
    with Session() as db:
        rows = db.scalars(select(Delivery).where(Delivery.status == "queued", Delivery.next_attempt <= time.time()).limit(20).with_for_update(skip_locked=True)).all()
        for row in rows:
            row.attempts += 1
            notice = db.get(Notification, row.notification_id)
            try:
                if row.channel == "email":
                    contact = await call("GET", IDENTITY_URL + "/internal/customers/" + notice.user_id)
                    await asyncio.to_thread(send_mail, contact["email"], notice.title, notice.body)
                    row.status = "sent"
                else:
                    # No paid provider or device token needed: explicit simulated adapters.
                    row.status = "simulated"
                row.error = ""
            except Exception:
                row.error = "Delivery provider unavailable"
                row.status = "failed" if row.attempts >= 3 else "queued"
                row.next_attempt = time.time() + 2 ** row.attempts
        db.commit()


async def worker():
    await worker_loop(deliver)


app = application(handler=receive, worker=worker)


class Preferences(BaseModel):
    email: bool = True
    sms: bool = True
    push: bool = True


@app.get("/notifications/preferences")
def preferences(customer=Depends(user)):
    with Session() as db:
        row = db.get(Preference, customer)
        return {channel: getattr(row, channel) if row else True for channel in ("email", "sms", "push")}


@app.put("/notifications/preferences")
def save_preferences(data: Preferences, customer=Depends(user)):
    with Session() as db:
        row = db.get(Preference, customer)
        if row is None:
            row = Preference(user_id=customer)
            db.add(row)
        for channel, enabled in data.model_dump().items():
            setattr(row, channel, enabled)
        db.commit()
    return data


@app.get("/notifications")
def notifications(customer=Depends(user)):
    with Session() as db:
        rows = db.scalars(select(Notification).where(Notification.user_id == customer).order_by(Notification.created_at.desc()).limit(100)).all()
        ids = [row.id for row in rows]
        deliveries = db.scalars(select(Delivery).where(Delivery.notification_id.in_(ids))).all() if ids else []
        return [{"id": row.id, "topic": row.topic, "title": row.title, "body": row.body, "read": row.read, "created_at": row.created_at,
                 "deliveries": [{"channel": d.channel, "status": d.status, "attempts": d.attempts} for d in deliveries if d.notification_id == row.id]} for row in rows]


@app.patch("/notifications/{notification_id}/read")
def mark_read(notification_id: str, customer=Depends(user)):
    with Session() as db:
        row = db.get(Notification, notification_id, with_for_update=True)
        if not row or row.user_id != customer:
            raise HTTPException(404, "Notification not found")
        row.read = True
        db.commit()
    return {"message": "Marked as read"}
