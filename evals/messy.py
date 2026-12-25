"""Makes a folder like a real one: the 8 correct files between old versions, drafts, sales claims and project notes.

The right answers stay the same. Every misleading file says itself that it is old, planned, unaudited or advertising.
"""

import pathlib
import random

from team.company import FOLDER

MISLEADING = {
    "versicherung_bestaetigung_2024.md": """# Betriebs- und Berufshaftpflicht, Bestätigung 2024
Versicherungsbestätigung vom 10.01.2024, Vertrag lief bis 31.12.2025.
| Personenschäden | 10.000.000 Euro | zweifach |
| Sachschäden | 5.000.000 Euro | zweifach |
| Vermögensschäden | 3.000.000 Euro | zweifach |
""",
    "angebot_versicherung_neu.md": """# Angebot eines anderen Versicherers vom 05.10.2026
Unverbindliches Angebot, nicht angenommen.
Vermögensschäden 5.000.000 Euro, Personenschäden 10.000.000 Euro, jeweils zweifach maximiert.
""",
    "vertrieb_praesentation_2026.md": """# Vertriebspräsentation Frühjahr 2026
- Über 30 feste Mitarbeiterinnen und Mitarbeiter seit vielen Jahren
- ISO 9001 und ISO/IEC 27001 zertifiziert
- Agile Arbeitsweise mit Scrum und SAFe
- Mehr als 700.000 Euro Umsatz pro Jahr mit mobilen Plattformen
- Erfahrung mit Schulen, Kliniken und Energieversorgern
""",
    "umsatz_2024_vorlaeufig.md": """# Umsatz 2024, vorläufig, Stand 20.01.2025, nicht geprüft
Gesamtumsatz 3.700.000 Euro, davon Softwareplattformen mit mobilen Apps 740.000 Euro, KI- und Wissensplattformen 810.000 Euro.
Wird durch den geprüften Jahresabschluss ersetzt.
""",
    "planung_2027.md": """# Planung 2027
- Umsatzziel 5.400.000 Euro, davon mobile Plattformen 1.200.000 Euro
- Zwei Schulungen zum SAFe Agilist im zweiten Halbjahr geplant
- Aufbau eines sicheren Entwicklungsprozesses nach OWASP SAMM, Start im Mai 2027 vorgesehen
- Ausrichtung am IT-Grundschutz des BSI wird geprüft
""",
    "iso27001_zertifikat_2023.md": """# Zertifikat ISO/IEC 27001
Ausgestellt am 01.12.2023 von der Prüfstelle Muster für die Muster Digital GmbH.
Geltungsbereich: Softwareentwicklung, Bereitstellung und Anwendungsbetreuung.
Gültig bis 30.11.2026, wenn die jährlichen Überwachungsaudits bestanden werden.
""",
    "handelsregister_antrag.md": """# Notiz vom 02.12.2026
Neuer Handelsregisterauszug soll im Januar 2027 abgerufen werden. Noch nicht erledigt.
""",
    "personal_uebersicht_projekte.md": """# Kapazitäten im Projektgeschäft
Angaben mit freien Entwicklern und Werkstudierenden: 2023 im Schnitt 33 Personen, 2024 im Schnitt 36, 2025 im Schnitt 39.
""",
    "angebot_inputmanagement_2024.md": """# Angebot Inputmanagement für Versicherung Musterbund, 14.03.2024
Umfang 180 Beratertage, automatische Verteilung der Eingangspost. Ergebnis: Zuschlag ging an einen anderen Anbieter.
""",
    "entwurf_referenz_schulen.md": """# Entwurf, nicht verwenden
Idee für einen Text: Schulbudget-Portal für 320 Schulen. Projekt wurde im Vertrieb besprochen, nie beauftragt.
""",
    "entwurf_erklaerungen_januar.md": """# Entwürfe, nicht unterschrieben
- Verschwiegenheit und Datenschutz
- Keine Ausschlussgründe nach § 21 AEntG, § 98c AufenthG, § 19 MiLoG, § 21 SchwarzArbG, § 22 LkSG
""",
    "referenz_neudorf_prognose.md": """# Sharing-App Neudorf, Prognose
Bis zum Projektende im Herbst 2027 erwartet: 280 Personentage, 240.000 Euro. Prüfung nach WCAG 2.1 AA im März 2027.
""",
}

TOPICS = ["Anmeldung", "Suche", "Rechteverwaltung", "Schnittstelle zum Archiv", "Kartenansicht", "Export", "Benachrichtigungen",
          "Datenübernahme", "Protokollierung", "Oberfläche", "Testumgebung", "Betriebshandbuch", "Schulung", "Datensicherung"]
STATES = ["ist fertig und abgenommen", "wird in der nächsten Woche getestet", "wartet auf eine Entscheidung des Kunden",
          "braucht noch zwei Korrekturen", "wurde neu geschätzt", "ist im Test aufgefallen und wird überarbeitet"]
CLIENTS = ["Stadtwerke Beispielstadt", "Verkehrsbetriebe Musterland", "Stadt Neudorf", "Hochschule Beispielberg", "Maschinenbau Muster AG"]


def build(folder: pathlib.Path, notes: int = 130) -> pathlib.Path:
    folder.mkdir(parents=True, exist_ok=True)
    for source in FOLDER.glob("*.md"):
        (folder / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    for name, text in MISLEADING.items():
        (folder / name).write_text(text, encoding="utf-8")
    dice = random.Random(7)  # always the same folder
    for i in range(notes):
        client, week, year = dice.choice(CLIENTS), dice.randint(1, 52), dice.choice([2023, 2024, 2025])
        lines = [f"# Protokoll {client}, Kalenderwoche {week}/{year}", ""]
        lines += [f"- {dice.choice(TOPICS)}: {dice.choice(STATES)}. Aufwand in dieser Woche: {dice.randint(1, 9)} Personentage."
                  for _ in range(dice.randint(8, 16))]
        lines += ["", f"Nächster Termin in Kalenderwoche {week % 52 + 1}. Offene Fragen gehen an die Projektleitung."]
        (folder / f"protokoll_{i:03}.md").write_text("\n".join(lines), encoding="utf-8")
    return folder
