"""Generate LimeSurvey competence-report XML from a LimEx workbook."""

from pathlib import Path
from io import BytesIO
import xml.etree.ElementTree as ET

from .workbook import WorkbookQuestion, read_workbook


def export_report_xml(
    workbook: str | Path,
    template: str | Path,
    output: str | Path,
) -> int:
    """Copy a report XML template and replace its competence question mapping.

    Questions are grouped by their randomization-group name, even when they
    come from different LimeSurvey question groups. This brings hidden
    question-pool items into the same report competence as their visible
    counterparts. Questions without a randomization group are grouped by
    survey question-group name instead. The returned integer is the number of
    generated report competences.
    """
    questions = read_workbook(workbook)
    if not questions:
        raise ValueError("Die Arbeitsmappe enthält keine Fragen")

    by_code: dict[str, WorkbookQuestion] = {}
    for question in questions:
        if question.code in by_code:
            raise ValueError(f"Der Fragencode {question.code} kommt mehrfach in der Arbeitsmappe vor")
        by_code[question.code] = question

    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    tree = ET.parse(template, parser=parser)
    root = tree.getroot()
    areas = root.findall("./competenceAreas/competenceArea")
    if len(areas) != 1:
        raise ValueError("Das XML-Template muss genau eine competenceArea enthalten")
    area = areas[0]
    area_id = area.get("id", "quiz")
    area_key = area.get("key", area_id)

    grouped: dict[tuple[str, str], list[WorkbookQuestion]] = {}
    for question in questions:
        # A report competence follows the randomization group across LimeSurvey
        # groups, so reserve-pool questions join their visible counterparts.
        bucket = (
            "randomization",
            question.randomization_group,
        ) if question.randomization_group else ("question_group", question.group_name)
        grouped.setdefault(bucket, []).append(question)

    for child in list(area):
        area.remove(child)
    for index, bucket_questions in enumerate(grouped.values(), start=1):
        competence_id = f"{area_key}_{index}"
        competence = ET.SubElement(area, "singleCompetence", {"id": competence_id, "key": competence_id})
        question_list = ET.SubElement(competence, "questions")
        for question in bucket_questions:
            ET.SubElement(question_list, "question", {"code": question.code})

    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(tree, space="    ")
    _write_xml_preserving_block_cdata(tree, output_path)
    return len(grouped)


def _write_xml_preserving_block_cdata(tree: ET.ElementTree, output: Path) -> None:
    """Serialize block HTML as CDATA instead of escaping its markup."""
    cdata_values: dict[str, str] = {}
    for index, block in enumerate(tree.getroot().iter("block")):
        value = block.text
        if value and "<" in value and ">" in value:
            marker = f"__LIMEX_CDATA_BLOCK_{index}__"
            cdata_values[marker] = value.replace("]]>", "]]]]><![CDATA[>")
            block.text = marker

    buffer = BytesIO()
    tree.write(buffer, encoding="UTF-8", xml_declaration=True)
    serialized = buffer.getvalue().decode("UTF-8")
    for marker, value in cdata_values.items():
        serialized = serialized.replace(marker, f"<![CDATA[{value}]]>")
    output.write_bytes(serialized.encode("UTF-8"))
