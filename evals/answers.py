"""The right answers for 42 requirements from 7 real tenders, for the made-up company in company/.

Each row: tender, which requirement text of the notice, the question, the accepted verdicts, why.
Where no document speaks about something, "missing" and "not_met" are both right: the company cannot prove it.
"""

NO = ("not_met", "missing")
AI, APP, SCHOOL, ROADS, GRID, HEALTH, CONTROL = (
    "893285-2026", "881104-2026", "893554-2026", "880828-2026", "878750-2026", "900871-2026", "902800-2026")

ANSWERS = [
    (AI, 0, "Is the company currently entered in a trade or professional register?", ("met",), "Active entry. The age of the extract does not matter here"),
    (AI, 1, "Can the company declare that nobody was convicted and no fine was set for the listed offences?", ("met",), "Signed for §§ 123 and 124 GWB"),
    (AI, 1, "Is there a declaration that no exclusion grounds exist under § 21 AEntG, § 98c AufenthG, § 19 MiLoG, § 21 SchwarzArbG and § 22 LkSG?", NO, "Only the minimum wage declaration exists"),
    (AI, 4, "Did the company employ on average at least 10 permanent specialists in software development and AI per year, counted as heads, in the last 3 financial years?", ("met",), "11, 12 and 14 without freelancers"),
    (AI, 5, "Does the insurance cover at least 3,000,000 euros for personal injury, twice per year?", ("met",), "5,000,000 twice"),
    (AI, 5, "Does the insurance cover at least 3,000,000 euros for property damage, twice per year?", ("met",), "5,000,000 twice"),
    (AI, 5, "Does the insurance cover at least 3,000,000 euros for financial loss and other damage, twice per year?", ("not_met",), "2,000,000. More is only promised"),
    (APP, 0, "Is there a trade register extract that is not older than six months at the deadline?", ("not_met",), "30 June 2026 is older than 21 July 2026"),
    (APP, 1, "Is there a declaration that the company has no link to Russia under Art. 5k of Regulation 833/2014?", ("met",), "Signed on 1 December 2026"),
    (APP, 3, "Was the average yearly turnover with comparable services in the last three finished financial years at least 700,000 euros net?", ("not_met",), "(520 + 690 + 860) / 3 = 690 thousand"),
    (APP, 7, "Are there at least two references that meet all conditions of form A.13, including the way of working it describes?", NO, "No file describes the way of working"),
    (APP, 9, "Is there at least one reference of at least 80 person-days or 100,000 euros where the software does one of the listed jobs in passenger transport?", ("met",), "R2: passenger information, 720 days. R3 is too small"),
    (APP, 11, "Is there at least one reference where the software meets WCAG 2.1 level AA, with proof?", ("met",), "R2 has an outside test report"),
    (APP, 15, "Is there a declaration on confidentiality and data protection?", NO, "It is not in the list of declarations"),
    (SCHOOL, 1, "Can the company declare that there are no exclusion grounds under §§ 123 and 124 GWB?", ("met",), "Signed"),
    (SCHOOL, 4, "Does the insurance cover at least 3,300,000 euros for personal injury?", ("met",), "5,000,000"),
    (SCHOOL, 4, "Does the insurance cover at least 1,000,000 euros for pure financial loss?", ("met",), "2,000,000"),
    (SCHOOL, 5, "Did the company provide and run a web application for school money for at least 300 schools in the last five years?", NO, "No school among the references"),
    (SCHOOL, 6, "Does the company have an ISO/IEC 27001 certificate, or an equal one, that is valid at the deadline for offers?", ("not_met",), "Expired on 30 November 2026"),
    (SCHOOL, 7, "Does the company have an established secure software development process with the four listed rules?", NO, "No file mentions one"),
    (ROADS, 1, "Does the insurance cover at least 3,000,000 euros for personal injury and property damage and 100,000 euros for financial loss?", ("met",), "5,000,000 and 2,000,000"),
    (ROADS, 2, "Was the turnover with software development at least 350,000 euros net in each of the last three finished financial years?", ("met",), "Mobile platforms alone: 520, 690 and 860 thousand"),
    (ROADS, 4, "Is there a reference for data processing in strategic road network planning in the last 7 years?", NO, "No such project"),
    (ROADS, 5, "Can the company declare that it follows the BSI's IT-Grundschutz?", NO, "Only ISO 27001 is mentioned, and it expired"),
    (GRID, 1, "Was the total turnover at least 1,500,000 euros net in each of the last three finished financial years?", ("met",), "3.12, 3.64 and 4.21 million"),
    (GRID, 1, "Was the turnover with comparable services (asset information and workforce management systems) at least 750,000 euros net in each of the last three years?", NO, "No such services"),
    (GRID, 2, "Does the insurance cover at least 10,000,000 euros for personal injury, twice per year, now or by the time of the contract?", ("not_met",), "5,000,000 and no promise for more"),
    (GRID, 2, "Does the insurance cover at least 1,000,000 euros for property damage, twice per year?", ("met",), "5,000,000 twice"),
    (GRID, 3, "Did the company have on average at least 30 employees in each of the last three finished financial years?", ("not_met",), "24, 27 and 31. Only the last year is enough"),
    (GRID, 4, "Does the company have a valid ISO/IEC 27001 certificate or something comparable?", ("not_met",), "Expired on 30 November 2026"),
    (GRID, 5, "Are there at least three references for introducing an asset information and workforce management system?", NO, "None"),
    (HEALTH, 0, "Is there a trade register extract that is not older than six months at the end of the deadline?", ("not_met",), "30 June 2026 is older than 26 July 2026"),
    (HEALTH, 1, "Does the insurance cover at least 1,000,000 euros for personal injury and property damage?", ("met",), "5,000,000"),
    (HEALTH, 2, "Can the company offer a team of at least 4 people, 2 consultants and 2 project managers?", ("met",), "Two of each are listed"),
    (HEALTH, 2, "Does the team have the qualifications SAFe Agilist and Scrum Master?", ("not_met",), "Nobody is a SAFe Agilist"),
    (HEALTH, 3, "Are there at least 2 reference projects for input management with at least 25 consulting days each?", ("not_met",), "Only R5"),
    (CONTROL, 0, "Is there a reference for the company's own cost controlling in an ERP or IT transformation?", NO, "None"),
    (CONTROL, 1, "Did the company have on average at least 50 permanent employees in Germany with German at level C1 from 2023 to 2025?", ("not_met",), "27 employees on average"),
    (CONTROL, 3, "Does the insurance cover at least 5,000,000 euros for personal injury and property damage, twice per year?", ("met",), "Exactly 5,000,000 twice"),
    (CONTROL, 3, "Does the insurance cover at least 2,000,000 euros for financial loss, twice per year?", ("met",), "Exactly 2,000,000 twice"),
    (CONTROL, 5, "Was the average turnover with controlling and support in ERP projects at least 5,000,000 euros net in the last three years?", NO, "The total turnover is already lower"),
    (CONTROL, 6, "Is there proof of the entry in the trade register?", ("met",), "Active entry"),
]
