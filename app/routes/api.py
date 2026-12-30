import asyncio
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from app.auth import User, admin, customer, identity, reviewer
from app.config import (
    MAX_AUTO,
    OIDC,
    PG,
    POLICY,
    PRODUCTS,
    REASONS,
    SECRET,
    env,
    product,
)
from app.db.audit import log, records
from app.db.models import Case, Entry, Order, Session, uid
from app.db.orders import make_order, submit
from app.services import notify
from app.tools.evidence import clean_photo, load_photo
from app.tools.policy import CLAUSES

router = APIRouter(prefix="/v1")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Purchase(Input):
    sku: int = Field(ge=0, lt=len(PRODUCTS), strict=True)


class Claim(Input):
    order: str = Field(max_length=60)
    reason: str = Field(max_length=60)
    note: str = Field(default="", max_length=800)
    unused: StrictBool
    photo: str = Field(default="", max_length=4194304)


class Review(Input):
    action: Literal["approved", "denied", "reverse", "retry"]
    note: str = Field(min_length=5, max_length=500)
    revision: int = Field(gt=0)


def summary(c, user):
    f = c.facts
    d = dict(
        id=c.id,
        order=c.order_id,
        status=c.status,
        created=c.created,
        sku=f["sku"],
        amount=f["amount"],
        name=f["name"],
        variant=f["variant"],
        reason=f["reason"],
        note=f["note"],
        hasPhoto=bool(c.photo),
        revision=c.revision,
        outcome=c.result.get("governance", {}).get("note", "")
        if c.status != "reversed"
        else "The demo credit was reversed.",
    )
    if user.role != "customer":
        d.update(
            facts=f,
            result=c.result,
            error=c.error,
            score=c.result.get("behavior", {}).get("score"),
            flags=c.result.get("decision", {}).get("flags", []),
            customer=f["customer"],
        )
    return d


async def visible(db, cid, user, lock=False):
    c = await db.get(Case, cid, with_for_update=lock)
    if not c or (user.role == "customer" and c.owner != user.id):
        raise HTTPException(404, "Return not found")
    return c


@router.get("/desk")
async def desk(user: User = Depends(identity)):
    async with Session() as db:
        query = select(Case).order_by(Case.created.desc())
        if user.role == "customer":
            query = query.where(Case.owner == user.id)
        rows = list(await db.scalars(query))
        orders = []
        if user.role == "customer":
            taken = {c.order_id for c in rows}
            for o in await db.scalars(
                select(Order)
                .where(Order.owner == user.id)
                .order_by(Order.delivered.desc())
            ):
                if o.id not in taken:
                    orders.append(
                        dict(**product(o.sku), id=o.id, delivered=o.delivered)
                    )
        return dict(
            user=user,
            demo=not OIDC,
            cases=[summary(c, user) for c in rows],
            orders=orders,
            reasons=REASONS,
            products=[product(i) for i in range(len(PRODUCTS))],
            policy=POLICY,
            limit=MAX_AUTO,
            clauses=CLAUSES,
            backend=("PostgreSQL" if PG else "SQLite"),
            language=bool(env("BIFROST_URL")),
        )


@router.post("/orders", status_code=201)
async def purchase(data: Purchase, user: User = customer):
    o = make_order(user, data.sku)
    async with Session.begin() as db:
        db.add(o)
    return {"order": o.id}


@router.post("/returns", status_code=202)
async def create(data: Claim, user: User = customer):
    if data.reason not in REASONS:
        raise HTTPException(422, "Choose a return reason")
    try:
        async with Session.begin() as db:
            order = await db.get(Order, data.order, with_for_update=True)
            if not order or order.owner != user.id:
                raise HTTPException(404, "Order not found")
            existing = await db.scalar(select(Case.id).where(Case.order_id == order.id))
            if existing:
                raise HTTPException(409, "This order already has a return")
            key, info = await asyncio.to_thread(clean_photo, data.photo)
            c = await submit(db, order, data.reason, data.note, data.unused, key, info)
    except IntegrityError:
        raise HTTPException(409, "This order already has a return")
    return {"id": c.id, "status": "queued"}


@router.get("/returns/{cid}/photo")
async def photo(cid: str, user: User = Depends(identity)):
    async with Session() as db:
        c = await visible(db, cid, user)
        if not c.photo:
            raise HTTPException(404, "No photo")
        return Response(
            await asyncio.to_thread(load_photo, c.photo),
            media_type="image/jpeg",
            headers={"Cache-Control": "private, no-store"},
        )


@router.get("/returns/{cid}/audit")
async def audit(cid: str, user: User = reviewer):
    async with Session() as db:
        await visible(db, cid, user)
        return await records(db, cid)


@router.post("/returns/{cid}/decision")
async def decide(cid: str, data: Review, request: Request, user: User = reviewer):
    if data.action in ("reverse", "retry") and user.role != "admin":
        raise HTTPException(403, "Admin only")
    try:
        async with Session.begin() as db:
            c = await visible(db, cid, user, True)
            allowed = {
                "reverse": "approved",
                "retry": "failed",
                "approved": "review",
                "denied": "review",
            }
            if c.revision != data.revision or c.status != allowed[data.action]:
                raise HTTPException(409, "Case changed. Refresh before trying again.")
            history = await records(db, cid)
            if not history["valid"] or c.facts != history["events"][0]["details"]:
                raise HTTPException(409, "Audit integrity check failed.")
            actor = "human:" + user.id
            if data.action == "reverse":
                c.status = "reversed"
                db.add(
                    Entry(
                        id=uid("TX"),
                        case_id=cid,
                        kind="reversal",
                        rupees=-c.facts["amount"],
                    )
                )
            elif data.action == "retry":
                c.status = "resolving" if c.answer else "queued"
                c.error = ""
            else:
                c.answer = {"status": data.action, "by": actor, "note": data.note}
                c.status = "resolving"
            await log(
                db,
                cid,
                actor,
                "reversed" if data.action == "reverse" else data.action + "_requested",
                {"note": data.note, "role": user.role, "revision": data.revision},
            )
    except (StaleDataError, IntegrityError):
        raise HTTPException(409, "Case changed. Refresh and try again.")
    if c.status == "reversed":
        await notify(c, request.app.state.redis)
    return {"status": c.status}


@router.get("/ledger")
async def ledger(user: User = admin):
    async with Session() as db:
        rows = await db.scalars(select(Entry).order_by(Entry.created.desc()))
        return [
            dict(
                id=e.id, case=e.case_id, kind=e.kind, rupees=e.rupees, created=e.created
            )
            for e in rows
        ]


@router.post("/ticket")
async def ticket(user: User = Depends(identity)):
    expiry = datetime.now(timezone.utc) + timedelta(seconds=30)
    return {
        "ticket": jwt.encode(
            {
                "sub": user.id,
                "role": user.role,
                "exp": expiry,
                "aud": "events",
                "jti": secrets.token_hex(16),
            },
            SECRET,
            algorithm="HS256",
        )
    }
