import argparse
from pathlib import Path

from .report_xml import export_report_xml


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="limex-report",
        description="Erzeugt einen Kompetenzbericht-XML aus einer LimEx-Arbeitsmappe",
    )
    parser.add_argument("workbook", help="Pfad zur LimEx-XLSX-Datei")
    parser.add_argument("template", help="Pfad zum XML-Berichtstemplate")
    parser.add_argument("-o", "--output", help="Pfad für die erzeugte XML-Datei")
    args = parser.parse_args()

    workbook = Path(args.workbook)
    template = Path(args.template)
    output = Path(args.output) if args.output else workbook.with_name(workbook.stem + "_report.xml")
    count = export_report_xml(workbook, template, output)
    print(f"Berichts-XML mit {count} Kompetenzgruppen wurde in {output} gespeichert.")


if __name__ == "__main__":
    main()
