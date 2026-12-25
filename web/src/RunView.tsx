// The board of one run: the tender, the decision, every requirement with its argument, and the proof next to it.
import { useEffect, useState, useSyncExternalStore } from "react";
import { Evidence, type Answer } from "./Evidence.tsx";
import { Flow, StepDetails, isStep } from "./Flow.tsx";
import { Button, Problem, ResultPicker, Sign, date, money, result } from "./parts.tsx";
import type { Line, Lot, Requirement, Result, Run } from "./run.ts";

const wideQuery = matchMedia("(min-width: 1080px)");
const useWide = () => useSyncExternalStore((on) => { wideQuery.addEventListener("change", on); return () => wideQuery.removeEventListener("change", on); }, () => wideQuery.matches);

const ANSWERS = { yes: "Bid", no: "Do not bid", only_if: "Bid only if the open points are solved", unknown: "The notice names no requirements" };

// Some buyers write a whole page into this field.
const awardName = (a: Lot["awards"][number]) => (a.type === "price" ? "Price" : [a.text, a.name].find((t) => t && t.length < 50) ?? "Quality");

function TenderHead({ run, recording }: { run: Run; recording: boolean }) {
  const n = run.notice!;
  const lot = n.lots[0];
  const days = lot?.deadline && !recording ? Math.ceil((Date.parse(lot.deadline.slice(0, 10)) - Date.now()) / 86_400_000) : null;
  const value = n.value ?? lot?.value;
  const facts: [string, string][] = [
    ["Buyer", n.buyer],
    ["Worth", value ? money(value, n.currency || lot?.currency) : "Not said"],
    [`Deadline for the ${lot?.deadline_for ?? "offer"}`, lot?.deadline ? date(lot.deadline) + (days === null ? "" : days < 0 ? ", over" : `, ${days} days left`) : "Not said"],
    ["Points for", lot?.awards.filter((a) => a.weight).map((a) => `${awardName(a)} ${a.weight}`).join(", ") || "Not said"],
  ];
  return (
    <header>
      <h1 lang="de" className="max-w-[42ch] text-2xl leading-tight font-extrabold tracking-tight text-pretty max-sm:hyphens-auto sm:text-3xl">{n.title}</h1>
      <dl className="mt-5 grid gap-x-10 gap-y-3 sm:grid-cols-2 xl:grid-cols-[auto_auto_auto_1fr]">
        {facts.map(([k, v]) => <div key={k}><dt className="text-sm text-soft">{k}</dt><dd className="font-semibold">{v}</dd></div>)}
      </dl>
      <a className="mt-3 inline-block underline underline-offset-4" href={`https://ted.europa.eu/en/notice/-/detail/${n.number}`} target="_blank" rel="noreferrer">Read the notice {n.number} on TED</a>
    </header>
  );
}

function DecisionSheet({ run, onPick, onApprove, onResult }: { run: Run; onPick: (id: string) => void; onApprove?: () => void; onResult?: (r: Result) => void }) {
  // The writer may forget to say that a point is open. The button never does.
  const refs = (line: Line) => line.refs.map((id) => {
    const open = run.findings[id] && !run.findings[id].settled;
    return (
      <button key={id} type="button" onClick={() => onPick(id)} aria-label={`Show the proof for ${id}${open ? ", which is still open" : ""}`}
        className={`ml-1 rounded-sm px-1.5 text-sm font-semibold hover:bg-marker hover:text-[#14211d] ${open ? "border border-pencil text-pencil" : "bg-marker/45"}`}>{id}{open && " open"}</button>
    );
  });
  const { page, decision, approved } = run;
  if (!decision) return null;
  return (
    <section aria-label="Decision" className="relative bg-sheet px-5 py-6 shadow-[0_1px_0_var(--line)] sm:px-8 sm:py-8">
      <div className="grid gap-x-12 gap-y-6 lg:grid-cols-[1.2fr_1fr]">
        <div>
          <h2 className="max-w-[24ch] text-2xl leading-snug font-bold text-balance sm:text-3xl">{page?.headline ?? ANSWERS[decision.answer]}</h2>
          <div className="mt-4 max-w-[62ch] space-y-2">{page?.summary.map((l, i) => <p key={i}>{l.text}{refs(l)}</p>)}</div>
        </div>
        <div className="flex flex-col gap-6">
          {!!page?.todo.length && (
            <div>
              <h3 className="font-bold">Before the deadline</h3>
              <ol className="mt-2 max-w-[55ch] list-decimal space-y-2 pl-5 marker:font-semibold">{page.todo.map((l, i) => <li key={i}>{l.text}{refs(l)}</li>)}</ol>
            </div>
          )}
          {approved ? (
            <div className="flex flex-wrap items-center gap-x-8 gap-y-4">
              <p className="stamp w-fit px-5 py-2 text-center text-xl leading-tight font-extrabold">Approved<span className="block text-sm font-semibold">{date(approved.at)}</span></p>
              {onResult && <div><p className="mb-1 text-sm text-soft">What became of it?</p><ResultPicker value={run.result} label="What became of it?" onChange={onResult} /></div>}
            </div>
          ) : onApprove && (
            <div className="flex flex-wrap items-center gap-4">
              <Button look="stamp" onClick={onApprove}>Approve this decision</Button>
              <p className="max-w-[32ch] text-sm text-soft">This only saves your decision. Nothing is sent to the buyer.</p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function Row({ run, need, open, onOpen, children }: { run: Run; need: Requirement; open: boolean; onOpen: () => void; children?: React.ReactNode }) {
  const finding = run.findings[need.id];
  const work = run.working[need.id];
  const talk = work?.talk ?? finding?.talk ?? [];
  const say = !work && finding ? result(finding) : null;
  return (
    <li className={`border-b border-line ${open ? "bg-sheet" : ""}`}>
      <button type="button" onClick={onOpen} aria-expanded={open}
        className="grid w-full grid-cols-[2.2rem_1fr_auto] items-center gap-x-3 gap-y-2 px-3 py-3 text-left hover:bg-sheet sm:grid-cols-[2.2rem_1fr_auto_5.5rem]">
        <span className="text-sm font-semibold text-soft">{need.id}</span>
        <span className="min-w-0">
          <span className="block font-semibold text-pretty">{need.title}</span>
          {work ? <span className="block text-sm text-soft">The {work.agent} {work.text}</span> : !need.must && <span className="block text-sm text-soft">Only for points or information</span>}
        </span>
        <span className="track max-sm:col-start-2 max-sm:row-start-2">
          {talk.map((t, i) => <Sign key={i} turn={t} />)}
          {(work || (!finding && run.going)) && <span className="busy" />}
        </span>
        <span className={`text-right font-bold ${say?.tone ?? ""} max-sm:col-start-3 max-sm:row-start-1`}>{say?.word}</span>
      </button>
      {children && <div className="px-3 pt-2 pb-6">{children}</div>}
    </li>
  );
}

export function RunView({ run, recording, first, onAnswer, onAgain, onDraft, onResult }: {
  run: Run; recording: boolean; first?: string; onAnswer: (a: Answer) => void; onAgain: () => void; onDraft?: (req: string) => void; onResult?: (r: Result) => void;
}) {
  const [picked, setPicked] = useState<string | null>(first ?? null);
  const wide = useWide();
  const needs = run.requirements ?? [];
  const { decision } = run;

  // On a wide screen the proof is never empty: first the first answer, and at the end the first problem.
  const problem = decision && [...decision.stop, ...decision.fix, ...decision.look][0];
  const [touched, setTouched] = useState(!!first);
  const [view, setView] = useState<"list" | "flow">("list");
  const shownId = touched ? picked : wide ? problem ?? Object.keys(run.findings)[0] ?? null : null;
  const pick = (id: string | null) => { setTouched(true); setPicked(id); };
  const need = needs.find((r) => r.id === shownId);
  const jump = (id: string) => { pick(id); requestAnimationFrame(() => document.getElementById("requirements")?.scrollIntoView({ behavior: "smooth", block: "start" })); };
  const here = !!first && !!needs.length;
  useEffect(() => { if (here) document.getElementById("requirements")?.scrollIntoView({ block: "start" }); }, [here]);
  useEffect(() => { if (run.notice) document.title = `${run.notice.title} | Tender team`; }, [run.notice]);

  const checked = needs.filter((r) => run.findings[r.id] && !run.working[r.id]).length;
  const canAnswer = recording ? "recording" : (run.waiting || run.approved) && !run.going ? "yes" : "busy";
  const proof = need ? <Evidence key={need.id} run={run} need={need} canAnswer={canAnswer} onAnswer={onAnswer} onDraft={onDraft} />
    : view === "flow" && isStep(shownId) ? <StepDetails run={run} step={shownId} /> : null;
  if (!run.notice) return run.error ? <Problem>{run.error}</Problem> : <p className="flex items-center gap-3 text-lg"><span className="busy" />Getting the tender from the EU's database</p>;
  return (
    <div className="space-y-8">
      <TenderHead run={run} recording={recording} />
      {run.error && <Problem>{run.error} {!recording && <button type="button" className="ml-2 font-semibold underline underline-offset-4" onClick={onAgain}>Continue</button>}</Problem>}
      <DecisionSheet run={run} onPick={jump} onApprove={run.waiting && !run.going ? () => onAnswer({ approve: true }) : undefined} onResult={onResult} />
      {needs.length ? (
        <div className={`grid items-start gap-8 ${view === "flow" ? "grid-cols-[minmax(0,1fr)] min-[1080px]:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]" : "grid-cols-[minmax(0,1fr)] min-[1080px]:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]"}`}>
          <section id="requirements" className="scroll-mt-4">
            <div className="flex flex-wrap items-baseline justify-between gap-x-6 border-b-2 border-ink pb-2">
              <div className="flex gap-5 text-xl">
                {([["list", `${needs.length} requirements`], ["flow", "Agent flow"]] as const).map(([v, label]) => (
                  <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}
                    className={`-mb-2 min-h-11 border-b-4 pb-1 font-bold ${view === v ? "border-ink" : "border-transparent text-soft hover:text-ink"}`}>{label}</button>
                ))}
              </div>
              <p aria-live="polite" className="text-soft max-sm:order-first max-sm:w-full">{run.now || (checked < needs.length ? `${checked} checked` : `All checked${run.seconds > 3 ? ` in ${Math.round(run.seconds)} seconds` : ""}, $${run.usd.toFixed(2)}`)}</p>
            </div>
            {view === "flow" && <Flow run={run} selected={shownId} onPick={pick} />}
            {view === "flow" && !wide && proof && <div className="border-t-2 border-ink pt-5">{proof}</div>}
            {view === "list" && <ol>
              {needs.map((r) => (
                <Row key={r.id} run={run} need={r} open={r.id === shownId} onOpen={() => pick(!wide && r.id === shownId ? null : r.id)}>
                  {!wide && r.id === shownId ? proof : undefined}
                </Row>
              ))}
            </ol>}
            <Legend />
          </section>
          {wide && <aside aria-label="Proof" className="sticky top-4 max-h-[calc(100dvh-2rem)] overflow-y-auto border-l-2 border-ink py-1 pr-2 pl-8">{proof ?? <p className="text-soft">The proof for each requirement appears here.</p>}</aside>}
        </div>
      ) : run.going ? (
        <section>
          <h2 className="border-b-2 border-ink pb-2 text-xl font-bold">{run.now || "The reader starts"}</h2>
          <ul lang="de">{run.notice.lots.flatMap((l) => l.criteria).slice(0, 12).map((c, i) => (
            <li key={i} className="reading border-b border-line py-3 font-serif" style={{ animationDelay: `${(i % 5) * 0.18}s` }}><p className="line-clamp-2 max-w-[90ch]">{c.text}</p></li>
          ))}</ul>
        </section>
      ) : decision && <p>The buyer writes the requirements only in the tender documents. {run.notice.lots[0]?.documents && <a className="underline underline-offset-4" href={run.notice.lots[0].documents} target="_blank" rel="noreferrer">Open the documents</a>}</p>}
    </div>
  );
}

const Legend = () => (
  <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm text-soft">
    {([["The checker's answer", { by: "checker", text: "", verdict: "met" }], ["The critic agrees", { by: "critic", text: "", agree: true }],
      ["The critic objects", { by: "critic", text: "", agree: false }], ["A quote is wrong", { by: "code", text: "" }], ["You", { by: "person", text: "" }]] as const)
      .map(([label, turn]) => <li key={label} className="flex items-center gap-1.5"><Sign turn={turn} />{label}</li>)}
  </ul>
);
