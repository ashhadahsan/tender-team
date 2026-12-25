import { useCallback, useEffect, useReducer, useRef, useState, type FormEvent } from "react";
import type { Answer } from "./Evidence.tsx";
import { Button, Problem, date, money } from "./parts.tsx";
import { empty, play, step, stream, type Event, type Run } from "./run.ts";
import { RunView } from "./RunView.tsx";

type Status = { ready: boolean; worker: string; critic: string; limit: number; files: string[] };
type Old = { id: string; title: string; buyer: string; approved: boolean; answer?: string };

const reduce = (run: Run, e: Event | "again" | "clear"): Run => (e === "clear" ? empty : e === "again" ? { ...run, going: true, waiting: false, error: "" } : step(run, e));
const why = (e: unknown) => (e instanceof TypeError ? "The server does not answer. Is it running?" : e instanceof Error ? e.message : String(e));

function useRoute() {
  const [at, setAt] = useState(location.hash.slice(1));
  useEffect(() => {
    const on = () => { setAt(location.hash.slice(1)); scrollTo(0, 0); };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return at;
}

function LiveRun({ id }: { id: string }) {
  const [run, send] = useReducer(reduce, empty);
  const stop = useRef<AbortController>(null);
  const go = useCallback(async (answer?: Answer) => {
    stop.current?.abort();
    const mine = (stop.current = new AbortController());
    send("again");
    try { await stream(`./api/runs/${id}/stream`, answer, send, mine.signal); }
    catch (e) { if (!mine.signal.aborted) send({ type: "error", text: why(e) }); }
  }, [id]);
  useEffect(() => { void go(); return () => stop.current?.abort(); }, [go]);
  return <RunView run={run} recording={false} onAnswer={(a) => void go(a)} onAgain={() => void go()} />;
}

function Recording() {
  const [run, send] = useReducer(reduce, empty);
  const [round, setRound] = useState(0);
  const fast = useRef(false);
  useEffect(() => {
    const stop = new AbortController();
    fast.current = false;
    send("clear");
    fetch("./demo.jsonl", { signal: stop.signal }).then((r) => r.text())
      .then((text) => play(text.trim().split("\n").map((l) => JSON.parse(l)), send, stop.signal, () => fast.current))
      .catch((e) => { if (!stop.signal.aborted) send({ type: "error", text: why(e) }); });
    return () => stop.abort();
  }, [round]);
  return (
    <>
      <div className="mb-8 flex flex-wrap items-center gap-x-4 gap-y-2 border-l-4 border-stamp pl-4">
        <p className="max-w-[75ch]">This is a recording of a real run. The tender is real, the company is made up. The checkers use a small, cheap model here, so the critics have work to do.</p>
        {run.waiting ? <button type="button" className="min-h-11 font-semibold underline underline-offset-4" onClick={() => setRound(round + 1)}>Play it again</button>
          : <button type="button" className="min-h-11 font-semibold underline underline-offset-4" onClick={() => { fast.current = true; }}>Skip to the end</button>}
      </div>
      <RunView run={run} recording onAgain={() => setRound(round + 1)}
        onAnswer={() => send({ type: "state", state: { approved: { at: new Date().toISOString() } } })} />
    </>
  );
}

/** What the team does, in one picture: the sentence that asks, the line that answers, and the gap. */
const Specimen = () => (
  <figure className="relative bg-sheet px-6 py-7 sm:px-8" aria-label="Example: the tender asks for 3 million euros of cover, the policy has 2 million.">
    <p className="text-sm font-semibold text-soft">The tender asks</p>
    <p lang="de" className="mt-1 font-serif text-xl leading-relaxed">Berufshaftpflicht mit einer Deckung von mindestens <mark>3.000.000 € für Vermögensschäden</mark></p>
    <p className="mt-6 text-sm font-semibold text-soft">Your file versicherung.md says</p>
    <p lang="de" className="mt-1 font-serif text-xl leading-relaxed"><mark style={{ animationDelay: "0.6s" }}>Vermögensschäden 2.000.000 Euro</mark>, zweifach</p>
    <p className="mt-6 font-semibold text-pencil">1,000,000 euros short. The insurer promised to raise it, so this can still be fixed.</p>
  </figure>
);

const field = "min-h-12 w-full rounded-md border border-ink/35 bg-sheet px-3 py-2 placeholder:text-soft";

function Home() {
  const [status, setStatus] = useState<Status | null | "none">(null);
  const [old, setOld] = useState<Old[]>([]);
  const [error, setError] = useState("");
  const [found, send] = useReducer(reduce, empty);
  useEffect(() => {
    document.title = "Tender team";
    fetch("./api/status").then((r) => (r.ok ? r.json() : Promise.reject())).then(setStatus, () => setStatus("none"));
    fetch("./api/runs").then((r) => (r.ok ? r.json() : [])).then(setOld, () => {});
  }, []);
  const check = async (tender: string) => {
    setError("");
    try {
      const got = await fetch("./api/runs", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ tender }) });
      const body = await got.json();
      if (!got.ok) throw new Error(body.detail);
      location.hash = body.id;
    } catch (e) { setError(why(e)); }
  };
  const look = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const wish = new FormData(e.currentTarget).get("wish");
    send("clear"); send("again");
    try { await stream("./api/scout", { wish }, send, new AbortController().signal); } catch (x) { send({ type: "error", text: why(x) }); }
  };
  const ready = status !== null && status !== "none" && status.ready;
  const looking = found.going && !found.picks && !found.error;
  return (
    <div className="space-y-16">
      <section className="grid items-center gap-x-16 gap-y-10 lg:grid-cols-[1.1fr_1fr]">
        <div>
          <h1 className="max-w-[14ch] text-5xl leading-[1.02] font-extrabold tracking-tight text-balance sm:text-6xl">Can we bid on this tender?</h1>
          <p className="mt-5 max-w-[52ch] text-lg">A team of AI agents checks every requirement against your own documents. A critic tries to prove each answer wrong. You see the proof and decide.</p>
          <div className="mt-7 flex flex-wrap items-center gap-4">
            <Button look="main" className="text-lg" onClick={() => { location.hash = "demo"; }}>Watch a recorded run</Button>
            <p className="text-soft">Half a minute, no key needed</p>
          </div>
        </div>
        <Specimen />
      </section>
      {status === "none" && <p className="max-w-[65ch] border-t-2 border-ink pt-8 text-lg">This page only plays the recording. To check your own tenders against your own documents, <a className="font-semibold underline underline-offset-4" href="https://github.com/ashhadahsan/tender-team">get the project on GitHub</a>. It runs on your computer.</p>}
      {status !== null && status !== "none" && !ready && <Problem>There is no key for an AI model yet. Put one into the file .env and start the server again. The recording works without it.</Problem>}
      {ready && (
        <section className="grid gap-x-16 gap-y-10 border-t-2 border-ink pt-8 lg:grid-cols-2">
          <form onSubmit={(e) => { e.preventDefault(); void check(String(new FormData(e.currentTarget).get("tender"))); }}>
            <h2 className="text-2xl font-bold">Check a tender</h2>
            <label htmlFor="tender" className="mt-2 block text-soft">Its number or link from ted.europa.eu</label>
            <div className="mt-3 flex gap-3 max-sm:flex-col"><input id="tender" name="tender" required placeholder="893285-2026" className={field} /><Button look="main" type="submit" className="shrink-0">Check it</Button></div>
            {error && <p role="alert" className="mt-2 text-pencil">{error}</p>}
          </form>
          <form onSubmit={look}>
            <h2 className="text-2xl font-bold">Find tenders that fit</h2>
            <label htmlFor="wish" className="mt-2 block text-soft">What are you looking for? You can leave it empty.</label>
            <div className="mt-3 flex gap-3 max-sm:flex-col"><input id="wish" name="wish" placeholder="Apps for cities, up to 500,000 euros" className={field} /><Button type="submit" className="shrink-0" disabled={looking}>Look for them</Button></div>
            {looking && <p aria-live="polite" className="mt-3 flex items-center gap-3 text-soft"><span className="busy" />{found.now}</p>}
            {found.error && <p role="alert" className="mt-2 text-pencil">{found.error}</p>}
          </form>
          {found.picks && (
            <div className="lg:col-span-2">
              <h2 className="border-b border-line pb-2 font-bold">{found.picks.length ? `${found.picks.length} tenders for you` : "Nothing that fits right now. Try other words."}</h2>
              <ol>{found.picks.map((p) => (
                <li key={p.number} className="grid gap-x-8 gap-y-3 border-b border-line py-5 md:grid-cols-[4rem_1fr_auto] md:items-start">
                  <p className="text-2xl font-extrabold">{p.fit}<span className="text-sm font-semibold text-soft">%</span></p>
                  <div>
                    <h3 lang="de" className="text-lg font-bold text-pretty hyphens-auto">{p.title}</h3>
                    <p className="text-soft">{p.buyer}, until {date(p.deadline) || "an unknown date"}{p.value ? `, ${money(p.value)}` : ""}</p>
                    <p className="mt-2 max-w-[70ch]">{p.why}</p>
                    <p className="mt-1 max-w-[70ch]"><strong className="text-pencil">Watch out:</strong> {p.risk}</p>
                  </div>
                  <Button onClick={() => void check(p.number)}>Check it</Button>
                </li>
              ))}</ol>
            </div>
          )}
        </section>
      )}
      {!!old.length && (
        <section>
          <h2 className="border-b-2 border-ink pb-2 text-xl font-bold">Your runs</h2>
          <ul>{old.map((r) => (
            <li key={r.id} className="border-b border-line"><a href={`#${r.id}`} className="flex items-baseline justify-between gap-x-6 px-3 py-3 hover:bg-sheet">
              <span lang="de" className="min-w-0 font-semibold text-pretty">{r.title}<span className="block text-sm font-normal text-soft">{r.buyer}</span></span>
              <span className={`shrink-0 ${r.approved ? "font-semibold text-stamp" : "text-soft"}`}>{r.approved ? "Approved" : r.answer ? "Waits for you" : "Not finished"}</span>
            </a></li>
          ))}</ul>
        </section>
      )}
      {status !== null && status !== "none" && <p className="text-soft">The agents can read {status.files.length} files of your company and cannot change anything. One run may cost at most ${status.limit.toFixed(2)}.</p>}
    </div>
  );
}

export function App() {
  const at = useRoute();
  return (
    <div className="mx-auto max-w-[1360px] px-4 pb-20 sm:px-8">
      <nav className="mb-10 flex items-center justify-between gap-4 py-5">
        <a href="#" className="text-lg font-extrabold"><span className="bg-marker px-1.5 py-0.5 text-[#14211d]">Tender</span> team</a>
        {at && <a href="#" className="font-semibold underline underline-offset-4">Check another tender</a>}
      </nav>
      <main>{at === "demo" ? <Recording /> : at ? <LiveRun key={at} id={at} /> : <Home />}</main>
    </div>
  );
}
