"""The web server: the page, the stream of what the agents do, and the MCP server for Claude Code, all on one desk.

Every step is saved in runs.db. Close the browser or restart the server, open the check again, and it goes on.
It is made for one person on one computer: there is no login, so do not put it on the internet.
"""

import asyncio
import json
import logging
import os
import re
import secrets
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.routing import Route

from team import agents, company, mcp_server, ted
from team.desk import NO_KEY, Answer, Desk, Emit, Result, ready

BIGGEST = 20_000_000  # bytes per file
log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with Desk.open(os.getenv("RUNS_DB", str(company.ROOT / "runs.db"))) as desk:
        server = mcp_server.build(desk)
        app.state.desk, app.state.mcp = desk, server.streamable_http_app(stateless_http=True)
        async with server.session_manager.run():
            yield


app = FastAPI(title="Tender team", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])  # your documents stay on this computer


@app.middleware("http")
async def only_own_page(request: Request, call_next: Callable) -> Any:
    """Another website open in the same browser must not start runs that cost money."""
    if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return JSONResponse({"detail": "Only the tender team's own page may do this"}, 403)
    return await call_next(request)


@app.exception_handler(ValueError)
async def explain(_: Request, e: ValueError) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 422)


class Start(BaseModel):
    tender: str


class Wish(BaseModel):
    wish: str = ""
    country: str = "DEU"


class After(BaseModel):
    result: Result


class Typed(BaseModel):
    name: str
    text: str


def lines(work: Callable[[Emit], Any]) -> StreamingResponse:
    """Runs the work and sends each event as one line of JSON, with the seconds since the start."""

    async def send() -> AsyncIterator[str]:
        queue: asyncio.Queue[dict | None] = asyncio.Queue()
        start = time.monotonic()

        async def run() -> None:
            try:
                await work(queue.put_nowait)
            except (agents.TooExpensive, ValueError) as e:
                queue.put_nowait({"type": "error", "text": str(e)})
            except Exception as e:  # The page must hear about every failure. The details go to the server's log.
                log.exception("A run failed")
                queue.put_nowait({"type": "error", "text": f"It stopped because of a problem ({type(e).__name__}). "
                                                           "Finished steps are saved, so you can continue."})
            finally:
                queue.put_nowait(None)

        task = asyncio.create_task(run())
        try:
            while (event := await queue.get()) is not None:
                yield json.dumps({"t": round(time.monotonic() - start, 2), **event}, ensure_ascii=False) + "\n"
        finally:
            task.cancel()

    return StreamingResponse(send(), media_type="application/x-ndjson")


async def free(run_id: str) -> Desk:
    if not re.fullmatch(ted.NUMBER.pattern + "-[0-9a-f]{8}", run_id):
        raise HTTPException(404, "There is no such run")
    desk: Desk = app.state.desk
    for _ in range(20):  # After a page reload the old connection needs a moment to end.
        if not desk.locks[run_id].locked():
            return desk
        await asyncio.sleep(0.1)
    raise HTTPException(409, "The agents already work on this, in another window or for Claude Code. Open it again in a minute.")


@app.get("/api/status")
async def status() -> dict:
    run = agents.Run()
    return {"ready": ready(), "worker": run.worker, "critic": run.critic, "limit": run.limit, "files": len(run.company.files),
            "own": run.company.own}


@app.get("/api/record")
async def record() -> dict:
    return await app.state.desk.record()


@app.post("/api/runs")
async def start(body: Start) -> dict:
    return {"id": new_id(body.tender)}


def new_id(tender: str) -> str:
    if not (found := re.search(ted.NUMBER, tender)):
        raise ValueError("A tender number looks like 893285-2026. You can also paste the link from ted.europa.eu.")
    return f"{found.group()}-{secrets.token_hex(4)}"


@app.post("/api/runs/{run_id}/stream")
async def stream(run_id: str, answer: Answer | None = None) -> StreamingResponse:
    desk = await free(run_id)
    return lines(lambda emit: desk.go(run_id, answer, emit))


@app.post("/api/runs/{run_id}/draft/{req}")
async def draft(run_id: str, req: str) -> StreamingResponse:
    desk = await free(run_id)
    return lines(lambda emit: desk.draft(run_id, req, emit))


@app.post("/api/runs/{run_id}/result")
async def result(run_id: str, body: After) -> dict:
    await (await free(run_id)).result(run_id, body.result)
    return {"result": body.result}


@app.get("/api/company")
async def company_files() -> dict:
    c = company.Company()
    return {"own": c.own, "files": c.files, "by": await app.state.desk.origins()}


@app.post("/api/company")
async def write_file(body: Typed) -> dict:
    return await app.state.desk.add_file(company.typed(body.name), body.text.encode())


@app.put("/api/company/{name}")
async def add_file(name: str, request: Request) -> dict:
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > BIGGEST:
            raise HTTPException(413, f"{name} is bigger than 20 MB.")
    return await app.state.desk.add_file(name, bytes(data))


@app.delete("/api/company/{name}")
async def remove_file(name: str) -> dict:
    company.remove(name)
    return await company_files()


@app.post("/api/scout")
async def scout(body: Wish) -> StreamingResponse:
    async def work(emit: Emit) -> None:
        if not ready():
            raise ValueError(NO_KEY)
        emit({"type": "picks", "picks": await agents.scout(agents.Run(), body.wish[:500], emit, body.country)})

    return lines(work)


class ToMcp:
    """Claude Code talks to /mcp. The MCP app is made new on every start, so the request is only handed over here."""

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        await app.state.mcp(scope, receive, send)


app.router.routes.append(Route("/mcp", endpoint=ToMcp()))
if (company.ROOT / "web" / "dist").exists():
    app.mount("/", StaticFiles(directory=company.ROOT / "web" / "dist", html=True))
