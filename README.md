# LimEx

LimEx wandelt LimeSurvey-Umfragen im `.lss`-Format in eine bearbeitbare Excel-Arbeitsmappe um und kann Änderungen aus der Arbeitsmappe zurück in eine importierbare `.lss`-Datei übernehmen.

## Voraussetzungen

- Python 3.10 oder neuer
- `openpyxl` (wird als Projektabhängigkeit installiert)

## Einmalige Einrichtung

Öffne PowerShell und wechsle in den Projektordner. Installiere LimEx dort einmalig:

```powershell
cd C:\GitHub\LimEx
python -m pip install -e .
```

## Eine Umfrage bearbeiten: Schritt für Schritt

Lege die LimeSurvey-Exportdatei `.lss` im Projektordner ab oder notiere ihren vollständigen Pfad.

### 1. LSS-Datei in Excel umwandeln

Führe in PowerShell im Projektordner folgenden Befehl aus. Er erzeugt `umfrage.xlsx` im aktuellen Ordner:

```powershell
python -c "from limex import export_workbook; print(export_workbook('umfrage.lss', 'umfrage.xlsx'), 'Fragen exportiert')"
```

Ersetze `umfrage.lss` durch den Namen deiner Quelldatei. Bei Dateien in einem anderen Ordner gib den vollständigen Pfad an, zum Beispiel `C:/Umfragen/meine_umfrage.lss`.

Die Arbeitsmappe enthält das Tabellenblatt `Fragen und Antworten` mit diesen Spalten:

1. `Nr.` – fortlaufende Nummer jeder Datenzeile
2. `Fragengruppe`
3. `Fragencode`
4. `Frage`
5. `Antworten`
6. `Bewertung der Antwort`
7. `Randomisierungsgruppenname`
8. `Tip Anzeigen`
9. `Diese Frage immer verstecken`
10. `Bedingung (Fragengruppe)`
11. `Bedingung (Frage)`
12. `Fragetyp`

Jede Antwort wird als eigene Zeile geführt. Gruppenname, Fragencode, Fragetext, Randomisierungsgruppe und Frageattribute werden in jeder Antwortzeile wiederholt, damit beim Bearbeiten keine leeren Felder entstehen. Die Zeilennummer wird beim Export neu fortlaufend vergeben. Der LSS→Excel-Export sortiert Fragen nach `group_order` und danach nach `question_order`. Beim Rückexport werden wiederholte Zeilen derselben Frage als eine Frage mit mehreren Antworten behandelt. Wenn du alle Zeilen einer Frage löschst, wird diese Frage auch aus der erzeugten LSS-Datei entfernt. Gruppen ohne Fragen werden ebenfalls aus der LSS-Datei entfernt. Neue Excel-Zeilen mit einem neuen Fragencode legen eine Frage an; ihre Gruppe wird bei Bedarf ebenfalls neu erstellt. Neue Fragen verwenden aktuell LimeSurveys Fragetyp `L` (Einfachauswahl). Gib dafür Fragencode, Fragetext, Gruppe und mindestens eine Antwort an. Die Reihenfolge der ersten Zeile jeder Frage in Excel bestimmt die Reihenfolge der Fragen in LimeSurvey. Die Fragengruppen werden nach dem ersten Auftreten ihres Namens in Excel sortiert; die Reihenfolge der Fragen innerhalb der Gruppe folgt ebenfalls Excel. `Bedingung (Fragengruppe)` wird als `groups.grelevance` für die ganze Fragengruppe übernommen. `Bedingung (Frage)` wird als `questions.relevance` für die einzelne Frage übernommen. LimeSurvey bezeichnet die ExpressionScript-Bedingung in der Oberfläche als Condition; die LSS-Datei speichert sie als Relevanz-Ausdruck. Beide Bedingungsfelder dürfen leer sein; ein leerer Wert entfernt die jeweilige Relevanzbedingung. `Fragetyp` ist der LimeSurvey-Typcode; für neue Zeilen wird `L` verwendet, wenn das Feld leer ist.

### 2. Arbeitsmappe bearbeiten

Öffne `umfrage.xlsx` in Excel und bearbeite die Antworten und gewünschten Werte. Lass die Überschriften unverändert und behalte die ursprüngliche LSS-Datei: Sie wird im nächsten Schritt als Vorlage benötigt. In `Tip Anzeigen` steht `1` für Tipp ausblenden und `0` für Tipp anzeigen. In `Diese Frage immer verstecken` steht `1` für Frage verbergen und `0` für Frage anzeigen.

Die **Fettschrift der Zelle `Frage`** wird beim Rückexport in LimeSurvey-HTML (`<strong>…</strong>`) umgesetzt. Formatiere daher die Fragezelle fett; die Antwortzellen beeinflussen die Formatierung des Fragetextes nicht.

### 3. Excel zurück in eine LSS-Datei umwandeln

Installiere das Projekt zunächst, falls noch nicht geschehen:

```powershell
python -m pip install -e .
```

Rufe den Converter dann in PowerShell aus dem Projektordner auf. Die Modulform funktioniert auch, wenn Windows den separaten Befehl `limex-lss` nicht im `PATH` findet. Sie erstellt `umfrage_import.lss`:

```powershell
python -m limex.cli umfrage.xlsx umfrage.lss -o umfrage_import.lss
```

Ersetze `umfrage.xlsx` und `umfrage.lss` durch die **Dateinamen, die tatsächlich im Projektordner liegen**. Im mitgelieferten Beispiel lautet der Befehl:

```powershell
python -m limex.cli LimeSurvey_639857_Fragen_Antworten_Bewertung_Randomisierung_edit.xlsx limesurvey_survey_639857.lss -o umfrage_import.lss
```

Die erste Datei ist die bearbeitete Excel-Arbeitsmappe, die zweite die originale LSS-Vorlage. Wenn du `-o` weglässt, wird neben der Vorlage eine Datei mit dem Suffix `_edit.lss` erstellt. Alternativ funktioniert nach der Installation auch `limex-lss` mit denselben Argumenten, sofern der Python-Skripte-Ordner in `PATH` eingetragen ist.

### 4. LSS-Datei in LimeSurvey importieren

Importiere `umfrage_import.lss` über die Importfunktion in LimeSurvey. Die ursprüngliche `.lss` bleibt unverändert.

## Aufruf aus Python

Falls du statt der Kommandozeile ein Python-Skript verwendest, lauten die entsprechenden Aufrufe:

```python
from limex import export_lss

anzahl = export_lss("umfrage.lss", "umfrage.xlsx", "umfrage_import.lss")
print(f"{anzahl} Fragen exportiert")
```

Die originale LSS-Datei wird als Vorlage benötigt, da sie Survey-, Gruppen-, Sprach- und Frageinformationen enthält, die nicht in der vereinfachten Arbeitsmappe stehen.

## Berichts-XML erzeugen

LimEx kann zusätzlich eine XML-Datei für den Kompetenzbericht aus einer LimEx-Arbeitsmappe erzeugen. Dazu wird ein vorhandenes XML-Berichtstemplate benötigt: dessen Berichtstexte, Seiten, Bilder, CSS- und Kompetenzstufen-Einstellungen bleiben erhalten; die Einträge unter `competenceAreas` werden aus den Fragen in Excel neu aufgebaut.

Installiere LimEx einmalig im Projektordner (`python -m pip install -e .`) und führe dann in PowerShell aus:

```powershell
python -m limex.report_cli "1_Einsteiger_1.xlsx" "C:\Pfad\limesurvey-HSF-Quiz_Einsteiger.xml" -o "1_Einsteiger_1_report.xml"
```

Die Excel-Datei muss die LimEx-Spaltenüberschriften enthalten. Ausgeblendete Fragengruppen, zum Beispiel Fragenpools mit `Bedingung (Fragengruppe)` gleich `0`, werden nicht verworfen. Fragen aus verschiedenen LimeSurvey-Fragengruppen mit demselben `Randomisierungsgruppenname` werden gemeinsam in einer `<singleCompetence>` zusammengefasst. So landen die Fragen aus einem Pool in derselben XML-Kompetenzgruppe wie die zugehörigen Fragen. Wenn der Randomisierungsgruppenname leer ist, werden die Fragen je Fragengruppe gebündelt. Die Fragecodes aus `Fragencode` werden als `<question code="…"/>` ausgegeben. HTML-Inhalte in Bericht-Textblöcken werden als CDATA ausgegeben, damit die Tags im Berichtstemplate unverändert bleiben. Die Erfolgsmeldung nennt die Anzahl der erzeugten Kompetenzgruppen; in einer Kompetenzgruppe können mehrere Fragecodes stehen. Ohne `-o` wird die Datei neben der Arbeitsmappe mit dem Suffix `_report.xml` gespeichert.

Nach Installation ist derselbe Vorgang auch über `limex-report` verfügbar:

```powershell
limex-report "1_Einsteiger_1.xlsx" "C:\Pfad\limesurvey-HSF-Quiz_Einsteiger.xml" -o "1_Einsteiger_1_report.xml"
```

In Python steht die Funktion `export_report_xml("arbeitsmappe.xlsx", "bericht_template.xml", "bericht.xml")` zur Verfügung.

## Spalte „Tip Anzeigen“

Die Spalte wird dem LimeSurvey-Frageattribut `hide_tip` zugeordnet. Sie steuert das Ausblenden des Tipps/Hilfetextes. Zulässige Werte sind `0` und `1`; beim Einlesen werden auch Ja/Nein- und True/False-Schreibweisen erkannt. Ein leerer Wert wird als `0` behandelt.

## Spalte „Diese Frage immer verstecken“

Die Spalte wird dem LimeSurvey-Frageattribut `hidden` zugeordnet und verbirgt die gesamte Frage. Sie ist unabhängig von `hide_tip`. `1` bedeutet versteckt, `0` bedeutet sichtbar. Wenn eine ältere Arbeitsmappe diese Spalte noch nicht enthält, bleibt der Wert aus der LSS-Vorlage erhalten.

## Hinweise

- Die Arbeitsmappe muss die erwarteten Spaltenüberschriften enthalten.
- Für den Rückexport müssen die Fragen zur LSS-Vorlage passen und die Gruppennamen müssen mit den Gruppen der Vorlage übereinstimmen.
- Die aktuelle vereinfachte Tabellenstruktur ist auf Fragen mit Antwortoptionen ausgelegt.

## Entwicklung

Quellcode liegt in `src/limex`, Tests in `tests`. Die Analyse- und Umsetzungsnotizen befinden sich in `docs`.
