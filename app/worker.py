from arq.connections import RedisSettings
from prometheus_client import start_http_server

from app.config import REDIS
from app.db.models import engine, init_db
from app.engine import process, runtime


async def startup(ctx):
    await init_db()
    ctx["manager"] = runtime()
    ctx["graph"] = await ctx["manager"].__aenter__()
    start_http_server(9101)


async def shutdown(ctx):
    await ctx["manager"].__aexit__(None, None, None)
    await engine.dispose()


async def review_return(ctx, cid):
    await process(ctx["graph"], cid, ctx["redis"])


class WorkerSettings:
    functions = [review_return]
    redis_settings = RedisSettings.from_dsn(REDIS)
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 4
    keep_result = 0
    job_timeout = 240
