import assert from "node:assert/strict";
import { test } from "node:test";
import { blocks, pieces } from "./marks.ts";
import { empty, step, type Event, type Finding } from "./run.ts";

const finding: Finding = { verdict: "met", reason: "", proofs: [], fix: "", settled: true, talk: [{ by: "checker", text: "Yes", verdict: "met" }] };
const play = (events: Event[]) => events.reduce(step, empty);

test("a quote is found although spaces and dashes differ", () => {
  assert.deepEqual(pieces("Eine  Versicherung –\nmit 3 Mio. Euro.", ["Versicherung - mit 3 Mio."]), [
    { text: "Eine  ", marked: false }, { text: "Versicherung –\nmit 3 Mio.", marked: true }, { text: " Euro.", marked: false },
  ]);
  assert.deepEqual(pieces("abc", ["not in it"]), [{ text: "abc", marked: false }]);
});

test("quotes that overlap never repeat or lose text", () => {
  const text = "one two three four";
  const cut = pieces(text, ["two three", "one two", "three four", "two three"]);
  assert.equal(cut.map((p) => p.text).join(""), text);
  assert.ok(cut.every((p) => p.marked));
});

test("the right row of a table is marked, and its border line is gone", () => {
  const got = blocks("# Cover\n| What | Sum |\n|---|---|\n| Financial loss | 2.000.000 Euro |\n- a point", ["Financial loss 2.000.000 Euro"]);
  assert.deepEqual(got.map((b) => [b.kind, b.marked]), [["title", false], ["row", false], ["row", true], ["point", false]]);
});

test("a requirement moves from working to checked", () => {
  const start: Event[] = [
    { type: "agent", agent: "checker", req: "R1", text: "checks" },
    { type: "talk", agent: "checker", req: "R1", entry: finding.talk[0]! },
  ];
  assert.equal(play(start).working.R1?.talk.length, 1);
  const done = play([...start, { type: "finding", req: "R1", finding }]);
  assert.deepEqual(done.working, {});
  assert.equal(done.findings.R1?.verdict, "met");
});

test("checking again keeps the old talk and takes the old decision away", () => {
  const run = play([
    { type: "finding", req: "R1", finding },
    { type: "state", state: { decision: { answer: "yes", stop: [], fix: [], look: [] } } },
    { type: "agent", agent: "checker", req: "R1", text: "checks again" },
  ]);
  assert.equal(run.decision, undefined);
  assert.equal(run.working.R1?.talk.length, 1);
});

test("opening a saved run again does not count its cost twice", () => {
  const saved: Event = { type: "cost", agent: "before", usd: 0.1 };
  assert.equal(play([saved, { type: "end", waiting: true }, saved]).usd, 0.1);
  assert.equal(play([saved, { type: "cost", agent: "writer", usd: 0.5 }]).usd, 0.6);
});

test("the result and a new paper change nothing else", () => {
  const run = step({ ...empty, waiting: true }, { type: "after", result: "won", drafts: {} });
  assert.deepEqual([run.result, run.going, run.waiting], ["won", false, true]);
  const paper = { kind: "email", to: "The insurer", title: "T", text: "X", check: [] } as const;
  assert.equal(step(run, { type: "draft", req: "R1", draft: { ...paper, check: [] } }).drafts.R1?.to, "The insurer");
});
