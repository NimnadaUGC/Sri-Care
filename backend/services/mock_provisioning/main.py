"""External telecom network adapter mock with durable idempotent operations."""
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Column, String

from common.platform import Base, Session, application, internal


class Operation(Base):
    __tablename__ = "operations"
    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False)
    service_code = Column(String, nullable=False)
    target = Column(String, nullable=False)
    status = Column(String, nullable=False)


app = application(events=False)


class Provision(BaseModel):
    operation_id: str = Field(max_length=64)
    user_id: str = Field(max_length=64)
    service_code: str = Field(max_length=64)
    target: Literal["active", "inactive"]
    scenario: Literal["success", "rejected", "retry"]


@app.post("/operations", dependencies=[Depends(internal)])
def provision(data: Provision):
    with Session() as db:
        row = db.get(Operation, data.operation_id)
        if row and (row.user_id, row.service_code, row.target) != (data.user_id, data.service_code, data.target):
            raise HTTPException(409, "Idempotency key request mismatch")
        first = row is None
        if first:
            row = Operation(id=data.operation_id, user_id=data.user_id, service_code=data.service_code, target=data.target,
                            status="rejected" if data.scenario == "rejected" else "completed")
            db.add(row)
            db.commit()
        if first and data.scenario == "retry":
            raise HTTPException(503, "Simulated lost provisioning response")
        return {"operation_id": row.id, "status": row.status}
