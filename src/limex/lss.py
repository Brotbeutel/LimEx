from copy import deepcopy
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from .workbook import WorkbookQuestion, read_workbook


def export_lss(template: str | Path, workbook: str | Path, output: str | Path) -> int:
    template_path = Path(template)
    output_path = Path(output)
    root = ET.parse(template_path).getroot()
    questions = read_workbook(workbook)

    group_rows = root.find("./group_l10ns/rows")
    if group_rows is None:
        raise ValueError("Die LSS-Vorlage enthält keine group_l10ns")

    groups_by_name: dict[str, str] = {}
    for row in group_rows.findall("row"):
        name = row.findtext("group_name")
        gid = row.findtext("gid")
        if name and gid:
            groups_by_name[name] = gid

    missing = sorted({question.group_name for question in questions if question.group_name not in groups_by_name})
    if missing:
        raise ValueError("Unbekannte Gruppe(n): " + ", ".join(missing))

    sid = root.findtext("./surveys/rows/row/sid")
    if not sid:
        raise ValueError("Die LSS-Vorlage enthält keine Survey-ID")

    by_text: dict[str, WorkbookQuestion] = {}
    for question in questions:
        by_text[question.text] = question
        by_text[_normalize_question_text(question.text)] = question
    source_count = len(root.findall("./questions/rows/row"))
    if len({_normalize_question_text(question.text) for question in questions}) != source_count:
        raise ValueError(
            f"Die Arbeitsmappe enthält {len({_normalize_question_text(question.text) for question in questions})} eindeutige Fragetexte, "
            f"die Vorlage enthält {source_count}"
        )

    _replace_section(root, "questions", _build_questions(root, sid, groups_by_name, by_text))
    _replace_section(root, "question_l10ns", _build_question_l10ns(root, by_text))
    _replace_section(root, "answers", _build_answers(root, by_text))
    _replace_section(root, "answer_l10ns", _build_answer_l10ns(root, by_text))
    _replace_section(root, "question_attributes", _build_attributes(root, by_text))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    _remove_formatting_whitespace(root)
    ET.ElementTree(root).write(output_path, encoding="UTF-8", xml_declaration=True)
    return len(questions)


def _remove_formatting_whitespace(root: ET.Element) -> None:
    for node in root.iter():
        if node.text is not None and not node.text.strip():
            node.text = None
        if node.tail is not None and not node.tail.strip():
            node.tail = None


def _replace_section(root: ET.Element, name: str, section: ET.Element) -> None:
    old = root.find(name)
    if old is not None:
        root.remove(old)
    root.insert(_section_index(root, name), section)


def _section_index(root: ET.Element, name: str) -> int:
    order = [
        "languages", "answers", "answer_l10ns", "groups", "group_l10ns",
        "questions", "question_l10ns", "question_attributes", "surveys",
        "surveys_languagesettings", "plugin_settings", "surveys_groups",
        "themes", "themes_inherited",
    ]
    index = order.index(name) if name in order else len(root)
    for position, child in enumerate(root):
        child_index = order.index(child.tag) if child.tag in order else len(order)
        if child_index > index:
            return position
    return len(root)


def _clone_template_row(root: ET.Element, section_name: str) -> ET.Element | None:
    section = root.find(section_name)
    if section is None:
        return None
    row = section.find("./rows/row")
    return deepcopy(row) if row is not None else None


def _build_questions(
    root: ET.Element,
    sid: str,
    groups_by_name: dict[str, str],
    by_text: dict[str, WorkbookQuestion],
) -> ET.Element:
    template_row = _clone_template_row(root, "questions")
    section = _copy_section(root, "questions")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen questions/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    source_rows = _clone_template_section_rows(root, "questions")
    for index, source_row in enumerate(source_rows, start=1):
        source_qid = source_row.findtext("qid")
        source_l10n = _source_question_text(root, source_qid)
        question = _question_for_text(by_text, source_l10n)
        row = _clone_or_empty(template_row)
        row = deepcopy(source_row)
        _set_row(row, {
            "sid": sid,
            "gid": groups_by_name[question.group_name],
            "type": "L",
            "title": question.code,
            "question_order": str(index),
        })
        rows.append(row)
    return section


def _build_question_l10ns(
    root: ET.Element,
    by_text: dict[str, WorkbookQuestion],
) -> ET.Element:
    template_row = _clone_template_row(root, "question_l10ns")
    section = _copy_section(root, "question_l10ns")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen question_l10ns/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    for source_row in _clone_template_section_rows(root, "question_l10ns"):
        qid = source_row.findtext("qid")
        question = _question_for_text(by_text, _source_question_text(root, qid))
        row = deepcopy(source_row)
        _set_row(row, {
            "question": _question_html(question),
            "language": "de",
        })
        rows.append(row)
    return section


def _question_html(question: WorkbookQuestion) -> str:
    text = question.text
    if not question.question_bold:
        return text
    lowered = text.lstrip().lower()
    if lowered.startswith(("<b>", "<strong>")):
        return text
    return f"<strong>{text}</strong>"


def _normalize_question_text(text: str) -> str:
    """Ignore only outer bold markup when matching LSS questions to XLSX rows."""
    normalized = text.strip()
    previous = None
    while previous != normalized:
        previous = normalized
        normalized = re.sub(r"^<(?:strong|b)\b[^>]*>(.*)</(?:strong|b)>$", r"\1", normalized, flags=re.IGNORECASE | re.DOTALL).strip()
    return normalized


def _question_for_text(by_text: dict[str, WorkbookQuestion], text: str) -> WorkbookQuestion:
    question = by_text.get(text)
    if question is None:
        question = by_text.get(_normalize_question_text(text))
    if question is None:
        raise ValueError(f"Frage aus LSS-Vorlage fehlt in Excel: {text}")
    return question


def _build_answers(
    root: ET.Element,
    by_text: dict[str, WorkbookQuestion],
) -> ET.Element:
    template_row = _clone_template_row(root, "answers")
    section = _copy_section(root, "answers")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen answers/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    existing_by_qid: dict[str, list[ET.Element]] = {}
    for answer_row in _clone_template_section_rows(root, "answers"):
        existing_by_qid.setdefault(answer_row.findtext("qid") or "", []).append(answer_row)

    next_aid = max(
        (int(row.findtext("aid") or "0") for rows in existing_by_qid.values() for row in rows),
        default=300000,
    ) + 1
    for source_row in _clone_template_section_rows(root, "questions"):
        qid = source_row.findtext("qid") or ""
        question = _question_for_text(by_text, _source_question_text(root, qid))
        existing = existing_by_qid.get(qid, [])
        for answer_index, answer in enumerate(question.answers):
            if answer_index < len(existing):
                row = deepcopy(existing[answer_index])
            else:
                row = _clone_or_empty(template_row)
                next_aid += 1
                _set_row(row, {"aid": str(next_aid)})
            _set_row(row, {
                "qid": qid,
                "code": answer.code,
                "sortorder": str(answer_index),
                "assessment_value": str(answer.assessment_value),
                "scale_id": "0",
            })
            rows.append(row)
    return section


def _build_answer_l10ns(
    root: ET.Element,
    by_text: dict[str, WorkbookQuestion],
) -> ET.Element:
    template_row = _clone_template_row(root, "answer_l10ns")
    section = _copy_section(root, "answer_l10ns")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen answer_l10ns/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    existing_answers: dict[str, list[ET.Element]] = {}
    for answer_row in _clone_template_section_rows(root, "answers"):
        existing_answers.setdefault(answer_row.findtext("qid") or "", []).append(answer_row)

    existing_l10n: dict[str, ET.Element] = {
        row.findtext("aid") or "": row
        for row in _clone_template_section_rows(root, "answer_l10ns")
    }
    next_l10n_id = max(
        (int(row.findtext("id") or "0") for row in existing_l10n.values()),
        default=400000,
    ) + 1

    for source_row in _clone_template_section_rows(root, "questions"):
        qid = source_row.findtext("qid") or ""
        question = _question_for_text(by_text, _source_question_text(root, qid))
        for answer_index, answer in enumerate(question.answers):
            answer_rows = existing_answers.get(qid, [])
            if answer_index < len(answer_rows):
                aid = answer_rows[answer_index].findtext("aid") or ""
            else:
                aid = str(max(
                    (int(value) for value in existing_l10n),
                    default=300000,
                ) + answer_index + 1)
            if aid in existing_l10n:
                row = deepcopy(existing_l10n[aid])
            else:
                row = _clone_or_empty(template_row)
                _set_row(row, {"id": str(next_l10n_id), "aid": aid})
                next_l10n_id += 1
            _set_row(row, {
                "answer": answer.text,
                "language": "de",
            })
            rows.append(row)
    return section


def _build_attributes(
    root: ET.Element,
    by_text: dict[str, WorkbookQuestion],
) -> ET.Element:
    section = _copy_section(root, "question_attributes")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen question_attributes/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    template_row = _clone_template_row(root, "question_attributes")
    for source_row in _clone_template_section_rows(root, "question_attributes"):
        attribute = source_row.findtext("attribute")
        if attribute in ("answer_order", "random_group", "hide_tip"):
            continue
        rows.append(deepcopy(source_row))

    for source_question in _clone_template_section_rows(root, "questions"):
        qid = source_question.findtext("qid") or ""
        question = _question_for_text(by_text, _source_question_text(root, qid))
        for attribute, value in (("answer_order", "random"), ("random_group", question.randomization_group), ("hide_tip", question.hide_tip)):
            if not value and attribute != "hide_tip":
                continue
            row = _clone_or_empty(template_row)
            _set_row(row, {
                "qid": qid,
                "attribute": attribute,
                "value": value,
                "language": "",
            })
            rows.append(row)
    return section


def export_workbook(source: str | Path, output: str | Path) -> int:
    """Export the simple editable question/answer workbook used by this converter."""
    import openpyxl

    root = ET.parse(source).getroot()
    question_rows = root.findall("./questions/rows/row")
    texts = {r.findtext("qid"): r.findtext("question", "") for r in root.findall("./question_l10ns/rows/row")}
    groups = {r.findtext("gid"): r.findtext("group_name", "") for r in root.findall("./group_l10ns/rows/row")}
    answers: dict[str, list[tuple[str, str]]] = {}
    answer_text = {r.findtext("aid"): r.findtext("answer", "") for r in root.findall("./answer_l10ns/rows/row")}
    for row in root.findall("./answers/rows/row"):
        answers.setdefault(row.findtext("qid", ""), []).append((answer_text.get(row.findtext("aid"), ""), row.findtext("assessment_value", "0")))
    attrs: dict[str, dict[str, str]] = {}
    for row in root.findall("./question_attributes/rows/row"):
        attrs.setdefault(row.findtext("qid", ""), {})[row.findtext("attribute", "")] = row.findtext("value", "") or "0"
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Fragen und Antworten"
    sheet.append(["Name der Gruppe", "Fragencode", "Frage", "Antworten", "Bewertung der Antwort", "Randomisierungsgruppenname", "Tip Anzeigen"])
    for q in question_rows:
        qid = q.findtext("qid", "")
        qattrs = attrs.get(qid, {})
        group = next((g for gid, g in groups.items() if gid == q.findtext("gid")), "")
        qa = answers.get(qid, [("", "0")])
        for index, (text, score) in enumerate(qa):
            sheet.append([group, q.findtext("title", ""),
                          texts.get(qid, "") if index == 0 else None, text, score,
                          qattrs.get("random_group", "") if index == 0 else None,
                          qattrs.get("hide_tip", "0") if index == 0 else None])
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    book.save(output)
    return len(question_rows)


def _copy_section(root: ET.Element, name: str) -> ET.Element:
    section = root.find(name)
    if section is None:
        raise ValueError(f"Die LSS-Vorlage enthält keinen {name}-Bereich")
    copy = deepcopy(section)
    rows = copy.find("rows")
    if rows is not None:
        for old in list(rows):
            rows.remove(old)
    return copy


def _clone_or_empty(template_row: ET.Element | None) -> ET.Element:
    if template_row is not None:
        return deepcopy(template_row)
    return ET.Element("row")


def _clone_template_section_rows(root: ET.Element, name: str) -> list[ET.Element]:
    section = root.find(name)
    if section is None:
        return []
    return [deepcopy(row) for row in section.findall("./rows/row")]


def _source_question_text(root: ET.Element, qid: str | None) -> str:
    if not qid:
        raise ValueError("Eine Vorlage-Frage hat keine qid")
    for row in root.findall("./question_l10ns/rows/row"):
        if row.findtext("qid") == qid:
            text = row.findtext("question")
            if text:
                return text
    raise ValueError(f"Kein Fragetext für qid {qid} gefunden")


def _set_row(row: ET.Element, values: dict[str, str]) -> None:
    for name, value in values.items():
        node = row.find(name)
        if node is None:
            node = ET.SubElement(row, name)
        node.text = value if value else None
