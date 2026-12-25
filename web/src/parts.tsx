// The small parts that more than one screen uses.
import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { Finding, Result, Turn, Verdict } from "./run.ts";

export const WORDS: Record<Verdict, string> = { met: "Met", not_met: "Not met", missing: "No proof" };

export const RESULTS: Record<Result, string> = { open: "Not sent yet", submitted: "Offer sent", won: "Won", lost: "Lost", skipped: "No offer" };
export const DECISIONS = { yes: "Bid", no: "Do not bid", only_if: "Bid if solved", unknown: "Not clear" };
export const field = "min-h-12 w-full rounded-md border border-ink/35 bg-sheet px-3 py-2 placeholder:text-soft";
export const why = (e: unknown) => (e instanceof TypeError ? "The server does not answer. Is it running?" : e instanceof Error ? e.message : String(e));
export const daysLeft = (iso: string) => Math.ceil((Date.parse(iso.slice(0, 10)) - Date.now()) / 86_400_000);
export const left = (iso: string) => { const d = daysLeft(iso); return !iso ? "No deadline known" : d < 0 ? "Over" : d === 0 ? "Today" : d === 1 ? "1 day left" : `${d} days left`; };

/** What became of a tender. It can be changed later, because people click the wrong thing. */
export const ResultPicker = ({ value, label, onChange }: { value: Result; label: string; onChange: (r: Result) => void }) => (
  <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value as Result)}
    className={`min-h-11 rounded-md border bg-sheet px-2 py-1.5 font-semibold ${value === "won" ? "border-good text-good" : value === "open" ? "border-ink/35 text-soft" : "border-ink/35"}`}>
    {(Object.keys(RESULTS) as Result[]).map((r) => <option key={r} value={r}>{RESULTS[r]}</option>)}
  </select>
);

/** What a person needs to know about a checked requirement, in one or two words. */
export function result(f: Finding): { word: string; tone: string } {
  if (!f.settled) return { word: "Open", tone: "text-pencil" };
  if (f.verdict === "met") return { word: "Met", tone: "text-good" };
  return { word: f.fix ? "Fixable" : WORDS[f.verdict], tone: "text-pencil" };
}

const paths = { yes: "M5 11.5l4 4L17 7", no: "M6 6l10 10M16 6L6 16", ask: "M8 8.2a3 3 0 115 2.3c-1.2.8-2 1.3-2 2.5M11 16.2v.1", wave: "M3 14c2-6 4-6 5.500-2s3 4 5-1 3.500-4 5.500-1" };
const Stroke = ({ d, width = 2.4 }: { d: string; width?: number }) => (
  <svg viewBox="0 0 22 22" className="size-full" aria-hidden="true">
    <path d={d} fill="none" stroke="currentColor" strokeWidth={width} strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const verdictSign: Record<Verdict, string> = { met: paths.yes, not_met: paths.no, missing: paths.ask };

export function sayWho(t: Turn): string {
  if (t.by === "checker") return `Checker: ${WORDS[t.verdict ?? "missing"].toLowerCase()}`;
  if (t.by === "critic") return t.agree ? "Critic agrees" : "Critic objects";
  return t.by === "code" ? "Automatic check found a mistake" : t.via ? `${t.via}, not you` : "You";
}

/** One turn of the argument: circle is the checker, bare pencil is the critic, square is code, violet is the person. */
export function Sign({ turn }: { turn: Turn }) {
  const { by, verdict = "missing", agree } = turn;
  const look = by === "checker" ? `rounded-full text-sheet ${verdict === "met" ? "bg-good" : verdict === "missing" ? "bg-soft" : "bg-pencil"}`
    : by === "critic" ? (agree ? "text-soft" : "text-pencil")
    : by === "code" ? "rounded-[3px] border-2 border-pencil text-pencil"
    : "rounded-[3px] bg-stamp text-sheet";
  const d = by === "checker" ? verdictSign[verdict] : by === "critic" ? (agree ? paths.yes : paths.wave) : by === "code" ? paths.no : "M6 11h10";
  return <span className={`sign ${look}`} title={sayWho(turn)}><Stroke d={d} width={by === "critic" ? 2.8 : 2.4} /></span>;
}

export function Button({ look = "plain", className = "", ...rest }: { look?: "main" | "plain" | "stamp" } & ButtonHTMLAttributes<HTMLButtonElement>) {
  const looks = {
    main: "bg-ink text-sheet enabled:hover:bg-ink/85",
    stamp: "bg-stamp text-sheet enabled:hover:bg-stamp/85",
    plain: "border border-ink/35 enabled:hover:border-ink enabled:hover:bg-ink/5",
  };
  return <button type="button" className={`min-h-11 rounded-md px-4 py-2 font-semibold transition-colors disabled:opacity-45 ${looks[look]} ${className}`} {...rest} />;
}

export const Problem = ({ children }: { children: ReactNode }) => (
  <p role="alert" className="border-l-4 border-pencil bg-sheet px-4 py-3">{children}</p>
);

export const date = (iso: string) => iso ? new Date(`${iso.slice(0, 10)}T12:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }) : "";
export const money = (value: number, currency = "EUR") => new Intl.NumberFormat("en-GB", { style: "currency", currency: currency || "EUR", maximumFractionDigits: 0 }).format(value);
