import asyncio
import logging
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from hashlib import sha256

import httpx
from prometheus_client import Counter, Histogram

from app.config import env
from app.db.models import now

log = logging.getLogger("returnguard")
outcomes = Counter("rg_outcomes", "Completed transitions", ["status"])
durations = Histogram("rg_node_seconds", "Node latency", ["agent"])
errors = Counter("rg_integration_errors", "Integration failures", ["service"])
clients = {}


async def broadcast(owner):
    for ws, user in list(clients.items()):
        if user.role != "customer" or user.id == owner:
            try:
                await ws.send_json({"refresh": True})
            except Exception:
                clients.pop(ws, None)


async def publish(owner, redis):
    if redis:
        await redis.publish("rg-updates", owner)
    else:
        await broadcast(owner)


async def listen(redis):
    async with redis.pubsub() as channel:
        await channel.subscribe("rg-updates")
        async for m in channel.listen():
            if m["type"] == "message":
                await broadcast(m["data"].decode())


def mail(cid, status):
    msg = EmailMessage()
    msg["Subject"] = f"Return {cid} · {status}"
    msg["From"] = "desk@returnguard.test"
    msg["To"] = "customer@local.test"
    msg.set_content(
        f"Your request {cid} is now {status}. Check My returns for details. Demo only."
    )
    with smtplib.SMTP(env("MAIL_HOST"), 1025, timeout=4) as server:
        server.send_message(msg)


async def telemetry(c):
    if not env("LANGFUSE_URL"):
        return
    stamp = now()
    tid = sha256(c.id.encode()).hexdigest()[:32]
    batch = [
        dict(
            id=f"{c.id}-{c.revision}",
            type="trace-create",
            timestamp=stamp,
            body=dict(
                id=tid,
                name="return-review",
                metadata={"case": c.id, "status": c.status},
            ),
        )
    ]
    for e in c.result.get("trace", []):
        ident = sha256((c.id + e["agent"]).encode()).hexdigest()[:16]
        usage = e["usage"]
        body = dict(
            id=ident,
            traceId=tid,
            name=e["agent"],
            startTime=(
                datetime.fromisoformat(stamp) - timedelta(milliseconds=e["ms"])
            ).isoformat(),
            endTime=stamp,
            metadata={
                "policy": e["policy"],
                "model": e["model"],
                "prompt": usage.get("prompt"),
                "ms": e["ms"],
            },
        )
        kind = "span-create"
        if usage.get("model"):
            kind = "generation-create"
            body.update(
                model=usage["model"],
                usage={
                    "input": usage["input_tokens"] or 0,
                    "output": usage["output_tokens"] or 0,
                },
            )
        batch.append(dict(id=ident, type=kind, timestamp=stamp, body=body))
    async with httpx.AsyncClient(timeout=4) as client:
        auth = (env("LANGFUSE_PUBLIC_KEY"), env("LANGFUSE_SECRET_KEY"))
        res = await client.post(
            env("LANGFUSE_URL") + "/api/public/ingestion",
            auth=auth,
            json={"batch": batch},
        )
        if res.raise_for_status().json().get("errors"):
            raise RuntimeError("Partial trace export")


async def notify(c, redis):
    outcomes.labels(c.status).inc()
    for name, func in [
        ("events", lambda: publish(c.owner, redis)),
        ("langfuse", lambda: telemetry(c)),
        (
            "mail",
            lambda: (
                asyncio.to_thread(mail, c.id, c.status)
                if env("MAIL_HOST")
                else asyncio.sleep(0)
            ),
        ),
    ]:
        try:
            await func()
        except Exception:
            errors.labels(name).inc()
            log.warning("%s notification failed for %s", name, c.id)


async def vault():
    if not env("VAULT_ADDR"):
        return
    import os

    async with httpx.AsyncClient(timeout=5) as client:
        r = await client.get(
            env("VAULT_ADDR") + "/v1/secret/data/returnguard",
            headers={"X-Vault-Token": env("VAULT_TOKEN", "")},
        )
        for k, v in r.raise_for_status().json()["data"]["data"].items():
            if k in {
                "AWS_ACCESS_KEY_ID",
                "AWS_SECRET_ACCESS_KEY",
                "BIFROST_KEY",
                "LANGFUSE_SECRET_KEY",
                "CONTEXTFORGE_TOKEN",
            }:
                os.environ[k] = str(v)
