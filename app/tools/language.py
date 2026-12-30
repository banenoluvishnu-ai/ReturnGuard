import json
from functools import lru_cache
from pathlib import Path

import httpx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import env
from app.tools.permissions import permit

PROMPTS = json.loads(
    (Path(__file__).parents[1] / "agents" / "prompts.json").read_text()
)
EXAMPLES = {
    "Size or fit": "too small too large size fit tight loose short sleeves wrong size",
    "Changed my mind": "no longer need it changed my mind do not like colour ordered by mistake unwanted",
    "Damaged": "broken cracked damaged scratched dented does not work torn shattered faulty defective",
    "Wrong item": "wrong product different model sent incorrect received another colour",
    "Missing parts": "missing parts no charger cable not included accessories",
}


@lru_cache
def text_index():
    tf = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
    return tf, tf.fit_transform(EXAMPLES.values())


def similarity(note):
    vectorizer, docs = text_index()
    scores = cosine_similarity(vectorizer.transform([note]), docs)[0]
    return list(EXAMPLES)[scores.argmax()], round(float(scores.max()), 3)


async def ask(agent, payload):
    url = env("BIFROST_URL")
    if not url:
        return None, {}
    await permit(agent, "classify" if agent == "intake" else "summarize")
    version, prompt = PROMPTS[agent]["version"], PROMPTS[agent]["text"]
    msgs = [
        dict(role="system", content=prompt),
        dict(role="user", content=json.dumps(payload, ensure_ascii=False)),
    ]
    model = env("LLM_MODEL", "groq/openai/gpt-oss-20b")
    meta = dict(
        prompt=version,
        messages=msgs,
        model=model,
        input_tokens=None,
        output_tokens=None,
        cost_usd=None,
    )
    try:
        headers = (
            {"Authorization": "Bearer " + env("BIFROST_KEY")}
            if env("BIFROST_KEY")
            else {}
        )
        data = dict(
            model=model,
            messages=msgs,
            temperature=0,
            max_tokens=400,
            response_format={"type": "json_object"},
        )
        if env("LLM_FALLBACK"):
            data["fallbacks"] = [env("LLM_FALLBACK")]
        async with httpx.AsyncClient(timeout=18) as client:
            res = (
                (
                    await client.post(
                        url.rstrip("/") + "/v1/chat/completions",
                        json=data,
                        headers=headers,
                    )
                )
                .raise_for_status()
                .json()
            )
        usage = res.get("usage") or {}
        meta.update(
            model=res.get("model", model),
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )
        rates = json.loads(env("USD_PER_MILLION") or "{}").get(meta["model"])
        if rates and None not in (meta["input_tokens"], meta["output_tokens"]):
            meta["cost_usd"] = round(
                (rates[0] * meta["input_tokens"] + rates[1] * meta["output_tokens"])
                / 1e6,
                9,
            )
        result = json.loads(res["choices"][0]["message"]["content"])
        key, kind = ("unclear", bool) if agent == "intake" else ("summary", str)
        if type(result[key]) is not kind:
            raise ValueError()
        return result[key], meta
    except Exception as exc:
        return None, dict(**meta, failure=type(exc).__name__)
