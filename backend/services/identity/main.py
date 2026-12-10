import asyncio
import secrets
import time
import uuid
from typing import Literal

import jwt
from fastapi import Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from pwdlib import PasswordHash
from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String, delete, select

from common.platform import Base, COOKIE_SECURE, JWT_SECRET, Session, application, digest, internal, limit, send_mail, token_claims

passwords = PasswordHash.recommended()
DUMMY_HASH = passwords.hash("not-a-real-customer-password")


class Customer(Base):
    """Seeded existing telco registry; contact destination cannot be self-selected."""
    __tablename__ = "customers"
    id = Column(String, primary_key=True)
    phone = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    account_number = Column(String, nullable=False)


class Account(Base):
    __tablename__ = "accounts"
    id = Column(String, ForeignKey("customers.id"), primary_key=True)
    password_hash = Column(String, nullable=False)


class Challenge(Base):
    __tablename__ = "challenges"
    id = Column(String, primary_key=True)
    customer_id = Column(String, nullable=False)
    purpose = Column(String, nullable=False)
    code_hash = Column(String, nullable=False)
    expires_at = Column(Float, nullable=False)
    attempts = Column(Integer, default=0)
    consumed = Column(Boolean, default=False)


class LoginSession(Base):
    __tablename__ = "login_sessions"
    id = Column(String, primary_key=True)
    customer_id = Column(String, nullable=False)
    expires_at = Column(Float, nullable=False)


def seed():
    import os
    with Session() as db:
        for id_, phone, name, email, number in [
            ("customer-001", "0771234567", "Nimnada Kavishwara", "nimnada@example.test", "STL-100001"),
            ("customer-002", "0777654321", "Kasuni Silva", "kasuni@example.test", "STL-100002"),
            ("customer-003", "0779876543", "Dilshan Fernando", "dilshan@example.test", "STL-100003"),
        ]:
            if not db.get(Customer, id_):
                db.add(Customer(id=id_, phone=phone, name=name, email=email, account_number=number))
        db.commit()
        demo_password = os.getenv("DEMO_PASSWORD")
        if demo_password and not db.get(Account, "customer-001"):
            db.add(Account(id="customer-001", password_hash=passwords.hash(demo_password)))
            db.commit()


app = application(seed=seed, events=False)


class Phone(BaseModel):
    phone: str = Field(pattern=r"^0\d{9}$")


class Login(Phone):
    password: str = Field(min_length=1, max_length=128)


class Start(Phone):
    purpose: Literal["register", "reset"]


class Complete(BaseModel):
    challenge_id: str = Field(max_length=64)
    code: str = Field(pattern=r"^\d{6}$")
    password: str = Field(min_length=10, max_length=128)


class ChangePassword(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


def active_session(db, jti, customer_id):
    row = db.get(LoginSession, jti)
    return bool(row and row.customer_id == customer_id and row.expires_at > time.time())


def current(request: Request):
    claims = token_claims(request)
    with Session() as db:
        if not active_session(db, claims["jti"], claims["sub"]):
            raise HTTPException(401, "Your session has expired. Please sign in again")
    return claims


@app.post("/auth/challenges", status_code=202)
async def start(data: Start, request: Request):
    code = f"{secrets.randbelow(1000000):06d}"
    challenge_id = str(uuid.uuid4())
    address = None
    with Session() as db:
        limit(db, "challenge-ip:" + (request.client.host if request.client else "unknown"), maximum=20)
        limit(db, "challenge:" + digest(data.phone), maximum=5)
        customer = db.scalar(select(Customer).where(Customer.phone == data.phone))
        account = db.get(Account, customer.id) if customer else None
        eligible = customer and ((data.purpose == "register" and not account) or (data.purpose == "reset" and account))
        if eligible:
            old = db.scalars(select(Challenge).where(Challenge.customer_id == customer.id, Challenge.purpose == data.purpose)).all()
            for row in old:
                row.consumed = True
            db.add(Challenge(id=challenge_id, customer_id=customer.id, purpose=data.purpose,
                             code_hash=digest(challenge_id + code), expires_at=time.time() + 600))
            db.commit()
            address = customer.email
    if address:
        try:
            await asyncio.to_thread(send_mail, address, "Your Sri-Care verification code", f"Your verification code is {code}. It expires in 10 minutes.\n\nIf you did not request this, ignore this message.")
        except OSError:
            raise HTTPException(503, "Verification delivery is unavailable. Please request a new code shortly")
    return {"challenge_id": challenge_id, "message": "If this number is eligible, a code has been sent to its registered email address"}


@app.post("/auth/complete")
def complete(data: Complete):
    with Session() as db:
        challenge = db.get(Challenge, data.challenge_id, with_for_update=True)
        if not challenge or challenge.consumed or challenge.expires_at < time.time() or challenge.attempts >= 5:
            raise HTTPException(400, "Invalid or expired code. Request a new code")
        challenge.attempts += 1
        if not secrets.compare_digest(challenge.code_hash, digest(data.challenge_id + data.code)):
            db.commit()
            raise HTTPException(400, "Invalid or expired code")
        # Serialise registration and password updates on the existing customer.
        db.get(Customer, challenge.customer_id, with_for_update=True)
        account = db.get(Account, challenge.customer_id)
        if challenge.purpose == "register":
            if account:
                raise HTTPException(409, "This customer already has an account")
            db.add(Account(id=challenge.customer_id, password_hash=passwords.hash(data.password)))
        else:
            if not account:
                raise HTTPException(400, "Invalid challenge")
            account.password_hash = passwords.hash(data.password)
        # Invalidate all unused challenges and sessions for this account.
        for row in db.scalars(select(Challenge).where(Challenge.customer_id == challenge.customer_id)):
            row.consumed = True
        db.execute(delete(LoginSession).where(LoginSession.customer_id == challenge.customer_id))
        db.commit()
    return {"message": "Password saved. You can now sign in"}


@app.post("/auth/login")
def login(data: Login, request: Request, response: Response):
    with Session() as db:
        limit(db, "login-ip:" + (request.client.host if request.client else "unknown"), maximum=50)
        key = "login:" + digest(data.phone)
        limit(db, key, maximum=10)
        customer = db.scalar(select(Customer).where(Customer.phone == data.phone))
        account = db.get(Account, customer.id) if customer else None
        valid = passwords.verify(data.password, account.password_hash if account else DUMMY_HASH)
        if not valid or not account:
            raise HTTPException(401, "Incorrect mobile number or password")
        from common.platform import RateLimit
        db.execute(delete(RateLimit).where(RateLimit.key == key))
        jti, expires = str(uuid.uuid4()), time.time() + 1800
        db.add(LoginSession(id=jti, customer_id=customer.id, expires_at=expires))
        db.commit()
        token = jwt.encode({"sub": customer.id, "jti": jti, "exp": expires, "iat": time.time(), "aud": "sri-care", "iss": "identity"}, JWT_SECRET, algorithm="HS256")
        response.set_cookie("sricare_session", token, max_age=1800, httponly=True, secure=COOKIE_SECURE, samesite="strict", path="/")
        return {"message": "Signed in"}


@app.get("/auth/me")
def me(claims=Depends(current)):
    with Session() as db:
        customer = db.get(Customer, claims["sub"])
        return {"id": customer.id, "name": customer.name, "phone": customer.phone, "email": customer.email, "account_number": customer.account_number}


@app.post("/auth/logout")
def logout(request: Request, response: Response):
    try:
        claims = token_claims(request)
        with Session() as db:
            db.execute(delete(LoginSession).where(LoginSession.id == claims["jti"]))
            db.commit()
    except HTTPException:
        pass
    response.delete_cookie("sricare_session", path="/")
    return {"message": "Signed out"}


@app.post("/auth/password")
def change_password(data: ChangePassword, response: Response, claims=Depends(current)):
    with Session() as db:
        limit(db, "password:" + claims["sub"], maximum=5)
        account = db.get(Account, claims["sub"], with_for_update=True)
        if not passwords.verify(data.current_password, account.password_hash):
            raise HTTPException(400, "Current password is incorrect")
        account.password_hash = passwords.hash(data.new_password)
        db.execute(delete(LoginSession).where(LoginSession.customer_id == account.id))
        db.commit()
    response.delete_cookie("sricare_session", path="/")
    return {"message": "Password changed. Sign in again"}


@app.get("/internal/session", dependencies=[Depends(internal)])
def inspect_session(jti: str, user_id: str):
    with Session() as db:
        return {"active": active_session(db, jti, user_id)}


@app.get("/internal/customers/{customer_id}", dependencies=[Depends(internal)])
def contact(customer_id: str):
    with Session() as db:
        row = db.get(Customer, customer_id)
        if not row:
            raise HTTPException(404, "Customer not found")
        return {"id": row.id, "name": row.name, "email": row.email, "phone": row.phone}
