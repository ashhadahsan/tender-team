// The company's documents: drop files in, look at the text the agents get, throw a file out.
import { useEffect, useState, type FormEvent } from "react";
import { Button, Problem, field, why } from "./parts.tsx";
import { call } from "./run.ts";

type Files = { own: boolean; files: Record<string, string>; by: Record<string, string> };
type Added = { name: string; text: string; scan: boolean };

const WANTED: [string, string][] = [
  ["What you do", "Services, usual size of your orders, what you do not do. The scout needs it to find tenders that fit."],
  ["Trade register", "The extract, not older than some months."],
  ["Insurance", "The confirmation with the sums for people, things and money, and its end date."],
  ["Turnover", "The last three years, also for your main field alone."],
  ["References", "Three or more projects: client, what you did, value, start and end, contact."],
  ["Your team", "Number of people per year, their skills and certificates."],
  ["Certificates", "ISO 9001, ISO 27001 and others, with their end dates."],
  ["Statements", "What you signed already: taxes paid, no reasons for exclusion, minimum wage."],
];

export function CompanyPage() {
  const [now, setNow] = useState<Files | null>(null);
  const [busy, setBusy] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [scans, setScans] = useState<string[]>([]);
  const [over, setOver] = useState(false);
  const load = () => call<Files>("./api/company").then(setNow, (e) => setErrors([why(e)]));
  useEffect(() => { document.title = "Your company | Tender team"; void load(); }, []);

  const add = async (files: File[]) => {
    setErrors([]);
    for (const [i, f] of files.entries()) {
      setBusy(`Reading ${f.name}${files.length > 1 ? `, ${i + 1} of ${files.length}` : ""}`);
      try {
        const got = await call<Added>(`./api/company/${encodeURIComponent(f.name)}`, "PUT", f);
        setScans((s) => (got.scan ? [...s.filter((x) => x !== got.name), got.name] : s.filter((x) => x !== got.name)));
      } catch (e) { setErrors((all) => [...all, why(e)]); }
    }
    setBusy("");
    await load();
  };
  const write = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const { name, text } = Object.fromEntries(new FormData(form));
    try { await call("./api/company", "POST", { name, text }); form.reset(); setErrors([]); await load(); } catch (x) { setErrors([why(x)]); }
  };
  const remove = (name: string) => call<Files>(`./api/company/${encodeURIComponent(name)}`, "DELETE").then(setNow, (e) => setErrors([why(e)]));

  const names = Object.keys(now?.files ?? {});
  return (
    <div className="space-y-12">
      <div>
        <h1 className="max-w-[22ch] text-4xl leading-[1.05] font-extrabold tracking-tight text-balance sm:text-5xl">{now?.own ? "What the agents know about your company" : "Give the agents your company's papers"}</h1>
        <p className="mt-4 max-w-[65ch] text-lg">The agents answer only with what is in these files, and they show you the line. What is not in here counts as "no proof".</p>
      </div>
      <div className="grid gap-x-16 gap-y-12 lg:grid-cols-[1.15fr_1fr]">
        <div className="space-y-8">
          <label onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); if (!busy) void add([...e.dataTransfer.files]); }}
            className={`flex min-h-44 cursor-pointer flex-col items-center justify-center gap-2 border-2 border-dashed px-6 py-8 text-center focus-within:outline-3 focus-within:outline-stamp ${over ? "border-stamp bg-stamp/10" : "border-ink/40 bg-sheet hover:border-ink"}`}>
            <input type="file" multiple disabled={!!busy} accept=".pdf,.docx,.xlsx,.txt,.md,.csv,.png,.jpg,.jpeg" className="sr-only"
              onChange={(e) => { const files = [...(e.target.files ?? [])]; e.target.value = ""; void add(files); }} />
            {busy ? <span className="flex items-center gap-3 text-lg font-semibold" aria-live="polite"><span className="busy" />{busy}</span> : <>
              <span className="text-xl font-bold">Drop your files here, or click to choose them</span>
              <span className="text-soft">PDF, Word, Excel, text, or a photo. Several at once is fine.</span></>}
          </label>
          {errors.map((e) => <Problem key={e}>{e}</Problem>)}
          {!!scans.length && <Problem>An AI model read {scans.join(" and ")} from a scan. Open {scans.length > 1 ? "them" : "it"} below and compare the numbers with the paper, because the agents will trust them.</Problem>}
          <section>
            <h2 className="border-b-2 border-ink pb-2 text-xl font-bold">{now?.own ? `${names.length} ${names.length === 1 ? "file" : "files"}` : "The example company"}</h2>
            {now && !now.own && <p className="py-3 text-soft">Muster Digital GmbH is made up. The agents use it until you add your first own file.</p>}
            {names.map((name) => (
              <details key={name} className="border-b border-line">
                <summary className="flex min-h-12 cursor-pointer items-center justify-between gap-4 px-3 hover:bg-sheet"><span className="min-w-0 truncate font-semibold">{name.replace(/\.md$/, "")}</span>{now!.own && now!.by[name] && <span className="shrink-0 text-sm font-semibold text-pencil">Added by {now!.by[name]}</span>}<span className="shrink-0 text-sm text-soft">What the agents read</span></summary>
                <pre lang="de" className="max-h-80 overflow-auto bg-sheet px-4 py-3 font-serif text-[1rem] whitespace-pre-wrap">{now!.files[name]}</pre>
                {now!.own && <button type="button" onClick={() => void remove(name)} className="min-h-11 px-3 font-semibold text-pencil underline underline-offset-4">Remove this file</button>}
              </details>
            ))}
          </section>
          <form onSubmit={write} className="space-y-3">
            <h2 className="text-xl font-bold">No paper for it? Write it down</h2>
            <input name="name" required aria-label="Name" placeholder="Name, for example Turnover" className={field} />
            <textarea name="text" required rows={4} aria-label="Text" placeholder={"2025: 1.240.000 Euro\n2024: 980.000 Euro\n2023: 850.000 Euro"} className={field} />
            <Button type="submit">Save it</Button>
          </form>
        </div>
        <div className="space-y-8">
          <section>
            <h2 className="border-b-2 border-ink pb-2 text-xl font-bold">What buyers ask for most</h2>
            <dl>{WANTED.map(([k, v]) => <div key={k} className="border-b border-line py-3"><dt className="font-semibold">{k}</dt><dd className="text-soft">{v}</dd></div>)}</dl>
          </section>
          <section>
            <h2 className="text-xl font-bold">Where your files go</h2>
            <p className="mt-2 max-w-[60ch]">Only the text is kept, on this computer, in the folder my-company. Git ignores it, so it is never published with the code. During a check the text goes to the AI company whose key you use.</p>
          </section>
        </div>
      </div>
    </div>
  );
}
