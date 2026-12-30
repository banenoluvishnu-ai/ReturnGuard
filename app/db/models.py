from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, ForeignKey, UniqueConstraint, event, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped
from sqlalchemy.orm import mapped_column as col

from app.config import DB, PG

engine = create_async_engine(DB, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)
if not PG:

    @event.listens_for(engine.sync_engine, "connect")
    def sqlite_setup(connection, _):
        connection.execute("PRAGMA busy_timeout=15000")
        connection.execute("PRAGMA foreign_keys=ON")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def uid(prefix):
    return prefix + "-" + uuid4().hex[:12].upper()


class Base(DeclarativeBase):
    pass


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = col(primary_key=True)
    owner: Mapped[str] = col(index=True)
    name: Mapped[str]
    sku: Mapped[int]
    amount: Mapped[int]
    delivered: Mapped[str]


class Case(Base):
    __tablename__ = "returns"
    id: Mapped[str] = col(primary_key=True)
    order_id: Mapped[str] = col(ForeignKey("orders.id"), unique=True)
    owner: Mapped[str] = col(index=True)
    created: Mapped[str] = col(default=now)
    status: Mapped[str] = col(index=True, default="queued")
    facts: Mapped[dict] = col(JSON)
    result: Mapped[dict] = col(JSON, default=dict)
    answer: Mapped[dict] = col(JSON, default=dict)
    photo: Mapped[str] = col(default="", index=True)
    error: Mapped[str] = col(default="")
    revision: Mapped[int] = col(default=1)
    __mapper_args__ = {"version_id_col": revision}


class Entry(Base):
    __tablename__ = "ledger"
    __table_args__ = (UniqueConstraint("case_id", "kind"),)
    id: Mapped[str] = col(primary_key=True)
    case_id: Mapped[str] = col(ForeignKey("returns.id"))
    kind: Mapped[str]
    rupees: Mapped[int]
    created: Mapped[str] = col(default=now)


class Audit(Base):
    __tablename__ = "audit"
    __table_args__ = (UniqueConstraint("case_id", "seq"),)
    id: Mapped[int] = col(primary_key=True)
    case_id: Mapped[str] = col(ForeignKey("returns.id"))
    seq: Mapped[int]
    created: Mapped[str]
    actor: Mapped[str]
    action: Mapped[str]
    details: Mapped[dict] = col(JSON)
    previous: Mapped[str]
    digest: Mapped[str]


async def init_db():
    async with engine.begin() as conn:
        if PG:
            await conn.execute(text("SELECT pg_advisory_xact_lock(81441)"))
        await conn.run_sync(Base.metadata.create_all)
        if PG:
            await conn.execute(
                text(
                    """CREATE OR REPLACE FUNCTION reject_change() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'append only'; END; $$"""
                )
            )
        for table in ["audit", "ledger"]:
            if PG:
                await conn.execute(
                    text(
                        f"CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} FOR EACH STATEMENT EXECUTE FUNCTION reject_change()"
                    )
                )
            else:
                for op in ["UPDATE", "DELETE"]:
                    await conn.execute(
                        text(
                            f"CREATE TRIGGER IF NOT EXISTS stop_{op}_{table} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT, 'append only'); END"
                        )
                    )
