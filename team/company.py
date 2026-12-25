"""The company's own documents: a folder of text files the agents may read, never change."""

import pathlib
import re

FOLDER = pathlib.Path(__file__).parent.parent / "company"


def _words(text: str) -> set[str]:
    # ponytail: compares the first 6 letters of each word, enough for a few dozen files. Use embeddings for hundreds.
    return {w[:6] for w in re.findall(r"\w{3,}", text.lower())}


def flat(text: str) -> str:
    """The same text without differences in spaces, table lines and dashes, to compare quotes fairly."""
    return re.sub(r"[\s|*#]+", " ", text.replace("–", "-").replace("\u00a0", " ")).strip()


class Company:
    def __init__(self, folder: pathlib.Path = FOLDER) -> None:
        self.files = {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.md"))}
        if not self.files:
            raise FileNotFoundError(f"No .md files in {folder}")

    @property
    def small(self) -> bool:
        return sum(map(len, self.files.values())) < 40_000  # about 12,000 tokens

    def read(self, name: str) -> str:
        return self.files.get(name) or f"There is no file {name}. The files are: {', '.join(self.files)}"

    def search(self, words: str) -> str:
        wanted, hits = _words(words), []
        for name, text in self.files.items():
            for line in text.splitlines():
                if score := len(wanted & _words(line)):
                    hits.append((score, f"{name}: {line.strip()}"))
        return "\n".join(h for _, h in sorted(hits, key=lambda h: -h[0])[:12]) or "Nothing found."

    def has(self, name: str, quote: str) -> bool:
        return len(flat(quote)) > 3 and flat(quote) in flat(self.files.get(name, ""))
