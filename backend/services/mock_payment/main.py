"""Deterministic external REST payment provider; never accepts card/PAN/CVV data."""
import uuid
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String

from common.platform import Base, Session, application, internal


class Charge(Base):
    __tablename__ = "charges"
    id = Column(String, primary_key=True)
    amount_cents = Column(Integer, nullable=False)
    status = Column(String, nullable=False)
    reference = Column(String, nullable=False)


app = application(events=False)


class ChargeRequest(BaseModel):
    payment_id: str = Field(max_length=64)
    amount_cents: int = Field(gt=0)
    currency: Literal["LKR"]
    scenario: Literal["success", "declined", "retry"]


@app.post("/charges", dependencies=[Depends(internal)])
def charge(data: ChargeRequest):
    with Session() as db:
        row = db.get(Charge, data.payment_id)
        if row and row.amount_cents != data.amount_cents:
            raise HTTPException(409, "Idempotency key amount mismatch")
        first = row is None
        if first:
            row = Charge(id=data.payment_id, amount_cents=data.amount_cents, reference="STL-" + uuid.uuid4().hex[:12].upper(),
                         status="declined" if data.scenario == "declined" else "succeeded")
            db.add(row)
            db.commit()
        if first and data.scenario == "retry":
            # The provider committed the charge but its response was lost.
            raise HTTPException(503, "Simulated lost gateway response; retry with the same identifier")
        return {"status": row.status, "reference": row.reference}
