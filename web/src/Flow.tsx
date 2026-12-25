// The team as a graph: which agents ran, in which order, and where the critic sent somebody back.
// The boxes have fixed places, so plain SVG is enough and no graph library is needed.
import type { ReactNode } from "react";
import { Sign, date } from "./parts.tsx";
import type { Requirement, Run, Turn } from "./run.ts";

export const STEPS = ["tender", "reader", "rule", "writer", "you"] as const;
export type Step = (typeof STEPS)[number];
export const isStep = (id: string | null): id is Step => STEPS.includes(id as Step);

const X = { tender: 0, reader: 100, checker: 236, critic: 390, rule: 540, writer: 628, you: 724 };
const W = { tender: 72, reader: 80, checker: 104, critic: 88, rule: 60, writer: 68, you: 56 };
const WIDTH = 784, TOP = 40, LANE = 42, BOX = 32;

type State = "idle" | "busy" | "done";
const look: Record<State, string> = {
  idle: "border-line text-soft",
  busy: "border-dashed border-ink bg-sheet",
  done: "border-ink bg-sheet",
};

const last = (talk: Turn[], by: Turn["by"]) => talk.findLast((t) => t.by === by);
const count = (talk: Turn[], by: Turn["by"]) => talk.filter((t) => t.by === by).length;

function stepState(run: Run, s: Step): State {
  if (run.doing === s) return "busy";
  const done = { tender: run.notice, reader: run.requirements, rule: run.decision, writer: run.page, you: run.approved }[s];
  return done ? "done" : s === "you" && run.waiting && !run.going ? "busy" : "idle";
}

export function Flow({ run, selected, onPick }: { run: Run; selected: string | null; onPick: (id: string) => void }) {
  const needs = run.requirements ?? [];
  const lanes = Math.max(needs.length, 3);
  const height = TOP + lanes * LANE + 34;
  const middle = TOP + (lanes * LANE) / 2 - (LANE - BOX) / 2;
  const laneY = (i: number) => TOP + i * LANE + BOX / 2;

  const box = (key: string, left: number, y: number, width: number, state: State, id: string, label: string, content: ReactNode, wrong = false) => (
    <button key={key} type="button" onClick={() => onPick(id)} aria-pressed={selected === id} aria-label={label}
      style={{ left, top: y - BOX / 2, width, height: BOX }}
      className={`absolute flex items-center justify-center gap-1.5 rounded-md border-2 px-1.5 text-sm font-semibold hover:bg-marker/40 ${look[state]} ${wrong ? "border-pencil!" : ""} ${selected === id ? "outline-3 outline-offset-1 outline-marker" : ""}`}>
      {content}
    </button>
  );
  const line = (key: string, d: string, state: State, color = "var(--ink)") => (
    <path key={key} d={d} fill="none" stroke={state === "idle" ? "var(--line)" : color} strokeWidth={state === "idle" ? 1.5 : 2} className={state === "busy" ? "flowing" : undefined} />
  );
  const curve = (x1: number, y1: number, x2: number, y2: number) => `M${x1} ${y1}C${(x1 + x2) / 2} ${y1} ${(x1 + x2) / 2} ${y2} ${x2} ${y2}`;
  const right = (s: keyof typeof X) => X[s] + W[s];

  const states = Object.fromEntries(STEPS.map((s) => [s, stepState(run, s)])) as Record<Step, State>;
  const seconds = (s?: number) => (s ? <span className="font-normal text-soft">{s.toFixed(0)} s</span> : null);
  const lines: ReactNode[] = [
    line("t-r", curve(right("tender"), middle, X.reader, middle), states.reader),
    line("rule-w", curve(right("rule"), middle, X.writer, middle), states.writer),
    line("w-you", curve(right("writer"), middle, X.you, middle), states.you),
  ];
  const boxes: ReactNode[] = [];
  const lane = (need: Requirement | undefined, i: number) => {
    const y = laneY(i);
    const work = need && run.working[need.id];
    const finding = need && run.findings[need.id];
    const talk = work?.talk ?? finding?.talk ?? [];
    const answer = last(talk, "checker"), review = last(talk, "critic");
    const objected = talk.some((t) => (t.by === "critic" && !t.agree) || t.by === "code");
    const checker: State = work?.agent === "checker" ? "busy" : answer ? "done" : "idle";
    const critic: State = work?.agent === "critic" ? "busy" : review ? "done" : "idle";
    const id = need?.id ?? `lane${i}`;
    lines.push(
      line(`${id}-in`, curve(right("reader"), middle, X.checker, y), need ? (checker === "idle" ? "idle" : checker) : "idle"),
      line(`${id}-cc`, `M${right("checker")} ${y}H${X.critic}`, critic),
      line(`${id}-out`, curve(right("critic"), y, X.rule, middle), finding && !work ? "done" : "idle"),
    );
    if (objected) lines.push(
      <path key={`${id}-back`} d={`M${X.critic + 14} ${y + BOX / 2}q0 7 -8 7H${right("checker") - 6}q-8 0 -8 -7`} fill="none" stroke="var(--pencil)" strokeWidth="2" markerEnd="url(#back)" />,
    );
    if (talk.some((t) => t.by === "person" && !t.verdict)) lines.push(
      <path key={`${id}-you`} d={`M${X.you + W.you / 2} ${middle + BOX / 2}V${height - 10}H${X.checker - 14}V${y + 6}q0 -6 6 -6H${X.checker}`} fill="none" stroke="var(--stamp)" strokeWidth="2" />,
    );
    if (!need) return;
    const rounds = count(talk, "checker");
    boxes.push(
      box(`${id}-a`, X.checker, y, W.checker, checker, id, `Checker of ${need.title}`,
        <>{id}{checker === "busy" ? <span className="busy size-4!" /> : answer && <span className="scale-75"><Sign turn={answer} /></span>}{rounds > 1 ? <span className="text-pencil">{rounds}×</span> : checker !== "busy" && seconds(answer?.seconds)}</>, objected),
      box(`${id}-b`, X.critic, y, W.critic, critic, id, `Critic of ${need.title}`,
        critic === "busy" ? <span className="busy size-4!" /> : review ? <><span className="scale-75"><Sign turn={review} /></span>{seconds(review.seconds)}</> : null),
    );
  };
  for (let i = 0; i < lanes; i++) lane(needs[i], i);

  const names: Record<Step, string> = { tender: "Tender", reader: "Reader", rule: "Rule", writer: "Writer", you: "You" };
  return (
    <div className="overflow-x-auto pt-3 pb-2" tabIndex={0} aria-label="Agent flow, scroll sideways on a small screen">
      <div className="relative mx-auto" style={{ width: WIDTH, height }}>
        <svg width={WIDTH} height={height} className="absolute inset-0" aria-hidden="true">
          <defs><marker id="back" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L8 4L0 8z" fill="var(--pencil)" /></marker></defs>
          {lines}
        </svg>
        <p className="absolute top-0 text-sm font-semibold text-soft" style={{ left: X.checker, width: W.checker }}>Checkers</p>
        <p className="absolute top-0 text-sm font-semibold text-soft" style={{ left: X.critic, width: W.critic }}>Critics</p>
        {STEPS.map((s) => box(s, X[s], middle, W[s], states[s], s, names[s], s === "you" && states.you !== "idle" ? <span className="text-stamp">You</span> : names[s]))}
        {boxes}
      </div>
    </div>
  );
}

const short = (model?: string) => model?.split(":").pop();

/** What one box of the graph did, for the boxes that are not about a single requirement. */
export function StepDetails({ run, step }: { run: Run; step: Step }) {
  const { notice, requirements = [], decision, page, steps } = run;
  const spent = steps[step];
  const made = spent && <p className="text-soft">{short(run.worker)}, {spent.seconds.toFixed(0)} seconds, ${spent.usd.toFixed(3)}</p>;
  const texts = notice?.lots.reduce((n, l) => n + l.criteria.length, 0) ?? 0;
  const list = (title: string, ids: string[]) => !!ids.length && (
    <div><h4 className="font-semibold">{title}</h4><ul className="mt-1 list-disc pl-5">{ids.map((id) => <li key={id}>{id} {requirements.find((r) => r.id === id)?.title}</li>)}</ul></div>
  );
  const about: Record<Step, [string, ReactNode]> = {
    tender: ["Tender", <p>Plain code gets the official notice {notice?.number} from the EU's database and finds {texts} texts with requirements in it. No AI model is used here.</p>],
    reader: ["Reader", requirements.length
      ? <><p>It split {texts} texts into {requirements.length} single questions. Each one goes to its own checker, who does not see the others.</p><ol className="space-y-1">{requirements.map((r) => <li key={r.id}><strong>{r.id}</strong> {r.question}</li>)}</ol></>
      : <p>It splits the texts into single questions that can be answered with yes or no.</p>],
    rule: ["Rule", <><p>No AI model decides here. Plain code does: a must that a file disproves means no. A must that can still be fixed, or that is open, means only if. Otherwise yes.</p>
      {decision && <>{list("Stops the bid", decision.stop)}{list("Can still be fixed or handed in", decision.fix)}{list("Agents could not agree", decision.look)}{!decision.stop.length && !decision.fix.length && !decision.look.length && <p>Nothing stops this bid.</p>}</>}</>],
    writer: ["Writer", <p>It explains the decision in simple words. {page ? `It wrote ${page.summary.length + page.todo.length} sentences. Each one must name the requirements it is based on, or it is not shown.` : ""}</p>],
    you: ["You", <p>{run.approved ? `You approved this on ${date(run.approved.at)}.` : "The run stops here and is saved until you answer. You can approve it, send single answers back, or change them."}</p>],
  };
  return <div className="space-y-4"><h3 className="text-xl font-bold">{about[step][0]}</h3>{made}{about[step][1]}</div>;
}
