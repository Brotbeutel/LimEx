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

1. `Name der Gruppe`
2. `Fragencode`
3. `Frage`
4. `Antworten`
5. `Bewertung der Antwort`
6. `Randomisierungsgruppenname`
7. `Tip Anzeigen`

Jede Antwort wird als eigene Zeile geführt. Die Frageangaben stehen in der ersten Antwortzeile.

### 2. Arbeitsmappe bearbeiten

Öffne `umfrage.xlsx` in Excel und bearbeite die Antworten und gewünschten Werte. Lass die Überschriften unverändert und behalte die ursprüngliche LSS-Datei: Sie wird im nächsten Schritt als Vorlage benötigt. In `Tip Anzeigen` steht `1` für Tipp ausblenden und `0` für Tipp anzeigen.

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

## Spalte „Tip Anzeigen“

Die Spalte wird dem LimeSurvey-Frageattribut `hide_tip` zugeordnet. Sie steuert das Ausblenden des Tipps/Hilfetextes und ist unabhängig vom Attribut `hidden`, das eine ganze Frage verbirgt. Zulässige Werte sind `0` und `1`; beim Einlesen werden auch Ja/Nein- und True/False-Schreibweisen erkannt. Ein leerer Wert wird als `0` behandelt.

## Hinweise

- Die Arbeitsmappe muss die erwarteten Spaltenüberschriften enthalten.
- Für den Rückexport müssen die Fragen zur LSS-Vorlage passen und die Gruppennamen müssen mit den Gruppen der Vorlage übereinstimmen.
- Die aktuelle vereinfachte Tabellenstruktur ist auf Fragen mit Antwortoptionen ausgelegt.

## Entwicklung

Quellcode liegt in `src/limex`, Tests in `tests`. Die Analyse- und Umsetzungsnotizen befinden sich in `docs`.
