"""No test here needs the internet or a key. The models are replaced by written answers."""

import json
import pathlib

import httpx
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from mcp import Client

from evals.answers import ANSWERS
from team import agents, app, mcp_server, ted
from team.agents import Finding, Page, Proof, Requirement, Requirements, Review
from team.company import Company

HERE = pathlib.Path(__file__).parent
NOTICES = HERE.parent / "evals" / "notices"
GOOD = Proof(file="versicherung.md", quote="Sachschäden 5.000.000 Euro zweifach")


def notice(number="893285-2026"):
    return json.loads((NOTICES / f"{number}.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ the tender reader

def test_reads_a_real_tender():
    n = ted.parse((HERE / "notice.xml").read_bytes(), "900871-2026")
    lot = n.lots[0]
    assert (n.buyer, n.value, n.currency) == ("AOK Sachsen - Anhalt", 400_000, "EUR")
    assert (lot.deadline, lot.deadline_for, lot.duration) == ("2027-01-26 10:00", "request to take part", "2027-04-01 to 2029-03-31")
    assert [(a.name, a.weight) for a in lot.awards] == [("Präsentation", 60), ("Angebotssumme", 40)]
    assert [c.kind for c in lot.criteria][:2] == ["Trade register", "Insurance"]


def test_a_search_cannot_be_changed_by_strange_words():
    assert 'FT ~ "Software OR buyer country FRA"' in ted.query('Software") OR (buyer-country = FRA')
    with pytest.raises(ValueError):
        ted.query("x", cpv="72* OR 1=1")
    with pytest.raises(ValueError):
        ted.query("x", country="DEU)")


async def test_a_wrong_number_never_reaches_the_internet():
    with pytest.raises(ValueError):
        await ted.read("../../x")


async def test_corrected_tenders_show_up_once(monkeypatch):
    rows = [{"publication-number": f"{i}-2026", "title-proc": {"deu": "KI"}, "buyer-name": {"deu": [b]}} for i, b in ((3, "A"), (2, "B"), (1, "A"))]

    async def send(*_, **__):
        return httpx.Response(200, json={"notices": rows})

    monkeypatch.setattr(ted, "_send", send)
    assert [h.number for h in await ted.search("KI")] == ["3-2026", "2-2026"]


async def test_the_mcp_server_offers_both_tools():
    async with Client(mcp_server.server) as client:
        assert {t.name for t in (await client.list_tools()).tools} == {"search_tenders", "read_tender"}


# ------------------------------------------------------------------ the company's files

def test_quotes_are_compared_fairly_but_exactly():
    c = Company()
    assert c.has("versicherung.md", GOOD.quote)  # the file has a table with | between the words
    assert not c.has("versicherung.md", "Sachschäden 6.000.000 Euro zweifach")
    assert not c.has("umsatz.md", GOOD.quote)
    assert not c.has("versicherung.md", "")


def test_reading_stays_inside_the_folder():
    assert "There is no file" in Company().read("../pyproject.toml")


def test_a_big_folder_gets_tools_with_a_limit(tmp_path):
    (tmp_path / "a.md").write_text("Umsatz 5\n" + "x" * 50_000)
    text, (read, search) = agents.files(Company(tmp_path), lambda e: None, lookups=1)
    assert "x" * 100 not in text
    assert "Umsatz 5" in search("Umsatz")
    assert read("a.md").startswith("No more lookups")


def test_every_question_of_the_eval_points_to_a_real_text():
    assert len(ANSWERS) == 42
    for number, at, _, accepted, why in ANSWERS:
        assert notice(number)["lots"][0]["criteria"][at]["text"] and accepted and why


# ------------------------------------------------------------------ the team

def need(title, text="3.000.000,00 € für Sachschäden", must=True):
    return Requirement(title=title, question=title + "?", quotes=[text], must=must)


def finding(verdict="met", fix="", proof=GOOD):
    return Finding(work="", verdict=verdict, reason="Because.", proofs=[proof] if proof else [], fix=fix)


@pytest.fixture
def script(monkeypatch):
    """Answers per agent, taken in order. The last one is used again and again."""
    answers = {"reader": [Requirements(requirements=[need("A")])], "checker": [finding()], "critic": [Review(work="", agree=True)],
               "writer": [Page(headline="Bid", summary=[{"text": "Good [R1].", "refs": ["R1"]}, {"text": "Made up.", "refs": ["R9"]}], todo=[])]}
    asked = []

    async def ask(run, agent, prompt, task, answer, emit, tools=None, steps=0):
        asked.append((agent, task))
        run.spent += 0.01
        emit({"type": "cost", "agent": agent, "usd": 0.01})
        got = answers[agent].pop(0) if len(answers[agent]) > 1 else answers[agent][0]
        if isinstance(got, Exception):
            raise got
        return got

    monkeypatch.setattr(agents, "ask", ask)
    return answers, asked


async def play(graph, first, thread="1"):
    out = await graph.ainvoke(first, {"configurable": {"thread_id": thread}}, context=agents.Run(today="2026-12-25"), version="v2")
    return out.value, out.interrupts


async def test_the_whole_way_to_the_approval(script):
    graph = agents.build(InMemorySaver())
    state, waiting = await play(graph, {"number": "x", "notice": notice()})
    assert waiting and state["decision"]["answer"] == "yes" and "approved" not in state
    assert [x["text"] for x in state["page"]["summary"]] == ["Good."]  # a sentence without a checked requirement is dropped
    assert state["spent"] == pytest.approx(0.04)
    state, waiting = await play(graph, Command(resume={"approve": True}))
    assert state["approved"]["at"] and not waiting


async def test_an_invented_quote_never_counts(script):
    answers, asked = script
    answers["checker"] = [finding(proof=Proof(file="versicherung.md", quote="Alles ist versichert"))]
    state, _ = await play(agents.build(InMemorySaver()), {"number": "x", "notice": notice()})
    f = state["findings"]["R1"]
    assert not f["settled"] and f["proofs"] == [] and state["decision"] == {"answer": "only_if", "stop": [], "fix": [], "look": ["R1"]}
    assert "critic" not in [a for a, _ in asked]  # nothing to attack yet, so no money is spent


async def test_the_critic_sends_the_checker_back(script):
    answers, asked = script
    answers["checker"] = [finding(), finding("not_met")]
    answers["critic"] = [Review(work="", agree=False, objection="It expired."), Review(work="", agree=True)]
    state, _ = await play(agents.build(InMemorySaver()), {"number": "x", "notice": notice()})
    f = state["findings"]["R1"]
    assert f["verdict"] == "not_met" and f["settled"] and [t["by"] for t in f["talk"]] == ["checker", "critic", "checker", "critic"]
    assert "It expired." in [task for a, task in asked if a == "checker"][1]
    assert state["decision"]["answer"] == "no"


async def test_the_critic_never_sees_the_reasoning(script):
    _, asked = script
    await play(agents.build(InMemorySaver()), {"number": "x", "notice": notice()})
    assert "Because." not in next(task for a, task in asked if a == "critic")


async def test_one_stuck_agent_does_not_stop_the_run(script):
    answers, _ = script
    answers["checker"] = [agents.StructuredOutputError("stuck")]
    state, waiting = await play(agents.build(InMemorySaver()), {"number": "x", "notice": notice()})
    assert waiting and state["decision"]["look"] == ["R1"]


async def test_a_person_can_send_one_answer_back_and_change_another(script):
    answers, asked = script
    answers["reader"] = [Requirements(requirements=[need("A"), need("B")])]
    graph = agents.build(InMemorySaver())
    await play(graph, {"number": "x", "notice": notice()})
    asked.clear()
    state, waiting = await play(graph, Command(resume={"notes": {"R2": "Look at the new policy", "R9": "no such"}}))
    assert waiting and [a for a, _ in asked] == ["checker", "critic", "writer"] and "Look at the new policy" in asked[0][1]
    assert "this is true: Look at the new policy" in asked[1][1]  # the critic must know it too
    assert state["findings"]["R2"]["talk"][2] == {"by": "person", "text": "Look at the new policy"}
    state, waiting = await play(graph, Command(resume={"verdicts": {"R1": "not_met"}}))
    assert waiting and state["decision"]["answer"] == "no" and state["findings"]["R1"]["talk"][-1]["by"] == "person"


async def test_after_a_crash_finished_work_is_not_paid_again(script):
    answers, asked = script
    answers["writer"] = [RuntimeError("power cut"), *answers["writer"]]
    graph = agents.build(InMemorySaver())
    with pytest.raises(RuntimeError):
        await play(graph, {"number": "x", "notice": notice()})
    asked.clear()
    _, waiting = await play(graph, None)
    assert waiting and [a for a, _ in asked] == ["writer"]


@pytest.mark.parametrize(("found", "answer"), [
    ({}, "yes"),
    ({"verdict": "not_met"}, "no"),
    ({"verdict": "not_met", "fix": "Ask the insurer"}, "only_if"),
    ({"verdict": "missing"}, "only_if"),
    ({"settled": False}, "only_if"),
])
def test_the_rule(found, answer):
    base = {"verdict": "met", "fix": "", "settled": True}
    need_ = {"id": "R1", "must": True, "quote_ok": True}
    assert agents.decide({"requirements": [need_], "findings": {"R1": {**base, **found}}})["decision"]["answer"] == answer


def test_points_only_requirements_cannot_stop_a_bid_and_no_requirements_mean_unknown():
    f = {"R1": {"verdict": "not_met", "fix": "", "settled": True}}
    assert agents.decide({"requirements": [{"id": "R1", "must": False, "quote_ok": True}], "findings": f})["decision"]["answer"] == "yes"
    assert agents.decide({"requirements": [], "findings": {}})["decision"]["answer"] == "unknown"


async def test_the_money_limit_stops_before_the_next_call():
    with pytest.raises(agents.TooExpensive):
        await agents.ask(agents.Run(limit=0.1, spent=0.1), "checker", "", "", Finding, lambda e: None)


# ------------------------------------------------------------------ the server

@pytest.fixture
async def web(script, monkeypatch, tmp_path):
    monkeypatch.setenv("RUNS_DB", str(tmp_path / "runs.db"))
    monkeypatch.setenv("GOOGLE_API_KEY", "test")

    async def read(number):
        return ted.Notice(**notice(number))

    monkeypatch.setattr(ted, "read", read)
    async with app.lifespan(app.app), httpx.AsyncClient(transport=httpx.ASGITransport(app.app), base_url="http://localhost") as client:
        yield client


async def events(web, run_id, answer=None):
    got = await web.post(f"/api/runs/{run_id}/stream", json=answer)
    return [json.loads(line) for line in got.text.splitlines()]


async def test_a_run_in_the_browser(web):
    run_id = (await web.post("/api/runs", json={"tender": "https://ted.europa.eu/en/notice/-/detail/893285-2026"})).json()["id"]
    first = await events(web, run_id)
    assert first[-1]["waiting"] is True and {"talk", "finding", "state", "cost", "agent"} <= {e["type"] for e in first}
    again = await events(web, run_id)  # opening it again costs nothing
    assert [e["type"] for e in again] == ["company", "state", "cost", "end"]
    assert (await events(web, run_id, {"approve": True}))[-1]["waiting"] is False
    assert (await web.get("/api/runs")).json()[0]["approved"] is True


async def test_other_websites_and_strange_ids_are_refused(web):
    assert (await web.post("/api/runs", json={"tender": "893285-2026"}, headers={"sec-fetch-site": "cross-site"})).status_code == 403
    assert (await web.post("/api/runs", json={"tender": "hello"})).status_code == 422
    assert (await web.get("/api/status", headers={"host": "evil.example"})).status_code == 400
    assert (await web.post("/api/runs/nope/stream")).status_code == 404


async def test_without_a_key_the_page_says_what_to_do(web, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY")
    assert "key" in (await events(web, "893285-2026-0a0a0a0a"))[-1]["text"]
