from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.config import POLICY, product

from .audit import log
from .models import Case, Order, now, uid


def days_ago(n):
    return (datetime.now(timezone.utc) - timedelta(days=n)).isoformat(
        timespec="milliseconds"
    )


def make_order(user, sku, age=0, order_id=None):
    return Order(
        id=order_id or uid("OD"),
        owner=user.id,
        name=user.name,
        sku=sku,
        amount=product(sku)["amount"],
        delivered=days_ago(age),
    )


async def submit(
    db, order, reason, note, unused, key="", image=None, cid=None, created=None
):
    recent = await db.scalar(
        select(func.count())
        .select_from(Case)
        .where(Case.owner == order.owner, Case.created >= days_ago(30))
    )
    reused = bool(
        key and await db.scalar(select(Case.id).where(Case.photo == key).limit(1))
    )
    start = created or now()
    age = (datetime.fromisoformat(start) - datetime.fromisoformat(order.delivered)).days
    cid = cid or uid("RG")
    facts = {
        **product(order.sku),
        "id": cid,
        "order": order.id,
        "amount": order.amount,
        "customer": order.name,
        "age": age,
        "delivered": order.delivered,
        "reason": reason,
        "note": note,
        "unused": unused,
        "recent": recent,
        "photo": key,
        "image": image or {},
        "reused": reused,
        "policy_version": POLICY,
    }
    c = Case(
        id=cid,
        owner=order.owner,
        order_id=order.id,
        facts=facts,
        photo=key,
        created=start,
    )
    db.add(c)
    await db.flush()
    await log(db, cid, "customer:" + order.owner, "submitted", facts)
    return c
