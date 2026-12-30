import httpx

from app.config import env

RIGHTS = {
    "quality": {"validate"},
    "planner": {"plan"},
    "intake": {"normalize", "classify"},
    "policy": {"retrieve"},
    "image": {"inspect", "clip", "detector"},
    "behavior": {"score"},
    "decision": {"recommend"},
    "critic": {"check"},
    "explanation": {"explain", "summarize"},
    "governance": {"route", "resume"},
}


async def permit(agent, action):
    if action not in RIGHTS.get(agent, set()):
        raise PermissionError("Capability not assigned")
    if url := env("OPA_URL"):
        async with httpx.AsyncClient(timeout=4) as client:
            r = await client.post(
                url + "/v1/data/returnguard/allow",
                json={"input": {"agent": agent, "action": action}},
            )
            if r.raise_for_status().json().get("result") is not True:
                raise PermissionError("Policy refused capability")
