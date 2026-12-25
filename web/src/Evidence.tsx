// One requirement: what the tender asks, what the company can show, and how the agents argued about it.
import { useEffect, useRef, useState } from "react";
import { blocks, pieces } from "./marks.ts";
import { Button, Sign, WORDS, result, sayWho } from "./parts.tsx";
import type { Draft, Requirement, Run, Verdict } from "./run.ts";

export type Answer = { approve?: boolean; notes?: Record<string, string>; verdicts?: Record<string, Verdict> };

/** Moves the marked line into view inside its own box, without moving the page. */
function useShowMark(key: string) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const mark = box.current?.querySelector("mark");
    if (box.current && mark) box.current.scrollTop = mark.getBoundingClientRect().top - box.current.getBoundingClientRect().top + box.current.scrollTop - 48;
  }, [key]);
  return box;
}

const paper = "max-h-72 overflow-y-auto border border-line bg-sheet px-4 py-3 font-serif text-[1.02rem] leading-relaxed";

function TenderText({ run, need }: { run: Run; need: Requirement }) {
  const text = need.at === null ? need.quotes.join("\n") : run.notice?.lots.find((l) => l.id === need.lot)?.criteria[need.at]?.text ?? "";
  const box = useShowMark(need.id);
  return (
    <section>
      <h4 className="mb-1.5 text-sm font-semibold text-soft">The tender asks</h4>
      <div ref={box} lang="de" className={`${paper} hyphens-auto whitespace-pre-line`} tabIndex={0}>
        {pieces(text, need.quotes).map((p, i) => (p.marked ? <mark key={i}>{p.text}</mark> : p.text))}
      </div>
      {!need.quote_ok && <p className="mt-1.5 text-sm text-pencil">These words are not in the tender exactly like this. Please compare them yourself.</p>}
    </section>
  );
}

function CompanyFile({ run, file, quotes }: { run: Run; file: string; quotes: string[] }) {
  const box = useShowMark(file + quotes.join());
  return (
    <section>
      <h4 className="mb-1.5 text-sm font-semibold text-soft">Your file {file} says</h4>
      {run.by[file] && <p className="mb-1.5 max-w-[65ch] text-sm font-semibold text-pencil">{run.by[file]} added this file, not you. Compare it with the real paper before you approve.</p>}
      <div ref={box} lang="de" className={paper} tabIndex={0}>
        {blocks(run.files[file] ?? "", quotes).map((b, i) => {
          const text = (cell: string) => (b.marked && cell ? <mark>{cell}</mark> : cell);
          if (b.kind === "row") return <div key={i} style={{ gridTemplateColumns: `repeat(${b.cells.length}, minmax(0, 1fr))` }} className="grid gap-x-4 border-b border-line py-1 text-[0.95rem] hyphens-auto">{b.cells.map((c, j) => <span key={j}>{text(c)}</span>)}</div>;
          if (b.kind === "title") return <p key={i} className="pt-2 pb-1 font-semibold first:pt-0">{text(b.cells[0]!)}</p>;
          return <p key={i} className={b.kind === "point" ? "ml-4 list-item list-disc" : ""}>{text(b.cells[0]!)}</p>;
        })}
      </div>
    </section>
  );
}

/** The paper that can solve the problem. The person fills the gaps, signs it and sends it. */
function Paper({ draft }: { draft: Draft }) {
  const [copied, setCopied] = useState(false);
  if (draft.kind === "none") return <p className="max-w-[65ch]"><strong>No paper can solve this.</strong> {draft.text}</p>;
  const copy = () => navigator.clipboard.writeText(draft.kind === "email" ? `${draft.title}\n\n${draft.text}` : draft.text).then(() => setCopied(true), () => {});
  return (
    <div className="space-y-3">
      <p>{draft.kind === "email" ? "An email" : "A statement"} for: <strong>{draft.to}</strong></p>
      <div lang="de" className={`${paper} max-h-96 whitespace-pre-line`} tabIndex={0}>
        <p className="mb-3 font-semibold">{draft.title}</p>
        {draft.text.split(/(\[[^\]]+\])/).map((p, i) => (i % 2 ? <strong key={i} className="font-semibold text-pencil">{p}</strong> : p))}
      </div>
      {!!draft.check.length && <p className="text-pencil">This is in none of your files, please check it: {draft.check.join(", ")}</p>}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2"><Button onClick={() => void copy()}>{copied ? "Copied" : "Copy the text"}</Button><span className="text-sm text-soft">{draft.kind === "email" ? "Read it before you send it." : "Only sign it if every word is true."} The agents send nothing.</span></div>
    </div>
  );
}

export function Evidence({ run, need, canAnswer, onAnswer, onDraft }: {
  run: Run; need: Requirement; canAnswer: "yes" | "busy" | "recording"; onAnswer: (a: Answer) => void; onDraft?: (req: string) => void;
}) {
  const [note, setNote] = useState("");
  const finding = run.findings[need.id];
  const work = run.working[need.id];
  const talk = work?.talk ?? finding?.talk ?? [];
  const shown = work ? undefined : finding;
  const files = [...new Set(shown?.proofs.map((p) => p.file))];
  const say = shown && result(shown);
  return (
    <div className="space-y-5">
      <header>
        <h3 className="text-xl font-bold text-balance">{need.title}</h3>
        <p className="mt-1 max-w-[65ch] text-soft">{need.question}</p>
      </header>
      {shown && say && (
        <div>
          <p className="max-w-[65ch]"><strong className={say.tone}>{say.word}.</strong> {shown.reason}</p>
          {shown.fix && <p className="mt-2 max-w-[65ch]"><strong>What you can do:</strong> {shown.fix}</p>}
        </div>
      )}
      {shown && run.result === "open" && (shown.verdict !== "met" || !shown.settled) && (onDraft || run.drafts[need.id]) && (
        <section className="space-y-3 border-l-4 border-stamp pl-4">
          <h4 className="font-bold">Solve it</h4>
          {run.drafts[need.id] && <Paper draft={run.drafts[need.id]!} />}
          {onDraft && <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <Button look={run.drafts[need.id] ? "plain" : "stamp"} disabled={canAnswer !== "yes"} onClick={() => onDraft(need.id)}>{run.drafts[need.id] ? "Write it again" : "Write the paper for it"}</Button>
            {!run.drafts[need.id] && <span className="max-w-[40ch] text-sm text-soft">An agent writes the statement or the email that helps most, only with facts from your files.</span>}
          </div>}
        </section>
      )}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
        <TenderText run={run} need={need} />
        {files.map((f) => <CompanyFile key={f} run={run} file={f} quotes={shown!.proofs.filter((p) => p.file === f).map((p) => p.quote)} />)}
        {shown && !files.length && <p className="border border-dashed border-line px-4 py-3 text-soft">No file of the company says anything about this.</p>}
      </div>
      {!!talk.length && (
        <section>
          <h4 className="mb-2 text-sm font-semibold text-soft">How the agents came to this</h4>
          <ol className="space-y-3">
            {talk.map((t, i) => (
              <li key={i} className="flex gap-3">
                <Sign turn={t} />
                <p className="max-w-[60ch]"><strong>{sayWho(t)}.</strong> {t.text === "Agrees." ? "" : t.text}</p>
              </li>
            ))}
          </ol>
        </section>
      )}
      {work && <p className="flex items-center gap-3 text-soft"><span className="busy" />The {work.agent} {work.text}</p>}
      {shown && run.result === "open" && !(canAnswer === "recording" && run.approved) && (
        <form className="border-t border-line pt-4" onSubmit={(e) => { e.preventDefault(); onAnswer({ notes: { [need.id]: note } }); setNote(""); }}>
          <label className="font-semibold" htmlFor={`note-${need.id}`}>{shown.verdict === "met" && shown.settled ? "You see it differently?" : "Solved, or you see it differently?"}</label>
          {canAnswer === "recording" ? <p className="mt-1 text-soft">This is a recording. In your own run you can send an answer back with a note, or change it.</p> : (
            <>
              <textarea id={`note-${need.id}`} rows={2} value={note} onChange={(e) => setNote(e.target.value)} disabled={canAnswer === "busy"}
                placeholder="For example: the insurer confirmed 3 million yesterday, the letter is in the files"
                className="mt-2 w-full rounded-md border border-ink/35 bg-sheet px-3 py-2 placeholder:text-soft" />
              <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-2">
                <Button type="submit" disabled={canAnswer === "busy" || !note.trim()}>Check again with this note</Button>
                <span className="text-soft">or change it to</span>
                {(Object.keys(WORDS) as Verdict[]).filter((v) => v !== shown.verdict || !shown.settled).map((v) => (
                  <button key={v} type="button" disabled={canAnswer === "busy"} onClick={() => onAnswer({ verdicts: { [need.id]: v } })}
                    className="min-h-11 font-semibold text-stamp underline decoration-2 underline-offset-4 disabled:opacity-45">{WORDS[v]}</button>
                ))}
              </div>
            </>
          )}
        </form>
      )}
    </div>
  );
}
