// What came out of all checks: the points that can still be solved, and the numbers.
import { useEffect, useState, type ReactNode } from "react";
import { DECISIONS, Problem, RESULTS, ResultPicker, date, left, money, why } from "./parts.tsx";
import { call, type Decision, type Result } from "./run.ts";

export type Tender = {
  id: string; number: string; title: string; buyer: string; deadline: string; value: number | null;
  answer: Decision["answer"] | null; approved: boolean; result: Result; open: number;
};
type OpenPoint = { run: string; tender: string; buyer: string; deadline: string; req: string; title: string; reason: string; fix: string; unsure: boolean; drafted: boolean };
type Numbers = {
  checked: number; possible: number; sent: number; won: number; lost: number; win_rate: number | null; soon: number; won_eur: number; waiting_eur: number;
  gaps: { kind: string; tenders: string[] }[]; answers: number; changed_by_team: number; wrong_quotes: number; answers_seen: number; changed_by_you: number; solved: number;
  usd: number; usd_each: number | null;
};
type Log = { at: string; run: string; who: string; what: string; text: string; tender: string };
export type Everything = { tenders: Tender[]; problems: OpenPoint[]; numbers: Numbers; log: Log[]; example?: boolean };

/** The whole record. Without a server there is only the made-up example. */
export function useRecord(): { all: Everything | null; error: string; load: () => void } {
  const [all, setAll] = useState<Everything | null>(null);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  useEffect(() => {
    fetch("./api/record").then((r) => call<Everything>(r.status === 404 ? "./example.json" : "./api/record")).then(setAll, (e) => setError(why(e)));
  }, [round]);
  return { all, error, load: () => setRound((r) => r + 1) };
}

const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const Example = () => <p className="border-l-4 border-stamp pl-4">This is an example. The company, the tenders and the results are made up. Your own numbers appear here when you run the project on your computer.</p>;
const Title = ({ children }: { children: ReactNode }) => <h1 className="max-w-[24ch] text-4xl leading-[1.05] font-extrabold tracking-tight text-balance sm:text-5xl">{children}</h1>;
const Heading = ({ children }: { children: ReactNode }) => <h2 className="border-b-2 border-ink pb-2 text-xl font-bold">{children}</h2>;
const Empty = ({ children }: { children: ReactNode }) => <p className="max-w-[60ch] text-lg">{children} <a href="#" className="font-semibold underline underline-offset-4">Check a tender</a></p>;

export function Problems({ all }: { all: Everything }) {
  const runs = [...new Set(all.problems.map((p) => p.run))];
  return (
    <div className="space-y-10">
      {all.example && <Example />}
      <Title>{all.problems.length ? `${count(all.problems.length, "point")} can still be solved` : "Nothing to solve right now"}</Title>
      {!all.problems.length && <Empty>When a tender asks for something you cannot prove yet, it appears here until the deadline.</Empty>}
      {runs.map((run) => {
        const points = all.problems.filter((p) => p.run === run);
        const { tender, buyer, deadline } = points[0]!;
        return (
          <section key={run}>
            <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-b-2 border-ink pb-2">
              <h2 lang="de" className="min-w-0 max-w-[60ch] text-xl font-bold text-pretty">{tender}<span className="block text-base font-normal text-soft">{buyer}</span></h2>
              <p className="font-semibold">{left(deadline)}<span className="ml-2 font-normal text-soft">{date(deadline)}</span></p>
            </div>
            <ul>{points.map((p) => {
              const inside = <>
                <span className="text-sm font-semibold text-soft">{p.req}</span>
                <span className="min-w-0"><span className="block font-semibold">{p.title}</span>
                  <span className="mt-0.5 block max-w-[75ch]">{p.reason}</span>
                  {p.fix && <span className="mt-1.5 block max-w-[75ch]"><strong>What you can do:</strong> {p.fix}</span>}</span>
                <span className="font-semibold text-stamp underline decoration-2 underline-offset-4 max-sm:col-start-2">{p.drafted ? "Open the paper" : p.unsure ? "Decide it" : "Solve it"}</span>
              </>;
              const look = "grid grid-cols-[2.2rem_1fr] gap-x-3 gap-y-2 px-3 py-4 sm:grid-cols-[2.2rem_1fr_auto]";
              return <li key={p.req} className="border-b border-line">{all.example ? <div className={look}>{inside}</div> : <a href={`#${run}/${p.req}`} className={`${look} hover:bg-sheet`}>{inside}</a>}</li>;
            })}</ul>
          </section>
        );
      })}
    </div>
  );
}

const Tile = ({ label, value, more }: { label: string; value: string; more: string }) => (
  <div className="bg-sheet px-4 py-4 sm:px-5"><dt className="font-semibold">{label}</dt><dd className="mt-1 text-3xl font-extrabold tracking-tight sm:text-4xl">{value}</dd><dd className="mt-1 text-sm text-soft">{more}</dd></div>
);

/** One bar with its name and number next to it, so nobody has to read an axis. */
const Bar = ({ label, value, most, opens = false }: { label: string; value: number; most: number; opens?: boolean }) => (
  <span className="grid min-h-9 w-full grid-cols-[minmax(0,8.5rem)_1fr_2rem] items-center gap-3 py-1.5 text-left sm:grid-cols-[minmax(0,12rem)_1fr_2.5rem]">
    <span className="flex items-baseline gap-2 text-pretty">{opens && <svg viewBox="0 0 8 10" className="h-2.5 w-2 shrink-0 text-soft transition-transform group-open:rotate-90" aria-hidden="true"><path d="M1 1l6 4-6 4z" fill="currentColor" /></svg>}{label}</span>
    <span className="h-5 rounded-r-[4px] bg-ink" style={{ width: `${Math.max((value / Math.max(most, 1)) * 100, value ? 2 : 0)}%` }} />
    <span className="text-right font-bold tabular-nums">{value}</span>
  </span>
);

const SAID: Record<string, string> = { checked: "checked it", approved: "approved the decision", "looked again": "had a point checked again", draft: "had a paper written", result: "saved the result", file: "added a company file" };
const words = (x: Log) => x.what === "result" ? RESULTS[x.text as Result] : x.what === "checked" || x.what === "approved" ? DECISIONS[x.text as Decision["answer"]] : x.text;

export function Record({ all, onChange }: { all: Everything; onChange: () => void }) {
  const [error, setError] = useState("");
  const n = all.numbers;
  const decided = n.won + n.lost;
  const percent = (a: number, b: number) => (b ? `${Math.round((a / b) * 100)}%` : "–");
  const save = (id: string, result: Result) => call(`./api/runs/${id}/result`, "POST", { result }).then(() => { setError(""); onChange(); }, (e) => setError(why(e)));
  if (!n.checked) return <div className="space-y-6"><Title>No finished check yet</Title><Empty>Your win rate, your costs and what stops you most appear here after the first one.</Empty></div>;
  return (
    <div className="space-y-12">
      {all.example && <Example />}
      <Title>{decided ? `You won ${n.won} of ${count(decided, "decided offer")}` : `${count(n.checked, "tender")} checked, no result yet`}</Title>
      <dl className="grid gap-px overflow-hidden border border-line bg-line grid-cols-2 xl:grid-cols-4">
        <Tile label="Win rate" value={n.win_rate === null ? "–" : percent(n.won, decided)} more={n.won_eur ? `${money(n.won_eur)} won` : decided ? "The buyers did not say what they are worth" : "Needs a first won or lost offer"} />
        <Tile label="Waiting for the buyer" value={String(n.sent - decided)} more={n.waiting_eur ? `Worth ${money(n.waiting_eur)}` : "Offers sent, no answer yet"} />
        <Tile label="Deadline in 14 days" value={String(n.soon)} more="Possible, but no offer sent yet" />
        <Tile label="AI cost per tender" value={n.usd_each === null ? "–" : `$${n.usd_each.toFixed(2)}`} more={`$${n.usd.toFixed(2)} in total`} />
      </dl>
      <div className="grid gap-x-16 gap-y-12 lg:grid-cols-2">
        <section>
          <Heading>From check to win</Heading>
          <div className="mt-3">{([["Checked", n.checked], ["A bid is possible", n.possible], ["Offer sent", n.sent], ["Won", n.won]] as const).map(([l, v]) => <Bar key={l} label={l} value={v} most={n.checked} />)}</div>
        </section>
        <section>
          <Heading>What stops you most</Heading>
          {!!n.solved && <p className="mt-3">You solved {count(n.solved, "point")} after the first check.</p>}
          {n.gaps.length ? <div className="mt-3">{n.gaps.slice(0, 6).map((g) => (
            <details key={g.kind} className="group">
              <summary className="cursor-pointer list-none hover:bg-sheet [&::-webkit-details-marker]:hidden"><Bar opens label={g.kind} value={g.tenders.length} most={n.checked} /></summary>
              <ul lang="de" className="mb-3 ml-1 border-l-2 border-line pl-4 text-soft">{g.tenders.map((t, i) => <li key={i}>{t}</li>)}</ul>
            </details>
          ))}<p className="mt-2 text-sm text-soft">Number of tenders. Open a line to see which ones.</p></div> : <p className="mt-3">Nothing so far. You fulfilled every requirement that counts.</p>}
        </section>
      </div>
      <section>
        <Heading>Can you trust the agents?</Heading>
        <div className="mt-4 grid gap-x-12 gap-y-5 md:grid-cols-3">
          <p><strong className="block text-2xl">{n.answers_seen ? `${n.changed_by_you} of ${n.answers_seen}` : "–"}</strong>answers you corrected by hand. Only decisions you approved count here, because only there you looked.</p>
          <p><strong className="block text-2xl">{n.changed_by_team} of {n.answers}</strong>answers the team corrected itself, after the critic or the automatic check found a mistake.</p>
          <p><strong className="block text-2xl">{n.wrong_quotes}</strong>{n.wrong_quotes === 1 ? "answer" : "answers"} came with a quote that was in no file. The automatic check stopped {n.wrong_quotes === 1 ? "it" : "them"}.</p>
        </div>
      </section>
      <section>
        <Heading>Every tender</Heading>
        {error && <div className="mt-3"><Problem>{error}</Problem></div>}
        <ul>{all.tenders.map((t) => (
          <li key={t.id} className="flex flex-wrap items-center gap-x-5 gap-y-2 border-b border-line px-3 py-3 md:grid md:grid-cols-[1fr_10rem_8rem_13rem] md:gap-x-6">
            <span lang="de" className="w-full min-w-0 text-pretty">{all.example ? <strong className="font-semibold">{t.title}</strong> : <a href={`#${t.id}`} className="font-semibold underline decoration-line underline-offset-4 hover:decoration-ink">{t.title}</a>}
              <span className="block text-sm text-soft">{t.buyer}{t.value ? `, ${money(t.value)}` : ""}</span></span>
            <span>{date(t.deadline)}</span>
            <span className="font-semibold">{t.answer ? DECISIONS[t.answer] : "Not finished"}</span>
            {t.approved && !all.example ? <ResultPicker value={t.result} label={`Result of ${t.title}`} onChange={(r) => void save(t.id, r)} />
              : <span className={t.result === "won" ? "font-semibold text-good" : "text-soft"}>{t.approved ? RESULTS[t.result] : "Waits for your approval"}</span>}
          </li>
        ))}</ul>
      </section>
      {!!all.log.length && (
        <section>
          <Heading>What happened</Heading>
          <ol>{all.log.slice(0, 20).map((x, i) => (
            <li key={i} className="grid gap-x-6 border-b border-line px-3 py-2.5 sm:grid-cols-[10rem_1fr]">
              <time dateTime={x.at} className="text-soft">{new Date(x.at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</time>
              <span className="min-w-0"><strong className="font-semibold">{x.who === "you" ? "You" : x.who}</strong> {SAID[x.what] ?? x.what}{words(x) ? `: ${words(x)}` : ""}{x.tender && <span lang="de" className="block truncate text-sm text-soft">{x.tender}</span>}</span>
            </li>
          ))}</ol>
        </section>
      )}
    </div>
  );
}
