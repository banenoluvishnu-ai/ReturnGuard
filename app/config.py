import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
env = os.getenv
DATA = Path(env("RG_DATA", "data")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
DB = env("DATABASE_URL", f"sqlite+aiosqlite:///{DATA / 'store.db'}")
PG = DB.startswith("postgresql")
REDIS = env("REDIS_URL", "")
OIDC = env("OIDC_ISSUER", "")
SECRET = env("RG_SECRET", "")
ORIGIN = env("WEB_ORIGIN", "http://localhost:3000")
if len(SECRET) < 32:
    raise RuntimeError(
        "Use python run.py or set a random RG_SECRET of at least 32 characters."
    )
POLICY = "IND-2026.1"
MAX_AUTO = 3000
REASONS = [
    "Size or fit",
    "Changed my mind",
    "Damaged",
    "Wrong item",
    "Missing parts",
    "Other",
]
PRODUCTS = [
    ("Studio One headphones", "Graphite", 6499, 7),
    ("Pace running shoes", "Ivory · UK 9", 2299, 14),
    ("Pulse sport watch", "Tangerine", 4499, 7),
    ("Trail daypack", "Forest · 22 L", 1799, 14),
    ("Everyday sweatshirt", "Lilac · M", 1199, 14),
    ("Wave mini speaker", "Navy", 2499, 7),
    ("Orbit sunglasses", "Amber", 899, 14),
    ("Frame mirrorless camera", "Silver · 24 MP", 32999, 7),
    ("Terra insulated bottle", "Clay · 750 ml", 749, 14),
]


def product(i):
    name, variant, price, days = PRODUCTS[i]
    return dict(sku=i, name=name, variant=variant, amount=price, window=days)
