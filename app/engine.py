import asyncio
import logging
from contextlib import asynccontextmanager

from langgraph.types import Command
from sqlalchemy import select

from app.agents.graph import build_graph, eligible
from app.config import DATA, DB, PG
from app.db.audit import log, records
from app.db.models import Case, Entry, Session, uid
from app.services import durations, notify, vault
from app.tools.policy import prepare_vectors

PENDING = ("queued", "resolving")
locks = [asyncio.Lock() for _ in range(64)]


@asynccontextmanager
async def runtime():
    await vault()
    await prepare_vectors()
    if PG:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

        manager = AsyncPostgresSaver.from_conn_string(
            DB.replace("postgresql+psycopg://", "postgresql://")
        )
    else:
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

        manager = AsyncSqliteSaver.from_conn_string(str(DATA / "graph.db"))
    async with manager as saver:
        await saver.setup()
        yield build_graph(saver)


async def advance(graph, case):
    cfg = {"configurable": {"thread_id": case.id}}
    saved = await graph.aget_state(cfg)
    if not saved.values:
        if case.answer:
            raise RuntimeError("Missing checkpoint")
        await graph.ainvoke({"facts": case.facts, "trace": []}, cfg)
    elif saved.values.get("facts") != case.facts:
        raise RuntimeError("Input mismatch")
    elif saved.next:
        paused = any(task.interrupts for task in saved.tasks)
        if not paused or case.answer:
            cmd = Command(resume=case.answer) if paused else None
            await graph.ainvoke(cmd, cfg)
    state = await graph.aget_state(cfg)
    result = state.values
    if state.next:
        if not any(t.interrupts for t in state.tasks) or case.answer:
            raise RuntimeError("Unexpected graph pause")
        return result, "review"
    choice = result["governance"]
    if case.answer:
        if choice != case.answer:
            raise PermissionError("Wrong reviewer")
    elif (
        choice["status"] != "approved"
        or not eligible(result)
        or not result["critic"]["auto"]
    ):
        raise PermissionError("Human authorization missing")
    return result, choice["status"]


async def process(graph, cid, redis=None):
    async with locks[hash(cid) % 64], Session() as db:
        async with db.begin():
            c = await db.scalar(select(Case).where(Case.id == cid).with_for_update())
            if not c or c.status not in PENDING:
                return
            try:
                history = await records(db, cid)
                if not history["valid"] or c.facts != history["events"][0]["details"]:
                    raise ValueError("Corrupt case")
                if c.answer and not any(
                    e["actor"] == c.answer["by"]
                    and e["action"] == c.answer["status"] + "_requested"
                    and e["details"]["note"] == c.answer["note"]
                    and e["details"]["role"] in {"reviewer", "admin"}
                    for e in history["events"]
                ):
                    raise ValueError("Unverified decision")
                result, status = await advance(graph, c)
            except Exception as exc:
                c.error = type(exc).__name__
                c.status = "failed"
                await log(db, cid, "worker", "failed", {"type": c.error})
            else:
                old = len(c.result.get("trace", []))
                c.status = status
                c.result = result
                c.error = ""
                for item in result["trace"][old:]:
                    durations.labels(item["agent"]).observe(item["ms"] / 1000)
                    await log(db, cid, "agent:" + item["agent"], item["action"], item)
                if status == "approved":
                    db.add(
                        Entry(
                            id=uid("TX"),
                            case_id=cid,
                            kind="refund",
                            rupees=c.facts["amount"],
                        )
                    )
                choice = result.get("governance", {})
                await log(
                    db,
                    cid,
                    choice.get("by", "agent:governance"),
                    status,
                    {
                        "note": choice.get("note", "Awaiting a person"),
                        "credit": c.facts["amount"] if status == "approved" else 0,
                    },
                )
        await notify(c, redis)


async def pending():
    async with Session() as db:
        return list(
            await db.scalars(
                select(Case.id)
                .where(Case.status.in_(PENDING))
                .order_by(Case.created)
                .limit(100)
            )
        )


async def dispatcher(graph, redis):
    while True:
        try:
            for cid in await pending():
                if redis:
                    await redis.enqueue_job("review_return", cid, _job_id="rg-" + cid)
                else:
                    await process(graph, cid)
        except Exception:
            logging.exception("Dispatcher will retry")
        await asyncio.sleep(2 if redis else 0.45)
