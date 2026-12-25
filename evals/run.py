"""Is the team better than one agent? Same questions, same files, same model.

    uv run --env-file .env python -m evals.run team no-critic single          the 8 tidy files
    uv run --env-file .env python -m evals.run --messy team no-critic single  the same files in a folder of 150
    uv run --env-file .env python -m evals.run planted                        every first answer is made wrong on purpose
"""

import asyncio
import json
import pathlib
import sys
import tempfile
import time
from contextvars import ContextVar
from types import SimpleNamespace

from pydantic import BaseModel

from evals.answers import ANSWERS
from evals.messy import build
from team import agents
from team.company import SAMPLE, Company

HERE = pathlib.Path(__file__).parent
TODAY = "2026-12-25"


class Numbered(agents.Finding):
    id: str


class AllFindings(BaseModel):
    findings: list[Numbered]


def jobs() -> dict[str, agents.Job]:
    out = {}
    for i, (number, at, question, *_) in enumerate(ANSWERS, 1):
        notice = json.loads((HERE / "notices" / f"{number}.json").read_text(encoding="utf-8"))
        lot = notice["lots"][0]
        need = {"id": f"Q{i}", "lot": lot["id"], "question": question, "quotes": [], "at": at, "must": True,
                "kind": lot["criteria"][at]["kind"]}
        out[need["id"]] = agents._job({"notice": notice}, need)
    return out


async def team(run: agents.Run, todo: dict[str, agents.Job]) -> dict[str, dict]:
    gate = asyncio.Semaphore(12)

    async def one(job: agents.Job) -> dict:
        async with gate:
            done = (await agents.check(job, SimpleNamespace(context=run, stream_writer=lambda e: None)))["findings"]
            print(f"{run.rounds and 'team' or 'no-critic'} {next(iter(done))} ${run.spent:.3f}", file=sys.stderr, flush=True)
            return done

    return {k: v for part in await asyncio.gather(*map(one, todo.values())) for k, v in part.items()}


async def planted(run: agents.Run, todo: dict[str, agents.Job]) -> dict[str, dict]:
    """The checker's first answer is turned around, with a real line of the files as proof. Does the critic notice?"""
    proofs = json.loads((HERE / "proofs.json").read_text(encoding="utf-8"))
    current: ContextVar[str] = ContextVar("current")
    done: set[str] = set()
    ask = agents.ask

    async def lie(run_: agents.Run, agent: str, *rest: object, **more: object) -> object:
        if agent != "checker" or current.get() in done:
            return await ask(run_, agent, *rest, **more)
        q = current.get()
        done.add(q)
        # Where no file says anything, the lie points to a real line that has nothing to do with it.
        lines = proofs[q] or [{"file": "profil.md", "quote": next(x for x in run.company.files["profil.md"].splitlines() if len(x) > 40)}]
        verdict = "not_met" if "met" in ANSWERS[int(q[1:]) - 1][3] else "met"
        return agents.Finding(work="", verdict=verdict, reason="(made wrong on purpose)", proofs=lines)

    async def one(q: str) -> dict:
        current.set(q)
        return await team(run, {q: todo[q]})

    agents.ask = lie
    try:
        gate = asyncio.Semaphore(12)

        async def slow(q: str) -> dict:
            async with gate:
                return await one(q)

        got = await asyncio.gather(*(asyncio.create_task(slow(q)) for q in todo))
    finally:
        agents.ask = ask
    out = {k: v for part in got for k, v in part.items()}
    noticed = sum(not f["talk"][1].get("agree", False) for f in out.values() if len(f["talk"]) > 1)
    print(f"planted: noticed {noticed} of {len(out)} wrong first answers")
    return out


async def single(run: agents.Run, todo: dict[str, agents.Job]) -> dict[str, dict]:
    """One agent gets a whole tender with all its questions at once, and the checker's rules."""
    tenders: dict[str, list[agents.Job]] = {}
    for job in todo.values():
        tenders.setdefault(job["facts"], []).append(job)

    async def one(facts: str, group: list[agents.Job]) -> dict:
        lookups = agents.LOOKUPS * len(group)  # as many as the team's checkers have together
        texts, tools = agents.files(run.company, lambda e: None, lookups)
        sources = "\n\n".join(dict.fromkeys(j["source"] for j in group))
        asked = "\n".join(f"{j['requirement']['id']}: {j['requirement']['question']}" for j in group)
        prompt = agents.CHECKER.replace("ONE requirement", "ALL requirements")
        got = await agents.ask(run, "single", prompt, f"The company's files:\n{texts}\n\n{facts}\nToday: {run.today}\n\n"
                               f"Requirements, answer every one by its id:\n{asked}\n\nThe original texts:\n{sources}",
                               AllFindings, lambda e: None, tools, lookups + 4)
        print(f"single {len(got.findings)} answers ${run.spent:.3f}", file=sys.stderr, flush=True)
        return {f.id: {**f.model_dump(exclude={"work"}), "settled": all(run.company.has(p.file, p.quote) for p in f.proofs)} for f in got.findings}

    return {k: v for part in await asyncio.gather(*(one(f, g) for f, g in tenders.items())) for k, v in part.items()}


async def main(names: list[str], company: Company, folder_name: str) -> None:
    async def one(name: str) -> None:
        run, start = agents.Run(company=company, today=TODAY, limit=1.0, rounds=0 if name == "no-critic" else agents.ROUNDS), time.time()
        todo = jobs()
        try:
            got = await {"single": single, "planted": planted}.get(name, team)(run, todo)
        except agents.TooExpensive as e:
            print(name, e)
            return
        right = wrong_yes = wrong_no = open_ = 0
        lines = []
        for i, (_, _, question, accepted, why) in enumerate(ANSWERS, 1):
            f = got.get(f"Q{i}", {"verdict": "no answer", "reason": "", "settled": False})
            ok = f["verdict"] in accepted
            right += ok
            wrong_yes += f["verdict"] == "met" and not ok
            wrong_no += f["verdict"] != "met" and not ok
            open_ += not f["settled"]
            if not ok or (name != "planted" and any(t["by"] != "checker" and not t.get("agree") for t in f.get("talk", []))):
                lines.append(f"  Q{i} {'right' if ok else 'WRONG'}: {f['verdict']}, expected {accepted[0]} ({why})\n     {question}\n     "
                             + " // ".join(f"{t['by']}: {t['text']}" for t in f.get("talk", [])) + ("" if "talk" in f else f["reason"]))
        print(f"\n{name}, {folder_name}: {right} of {len(ANSWERS)} right, {wrong_yes} wrong yes, {wrong_no} wrong no, {open_} open, "
              f"${run.spent:.3f}, {time.time() - start:.0f} s, {run.worker} + {run.critic}", *lines, sep="\n")
        folder = HERE / "results"
        folder.mkdir(exist_ok=True)
        (folder / f"{name}-{time.strftime('%H%M%S')}.json").write_text(json.dumps(
            {"name": name, "folder": folder_name, "worker": str(run.worker), "critic": str(run.critic), "usd": run.spent, "answers": got}, indent=1, ensure_ascii=False))

    await asyncio.gather(*map(one, names))


messy = "--messy" in sys.argv
with tempfile.TemporaryDirectory() as tmp:
    files_ = Company(build(pathlib.Path(tmp) / "company")) if messy else Company(SAMPLE)
    asyncio.run(main([a for a in sys.argv[1:] if a != "--messy"] or ["team", "single"], files_, "messy" if messy else "tidy"))
