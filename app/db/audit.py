import json
from hashlib import sha256

from sqlalchemy import select

from .models import Audit, now


def fingerprint(row):
    return sha256(
        json.dumps(
            row, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()


async def log(db, cid, actor, action, details):
    last = await db.scalar(
        select(Audit).where(Audit.case_id == cid).order_by(Audit.seq.desc()).limit(1)
    )
    raw = dict(
        case_id=cid,
        seq=1 if not last else last.seq + 1,
        created=now(),
        actor=actor,
        action=action,
        details=details,
        previous=last.digest if last else "0" * 64,
    )
    db.add(Audit(**raw, digest=fingerprint(raw)))
    await db.flush()


async def records(db, cid):
    events = []
    prev = "0" * 64
    valid = True
    for row in await db.scalars(
        select(Audit).where(Audit.case_id == cid).order_by(Audit.seq)
    ):
        raw = {
            k: getattr(row, k)
            for k in (
                "case_id",
                "seq",
                "created",
                "actor",
                "action",
                "details",
                "previous",
            )
        }
        valid &= (
            row.seq == len(events) + 1
            and row.previous == prev
            and fingerprint(raw) == row.digest
        )
        events.append(dict(**raw, digest=row.digest))
        prev = row.digest
    return dict(valid=bool(events) and valid, events=events)
