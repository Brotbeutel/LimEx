import argparse
from pathlib import Path

from .lss import export_lss


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="limex-lss",
        description="Erzeugt aus einer LimeSurvey-Arbeitsmappe eine LSS-Datei",
    )
    parser.add_argument("workbook", help="Pfad zur korrigierten XLSX-Datei")
    parser.add_argument("template", help="Pfad zur originalen LSS-Datei")
    parser.add_argument("-o", "--output", help="Zielpfad der neuen LSS-Datei")
    args = parser.parse_args()

    workbook = Path(args.workbook)
    template = Path(args.template)
    output = Path(args.output) if args.output else template.with_name(template.stem + "_edit.lss")
    count = export_lss(template, workbook, output)
    print(f"{count} Fragen wurden in {output} exportiert.")


if __name__ == "__main__":
    main()
