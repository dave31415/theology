"""A local pass-through for the agent's Anthropic API calls.

Each chat's Claude Code process is pointed here (ANTHROPIC_BASE_URL=http://127.0.0.1:PORT/llm/<sid>),
and every request is forwarded unchanged to the real API. THEO_LLM_LOG=<dir> writes each request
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

UPSTREAM = os.environ.get("THEO_UPSTREAM", "https://api.anthropic.com")
HOP = {"host", "content-length", "connection", "keep-alive", "transfer-encoding", "accept-encoding",
       "proxy-authorization", "te", "upgrade"}
RESP_DROP = {"content-length", "connection", "keep-alive", "transfer-encoding", "content-encoding"}

router = APIRouter()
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
    body = await request.body()
    if request.method == "POST":
        _log(sid, path, body)
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}
    headers["accept-encoding"] = "identity"
    upstream = client().build_request(request.method, "/" + path, params=request.query_params,
                                      headers=headers, content=body)
    r = await client().send(upstream, stream=True)
    out_headers = {k: v for k, v in r.headers.items() if k.lower() not in RESP_DROP}

    async def stream():
        try:
            async for chunk in r.aiter_raw():
                yield chunk
        finally:
            await r.aclose()

    if "text/event-stream" in r.headers.get("content-type", ""):
        return StreamingResponse(stream(), status_code=r.status_code, headers=out_headers)
    content = await r.aread()
    await r.aclose()
    return Response(content, status_code=r.status_code, headers=out_headers)
