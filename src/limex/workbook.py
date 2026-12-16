from dataclasses import dataclass
from pathlib import Path
import openpyxl


@dataclass(slots=True)
class WorkbookAnswer:
    code: str
    text: str
    assessment_value: int


@dataclass(slots=True)
class WorkbookQuestion:
    group_name: str
    code: str
    text: str
    randomization_group: str
    hide_tip: str
    hidden: str
    question_bold: bool
    question_type: str
    group_relevance: str | None
    condition: str | None
    answers: list[WorkbookAnswer]


def read_workbook(path: str | Path) -> list[WorkbookQuestion]:
    # Formatting is meaningful for question text (for example, bold should be
    # translated to HTML when LimeSurvey XML is generated).
    workbook = openpyxl.load_workbook(path, data_only=True, read_only=False)
    sheet = workbook["Fragen und Antworten"] if "Fragen und Antworten" in workbook.sheetnames else workbook.active
    rows = sheet.iter_rows()
    try:
        headers = tuple(cell.value for cell in next(rows))
    except StopIteration:
        raise ValueError("Die Arbeitsmappe ist leer")

    header_map = {str(value).strip(): index for index, value in enumerate(headers) if value is not None}
    group_header = "Fragengruppe" if "Fragengruppe" in header_map else "Name der Gruppe"
    required = (group_header, "Fragencode", "Frage", "Antworten", "Bewertung der Antwort", "Randomisierungsgruppenname")
    if any(name not in header_map for name in required) or (
        "Tip Anzeigen" in header_map and "Diese Frage immer verstecken" not in header_map
    ):
        raise ValueError(f"Unerwartete Spalten in '{sheet.title}'")

    group_col = header_map[group_header]
    code_col = header_map["Fragencode"]
    question_col = header_map["Frage"]
    answer_col = header_map["Antworten"]
    assessment_col = header_map["Bewertung der Antwort"]
    random_col = header_map["Randomisierungsgruppenname"]

    questions: list[WorkbookQuestion] = []
    current: WorkbookQuestion | None = None
    for row in rows:
        values = tuple(cell.value for cell in row)
        group_name = _text(values[group_col])
        code = _text(values[code_col])
        if not group_name or not code:
            continue

        question_text = _text(values[question_col])
        if question_text:
            if current is not None and current.group_name == group_name and current.code == code:
                if current.text != question_text:
                    raise ValueError(f"Frage {code} hat über mehrere Antwortzeilen unterschiedliche Fragetexte")
            else:
                current = WorkbookQuestion(
                    group_name=group_name,
                    code=code,
                    text=question_text,
                    randomization_group=_text(values[random_col]),
                    hide_tip=_boolean_text(values[header_map["Tip Anzeigen"]] if "Tip Anzeigen" in header_map else None, default="0"),
                    hidden=_boolean_text(values[header_map["Diese Frage immer verstecken"]] if "Diese Frage immer verstecken" in header_map else None, default=""),
                    question_bold=bool(row[question_col].font.bold),
                    question_type=_text(values[header_map["Fragetyp"]]).upper() if "Fragetyp" in header_map and _text(values[header_map["Fragetyp"]]) else "L",
                    group_relevance=_text(values[header_map["Bedingung (Fragengruppe)"]]) if "Bedingung (Fragengruppe)" in header_map else (_text(values[header_map["Gruppenrelevanz"]]) if "Gruppenrelevanz" in header_map else (_text(values[header_map["Bedingung/Gruppenrelevanz"]]) if "Bedingung/Gruppenrelevanz" in header_map else None)),
                    condition=_text(values[header_map["Bedingung (Frage)"]]) if "Bedingung (Frage)" in header_map else (_text(values[header_map["Bedingung"]]) if "Bedingung" in header_map else None),
                    answers=[],
                )
                questions.append(current)
        elif current is None or current.group_name != group_name or current.code != code:
            raise ValueError(f"Frage {code} benötigt in ihrer ersten Zeile einen Fragetext")

        if current is None:
            raise ValueError(f"Antwort ohne zugeordnete Frage gefunden: {code}")

        answer_text = _text(values[answer_col])
        if not answer_text:
            raise ValueError(f"Frage {code} hat eine leere Antwort")
        assessment = _assessment(values[assessment_col])
        code_letter = chr(ord("A") + len(current.answers))
        current.answers.append(WorkbookAnswer(code_letter, answer_text, assessment))

    return questions


def _text(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _assessment(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return 1 if value == 1 else 0
    text = _text(value).lower()
    if text in ("1", "y", "ja", "true", "correct"):
        return 1
    return 0


def _boolean_text(value: object, default: str) -> str:
    if value is None or _text(value) == "":
        return default
    text = _text(value).lower()
    if text in ("1", "y", "ja", "true", "yes"):
        return "1"
    if text in ("0", "n", "nein", "false", "no"):
        return "0"
    raise ValueError(f"Ungültiger Boolean-Wert: {value!r}; erwartet 0/1 oder Ja/Nein")
