from unittest.mock import patch

import httpx
import pytest

from app.tools.language import ask
from app.tools.permissions import permit
from app.tools.policy import retrieve


@pytest.mark.asyncio
async def test_gateway_cost(monkeypatch):
    monkeypatch.setenv("BIFROST_URL", "http://gateway.test")
    monkeypatch.setenv("USD_PER_MILLION", '{"sample-model":[1.0,2.0]}')

    async def post(self, url, json, **kwargs):
        assert json["messages"][0]["role"] == "system"
        assert "customer" in json["messages"][1]["content"]
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "model": "sample-model",
                "usage": {"prompt_tokens": 100, "completion_tokens": 20},
                "choices": [{"message": {"content": '{"unclear":true}'}}],
            },
        )

    with patch.object(httpx.AsyncClient, "post", post):
        value, meta = await ask("intake", {"note": "customer text"})
    assert value and meta["cost_usd"] == 0.00014 and meta["prompt"] == "intake.1"


@pytest.mark.asyncio
async def test_missing_model(monkeypatch):
    monkeypatch.setenv("BIFROST_URL", "http://gateway.test")
    with patch.object(
        httpx.AsyncClient, "post", side_effect=httpx.TimeoutException("timeout")
    ):
        value, meta = await ask("intake", {})
    assert value is None and meta["failure"] and meta["cost_usd"] is None


@pytest.mark.asyncio
async def test_opa_default_deny(monkeypatch):
    monkeypatch.setenv("OPA_URL", "http://policy.test")

    async def post(self, url, json):
        assert json["input"]["agent"] == "behavior"
        return httpx.Response(200, request=httpx.Request("POST", url), json={})

    with patch.object(httpx.AsyncClient, "post", post), pytest.raises(PermissionError):
        await permit("behavior", "score")


@pytest.mark.asyncio
async def test_vector_result_cannot_replace_mandatory_policy(monkeypatch):
    monkeypatch.setenv("QDRANT_URL", "http://policy.test")

    async def post(self, url, json):
        assert len(json["query"]) > 1
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "result": {"points": [{"payload": {"clause": "P05"}, "score": 0.95}]}
            },
        )

    with patch.object(httpx.AsyncClient, "post", post):
        result = await retrieve(
            dict(
                reason="Other",
                note="Size too large",
                amount=6800,
                age=52,
                window=7,
                unused=False,
            )
        )
    assert {"P02", "P03", "P05", "P06"} == set(result["citations"]) and len(
        result["flags"]
    ) == 4
