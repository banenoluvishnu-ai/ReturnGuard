from functools import lru_cache

import httpx
from sklearn.feature_extraction.text import TfidfVectorizer

from app.config import MAX_AUTO, POLICY, env

CLAUSES = {
    "P01": "Standard items can be returned through day 14 after delivery. Later requests need an exception.",
    "P02": "Electronics can be returned through day 7 after delivery. Later requests need an exception.",
    "P03": f"Amounts of INR {MAX_AUTO} or more must be reviewed by a person.",
    "P04": "Damaged, wrong item and missing parts claims need a clear product photo.",
    "P05": "Size or fit and changed my mind returns are eligible if unused and in the original packaging.",
    "P06": "Other or ambiguous reasons and unusual patterns require a reviewer. Only people can deny.",
}


@lru_cache
def index():
    tf = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
    return tf, tf.fit_transform(CLAUSES.values()).toarray()


async def prepare_vectors():
    if not env("QDRANT_URL"):
        return
    _, vectors = index()
    async with httpx.AsyncClient(base_url=env("QDRANT_URL"), timeout=8) as client:
        path = "/collections/rg_ind_2026_1"
        if (await client.get(path)).status_code == 404:
            r = await client.put(
                path, json={"vectors": {"size": vectors.shape[1], "distance": "Cosine"}}
            )
            if r.status_code != 409:
                r.raise_for_status()
        points = [
            dict(id=i, vector=v.tolist(), payload={"clause": key, "version": POLICY})
            for i, (key, v) in enumerate(zip(CLAUSES, vectors))
        ]
        (
            await client.put(path + "/points?wait=true", json={"points": points})
        ).raise_for_status()


async def retrieve(f):
    tf, vectors = index()
    vec = tf.transform([f["reason"] + " " + f["note"]]).toarray()[0]
    if env("QDRANT_URL"):
        async with httpx.AsyncClient(timeout=6) as client:
            r = await client.post(
                env("QDRANT_URL") + "/collections/rg_ind_2026_1/points/query",
                json={"query": vec.tolist(), "limit": 2, "with_payload": True},
            )
            hits = [
                x["payload"]["clause"]
                for x in r.raise_for_status().json()["result"]["points"]
                if x["score"] > 0
            ]
    else:
        scores = vectors @ vec
        hits = [list(CLAUSES)[i] for i in (-scores).argsort()[:2] if scores[i] > 0]
    ids = ["P02" if f["window"] == 7 else "P01", "P03"]
    ids.append(
        "P05"
        if f["reason"] in ("Size or fit", "Changed my mind")
        else "P06"
        if f["reason"] == "Other"
        else "P04"
    )
    flags = []
    if f["amount"] >= MAX_AUTO:
        flags.append("High-value order")
    if f["age"] > f["window"]:
        flags.append("Outside return window")
    if not f["unused"]:
        flags.append("Item condition needs review")
    if f["reason"] == "Other":
        flags.append("Unclear reason")
    return dict(
        version=POLICY,
        citations={i: CLAUSES[i] for i in dict.fromkeys(ids + hits)},
        retrieved=hits,
        flags=flags,
    )
