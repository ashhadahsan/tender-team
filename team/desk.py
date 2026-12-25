"""The desk: every check, what came out of it, and the numbers. The web page and Claude Code work on the same desk.

The checks themselves are saved by LangGraph after each step. The log next to them only grows: who did what and when.
"""

import asyncio
import datetime
import json
import os
import pathlib
from collections import Counter, defaultdict
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any, Literal

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command
from pydantic import BaseModel

from team import agents, company

SHOWN = ("notice", "requirements", "findings", "decision", "page", "approved")
Result = Literal["open", "submitted", "won", "lost", "skipped"]
Emit = Callable[[dict], None]
YOU = "you"
BY_AI = ", read by AI from a scan"
NO_KEY = "There is no key for an AI model yet. Put one into the file .env, the README shows how."


class Answer(BaseModel):
    approve: bool = False
    notes: dict[str, str] = {}
    verdicts: dict[str, agents.Verdict] = {}


def ready() -> bool:
    return any(os.getenv(k) for k in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY"))


def config(run_id: str) -> dict:
    return {"configurable": {"thread_id": run_id}, "max_concurrency": 8}


# ---------------------------------------------------------------- the numbers, made by plain code from what is saved

def deadline(t: dict) -> str:
    return min((x["deadline"] for x in t["notice"]["lots"] if x["deadline"]), default="")


def _worth(t: dict) -> float | None:
    """Only euros are added up. Many buyers do not say what a tender is worth."""
    n = t["notice"]
    value, currency = (n["value"], n["currency"]) if n["value"] else (sum(x["value"] or 0 for x in n["lots"]), n["lots"][0]["currency"])
    return value if value and currency == "EUR" else None


def brief(t: dict) -> dict:
    d = t["decision"]
    return {"id": t["id"], "number": t["notice"]["number"], "title": t["notice"]["title"], "buyer": t["notice"]["buyer"],
            "deadline": deadline(t), "value": _worth(t), "answer": d and d["answer"], "approved": bool(t["approved"]),
            "result": t["result"], "open": len(d["fix"] + d["look"]) if d else 0}


def problems(tenders: list[dict], today: str) -> list[dict]:
    """Every point that can still be solved in time, the nearest deadline first."""
    out = []
    for t in tenders:
        if not t["decision"] or t["decision"]["answer"] == "no" or t["result"] != "open":
            continue
        lots = {x["id"]: x for x in t["notice"]["lots"]}
        for r in t["requirements"]:
            until = lots[r["lot"]]["deadline"]
            if r["id"] in t["decision"]["fix"] + t["decision"]["look"] and (not until or until[:10] >= today):
                f = t["findings"][r["id"]]
                out.append({"run": t["id"], "tender": t["notice"]["title"], "buyer": t["notice"]["buyer"], "deadline": until,
                            "req": r["id"], "title": r["title"], "reason": f["reason"], "fix": f["fix"],
                            "unsure": r["id"] in t["decision"]["look"], "drafted": r["id"] in t["drafts"]})
    return sorted(out, key=lambda p: p["deadline"] or "9999")


def _verdicts(talk: list[dict]) -> list[str]:
    return [x["verdict"] for x in talk if x["by"] == "checker"]


def numbers(tenders: list[dict], today: str) -> dict:
    done = [t for t in tenders if t["decision"]]
    by = Counter(t["result"] for t in done)
    sent, decided = by["submitted"] + by["won"] + by["lost"], by["won"] + by["lost"]
    soon = (datetime.date.fromisoformat(today) + datetime.timedelta(days=14)).isoformat()
    waiting = [t for t in done if t["result"] == "open" and t["decision"]["answer"] != "no" and today <= deadline(t)[:10] <= soon]
    gaps: dict[str, list[str]] = defaultdict(list)
    changed_by_team = quotes = seen = changed_by_you = solved = 0
    for t in done:
        stopping = t["decision"]["stop"] + t["decision"]["fix"]
        for kind in {r["kind"] for r in t["requirements"] if r["id"] in stopping}:
            gaps[kind].append(t["notice"]["title"])
        for f in t["findings"].values():
            person = next((i for i, x in enumerate(f["talk"]) if x["by"] == "person"), len(f["talk"]))
            alone = _verdicts(f["talk"][:person])
            changed_by_team += len(set(alone)) > 1
            quotes += any(x["by"] == "code" and "quote" in x["text"] for x in f["talk"])
            by_hand = [x["verdict"] for x in f["talk"] if x["by"] == "person" and "verdict" in x]
            # A point that is met after a note was solved, for example with a new insurance. The first answer was not wrong.
            solved += bool(alone) and alone[-1] != "met" and f["verdict"] == "met" and not by_hand
            if t["approved"] and alone:  # only here a person has looked at the answers
                seen += 1
                changed_by_you += bool(by_hand) and by_hand[-1] != alone[-1]
    return {
        "checked": len(done), "possible": sum(t["decision"]["answer"] != "no" for t in done), "sent": sent, "won": by["won"],
        "lost": by["lost"], "win_rate": round(by["won"] / decided, 2) if decided else None, "soon": len(waiting),
        "won_eur": sum(_worth(t) or 0 for t in done if t["result"] == "won"),
        "waiting_eur": sum(_worth(t) or 0 for t in done if t["result"] == "submitted"),
        "gaps": sorted(({"kind": k, "tenders": v} for k, v in gaps.items()), key=lambda g: -len(g["tenders"])),
        "answers": sum(len(t["findings"]) for t in done), "changed_by_team": changed_by_team, "wrong_quotes": quotes,
        "answers_seen": seen, "changed_by_you": changed_by_you, "solved": solved,
    }


# ---------------------------------------------------------------- the desk

class Desk:
    def __init__(self, saver: AsyncSqliteSaver) -> None:
        self.saver, self.graph = saver, agents.build(saver)
        self.locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.files = asyncio.Lock()

    @classmethod
    @asynccontextmanager
    async def open(cls, path: str) -> AsyncIterator["Desk"]:
        async with AsyncSqliteSaver.from_conn_string(path) as saver:
            await saver.setup()
            await saver.conn.execute("CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, at TEXT NOT NULL, run TEXT NOT NULL, "
                                     "who TEXT NOT NULL, what TEXT NOT NULL, text TEXT NOT NULL, usd REAL NOT NULL)")
            await saver.conn.commit()
            yield cls(saver)

    async def note(self, run: str, who: str, what: str, text: str = "", usd: float = 0.0) -> None:
        now = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
        async with self.saver.lock:
            await self.saver.conn.execute("INSERT INTO log (at, run, who, what, text, usd) VALUES (?, ?, ?, ?, ?, ?)",
                                          (now, run, who, what, text, usd))
            await self.saver.conn.commit()

    async def log(self, run: str | None = None) -> list[dict]:
        where, values = ("WHERE run = ?", (run,)) if run else ("", ())
        async with self.saver.conn.execute(f"SELECT at, run, who, what, text, usd FROM log {where} ORDER BY id", values) as rows:
            return [dict(zip(("at", "run", "who", "what", "text", "usd"), row, strict=True)) async for row in rows]

    async def get(self, run_id: str, log: list[dict] | None = None) -> dict:
        """One check with everything that happened to it. An unknown id gives an empty one."""
        saved = await self.graph.aget_state(config(run_id))
        log = await self.log(run_id) if log is None else log
        drafts = {d.pop("req"): d for d in (json.loads(x["text"]) for x in log if x["what"] == "draft")}
        return {"id": run_id, "notice": None, "requirements": [], "findings": {}, "decision": None, "page": None, "approved": None,
                **{k: v for k, v in saved.values.items() if k in SHOWN}, "waiting": bool(saved.interrupts), "drafts": drafts,
                "result": next((x["text"] for x in reversed(log) if x["what"] == "result"), "open"),
                "usd": saved.values.get("spent", 0.0) + sum(x["usd"] for x in log), "log": log}

    async def record(self) -> dict:
        """Everything the pages with the problems and the numbers show."""
        # ponytail: reads every saved check each time, fine for some hundred. Keep a summary table when it gets slow.
        query = "SELECT thread_id FROM checkpoints WHERE checkpoint_ns = '' GROUP BY thread_id ORDER BY MAX(checkpoint_id) DESC"
        async with self.saver.conn.execute(query) as rows:
            ids = [row[0] async for row in rows]
        log, by_run = await self.log(), defaultdict(list)
        for line in log:
            by_run[line["run"]].append(line)
        tenders = [t for i in ids if (t := await self.get(i, by_run[i]))["notice"]]
        # One tender counts once: the check with a result, or else the newest one.
        latest: dict[str, dict] = {}
        for t in sorted(tenders, key=lambda t: t["result"] == "open"):
            latest.setdefault(t["notice"]["number"], t)
        shown = [t for t in tenders if latest[t["notice"]["number"]] is t]
        today, titles = datetime.date.today().isoformat(), {t["id"]: t["notice"]["title"] for t in tenders}
        counted = numbers(shown, today)
        usd = sum(t["usd"] for t in tenders)
        return {"tenders": [brief(t) for t in shown], "problems": problems(shown, today),
                "numbers": {**counted, "usd": usd, "usd_each": usd / counted["checked"] if counted["checked"] else None},
                "log": [{**{k: x[k] for k in ("at", "run", "who", "what")}, "text": json.loads(x["text"])["title"] if x["what"] == "draft" else x["text"],
                         "tender": titles.get(x["run"], "")} for x in reversed(log[-60:])]}

    async def go(self, run_id: str, answer: Answer | None, emit: Emit, who: str = YOU) -> None:
        """Starts a check, continues it after a stop, or hands over an answer. A finished check only shows its state."""
        async with self.locks[run_id]:
            t = await self.get(run_id)
            run = agents.Run(spent=t["usd"])
            emit({"type": "company", "files": run.company.files, "worker": run.worker, "critic": run.critic, "own": run.company.own,
                  "by": await self.origins()})
            if t["notice"]:
                emit({"type": "state", "state": {k: t[k] for k in SHOWN if t[k]}})
                emit({"type": "after", "result": t["result"], "drafts": t["drafts"]})
                emit({"type": "cost", "agent": "before", "usd": run.spent})
            again = bool(answer and (answer.notes or answer.verdicts))
            if (t["waiting"] and answer is None) or (t["approved"] and not again):
                emit({"type": "end", "waiting": t["waiting"]})
                return
            if again and not set(sent := {**answer.notes, **answer.verdicts}) <= set(t["findings"]):
                raise ValueError(f"There is no checked requirement {', '.join(sent)}")
            if again and t["result"] != "open":
                raise ValueError("This tender is closed, so its check stays as it was. Set it back to open first.")
            if not ready() and not (answer and answer.approve):
                raise ValueError(NO_KEY)
            first: Any = {"number": run_id.rsplit("-", 1)[0]}
            if t["approved"]:  # A solved point must be checked again, also after the approval. Then it needs a new approval.
                await self.graph.aupdate_state(config(run_id), {"approved": None}, as_node="write")
                emit({"type": "state", "state": {"approved": None}})
            if t["waiting"] or t["approved"]:
                first = Command(resume={**answer.model_dump(), "via": "" if who == YOU else who})
            elif t["notice"]:
                first = None  # goes on where it stopped
            async for part in self.graph.astream(first, config(run_id), context=run, stream_mode=["custom", "updates"], version="v2"):
                if part["type"] == "custom":
                    emit(part["data"])
                    continue
                for step in part["data"].values():
                    if isinstance(step, dict) and (state := {k: step[k] for k in SHOWN if k in step}):
                        emit({"type": "state", "state": state})
            new = await self.get(run_id)
            await self._remember(t, new, answer, who)
            emit({"type": "end", "waiting": new["waiting"]})

    async def _remember(self, old: dict, new: dict, answer: Answer | None, who: str) -> None:
        if not answer:
            await self.note(new["id"], who, "checked", new["decision"]["answer"])
        elif answer.approve and not (answer.notes or answer.verdicts):
            await self.note(new["id"], who, "approved", new["decision"]["answer"])
        for r in new["requirements"]:
            if r["id"] in {**answer.notes, **answer.verdicts} if answer else {}:
                was, now = (agents.say_result(t["findings"][r["id"]]) for t in (old, new))
                await self.note(new["id"], who, "looked again", f"{r['title']}: {was}" + (f", now {now}" if was != now else ", stays the same"))

    async def draft(self, run_id: str, req: str, emit: Emit, who: str = YOU) -> dict:
        async with self.locks[run_id]:
            t = await self.get(run_id)
            if req not in t["findings"]:
                raise ValueError(f"There is no checked requirement {req}")
            if not ready():
                raise ValueError(NO_KEY)
            run = agents.Run(spent=t["usd"])
            made = await agents.draft(run, t, req, emit)
            await self.note(run_id, who, "draft", json.dumps({"req": req, **made}, ensure_ascii=False), run.spent - t["usd"])
            emit({"type": "draft", "req": req, "draft": made})
            emit({"type": "end", "waiting": t["waiting"]})
            return made

    async def result(self, run_id: str, result: Result, who: str = YOU) -> None:
        t = await self.get(run_id)
        if not t["approved"]:
            raise ValueError("A person has to approve the decision on the page first.")
        if t["result"] != result:
            await self.note(run_id, who, "result", result)

    async def origins(self) -> dict[str, str]:
        """The company files that an assistant added, and which one. The page marks them, because the agents trust every file."""
        # Upper and lower case are the same file on a Mac and on Windows.
        last = {x["text"].removesuffix(BY_AI).casefold(): x["who"] for x in await self.log() if x["what"] == "file"}
        return {name: who for name in company.Company().files if (who := last.get(name.casefold(), YOU)) != YOU}

    async def add_file(self, name: str, data: bytes, who: str = YOU) -> dict:
        """Turns one document of the company into text and keeps it. A model only reads scans and photos."""
        async with self.files:  # one file at a time, so nobody replaces it between the question who added it and the saving
            if who != YOU and (there := company.find(name)) and (await self.origins()).get(there) != who:
                raise ValueError(f"The person added {there}, so only they can replace it, on the page. Use another name.")
            text, scan, run = await asyncio.to_thread(company.to_text, name, data), False, agents.Run()
            if not text.strip():
                if not ready():
                    raise ValueError(f"{name} is a picture or a scan. An AI model has to read it, and there is no key yet.")
                scan, text = True, await agents.transcribe(run, data, company.PICTURES[pathlib.Path(name).suffix.lower()])
            saved = company.save(name, text)
            # The note is written even when the browser closes now. Without it nobody knows who added the file.
            await asyncio.shield(self.note("", who, "file", saved + BY_AI * scan, run.spent))
        return {"name": saved, "text": text, "scan": scan}
