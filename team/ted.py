"""Reads public tenders from TED, the EU's tender database. Plain code, no AI and no account.

Everything the database stores as a field (deadline, value, duration, award points) is taken from the
field. Only the free text of the requirements is left for the agents.
"""

import asyncio
import re
import xml.etree.ElementTree as ET
from typing import Any

import httpx
from pydantic import BaseModel

API = "https://api.ted.europa.eu/v3/notices/search"
NUMBER = re.compile(r"\d{1,8}-20\d\d")

# Names for the EU's requirement codes: https://docs.ted.europa.eu/eforms/latest/reference/code-lists/
KINDS = {
    "slc-abil-ref-services": "References for similar services",
    "slc-abil-ref-work": "References for similar works",
    "slc-abil-ref-supply": "References for similar deliveries",
    "slc-abil-staff-yrly-avg-mp": "Number of staff",
    "slc-abil-staff-qual": "Staff qualifications",
    "slc-abil-staff-tech-work": "Technical staff",
    "slc-abil-mgmt-qual": "Quality management",
    "slc-abil-qual-inst": "Quality control",
    "slc-abil-subc": "Subcontracting",
    "slc-sche-qu-cert-indep": "Quality certificates",
    "slc-sec-inf": "Information security",
    "slc-sec-supply": "Security of supply",
    "slc-stand-ins": "Insurance",
    "slc-stand-to-gen": "Yearly turnover",
    "slc-stand-to-avg": "Average turnover",
    "slc-stand-to-spec": "Turnover in this field",
    "slc-stand-to-spec-avg": "Average turnover in this field",
    "slc-stand-ratio": "Financial ratios",
    "slc-stand-other": "Other financial requirement",
    "slc-suit-reg-trade": "Trade register",
    "slc-suit-reg-prof": "Professional register",
    "slc-suit-auth-mbrshp": "Permit or membership",
}


class Criterion(BaseModel):
    code: str
    kind: str
    text: str
    points: float | None = None


class Award(BaseModel):
    type: str
    name: str
    text: str
    weight: float | None = None
    unit: str = ""


class Lot(BaseModel):
    id: str
    title: str
    text: str
    deadline: str = ""
    deadline_for: str = "offer"
    value: float | None = None
    currency: str = ""
    duration: str = ""
    criteria: list[Criterion] = []
    awards: list[Award] = []
    documents: str = ""


class Notice(BaseModel):
    number: str
    title: str
    buyer: str
    city: str = ""
    text: str
    procedure: str = ""
    cpv: list[str] = []
    value: float | None = None
    currency: str = ""
    lots: list[Lot]

    @property
    def url(self) -> str:
        return f"https://ted.europa.eu/en/notice/-/detail/{self.number}"


class Hit(BaseModel):
    number: str
    title: str
    buyer: str
    deadline: str = ""
    value: float | None = None
    about: str = ""


def _text(node: ET.Element | None, path: str) -> str:
    found = node.find(path) if node is not None else None
    return " ".join((found.text or "").split()) if found is not None else ""


def _number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def _points(node: ET.Element) -> tuple[float | None, str]:
    """The weight of a criterion. A minimum score uses the same tags, so only weights count."""
    for p in node.iterfind(".//{*}AwardCriterionParameter"):
        code = p.find("{*}ParameterCode")
        if code is not None and code.get("listName") == "number-weight":
            return _number(_text(p, "{*}ParameterNumeric")), "%" if (code.text or "").startswith("per") else "points"
    return None, ""


def _value(project: ET.Element | None) -> tuple[float | None, str]:
    for path in ("{*}RequestedTenderTotal/{*}EstimatedOverallContractAmount", ".//{*}FrameworkMaximumAmount"):
        if project is not None and (amount := project.find(path)) is not None:
            return _number(amount.text or ""), amount.get("currencyID", "")
    return None, ""


def _lot(node: ET.Element) -> Lot:
    project, terms, process = (node.find("{*}" + n) for n in ("ProcurementProject", "TenderingTerms", "TenderingProcess"))
    if project is None:
        raise ValueError("this lot has no description")
    lot = Lot(id=_text(node, "{*}ID"), title=_text(project, "{*}Name"), text=_text(project, "{*}Description"))
    for tag, what in (("TenderSubmissionDeadlinePeriod", "offer"), ("ParticipationRequestReceptionPeriod", "request to take part")):
        if day := _text(process, f"{{*}}{tag}/{{*}}EndDate"):
            lot.deadline = f"{day[:10]} {_text(process, f'{{*}}{tag}/{{*}}EndTime')[:5]}".strip()
            lot.deadline_for = what
            break
    lot.value, lot.currency = _value(project)
    if (length := project.find("{*}PlannedPeriod/{*}DurationMeasure")) is not None:
        lot.duration = f"{length.text} {length.get('unitCode', '').lower()}s"
    elif end := _text(project, "{*}PlannedPeriod/{*}EndDate"):
        lot.duration = f"{_text(project, '{*}PlannedPeriod/{*}StartDate')[:10]} to {end[:10]}".removeprefix(" ")
    if terms is None:
        return lot
    lot.documents = _text(terms, "{*}CallForTendersDocumentReference/{*}Attachment/{*}ExternalReference/{*}URI")
    for c in terms.iterfind(".//{*}SelectionCriteria"):
        code = _text(c, "{*}TendererRequirementTypeCode") or _text(c, "{*}CriterionTypeCode")
        if text := _text(c, "{*}Description"):
            lot.criteria.append(Criterion(code=code, kind=KINDS.get(code, "Requirement"), text=text, points=_points(c)[0]))
    for a in terms.iterfind(".//{*}SubordinateAwardingCriterion"):
        weight, unit = _points(a)
        kind, name = _text(a, "{*}AwardingCriterionTypeCode"), _text(a, "{*}Name")
        lot.awards.append(Award(type=kind, name=name or kind, text=_text(a, "{*}Description"), weight=weight, unit=unit))
    return lot


def parse(xml: bytes | str, number: str) -> Notice:
    root = ET.fromstring(xml)
    lots = [n for n in root.iterfind("{*}ProcurementProjectLot") if (n.findtext("{*}ID") or "").startswith("LOT")]
    if not lots:
        raise ValueError(f"{number} is not a call for tenders, it has no lots")
    project = root.find("{*}ProcurementProject")
    org = _text(root, "{*}ContractingParty/{*}Party/{*}PartyIdentification/{*}ID")
    buyer = next((c for c in root.iterfind(".//{*}Organization/{*}Company")
                  if _text(c, "{*}PartyIdentification/{*}ID") == org), None)
    value, currency = _value(project)
    codes = [e.text for e in root.iterfind(".//{*}ItemClassificationCode") if e.text]
    return Notice(
        number=number,
        title=_text(project, "{*}Name"),
        buyer=_text(buyer, "{*}PartyName/{*}Name"),
        city=_text(buyer, "{*}PostalAddress/{*}CityName"),
        text=_text(project, "{*}Description"),
        procedure=_text(root, "{*}TenderingProcess/{*}ProcedureCode"),
        cpv=list(dict.fromkeys(codes)),
        value=value,
        currency=currency,
        lots=[_lot(n) for n in lots],
    )


async def _send(http: httpx.AsyncClient, method: str, url: str, **more: Any) -> httpx.Response:
    """TED answers 429 when it is asked too often, so wait and ask again."""
    for wait in (5, 20, 0):
        answer = await http.request(method, url, **more)
        if answer.status_code != 429 or not wait:
            break
        await asyncio.sleep(wait)
    answer.raise_for_status()
    return answer


async def read(number: str) -> Notice:
    if not NUMBER.fullmatch(number):
        raise ValueError("A tender number looks like 900871-2026")
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as http:
        answer = await _send(http, "GET", f"https://ted.europa.eu/en/notice/{number}/xml")
    return parse(answer.content, number)


def query(words: str, country: str = "DEU", cpv: str = "", days_left: int = 14) -> str:
    """Builds the search in TED's own language. Only letters, digits and spaces get in."""
    parts = ["notice-type IN (cn-standard cn-social)"]
    if clean := " ".join(re.findall(r"\w+", words)):
        parts.append(f'FT ~ "{clean}"')
    if country:
        if not re.fullmatch(r"[A-Z]{3}", country):
            raise ValueError("A country has three capital letters, for example DEU")
        parts.append(f"buyer-country = {country}")
    if cpv:
        if not re.fullmatch(r"\d{2,8}\*?", cpv):
            raise ValueError("A CPV code has 2 to 8 digits and may end with *, for example 72*")
        parts.append(f"classification-cpv = {cpv}")
    parts.append(f"(deadline-receipt-tender-date-lot > today({int(days_left)})"
                 f" OR deadline-receipt-request-date-lot > today({int(days_left)}))")
    return " AND ".join(parts) + " SORT BY publication-date DESC"


def _pick(value: Any) -> str:
    """TED gives texts per language. Take German or English when there is one."""
    if isinstance(value, dict):
        value = value.get("deu") or value.get("eng") or next(iter(value.values()), "")
    if isinstance(value, list):
        value = value[0] if value else ""
    return " ".join(str(value or "").split())


async def search(words: str, country: str = "DEU", cpv: str = "", days_left: int = 14, limit: int = 10) -> list[Hit]:
    fields = ["publication-number", "title-proc", "notice-title", "buyer-name", "description-proc", "estimated-value-proc",
              "deadline-receipt-tender-date-lot", "deadline-receipt-request-date-lot"]
    body = {"query": query(words, country, cpv, days_left), "fields": fields, "limit": max(1, min(limit, 50)), "page": 1}
    async with httpx.AsyncClient(timeout=30) as http:
        found = (await _send(http, "POST", API, json=body)).json()["notices"]
    hits = [
        Hit(
            number=n["publication-number"],
            title=_pick(n.get("title-proc")) or _pick(n.get("notice-title")),
            buyer=_pick(n.get("buyer-name")),
            deadline=_pick(n.get("deadline-receipt-tender-date-lot") or n.get("deadline-receipt-request-date-lot"))[:10],
            value=_number(_pick(n.get("estimated-value-proc"))),
            about=_pick(n.get("description-proc"))[:400],
        )
        for n in found
    ]
    # A corrected tender is published again under a new number. The newest comes first, so keep that one.
    newest: dict[tuple[str, str], Hit] = {}
    for h in hits:
        newest.setdefault((h.title, h.buyer), h)
    return list(newest.values())
