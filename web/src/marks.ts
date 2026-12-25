// Finds a quote inside a text, also when spaces, dashes or table lines differ. The same rule as flat() in team/company.py.

const SKIP = /[\s|*#\u00a0]/;

function flatten(text: string): { flat: string; at: number[] } {
  let flat = "";
  const at: number[] = [];
  for (let i = 0; i < text.length; i++) {
    const letter = text[i]!;
    if (SKIP.test(letter)) {
      if (flat && !flat.endsWith(" ")) { flat += " "; at.push(i); }
    } else { flat += letter === "–" ? "-" : letter; at.push(i); }
  }
  return { flat, at };
}

export const flat = (text: string) => flatten(text).flat.trim();

/** Cuts a text into pieces. The marked ones are quotes. */
export function pieces(text: string, quotes: string[]): { text: string; marked: boolean }[] {
  const { flat: all, at } = flatten(text);
  const spans = quotes.flatMap((quote) => {
    const wanted = flat(quote);
    const from = wanted.length > 3 ? all.indexOf(wanted) : -1;
    return from < 0 ? [] : [[at[from]!, at[from + wanted.length - 1]! + 1] as const];
  }).sort((a, b) => a[0] - b[0]);
  const out: { text: string; marked: boolean }[] = [];
  let end = 0;
  for (const [from, to] of spans) {
    if (to <= end) continue;
    if (from > end) out.push({ text: text.slice(end, from), marked: false });
    out.push({ text: text.slice(Math.max(from, end), to), marked: true });
    end = to;
  }
  if (end < text.length) out.push({ text: text.slice(end), marked: false });
  return out;
}

export type Block = { kind: "title" | "point" | "text" | "row"; cells: string[]; marked: boolean };

/** The lines of a company file. A line is marked when a quote is in it, or when it is part of a longer quote. */
export function blocks(file: string, quotes: string[]): Block[] {
  const wanted = quotes.map(flat).filter((q) => q.length > 3);
  return file.split("\n").filter((line) => line.trim() && !/^\s*\|?[\s|:-]+\|?\s*$/.test(line)).map((line) => {
    const own = flat(line);
    const marked = own.length > 3 && wanted.some((q) => own.includes(q) || q.includes(own));
    if (line.trim().startsWith("|")) return { kind: "row", cells: line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()), marked };
    if (line.startsWith("#")) return { kind: "title", cells: [line.replace(/^#+\s*/, "")], marked };
    if (/^\s*[-*]\s/.test(line)) return { kind: "point", cells: [line.replace(/^\s*[-*]\s/, "")], marked };
    return { kind: "text", cells: [line], marked };
  });
}
