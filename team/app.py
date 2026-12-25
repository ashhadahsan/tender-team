"""The web server. It starts runs, streams what the agents do line by line, and takes the person's answer.

Every step is saved in runs.db. Close the browser or restart the server, open the run again, and it goes on.
It is made for one person on one computer: there is no login, so do not put it on the internet.
"""

import asyncio
import json
import logging
import os
import pathlib
import re
import secrets
import time
from collections import defaultdict
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command
from pydantic import BaseModel

from team import agents, ted

ROOT = pathlib.Path(__file__).parent.parent
SHOWN = ("notice", "requirements", "findings", "decision", "page", "approved")
log = logging.getLogger("uvicorn.error")
locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with AsyncSqliteSaver.from_conn_string(os.getenv("RUNS_DB", str(ROOT / "runs.db"))) as saver:
        await saver.setup()
        app.state.saver, app.state.graph = saver, agents.build(saver)
        yield


app = FastAPI(title="Tender team", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])  # your documents stay on this computer


@app.middleware("http")
async def only_own_page(request: Request, call_next: Callable) -> Any:
    """Another website open in the same browser must not start runs that cost money."""
    if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return JSONResponse({"detail": "Only the tender team's own page may do this"}, 403)
    return await call_next(request)


class Start(BaseModel):
    tender: str


class Wish(BaseModel):
    wish: str = ""
    country: str = "DEU"


class Answer(BaseModel):
    approve: bool = False
    notes: dict[str, str] = {}
    verdicts: dict[str, agents.Verdict] = {}


def ready() -> bool:
    return any(os.getenv(k) for k in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY"))


def lines(work: Callable[[Callable[[dict], None]], Any]) -> StreamingResponse:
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


def config(run_id: str) -> dict:
    return {"configurable": {"thread_id": run_id}, "max_concurrency": 8}


@app.get("/api/status")
async def status() -> dict:
    run = agents.Run()
    return {"ready": ready(), "worker": run.worker, "critic": run.critic, "limit": run.limit, "files": list(run.company.files)}


@app.get("/api/runs")
async def runs() -> list[dict]:
    query = "SELECT thread_id FROM checkpoints WHERE checkpoint_ns = '' GROUP BY thread_id ORDER BY MAX(checkpoint_id) DESC LIMIT 20"
    async with app.state.saver.conn.execute(query) as cursor:
        ids = [row[0] async for row in cursor]
    out = []
    for run_id in ids:
        values = (await app.state.graph.aget_state(config(run_id))).values
        if notice := values.get("notice"):
            out.append({"id": run_id, "title": notice["title"], "buyer": notice["buyer"], "approved": bool(values.get("approved")),
                        "answer": values.get("decision", {}).get("answer")})
    return out


@app.post("/api/runs")
async def start(body: Start) -> dict:
    found = re.search(ted.NUMBER, body.tender)
    if not found:
        raise HTTPException(422, "A tender number looks like 893285-2026. You can also paste the link from ted.europa.eu.")
    return {"id": f"{found.group()}-{secrets.token_hex(4)}"}


@app.post("/api/runs/{run_id}/stream")
async def stream(run_id: str, answer: Answer | None = None) -> StreamingResponse:
    """Starts the run, continues it after a stop, or hands over the person's answer. A finished run only shows its state."""
    if not re.fullmatch(ted.NUMBER.pattern + "-[0-9a-f]{8}", run_id):
        raise HTTPException(404, "There is no such run")
    for _ in range(20):  # After a page reload the old connection needs a moment to end.
        if not locks[run_id].locked():
            break
        await asyncio.sleep(0.1)
    else:
        raise HTTPException(409, "This run is already open in another window")
    graph = app.state.graph

    async def work(emit: Callable[[dict], None]) -> None:
        async with locks[run_id]:
            before = await graph.aget_state(config(run_id))
            run = agents.Run(spent=before.values.get("spent", 0.0))
            emit({"type": "company", "files": run.company.files, "worker": run.worker, "critic": run.critic})
            if before.values:
                emit({"type": "state", "state": {k: before.values[k] for k in SHOWN if k in before.values}})
                emit({"type": "cost", "agent": "before", "usd": run.spent})
            waiting = bool(before.interrupts)
            if waiting and answer is None or before.values.get("approved"):
                emit({"type": "end", "waiting": waiting})
                return
            if not ready() and not (answer and answer.approve):
                raise ValueError("There is no key for an AI model yet. Put one into the file .env, the README shows how.")
            first: Any = {"number": run_id.rsplit("-", 1)[0]}
            if waiting:
                first = Command(resume=answer.model_dump())
            elif before.values:
                first = None  # goes on where it stopped
            async for part in graph.astream(first, config(run_id), context=run, stream_mode=["custom", "updates"], version="v2"):
                if part["type"] == "custom":
                    emit(part["data"])
                    continue
                for step in part["data"].values():
                    if isinstance(step, dict) and (state := {k: step[k] for k in SHOWN if k in step}):
                        emit({"type": "state", "state": state})
            emit({"type": "end", "waiting": bool((await graph.aget_state(config(run_id))).interrupts)})

    return lines(work)


@app.post("/api/scout")
async def scout(body: Wish) -> StreamingResponse:
    async def work(emit: Callable[[dict], None]) -> None:
        if not ready():
            raise ValueError("There is no key for an AI model yet. Put one into the file .env, the README shows how.")
        emit({"type": "picks", "picks": await agents.scout(agents.Run(), body.wish[:500], emit, body.country)})

    return lines(work)


if (ROOT / "web" / "dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True))
