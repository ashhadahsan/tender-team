// A run is a list of events. The live stream and the recording go through the same function, so they look the same.

export type Verdict = "met" | "not_met" | "missing";
export type Speaker = "checker" | "critic" | "code" | "person";
export type Turn = { by: Speaker; text: string; verdict?: Verdict; agree?: boolean; seconds?: number; via?: string }; // via: the assistant that wrote it for the person
export type Proof = { file: string; quote: string };
export type Finding = { verdict: Verdict; reason: string; proofs: Proof[]; fix: string; settled: boolean; talk: Turn[] };
export type Requirement = {
  id: string; lot: string; title: string; question: string; quotes: string[]; must: boolean; at: number | null; kind: string; quote_ok: boolean;
};
export type Lot = {
  id: string; title: string; deadline: string; deadline_for: string; duration: string; value: number | null; currency: string;
  criteria: { kind: string; text: string }[]; awards: { type: string; name: string; text: string; weight: number | null }[]; documents: string;
};
export type Notice = { number: string; title: string; buyer: string; city: string; value: number | null; currency: string; lots: Lot[] };
export type Line = { text: string; refs: string[] };
export type Page = { headline: string; summary: Line[]; todo: Line[] };
export type Decision = { answer: "yes" | "no" | "only_if" | "unknown"; stop: string[]; fix: string[]; look: string[] };
export type Pick = { number: string; title: string; buyer: string; deadline: string; value: number | null; fit: number; why: string; risk: string };
/** A paper the fixer wrote for one open problem. check: numbers in it that no document knows. */
export type Draft = { kind: "statement" | "email" | "none"; to: string; title: string; text: string; check: string[] };
export type Result = "open" | "submitted" | "won" | "lost" | "skipped";
type Saved = Partial<{
  notice: Notice; requirements: Requirement[]; findings: Record<string, Finding>; decision: Decision; page: Page; approved: { at: string } | null;
}>;

export type Event = { t?: number } & (
  | { type: "company"; files: Record<string, string>; by?: Record<string, string>; worker?: string; critic?: string }
  | { type: "after"; result: Result; drafts?: Record<string, Draft> }
  | { type: "draft"; req: string; draft: Draft }
  | { type: "state"; state: Saved }
  | { type: "agent" | "tool"; agent: string; req?: string; text: string }
  | { type: "talk"; agent: string; req: string; entry: Turn }
  | { type: "finding"; req: string; finding: Finding }
  | { type: "cost"; agent: string; req?: string; usd: number; seconds?: number }
  | { type: "picks"; picks: Pick[] }
  | { type: "end"; waiting: boolean }
  | { type: "error"; text: string }
);

/** What one requirement is doing right now. */
export type Work = { agent: string; text: string; talk: Turn[] };

export type Run = Saved & {
  findings: Record<string, Finding>;
  files: Record<string, string>;
  by: Record<string, string>; // files that an assistant added
  working: Record<string, Work>;
  now: string; // what the agents outside the requirements do
  doing: string; // which of them it is
  steps: Record<string, { usd: number; seconds: number }>; // money and time per agent, or per requirement
  worker?: string;
  critic?: string;
  usd: number;
  seconds: number;
  waiting: boolean;
  going: boolean;
  error: string;
  picks?: Pick[];
  result: Result; // what became of the tender
  drafts: Record<string, Draft>;
};

export const empty: Run = { result: "open", drafts: {}, findings: {}, files: {}, by: {}, working: {}, now: "", doing: "", steps: {}, usd: 0, seconds: 0, waiting: false, going: false, error: "" };

const drop = <T,>(from: Record<string, T>, key: string) => Object.fromEntries(Object.entries(from).filter(([k]) => k !== key));

export function step(run: Run, e: Event): Run {
  const next = { ...run, going: true, seconds: Math.max(run.seconds, e.t ?? 0) };
  switch (e.type) {
    case "company":
      return { ...next, files: e.files, by: e.by ?? {}, worker: e.worker, critic: e.critic };
    case "state":
      return { ...next, ...e.state, findings: { ...run.findings, ...e.state.findings }, now: e.state.page ? "" : run.now };
    case "after":
      return { ...next, going: run.going, result: e.result, drafts: e.drafts ?? run.drafts };
    case "draft":
      return { ...next, drafts: { ...run.drafts, [e.req]: e.draft } };
    case "agent":
    case "tool": {
      if (!e.req) return { ...next, now: `The ${e.agent} ${e.text}`, doing: e.agent };
      const talk = run.working[e.req]?.talk ?? run.findings[e.req]?.talk ?? [];
      // A requirement that is checked again makes the old decision invalid.
      return { ...next, now: "", doing: "", decision: undefined, page: undefined, working: { ...run.working, [e.req]: { agent: e.agent, text: e.text, talk } } };
    }
    case "talk": {
      const old = run.working[e.req] ?? { agent: e.agent, text: "", talk: run.findings[e.req]?.talk ?? [] };
      return { ...next, working: { ...run.working, [e.req]: { ...old, talk: [...old.talk, e.entry] } } };
    }
    case "finding":
      return { ...next, findings: { ...run.findings, [e.req]: e.finding }, working: drop(run.working, e.req) };
    case "cost": {
      if (e.agent === "before") return { ...next, usd: e.usd }; // the total of a saved run, not a new cost
      const old = run.steps[e.req ?? e.agent] ?? { usd: 0, seconds: 0 };
      const steps = { ...run.steps, [e.req ?? e.agent]: { usd: old.usd + e.usd, seconds: old.seconds + (e.seconds ?? 0) } };
      return { ...next, usd: run.usd + e.usd, steps, doing: e.agent === run.doing ? "" : run.doing };
    }
    case "picks":
      return { ...next, picks: e.picks, now: "" };
    case "end":
      return { ...next, going: false, waiting: e.waiting, now: "", doing: "", working: {} };
    case "error":
      return { ...next, going: false, error: e.text, now: "", doing: "", working: {} };
  }
}

/** One plain request. A problem comes back as an error with the server's own words. */
export async function call<T>(url: string, method = "GET", body?: unknown): Promise<T> {
  const raw = body instanceof Blob;
  const answer = await fetch(url, { method, body: body === undefined ? undefined : raw ? body : JSON.stringify(body), headers: body === undefined || raw ? {} : { "content-type": "application/json" } });
  const got = await answer.json().catch(() => null);
  if (!answer.ok) throw new Error(typeof got?.detail === "string" ? got.detail : "The server does not answer. Is it running?");
  return got;
}

/** Sends a request and hands over the answer line by line while it arrives. */
export async function stream(url: string, body: unknown, on: (e: Event) => void, signal: AbortSignal): Promise<void> {
  const answer = await fetch(url, {
    method: "POST", headers: { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body), signal,
  });
  if (!answer.ok || !answer.body) throw new Error((await answer.json().catch(() => null))?.detail ?? "The server does not answer. Is it running?");
  const reader = answer.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  for (;;) {
    const { done, value } = await reader.read();
    const lines = (rest + (value ?? "")).split("\n");
    rest = lines.pop() ?? "";
    for (const line of lines) if (line) on(JSON.parse(line));
    if (done) return;
  }
}

/** Plays a recording in its own rhythm, but never waits longer than a second and a half. */
export async function play(events: Event[], on: (e: Event) => void, signal: AbortSignal, fast: () => boolean): Promise<void> {
  let last = 0;
  for (const e of events) {
    const wait = Math.min(((e.t ?? last) - last) * 1000, 1500);
    last = e.t ?? last;
    for (let waited = 0; waited < wait && !fast() && !signal.aborted; waited += 50) await new Promise((r) => setTimeout(r, 50));
    if (signal.aborted) return;
    on(e);
  }
}
