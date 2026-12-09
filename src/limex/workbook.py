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
    question_bold: bool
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

    required = (
        "Name der Gruppe",
        "Fragencode",
        "Frage",
        "Antworten",
        "Bewertung der Antwort",
        "Randomisierungsgruppenname",
    )
    if headers[: len(required)] != required or (len(headers) > len(required) and headers[len(required)] != "Tip Anzeigen"):
        raise ValueError(f"Unerwartete Spalten in '{sheet.title}'")

    questions: list[WorkbookQuestion] = []
    current: WorkbookQuestion | None = None
    for row in rows:
        values = tuple(cell.value for cell in row)
        group_name = _text(values[0])
        code = _text(values[1])
        if not group_name or not code:
            continue

        question_text = _text(values[2])
        if question_text:
            if not question_text:
                raise ValueError(f"Frage {code} hat keinen Fragetext")
            current = WorkbookQuestion(
                group_name=group_name,
                code=code,
                text=question_text,
                randomization_group=_text(values[5]),
                hide_tip=_boolean_text(values[6] if len(values) > 6 else None, default="0"),
                question_bold=bool(row[2].font.bold),
                answers=[],
            )
            questions.append(current)

        if current is None:
            raise ValueError(f"Antwort ohne zugeordnete Frage gefunden: {code}")

        answer_text = _text(values[3])
        if not answer_text:
            raise ValueError(f"Frage {code} hat eine leere Antwort")
        assessment = _assessment(values[4])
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
