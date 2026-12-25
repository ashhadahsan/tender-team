"""Makes web/public/example.json: the track record of a made-up company, for the web page that runs without a server.

    uv run python -m evals.example

Buyers, tenders and results are invented. The numbers are counted by the same code as real ones.
"""

import json

from team import company, desk

TODAY = "2026-12-28"
# title, buyer, deadline, euros, result, approved, requirements: (title, kind, verdict, fix, how the agents got there)
OK = ("Trade register extract", "Trade register", "met", "", "")
REF = ("Three similar projects", "References for similar services", "met", "", "")
TENDERS = [
    ("Chatbot für die Bürgerdienste", "Stadt Musterhausen", "2027-01-08 12:00", 240_000, "open", True, [
        OK, REF, ("Insurance for financial loss", "Insurance", "not_met", "Ask the insurer for the confirmation of 3 million euros, promised in November.", "critic"),
        ("Statement on the minimum wage", "Other financial requirement", "missing", "", "")]),
    ("App für Fahrgastinformationen", "Verkehrsbetriebe Beispielstadt", "2027-01-19 10:00", 410_000, "open", False, [
        OK, REF, ("ISO 27001 certificate", "Information security", "met", "", "quote"),
        ("A named project lead with a certificate", "Staff qualifications", "missing", "Name the project lead and add the certificate.", "")]),
    ("Wissensplattform für die Verwaltung", "Landkreis Neuland", "2026-12-04 12:00", 320_000, "submitted", True, [OK, REF, ("Turnover of 500,000 euros", "Yearly turnover", "met", "", "solved")]),
    ("Pflege der Webseiten", "Hochschule Musterberg", "2026-11-20 12:00", 95_000, "won", True, [OK, REF, ("Five developers", "Number of staff", "met", "", "")]),
    ("Digitales Archiv mit Suche", "Stadtwerke Beispielstadt", "2026-11-12 09:00", 180_000, "won", True, [OK, REF, ("Insurance for damage to things", "Insurance", "met", "", "person")]),
    ("Portal für Bauanträge", "Stadt Neudorf", "2026-11-05 12:00", None, "lost", True, [OK, REF]),
    ("Einführung eines SAP-Moduls", "Klinikum Musterhausen", "2026-12-15 12:00", 1_900_000, "skipped", True, [
        OK, ("Five SAP projects", "References for similar services", "not_met", "", "critic"), ("Turnover of 5 million euros", "Yearly turnover", "not_met", "", "")]),
    ("Rahmenvertrag Softwareentwicklung", "Zweckverband IT Beispielland", "2026-12-18 11:00", 2_400_000, "open", False, [
        OK, REF, ("Turnover of 2 million euros on average", "Average turnover", "not_met", "", "critic"), ("Insurance of 10 million euros", "Insurance", "not_met", "", "")]),
]
TALK = {"": [("checker", 1), ("critic", 1)], "critic": [("checker", 0), ("critic", 0), ("checker", 1), ("critic", 1)],
        "quote": [("checker", 1), ("code", 0), ("checker", 1), ("critic", 1)], "person": [("checker", 0), ("critic", 1), ("person", 1)], "solved": [("checker", 0), ("critic", 1), ("note", 1), ("checker", 1), ("critic", 1)]}
LOG = [("2026-12-28T08:12:00Z", 0, "Claude Code", "draft", "Bestätigung der Deckungssumme"), ("2026-12-28T08:10:00Z", 0, "you", "approved", "only_if"),
       ("2026-12-28T08:02:00Z", 1, "Claude Code", "checked", "only_if"), ("2026-12-22T15:40:00Z", 3, "you", "result", "won"),
       ("2026-12-21T09:05:00Z", 5, "you", "result", "lost"), ("2026-12-15T16:20:00Z", 6, "you", "result", "skipped"),
       ("2026-12-03T11:31:00Z", 2, "you", "result", "submitted"), ("2026-12-02T14:03:00Z", 2, "you", "looked again", "Turnover of 500,000 euros: not met, now met")]


def talk(verdict: str, how: str) -> list[dict]:
    other = "not_met" if verdict == "met" else "met"
    return [{"by": "person" if by == "note" else by, "text": "quote" if by == "code" else "", "agree": bool(right), **({"verdict": verdict if right else other} if by in ("checker", "person") else {})}
            for by, right in TALK[how]]


def made(i: int) -> dict:
    title, buyer, until, euros, result, approved, needs = TENDERS[i]
    rows = [{"id": f"R{n}", "lot": "LOT-0001", "title": t, "kind": kind} for n, (t, kind, *_) in enumerate(needs, 1)]
    found = {f"R{n}": {"verdict": v, "fix": fix, "settled": True, "talk": talk(v, how),
                       "reason": {"met": "Proven.", "missing": "No file says anything about this.", "not_met": "The policy covers 2 million euros."}[v]}
             for n, (_, _, v, fix, how) in enumerate(needs, 1)}
    fix = [r for r, f in found.items() if f["verdict"] == "missing" or f["verdict"] == "not_met" and f["fix"]]
    stop = [r for r, f in found.items() if f["verdict"] == "not_met" and not f["fix"]]
    lot = {"id": "LOT-0001", "deadline": until, "value": euros, "currency": "EUR"}
    return {"id": f"{i}", "notice": {"number": f"{i}", "title": title, "buyer": buyer, "value": euros, "currency": "EUR", "lots": [lot]},
            "requirements": rows, "findings": found, "result": result, "approved": {"at": TODAY} if approved else None, "drafts": {"R3": {}} if i == 0 else {},
            "decision": {"answer": "no" if stop else "only_if" if fix else "yes", "stop": stop, "fix": fix, "look": []}}


if __name__ == "__main__":
    all_ = [made(i) for i in range(len(TENDERS))]
    usd = 0.09 * len(all_)
    out = {"example": True, "tenders": [desk.brief(t) for t in all_], "problems": desk.problems(all_, TODAY),
           "numbers": {**desk.numbers(all_, TODAY), "usd": usd, "usd_each": usd / len(all_)},
           "log": [{"at": at, "run": str(i), "who": who, "what": what, "text": text, "tender": TENDERS[i][0]} for at, i, who, what, text in LOG]}
    (company.ROOT / "web" / "public" / "example.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out["numbers"], ensure_ascii=False, indent=1))
