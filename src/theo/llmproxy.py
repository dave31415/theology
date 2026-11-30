"""A local pass-through for the agent's Anthropic API calls, with a response cache.

Each chat's Claude Code process is pointed here (ANTHROPIC_BASE_URL=http://127.0.0.1:PORT/llm/<sid>),
and every request is forwarded unchanged to the real API, unless theo.llmcache already holds the
response to that exact request, in which case it is replayed. THEO_LLM_LOG=<dir> writes each request
body to that directory (used to see which parts of a request vary between identical questions).
"""

from __future__ import annotations

import itertools
import json
import os
from pathlib import Path

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import Response, StreamingResponse

from theo import llmcache

# Where calls really go: THEO_UPSTREAM, else a gateway the user already set for Claude Code
# (ANTHROPIC_BASE_URL in theo's own environment; the agent's copy points back here), else the API.
UPSTREAM = (os.environ.get("THEO_UPSTREAM")
            or (os.environ.get("ANTHROPIC_BASE_URL") if "/llm/" not in os.environ.get("ANTHROPIC_BASE_URL", "") else None)
            or "https://api.anthropic.com").rstrip("/")
HOP = {"host", "content-length", "connection", "keep-alive", "transfer-encoding", "accept-encoding",
       "proxy-authorization", "te", "upgrade"}
RESP_DROP = {"content-length", "connection", "keep-alive", "transfer-encoding", "content-encoding"}

router = APIRouter()
# The paths in use: each chat's secret key (theo.agent.Session.key) and the summarizer's. Anything
# else is refused, so the pass-through can't be used from outside, even for cached responses.
keys: set[str] = set()


def register(key: str) -> str:
    keys.add(key)
    return key
_client: httpx.AsyncClient | None = None
_seq = itertools.count(1)


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(base_url=UPSTREAM, timeout=httpx.Timeout(600, connect=20))
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _log(sid: str, path: str, body: bytes) -> None:
    d = os.environ.get("THEO_LLM_LOG")
    if not d:
        return
    Path(d).mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(body)
    except ValueError:
        data = {"raw": body.decode("utf-8", "replace")}
    name = f"{next(_seq):04d}-{sid[:8]}-{path.replace('/', '_')}.json"
    (Path(d) / name).write_text(json.dumps(data, indent=1, ensure_ascii=False))


@router.api_route("/llm/{sid}/{path:path}", methods=["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH"],
                  include_in_schema=False)
async def forward(sid: str, path: str, request: Request):
    if sid not in keys:
        return Response(status_code=404)
    body = await request.body()
    if request.method == "POST":
        _log(sid, path, body)
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}
    k = llmcache.key(path, body, {h.lower(): v for h, v in request.headers.items()}) \
        if request.method == "POST" and llmcache.enabled() else None
    if k and sid not in llmcache.stats.bypass:
        cached = llmcache.get(k)
        if cached:
            llmcache.stats.record(sid, hit=True)
            ctype, payload = cached
            return Response(payload, status_code=200, headers={"content-type": ctype, "x-theo-cache": "hit"})
    if k:
        llmcache.stats.record(sid, hit=False)
    model = ""
    if k:
        try:
            model = json.loads(body).get("model", "")
        except ValueError:
            pass

    headers["accept-encoding"] = "identity"
    upstream = client().build_request(request.method, "/" + path, params=request.query_params,
                                      headers=headers, content=body)
    r = await client().send(upstream, stream=True)
    out_headers = {k_: v for k_, v in r.headers.items() if k_.lower() not in RESP_DROP}
    ctype = r.headers.get("content-type", "")

    def store(payload: bytes) -> None:
        if k and r.status_code == 200 and llmcache.complete(ctype, payload):
            llmcache.put(k, model, ctype, payload)

    if "text/event-stream" in ctype:
        async def stream():
            buf = bytearray()
            try:
                async for chunk in r.aiter_raw():
                    buf.extend(chunk)
                    yield chunk
                store(bytes(buf))           # only a stream that ran to the end
            finally:
                await r.aclose()

        return StreamingResponse(stream(), status_code=r.status_code, headers=out_headers)
    content = await r.aread()
    await r.aclose()
    store(content)
    return Response(content, status_code=r.status_code, headers=out_headers)
