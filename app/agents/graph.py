import asyncio
import re
from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.config import MAX_AUTO, POLICY, REASONS, env
from app.tools.condition import normalize_claim
from app.tools.evidence import inspect_image
from app.tools.language import ask, similarity
from app.tools.permissions import permit
from app.tools.policy import retrieve
from app.tools.risk import MODEL, assess


class ReturnState(TypedDict, total=False):
    facts: dict
    quality: dict
    planner: dict
    intake: dict
    policy: dict
    image: dict
    behavior: dict
    decision: dict
    critic: dict
    explanation: dict
    governance: dict
    trace: list


async def quality(s):
    f = s["facts"]
    valid = (
        f["amount"] > 0
        and f["age"] >= 0
        and f["reason"] in REASONS
        and f["window"] in (7, 14)
    )
    return {"flags": [] if valid else ["Order data inconsistent"]}


async def planner(s):
    f = s["facts"]
    return {
        "checks": ["policy", "behavior"]
        + (["photo match"] if f["photo"] else ["evidence requirement"]),
        "priority": "high" if f["amount"] >= MAX_AUTO else "standard",
        "inspect": bool(f["photo"]),
    }


async def intake(s):
    f = s["facts"]
    note = await normalize_claim(f["note"])
    label, confidence = similarity(note)
    flags = []
    if note and (
        len(note) < 5
        or confidence < 0.10
        or label != f["reason"]
        or re.search(
            r"ignore|refund now|bypass|approve|instructions|override|\bused\b|\bworn\b|not sure",
            note,
            re.I,
        )
    ):
        flags.append("Review customer statement")
    if f["reason"] in REASONS[:2] and re.search(
        r"broken|damag|wrong item|missing|cracked|defect|faulty|torn|scratch",
        note,
        re.I,
    ):
        flags.append("Possible conflicting damage or fulfilment claim")
    unclear, usage = await ask("intake", {"selected": f["reason"], "note": note})
    if unclear or usage.get("failure"):
        flags.append("Language check inconclusive")
    return dict(
        flags=flags,
        match=label if confidence else None,
        similarity=confidence,
        unclear=unclear,
        usage=usage,
    )


async def policy(s):
    return await retrieve(s["facts"])


async def image(s):
    if s["planner"]["inspect"] and env("CLIP_PATH") and env("DETECTOR_PATH"):
        await permit("image", "clip")
        await permit("image", "detector")
    return await asyncio.to_thread(inspect_image, s["facts"])


async def behavior(s):
    return await asyncio.to_thread(assess, s["facts"])


async def decision(s):
    flags = [
        reason
        for k in ("quality", "intake", "policy", "image", "behavior")
        for reason in s[k]["flags"]
    ]
    return {"flags": flags, "recommendation": "Review" if flags else "Approve"}


def eligible(s):
    f = s["facts"]
    return (
        0 < f["amount"] < MAX_AUTO
        and 0 <= f["age"] <= f["window"]
        and f["unused"]
        and f["recent"] < 3
        and not f["reused"]
        and s["behavior"]["score"] < 55
        and f["reason"] in REASONS[:-1]
        and (f["reason"] in REASONS[:2] or bool(f["photo"]))
        and f["policy_version"] == s["policy"]["version"] == POLICY
        and bool(s["policy"]["citations"])
        and all(
            not s[k]["flags"]
            for k in ("quality", "intake", "policy", "image", "behavior", "decision")
        )
    )


async def critic(s):
    ok = eligible(s) and s["decision"]["recommendation"] == "Approve"
    return {
        "auto": ok,
        "check": "All controls passed" if ok else "Human approval required",
    }


async def explanation(s):
    reasons = s["decision"]["flags"]
    summary = ". ".join(reasons) or s["critic"]["check"]
    note, usage = await ask(
        "explanation",
        dict(
            check=s["critic"]["check"],
            flags=reasons,
            clauses=list(s["policy"]["citations"]),
        ),
    )
    if usage.get("failure"):
        summary += ". Explanation unavailable"
    return dict(summary=summary, advisory=note[:500] if note else "", usage=usage)


async def governance(s):
    if (
        eligible(s)
        and s["critic"]["auto"]
        and not s["explanation"]["usage"].get("failure")
    ):
        return {
            "status": "approved",
            "by": "agent:governance",
            "note": "Eligible under the return policy.",
        }
    answer = interrupt(
        {
            "case": s["facts"]["id"],
            "reason": s["explanation"]["summary"],
            "actions": ["approved", "denied"],
        }
    )
    await permit("governance", "resume")
    if (
        answer["status"] not in {"approved", "denied"}
        or not answer["by"].startswith("human:")
        or not answer["note"].strip()
    ):
        raise ValueError("Missing human authorization")
    return answer


NODES = [
    (quality, "validate", "validation-v1"),
    (planner, "plan", "planner-v1"),
    (intake, "normalize", "tfidf-intent-v1"),
    (policy, "retrieve", "tfidf-policy-v1"),
    (image, "inspect", "evidence-v1"),
    (behavior, "score", MODEL),
    (decision, "recommend", "rules-v1"),
    (critic, "check", "critic-v1"),
    (explanation, "explain", "template-v1"),
    (governance, "route", "gate-v1"),
]


def instrument(fn, action, model):
    agent = fn.__name__

    async def run(state: ReturnState):
        start = perf_counter()
        await permit(agent, action)
        output = await fn(state)
        usage = output.get("usage") or {}
        model_id = (
            env("CLIP_PATH") + " + " + env("DETECTOR_PATH")
            if agent == "image" and "clip" in output
            else model
        )
        event = dict(
            agent=agent,
            action=action,
            model=model_id,
            policy=POLICY,
            inputs=["facts"] + [k for k in state if k not in ("trace", "facts")],
            ms=round((perf_counter() - start) * 1000, 2),
            output=output,
            usage=usage
            or dict(input_tokens=0, output_tokens=0, cost_usd=0, prompt=None),
        )
        return {agent: output, "trace": state.get("trace", []) + [event]}

    return run


def build_graph(checkpointer):
    graph = StateGraph(ReturnState)
    previous = START
    for fn, action, model in NODES:
        name = "agent_" + fn.__name__
        graph.add_node(name, instrument(fn, action, model))
        graph.add_edge(previous, name)
        previous = name
    graph.add_edge(previous, END)
    return graph.compile(checkpointer=checkpointer)
