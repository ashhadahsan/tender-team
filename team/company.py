"""The company's own documents. The agents may read them, never change them.

Your files are turned into text and kept in my-company/, which Git ignores. As long as that folder is empty,
the made-up example company in company/ is used.
"""

import io
import pathlib
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

import openpyxl
import pypdf
from defusedxml.ElementTree import fromstring  # openpyxl uses defusedxml too when it is installed

ROOT = pathlib.Path(__file__).parent.parent
SAMPLE = ROOT / "company"
OWN = ROOT / "my-company"
# Limits, because a small file can unpack to many gigabytes or claim to have a billion cells.
UNPACKED, PAGES, CELLS, LETTERS = 100_000_000, 300, 500_000, 1_000_000
PICTURES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".pdf": "application/pdf"}


def _words(text: str) -> set[str]:
    # ponytail: compares the first 6 letters of each word, enough for a few dozen files. Use embeddings for hundreds.
    return {w[:6] for w in re.findall(r"\w{3,}", text.lower())}


def flat(text: str) -> str:
    """The same text without differences in spaces, table lines and dashes, to compare quotes fairly."""
    return re.sub(r"[\s|*#]+", " ", text.replace("–", "-").replace("\u00a0", " ")).strip()


class Company:
    def __init__(self, folder: pathlib.Path | None = None) -> None:
        folder = folder or (OWN if any(OWN.glob("*.md")) else SAMPLE)
        self.own = folder == OWN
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


# ---------------------------------------------------------------- from a PDF, Word or Excel file to text

def _row(cells: list[str]) -> str:
    return "| " + " | ".join(" ".join(c.split()) for c in cells) + " |"


def _short(letters: int) -> None:
    if letters > LETTERS:
        raise ValueError("The text is too long. Add only the part that matters.")


def _pdf(data: bytes) -> str:
    reader = pypdf.PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("This PDF has a password. Save it without one and add it again.")
    if len(reader.pages) > PAGES:
        raise ValueError(f"This PDF has more than {PAGES} pages. Add only the part that matters.")
    pages = []
    for page in reader.pages:
        lines = (re.split(r"\s{3,}", line.strip()) for line in page.extract_text(extraction_mode="layout").splitlines())
        pages.append("\n".join(_row(cells) if len(cells) > 1 else cells[0] for cells in lines if cells[0]))
        _short(sum(map(len, pages)))
    if sum(map(len, pages)) < 40 * len(pages):
        return ""  # a scan
    return "\n\n".join(p if len(p) > 20 else f"(Page {i} has no text. It may be a picture.)" for i, p in enumerate(pages, 1))


def _word(data: bytes) -> str:
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

    def text(node: ET.Element) -> str:
        return "".join(t.text or "" if t.tag == w + "t" else " " for t in node.iter() if t.tag in (w + "t", w + "tab", w + "br"))

    out = []
    for part in fromstring(zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml"), forbid_dtd=True).iterfind(w + "body/*"):
        if part.tag == w + "tbl":
            out += [_row([text(cell) for cell in row.iterfind(w + "tc")]) for row in part.iterfind(w + "tr")]
        elif line := text(part).strip():
            out.append(line)
    return "\n".join(out)


def _excel(data: bytes) -> str:
    def text(value: object) -> str:
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return "" if value is None else str(value).removesuffix(" 00:00:00")

    out, cells, letters = [], 0, 0
    for sheet in openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True):
        sheet.reset_dimensions()  # the size that the file claims can be wrong
        out.append(f"## {sheet.title}")
        for row in sheet.iter_rows(values_only=True):
            cells += len(row) + 1
            if cells > CELLS:
                raise ValueError("This Excel file has too many cells. Add only the part that matters.")
            letters += sum(len(v) for v in row if isinstance(v, str))
            _short(letters)
            if any(texts := [text(v) for v in row]):
                out.append(_row(texts))
    return "\n".join(out)


def to_text(name: str, data: bytes) -> str:
    """The text of a file. Empty means it is a picture or a scan, so a model has to read it."""
    kind = pathlib.Path(name).suffix.lower()
    if kind in (".md", ".txt", ".csv"):
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return data.decode("cp1252", errors="replace")  # old Windows files
    read = {".pdf": _pdf, ".docx": _word, ".xlsx": _excel}.get(kind)
    if not read and kind not in PICTURES:
        raise ValueError(f"{name}: only PDF, Word (.docx), Excel (.xlsx), text files and pictures (.png, .jpg) can be read.")
    try:
        if kind in (".docx", ".xlsx") and sum(f.file_size for f in zipfile.ZipFile(io.BytesIO(data)).infolist()) > UNPACKED:
            raise ValueError("This file is too big when it is unpacked.")
        return read(data) if read else ""
    except ValueError as e:
        raise ValueError(f"{name}: {e}") from e
    except Exception as e:  # Broken files fail in many ways inside the libraries.
        raise ValueError(f"{name} is damaged or not a real {kind} file.") from e


def typed(name: str) -> str:
    """The file name for a text that somebody typed or copied. "Police", "Police.md" and "Police.pdf" are the same paper."""
    p = pathlib.PurePath(name)
    return f"{p.stem if p.suffix.lower() in ('.md', '.txt', '.csv', '.docx', '.xlsx', *PICTURES) else name}.txt"


def key(name: str) -> str:
    """Equal for two names that are the same file on a Mac or on Windows: upper or lower case, and "ü" as one sign or as two."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


def _path(name: str) -> pathlib.Path:
    name = unicodedata.normalize("NFC", name)  # a Mac sends "ü" as two signs
    stem = re.sub(r"[^\w -]+", "-", pathlib.PurePath(name.replace("\\", "/")).stem).strip(" -")[:80]
    if not stem:
        raise ValueError("The file needs a name.")
    return OWN / f"{stem}.md"


def find(name: str) -> str | None:
    """The file that a document with this name would replace."""
    return next((p.name for p in OWN.glob("*.md") if key(p.name) == key(_path(name).name)), None)


def save(name: str, text: str) -> str:
    """Keeps the text of one document. The same name replaces the old text."""
    if len(text.strip()) < 10:
        raise ValueError(f"{name}: there is no text in it.")
    _short(len(text))
    path = OWN / (find(name) or _path(name).name)
    OWN.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path.name


def remove(name: str) -> None:
    _path(name).unlink(missing_ok=True)
