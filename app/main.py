import asyncio
from contextlib import AsyncExitStack, asynccontextmanager

import jwt
from fastapi import FastAPI, Response, WebSocket, WebSocketDisconnect
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.auth import User
from app.config import ORIGIN, REDIS, SECRET, env
from app.db.models import engine, init_db
from app.db.seed import seed
from app.engine import dispatcher, runtime
from app.routes.api import router
from app.services import clients, listen, vault


@asynccontextmanager
async def lifespan(app):
    async with AsyncExitStack() as stack:
        await init_db()
        if env("SEED_DEMO", "1") == "1":
            await seed()
        redis = graph = None
        tasks = []
        if REDIS:
            from arq.connections import RedisSettings, create_pool

            await vault()
            redis = await create_pool(RedisSettings.from_dsn(REDIS))
            tasks.append(asyncio.create_task(listen(redis)))
        else:
            graph = await stack.enter_async_context(runtime())
        app.state.redis = redis
        tasks.append(asyncio.create_task(dispatcher(graph, redis)))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if redis:
                await redis.aclose()
            await engine.dispose()


app = FastAPI(title="ReturnGuard", version="1.0.0", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.websocket("/ws/returns")
async def updates(ws: WebSocket):
    if ws.headers.get("origin") != ORIGIN:
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        raw = await asyncio.wait_for(ws.receive_text(), timeout=6)
        d = jwt.decode(
            raw,
            SECRET,
            algorithms=["HS256"],
            audience="events",
            options={"require": ["sub", "exp"]},
        )
        clients[ws] = User(d["sub"], d["role"], "")
        await ws.send_json({"connected": True})
        async with asyncio.timeout(300):
            while True:
                await ws.receive_text()
    except (WebSocketDisconnect, jwt.PyJWTError, TimeoutError, KeyError):
        pass
    finally:
        clients.pop(ws, None)
        try:
            await ws.close()
        except RuntimeError:
            pass
