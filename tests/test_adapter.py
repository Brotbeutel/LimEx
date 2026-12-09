import xml.etree.ElementTree as ET
from pathlib import Path

from limex import export_lss, read_workbook


EDIT_WORKBOOK = "LimeSurvey_639857_Fragen_Antworten_Bewertung_Randomisierung_edit.xlsx"
SOURCE_LSS = "limesurvey_survey_639857.lss"


def test_edited_workbook_reads_questions_and_answers():
    questions = read_workbook(EDIT_WORKBOOK)

    assert len(questions) == 333
    assert questions[0].code == "BBBQ01"
    assert len(questions[0].answers) == 4
    assert questions[0].randomization_group == "bbb_1"
    assert sum(answer.assessment_value for answer in questions[0].answers) == 1
    assert [question.code for question in questions if question.text == "Wie lautet der Netzwerkname des Hochschul-WLAN?"] == ["EDUQ01"]


def test_export_replaces_question_tables(tmp_path):
    output = tmp_path / "survey_edit.lss"

    count = export_lss(SOURCE_LSS, EDIT_WORKBOOK, output)
    root = ET.parse(output).getroot()

    assert count == 333
    assert len(root.findall("./questions/rows/row")) == 333
    assert len(root.findall("./question_l10ns/rows/row")) == 333
    assert len(root.findall("./answers/rows/row")) == 1332
    assert len(root.findall("./answer_l10ns/rows/row")) == 1332
    assert len(root.findall("./question_attributes/rows/row")) >= 13000


def test_export_is_below_two_megabyte(tmp_path):
    output = tmp_path / "survey_edit.lss"

    export_lss(SOURCE_LSS, EDIT_WORKBOOK, output)

    assert output.stat().st_size < 2_000_000
