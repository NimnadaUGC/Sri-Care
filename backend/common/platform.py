"""Infrastructure only: no cross-service business tables or shared DB sessions."""
import asyncio
import contextlib
import hashlib
import hmac
import json
import logging
import os
import smtplib
import time
import uuid
from contextlib import asynccontextmanager
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone

import aio_pika
import httpx
import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import JSON, Column, Float, Integer, String, create_engine, select, text
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.exc import OperationalError
from sqlalchemy.dialects.postgresql import insert

log = logging.getLogger("sricare")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
SERVICE = os.getenv("SERVICE", "identity")
INTERNAL_KEY = os.environ["INTERNAL_KEY"]
JWT_SECRET = os.environ["JWT_SECRET"]
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
RABBIT_URL = os.getenv("RABBITMQ_URL", "amqp://sricare:sricare@rabbitmq/")
IDENTITY_URL = os.getenv("IDENTITY_URL", "http://identity:8000")
Base = declarative_base()
engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True, connect_args={"connect_timeout": 3})
Session = sessionmaker(bind=engine, expire_on_commit=False)


def business_today():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


class Outbox(Base):
    __tablename__ = "outbox"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    topic = Column(String, nullable=False)
    payload = Column(JSON, nullable=False)
    created_at = Column(Float, default=time.time)
    published_at = Column(Float)


class Inbox(Base):
    __tablename__ = "inbox"
    id = Column(String, primary_key=True)
    received_at = Column(Float, default=time.time)


class RateLimit(Base):
    __tablename__ = "rate_limits"
    key = Column(String, primary_key=True)
    count = Column(Integer, default=0)
    window = Column(Float, default=time.time)


def emit(db, topic, user_id, **payload):
    """The domain update and event are committed in the SAME service transaction."""
    event = Outbox(topic=topic, payload={"user_id": user_id, **payload})
    db.add(event)
    return event


def internal(x_internal_key: str = Header(default="")):
    if not hmac.compare_digest(x_internal_key, INTERNAL_KEY):
        raise HTTPException(403, "Internal endpoint")


def token_claims(request: Request):
    token = request.cookies.get("sricare_session", "")
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=["HS256"], audience="sri-care", issuer="identity")
        if not claims.get("sub") or not claims.get("jti"):
            raise ValueError("Invalid claims")
        return claims
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "Please sign in to continue")


async def user(request: Request):
    claims = token_claims(request)
    # Identity is authoritative for revocation, including password resets and logout.
    if SERVICE != "identity":
        data = await call("GET", IDENTITY_URL + "/internal/session", params={"jti": claims["jti"], "user_id": claims["sub"]})
        if not data.get("active"):
            raise HTTPException(401, "Your session has expired. Please sign in again")
    return claims["sub"]


async def call(method, url, **kwargs):
    try:
        async with httpx.AsyncClient(timeout=4) as client:
            response = await client.request(method, url, headers={"X-Internal-Key": INTERNAL_KEY}, **kwargs)
        if response.status_code >= 400:
            detail = response.json().get("detail", "A connected service is unavailable")
            raise HTTPException(response.status_code, detail)
        return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "A connected service is temporarily unavailable. Please try again")


def send_mail(address, subject, body):
    msg = EmailMessage()
    msg["From"] = "Sri-Care <no-reply@sricare.local>"
    msg["To"] = address
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(os.getenv("SMTP_HOST", "mailpit"), int(os.getenv("SMTP_PORT", "1025")), timeout=4) as smtp:
        smtp.send_message(msg)


def digest(value):
    return hmac.new(JWT_SECRET.encode(), value.encode(), hashlib.sha256).hexdigest()


def limit(db, key, maximum=5, seconds=600):
    # Update under a DB row lock so replicas share the same attempt budget.
    db.execute(insert(RateLimit).values(key=key, count=0, window=time.time()).on_conflict_do_nothing(index_elements=["key"]))
    row = db.get(RateLimit, key, with_for_update=True)
    if time.time() - row.window > seconds:
        row.count, row.window = 0, time.time()
    if row.count >= maximum:
        raise HTTPException(429, "Too many attempts. Please wait before trying again")
    row.count += 1
    db.commit()


async def topology(channel):
    exchange = await channel.declare_exchange("sricare.events", aio_pika.ExchangeType.TOPIC, durable=True)
    dead = await channel.declare_exchange("sricare.dead", aio_pika.ExchangeType.FANOUT, durable=True)
    dlq = await channel.declare_queue("sricare.dead", durable=True)
    await dlq.bind(dead)
    # Declare subscriptions before publishing, even when consumers are stopped.
    for name, topics in {"billing": ["payment.succeeded", "subscription.changed"], "notifications": ["bill.*", "payment.*", "subscription.*", "service.*"]}.items():
        queue = await channel.declare_queue("sricare." + name, durable=True, arguments={"x-dead-letter-exchange": "sricare.dead"})
        for topic in topics:
            await queue.bind(exchange, routing_key=topic)
    return exchange


async def messaging(handler=None):
    while True:
        try:
            connection = await aio_pika.connect_robust(RABBIT_URL)
            async with connection:
                channel = await connection.channel(publisher_confirms=True)
                await channel.set_qos(prefetch_count=10)
                exchange = await topology(channel)

                async def consume(message):
                    async with message.process(requeue=False):
                        event = json.loads(message.body)
                        # Three bounded attempts, then reject to DLQ. Domain inboxes
                        # make redeliveries harmless if ACK is lost after commit.
                        for attempt in range(3):
                            try:
                                await handler(event)
                                return
                            except Exception:
                                if attempt == 2:
                                    log.exception("Event moved to dead-letter queue: %s", event.get("id"))
                                    raise
                                await asyncio.sleep(0.5 * 2 ** attempt)

                if handler:
                    queue = await channel.get_queue("sricare." + SERVICE)
                    await queue.consume(consume)
                while True:
                    with Session() as db:
                        # Locks avoid two publisher replicas racing on an outbox row.
                        rows = db.scalars(select(Outbox).where(Outbox.published_at.is_(None)).order_by(Outbox.created_at).limit(20).with_for_update(skip_locked=True)).all()
                        for row in rows:
                            await exchange.publish(aio_pika.Message(
                                body=json.dumps({"id": row.id, "topic": row.topic, "payload": row.payload}).encode(),
                                message_id=row.id, content_type="application/json", delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                            ), routing_key=row.topic, mandatory=True)
                            row.published_at = time.time()
                        db.commit()
                    await asyncio.sleep(0.5)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.warning("Broker unavailable; committed events remain in the outbox", exc_info=False)
            await asyncio.sleep(3)


def application(seed=None, handler=None, worker=None, events=True):
    @asynccontextmanager
    async def lifespan(app):
        for attempt in range(60):
            try:
                Base.metadata.create_all(engine)
                if seed:
                    seed()
                break
            except OperationalError:
                if attempt == 59:
                    raise
                log.info("Waiting for the service database to become ready")
                await asyncio.sleep(2)
        tasks = []
        if events:
            tasks.append(asyncio.create_task(messaging(handler)))
        if worker:
            tasks.append(asyncio.create_task(worker()))
        yield
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        engine.dispose()

    app = FastAPI(title="Sri-Care · " + SERVICE, version="1.0.0", lifespan=lifespan)

    @app.middleware("http")
    async def safeguards(request, next_call):
        origin = request.headers.get("origin")
        allowed = os.getenv("PUBLIC_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173").split(",")
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin not in allowed:
            return JSONResponse({"detail": "Untrusted request origin"}, status_code=403)
        response = await next_call(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Request-ID"] = str(uuid.uuid4())
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health")
    def health():
        return {"service": SERVICE, "status": "ok"}

    @app.get("/ready")
    def ready():
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"service": SERVICE, "database": "ready"}

    return app


async def worker_loop(step):
    while True:
        try:
            await step()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Worker iteration failed; durable jobs will be retried")
        await asyncio.sleep(1)
