from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.auth import User
from app.db.models import Order, Session
from app.db.orders import make_order, submit


async def seed():
    async with Session.begin() as db:
        if await db.scalar(select(Order.id).limit(1)):
            return
        buyer = User("buyer", "customer", "Aarav Rao")
        for i, sku in enumerate([4, 0, 1, 5, 8, 3, 2, 7]):
            db.add(
                make_order(buyer, sku, [2, 3, 5, 14, 2, 8, 2, 3][i], f"OD-{87400 + i}")
            )
        samples = [
            (
                "Meera Iyer",
                0,
                2,
                "Damaged",
                "The right ear cup stopped working on the second day.",
                True,
            ),
            ("Arjun Reddy", 2, 4, "Changed my mind", "I no longer need it.", True),
            ("Diya Menon", 1, 19, "Size or fit", "The shoes are too small.", True),
            (
                "Kabir Das",
                3,
                2,
                "Wrong item",
                "I ordered green but received a different bag.",
                True,
            ),
            ("Nila Shah", 4, 3, "Size or fit", "Sleeves are too short.", True),
            ("Riya Sen", 8, 3, "Changed my mind", "", True),
            (
                "Dev Patel",
                7,
                6,
                "Missing parts",
                "The charger was missing from the package.",
                False,
            ),
            ("Ananya Roy", 6, 3, "Changed my mind", "I changed my mind.", True),
            ("Rahul Kumar", 5, 4, "Changed my mind", "", True),
        ]
        for i, (name, sku, age, reason, note, unused) in enumerate(samples):
            u = User("sample" + str(i), "customer", name)
            o = make_order(u, sku, age, f"OD-{87390 - i}")
            start = datetime.now(timezone.utc) - timedelta(minutes=6 + 17 * i)
            o.delivered = (start - timedelta(days=age)).isoformat(
                timespec="milliseconds"
            )
            db.add(o)
            await db.flush()
            await submit(
                db,
                o,
                reason,
                note,
                unused,
                cid=f"RG-{1048 - i}",
                created=start.isoformat(timespec="milliseconds"),
            )
