from copy import deepcopy
from pathlib import Path
import xml.etree.ElementTree as ET

from .workbook import WorkbookQuestion, read_workbook


def export_lss(template: str | Path, workbook: str | Path, output: str | Path) -> int:
    template_path = Path(template)
    output_path = Path(output)
    root = ET.parse(template_path).getroot()
    questions = read_workbook(workbook)

    sid = root.findtext("./surveys/rows/row/sid")
    if not sid:
        raise ValueError("Die LSS-Vorlage enthält keine Survey-ID")

    groups_by_name = _ensure_groups(root, sid, questions)

    by_code: dict[str, WorkbookQuestion] = {}
    source_codes = {row.findtext("title", "") for row in root.findall("./questions/rows/row")}
    for question in questions:
        if question.code in by_code:
            raise ValueError(f"Der Fragencode {question.code} kommt in der Arbeitsmappe mehrfach vor")
        if question.code not in source_codes and question.question_type != "L":
            raise ValueError(f"Neue Fragen unterstützen derzeit nur den Fragetyp L (Einfachauswahl): {question.code}")
        by_code[question.code] = question

    _replace_section(root, "questions", _build_questions(root, sid, groups_by_name, by_code))
    _replace_section(root, "question_l10ns", _build_question_l10ns(root, by_code))
    _replace_section(root, "answers", _build_answers(root, by_code))
    _replace_section(root, "answer_l10ns", _build_answer_l10ns(root, by_code))
    _replace_section(root, "question_attributes", _build_attributes(root, by_code))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    _remove_formatting_whitespace(root)
    ET.ElementTree(root).write(output_path, encoding="UTF-8", xml_declaration=True)
    return len(questions)


def _ensure_groups(root: ET.Element, sid: str, questions: list[WorkbookQuestion]) -> dict[str, str]:
    group_section = root.find("groups")
    l10n_section = root.find("group_l10ns")
    if group_section is None or group_section.find("rows") is None:
        raise ValueError("Die LSS-Vorlage enthält keinen groups/rows-Bereich")
    if l10n_section is None or l10n_section.find("rows") is None:
        raise ValueError("Die LSS-Vorlage enthält keinen group_l10ns/rows-Bereich")

    group_rows = group_section.findall("./rows/row")
    l10n_rows = l10n_section.findall("./rows/row")
    original_group_rows = list(group_rows)
    original_l10n_rows = list(l10n_rows)
    groups_by_name: dict[str, str] = {}
    groups_by_gid: dict[str, ET.Element] = {}
    for row in l10n_rows:
        name, gid = row.findtext("group_name"), row.findtext("gid")
        if name and gid:
            groups_by_name[name] = gid
    for row in group_rows:
        gid = row.findtext("gid")
        if gid:
            groups_by_gid[gid] = row

    relevance_by_name: dict[str, str] = {}
    for question in questions:
        if question.group_relevance is None:
            continue
        previous = relevance_by_name.get(question.group_name)
        if question.group_name in relevance_by_name and previous != question.group_relevance:
            raise ValueError(f"Fragengruppe {question.group_name} hat uneinheitliche Gruppenrelevanzwerte")
        relevance_by_name[question.group_name] = question.group_relevance

    requested_names = list(dict.fromkeys(q.group_name for q in questions if q.group_name))
    requested_gids = {groups_by_name[name] for name in requested_names if name in groups_by_name}
    for row in list(group_section.findall("./rows/row")):
        if row.findtext("gid") not in requested_gids:
            group_section.find("rows").remove(row)
    for row in list(l10n_section.findall("./rows/row")):
        if row.findtext("gid") not in requested_gids:
            l10n_section.find("rows").remove(row)
    groups_by_name = {name: gid for name, gid in groups_by_name.items() if gid in requested_gids}
    group_rows = group_section.findall("./rows/row")
    l10n_rows = l10n_section.findall("./rows/row")
    groups_by_gid = {row.findtext("gid"): row for row in group_rows if row.findtext("gid")}

    for name, gid in groups_by_name.items():
        if name in relevance_by_name:
            _set_row(groups_by_gid[gid], {"grelevance": relevance_by_name[name]})
            for localized in l10n_rows:
                if localized.findtext("gid") == gid:
                    _set_row(localized, {"grelevance": relevance_by_name[name]})

    new_names = [name for name in requested_names if name not in groups_by_name]

    if new_names:
        group_template = deepcopy(original_group_rows[0]) if original_group_rows else ET.Element("row")
        l10n_template = deepcopy(original_l10n_rows[0]) if original_l10n_rows else ET.Element("row")
        next_gid = max((int(row.findtext("gid") or "0") for row in original_group_rows), default=0) + 1
        next_l10n_id = max((int(row.findtext("id") or "0") for row in original_l10n_rows), default=0) + 1
        language_nodes = root.findall("./languages/language")
        languages = [node.text for node in language_nodes if node.text] or [l10n_template.findtext("language", "de")]

        group_target = group_section.find("rows")
        l10n_target = l10n_section.find("rows")
        for offset, name in enumerate(new_names):
            gid = str(next_gid + offset)
            group_row = deepcopy(group_template)
            _set_row(group_row, {
                "gid": gid,
                "sid": sid,
                "randomization_group": "",
                "grelevance": relevance_by_name.get(name, ""),
            })
            group_target.append(group_row)
            groups_by_gid[gid] = group_row
            for language in languages:
                row = deepcopy(l10n_template)
                _set_row(row, {
                    "id": str(next_l10n_id),
                    "gid": gid,
                    "group_name": name,
                    "description": "",
                    "language": language,
                    "sid": sid,
                    "randomization_group": "",
                    "grelevance": relevance_by_name.get(name, ""),
                })
                l10n_target.append(row)
                l10n_rows.append(row)
                next_l10n_id += 1
            groups_by_name[name] = gid

    for order, name in enumerate(requested_names, start=0):
        gid = groups_by_name[name]
        _set_row(groups_by_gid[gid], {"group_order": str(order)})
        for localized in l10n_rows:
            if localized.findtext("gid") == gid:
                _set_row(localized, {"group_order": str(order)})
    return groups_by_name


def _theme_for_type(question_type: str) -> str:
    return {"L": "listradio", "M": "multiplechoice", "S": "shortfreetext", "T": "longfreetext", "N": "numerical"}.get(question_type, "listradio")


def _qid_for_code(root: ET.Element, code: str) -> str:
    for row in root.findall("./questions/rows/row"):
        if row.findtext("title") == code:
            return row.findtext("qid", "")
    raise ValueError(f"Neue Frage {code} wurde nicht angelegt")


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
    by_code: dict[str, WorkbookQuestion],
) -> ET.Element:
    template_row = _clone_template_row(root, "questions")
    section = _copy_section(root, "questions")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen questions/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    source_by_code = {row.findtext("title", ""): row for row in _clone_template_section_rows(root, "questions")}
    next_qid = max((int(row.findtext("qid") or "0") for row in source_by_code.values()), default=0) + 1
    order = 0
    for question in by_code.values():
        code = question.code
        source_row = source_by_code.get(code)
        if source_row is None:
            source_row = _clone_or_empty(template_row)
            relevance = question.condition if question.condition is not None else "1"
            _set_row(source_row, {"qid": str(next_qid), "parent_qid": "0", "sid": sid,
                                  "type": question.question_type, "title": code, "other": "N",
                                  "mandatory": "N", "encrypted": "N", "scale_id": "0",
                                  "same_default": "0", "relevance": relevance,
                                  "question_theme_name": _theme_for_type(question.question_type),
                                  "modulename": "", "same_script": "0"})
            next_qid += 1
        else:
            source_row = deepcopy(source_row)
        order += 1
        _set_row(source_row, {
            "sid": sid,
            "gid": groups_by_name[question.group_name],
            "type": question.question_type,
            "title": question.code,
            "question_order": str(order),
        })
        if question.condition is not None:
            _set_row(source_row, {"relevance": question.condition})
        rows.append(source_row)
    return section


def _build_question_l10ns(
    root: ET.Element,
    by_code: dict[str, WorkbookQuestion],
) -> ET.Element:
    template_row = _clone_template_row(root, "question_l10ns")
    section = _copy_section(root, "question_l10ns")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen question_l10ns/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    existing_qid = {r.findtext("title", ""): r.findtext("qid", "") for r in root.findall("./questions/rows/row")}
    existing_l10n = {r.findtext("qid", ""): r for r in _clone_template_section_rows(root, "question_l10ns")}
    next_l10n_id = max((int(r.findtext("id") or "0") for r in existing_l10n.values()), default=0) + 1
    language = root.findtext("./surveys/rows/row/language") or root.findtext("./surveys_languagesettings/rows/row/surveyls_language") or "de"
    for question in by_code.values():
        qid = existing_qid.get(question.code)
        if qid and qid in existing_l10n:
            row = deepcopy(existing_l10n[qid])
        else:
            row = _clone_or_empty(template_row)
            qid = _qid_for_code(root, question.code)
            _set_row(row, {"id": str(next_l10n_id), "qid": qid, "help": "", "script": ""})
            next_l10n_id += 1
        _set_row(row, {"question": _question_html(question), "language": language})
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


def _retained_qids(root: ET.Element, by_code: dict[str, WorkbookQuestion]) -> set[str]:
    return {
        row.findtext("qid", "")
        for row in root.findall("./questions/rows/row")
        if row.findtext("title", "") in by_code
    }


def _code_for_qid(root: ET.Element, qid: str | None) -> str:
    for row in root.findall("./questions/rows/row"):
        if row.findtext("qid") == qid:
            return row.findtext("title", "")
    raise ValueError(f"Keine Frage für qid {qid} gefunden")


def _build_answers(
    root: ET.Element,
    by_code: dict[str, WorkbookQuestion],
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
        question = by_code.get(source_row.findtext("title", ""))
        if question is None:
            continue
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
    by_code: dict[str, WorkbookQuestion],
) -> ET.Element:
    template_row = _clone_template_row(root, "answer_l10ns")
    section = _copy_section(root, "answer_l10ns")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen answer_l10ns/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    existing_l10n = {
        row.findtext("aid", ""): row
        for row in _clone_template_section_rows(root, "answer_l10ns")
    }
    next_l10n_id = max((int(row.findtext("id") or "0") for row in existing_l10n.values()), default=400000) + 1
    language = root.findtext("./languages/language") or "de"
    for answer_row in _clone_template_section_rows(root, "answers"):
        aid = answer_row.findtext("aid", "")
        if aid in existing_l10n:
            row = deepcopy(existing_l10n[aid])
        else:
            row = _clone_or_empty(template_row)
            _set_row(row, {"id": str(next_l10n_id), "aid": aid})
            next_l10n_id += 1
        qid = answer_row.findtext("qid", "")
        question = by_code[_code_for_qid(root, qid)]
        answer_code = answer_row.findtext("code", "")
        answer = next((item for item in question.answers if item.code == answer_code), None)
        if answer is None:
            raise ValueError(f"Antwort {answer_code} für Frage {question.code} fehlt")
        _set_row(row, {"answer": answer.text, "language": language})
        rows.append(row)
    return section


def _build_attributes(
    root: ET.Element,
    by_code: dict[str, WorkbookQuestion],
) -> ET.Element:
    section = _copy_section(root, "question_attributes")
    rows = section.find("rows")
    if rows is None:
        raise ValueError("Die LSS-Vorlage hat keinen question_attributes/rows-Bereich")
    for old in list(rows):
        rows.remove(old)

    template_row = _clone_template_row(root, "question_attributes")
    retained_qids = _retained_qids(root, by_code)
    for source_row in _clone_template_section_rows(root, "question_attributes"):
        attribute = source_row.findtext("attribute")
        qid = source_row.findtext("qid") or ""
        if qid not in retained_qids:
            continue
        question = by_code[_code_for_qid(root, qid)] if attribute == "hidden" else None
        if attribute in ("answer_order", "random_group", "hide_tip") or (
            attribute == "hidden" and question is not None and question.hidden != ""
        ):
            continue
        rows.append(deepcopy(source_row))

    for source_question in _clone_template_section_rows(root, "questions"):
        qid = source_question.findtext("qid") or ""
        question = by_code.get(source_question.findtext("title", ""))
        if question is None:
            continue
        for attribute, value in (
            ("answer_order", "random"),
            ("random_group", question.randomization_group),
            ("hide_tip", question.hide_tip),
        ):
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
        if question.hidden != "":
            row = _clone_or_empty(template_row)
            _set_row(row, {
                "qid": qid,
                "attribute": "hidden",
                "value": question.hidden,
                "language": "",
            })
            rows.append(row)
    return section


def export_workbook(source: str | Path, output: str | Path) -> int:
    """Export the simple editable question/answer workbook used by this converter."""
    import openpyxl

    root = ET.parse(source).getroot()
    question_rows = root.findall("./questions/rows/row")
    group_order = {
        row.findtext("gid", ""): _int_or(row.findtext("group_order"), 0)
        for row in root.findall("./groups/rows/row")
    }
    question_rows.sort(key=lambda row: (
        group_order.get(row.findtext("gid", ""), 0),
        _int_or(row.findtext("question_order"), 0),
    ))
    texts = {r.findtext("qid"): r.findtext("question", "") for r in root.findall("./question_l10ns/rows/row")}
    groups = {r.findtext("gid"): r.findtext("group_name", "") for r in root.findall("./group_l10ns/rows/row")}
    answers: dict[str, list[tuple[str, str]]] = {}
    answer_text = {r.findtext("aid"): r.findtext("answer", "") for r in root.findall("./answer_l10ns/rows/row")}
    for row in root.findall("./answers/rows/row"):
        answers.setdefault(row.findtext("qid", ""), []).append((answer_text.get(row.findtext("aid"), ""), row.findtext("assessment_value", "0")))
    attrs: dict[str, dict[str, str]] = {}
    for row in root.findall("./question_attributes/rows/row"):
        attrs.setdefault(row.findtext("qid", ""), {})[row.findtext("attribute", "")] = row.findtext("value", "") or "0"
    group_relevance = {r.findtext("gid", ""): r.findtext("grelevance", "") or "" for r in root.findall("./groups/rows/row")}
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Fragen und Antworten"
    sheet.append(["Nr.", "Fragengruppe", "Fragencode", "Frage", "Antworten", "Bewertung der Antwort", "Randomisierungsgruppenname", "Tip Anzeigen", "Diese Frage immer verstecken", "Bedingung (Fragengruppe)", "Bedingung (Frage)", "Fragetyp"])
    number = 1
    for q in question_rows:
        qid = q.findtext("qid", "")
        qattrs = attrs.get(qid, {})
        group = next((g for gid, g in groups.items() if gid == q.findtext("gid")), "")
        qa = answers.get(qid, [("", "0")])
        for index, (text, score) in enumerate(qa):
            sheet.append([number, group, q.findtext("title", ""),
                          texts.get(qid, ""), text, score,
                          qattrs.get("random_group", ""),
                          qattrs.get("hide_tip", "0"),
                          qattrs.get("hidden", "0"),
                          group_relevance.get(q.findtext("gid", ""), "0"),
                          q.findtext("relevance", ""),
                          q.findtext("type", "L")])
            number += 1
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    book.save(output)
    return len(question_rows)


def _int_or(value: str | None, default: int) -> int:
    try:
        return int(value) if value is not None else default
    except ValueError:
        return default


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
