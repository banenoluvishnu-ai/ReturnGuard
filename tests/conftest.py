import os
import secrets
import tempfile

tmp = tempfile.TemporaryDirectory()
for key in (
    "REDIS_URL",
    "OIDC_ISSUER",
    "OPA_URL",
    "BIFROST_URL",
    "S3_ENDPOINT",
    "VAULT_ADDR",
    "CONTEXTFORGE_URL",
    "LANGFUSE_URL",
    "MAIL_HOST",
    "QDRANT_URL",
    "CLIP_PATH",
    "DETECTOR_PATH",
):
    os.environ[key] = ""
os.environ.update(
    RG_SECRET=secrets.token_hex(32),
    RG_DATA=tmp.name,
    SEED_DEMO="0",
    WEB_ORIGIN="http://localhost:3000",
)
os.environ["DATABASE_URL"] = (
    "sqlite+aiosqlite:///" + tmp.name.replace("\\", "/") + "/test.db"
)
