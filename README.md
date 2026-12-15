# Stromlage Deutschland

Ein lokal startbares Streamlit-Dashboard für den deutschen Strommarkt. Es zeigt
Netzfrequenz, Stromerzeugung und Verbrauch, Importe/Exporte nach Nachbarland
sowie Day-ahead-Börsenpreise. Die Ansichten aktualisieren sich alle 15 Minuten,
solange das Browser-Tab geöffnet ist.

## Inhaltsverzeichnis

- [Dashboard-Vorschau](#dashboard-vorschau)
- [Voraussetzungen](#voraussetzungen)
- [Installation unter Windows](#installation-unter-windows)
- [Dashboard starten](#dashboard-starten)
- [Angezeigte Kennzahlen](#angezeigte-kennzahlen)
- [Datenquellen und Aktualität](#datenquellen-und-aktualität)
- [Projektstruktur](#projektstruktur)
- [Tests](#tests)

## Dashboard-Vorschau

![Vollständiger Screenshot des Strom-Dashboards](screenshots/dashboard.png)

## Voraussetzungen

- Python 3.10 oder neuer
- Internetverbindung zur Energy-Charts-API

## Installation unter Windows

PowerShell im Projektordner öffnen:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Falls die Aktivierung in PowerShell gesperrt ist, kann Streamlit direkt mit dem
Projektinterpreter gestartet werden:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Dashboard starten

Nach dem Klonen oder Herunterladen des Projekts im Projektordner die Datei
[start_dashboard.bat](start_dashboard.bat) doppelklicken. Ein Klick auf den
Link in einer online angezeigten README lädt die Datei nur herunter; er kann
sie nicht ausführen. Beim ersten Start erstellt die Batch-Datei eine virtuelle
Umgebung und installiert die benötigten Pakete; danach startet sie das
Dashboard und öffnet es im Standardbrowser. Das Konsolenfenster zeigt den
Dashboard-Namen und die lokale Adresse an und muss geöffnet bleiben, solange
das Dashboard genutzt wird. Mit `Strg+C` lässt es sich beenden.

Alternativ kann das Dashboard nach der Installation manuell in PowerShell
gestartet werden:

```powershell
streamlit run app.py
```

Streamlit öffnet das Dashboard standardmäßig unter
`http://localhost:8501`. Für einen Zugriff im lokalen Netzwerk:

```powershell
streamlit run app.py --server.address 0.0.0.0
```

## Angezeigte Kennzahlen

Fachbegriffe werden direkt bei den zugehörigen Kennzahlen, Diagrammen und
Tabellenspalten auf der Seite erläutert.

- **Netzfrequenz:** Messung der kontinentaleuropäischen Netzfrequenz in
  Freiburg, Deutschland. Die Frequenz wird mit einer Sekunde Auflösung
  geliefert; das Dashboard zeigt den Verlauf der letzten 15 Minuten. Der
  Sollwert beträgt 50 Hz; 49,95–50,05 Hz ist der Frequenzqualitätsbereich.
  Bei starkem Absinken können Schutzsysteme im Bereich von etwa 49–48 Hz
  stufenweise Verbraucher trennen, um einen größeren Ausfall zu verhindern.
  Das ist ein ernster Netznotfall, aber keine feste Blackout-Schwelle. Siehe
  [EU-Verordnung 2017/1485, Artikel 127](https://eur-lex.europa.eu/eli/reg/2017/1485/oj)
  und
  [EU-Verordnung 2017/2196, Artikel 15](https://eur-lex.europa.eu/eli/reg/2017/2196/oj).
- **Erzeugung und Verbrauch:** Leistung in MW, nach Energieträgern aggregiert.
  Die Gesamtproduktion ist die Summe der verfügbaren Erzeugungsarten.
  Pumpspeicherverbrauch, Last, Grenzhandel und Kennzahlen werden dabei nicht
  als Erzeugung addiert. Die API stellt keine Live-Leistung einzelner
  Kraftwerksblöcke bereit. Beim Überfahren einer farbigen Fläche zeigt das
  Diagramm den nächstgelegenen 15-Minuten-Wert und dessen Anteil an der
  Gesamterzeugung; die Legende folgt der Stapelreihenfolge.
- **Produktion / Verbrauch:** Anteil der aggregierten Eigenproduktion am
  gemeldeten Verbrauch. Der Wert kann über 100 % liegen, wenn im betrachteten
  Zeitraum netto exportiert wird. Ein zweiter Fortschrittsbalken zeigt den
  Erneuerbaren-Anteil am Verbrauch.
- **Grenzflüsse:** Die Ländertabelle zeigt geplante kommerzielle Handelswerte
  und physische Stromflüsse getrennt. Positive Handelswerte bedeuten Import,
  negative Werte Export. Die physischen Flüsse können gegenüber den
  Handelsdaten zeitlich verzögert sein. Die Karte stellt die neun direkten
  Nachbarländer schematisch dar; weitere Marktverbindungen stehen in der Tabelle.
  Auch Handel mit nicht benachbarten Ländern ist über gekoppelte Märkte möglich.
  Strom kann dabei durch andere Länder transitieren; der geplante Handel ist
  keine direkte Leitung und muss nicht dem tatsächlichen Netzfluss entsprechen.
- **Importwert:** Geschätzter Wert der geplanten Importe für ein
  Viertelstundenintervall, bewertet mit dem deutschen Day-ahead-Preis. Das ist
  keine tatsächliche Handelsabrechnung und berücksichtigt weder
  Übertragungsentgelte noch Verluste oder Intraday-Geschäfte.
- **Börsenpreis:** Day-ahead-Spotpreis der Gebotszone DE-LU in EUR/MWh. Das
  Dashboard rechnet ihn zusätzlich als ct/kWh um (EUR/MWh geteilt durch 10).
  Das ist kein Haushaltsstromtarif inklusive Netzentgelten, Steuern und Abgaben.
- **Preisvergleich:** Der aktuelle Preis wird mit dem Mittelwert derselben
  Viertelstunde der letzten 7, 30 oder 90 Tage verglichen. Als „teurer“ oder
  „günstiger“ gilt eine Abweichung von mindestens 10 % oder 5 EUR/MWh
  (maßgeblich ist die größere Schwelle).
- **Tagesverlauf:** Vergangene Day-ahead-Lieferintervalle sind durchgezogen,
  noch ausstehende Intervalle gestrichelt dargestellt.

## Datenquellen und Aktualität

Alle Daten werden über die öffentliche API von
[Energy-Charts / Fraunhofer ISE](https://api.energy-charts.info/) bezogen. Die
Day-ahead-Preise stammen laut API-Lizenzangabe von
[SMARD / Bundesnetzagentur](https://www.smard.de/). Die API stellt Frequenz,
Erzeugung, Verbrauch, Preise und Grenzflüsse mit unterschiedlichen
Aktualisierungsständen bereit. Deshalb zeigt das Dashboard die jeweiligen
Zeitstempel an und kennzeichnet verzögerte Werte, statt sie als Live-Daten
auszugeben.

Die API ist rate-limitiert. Erfolgreiche Antworten werden im laufenden
Streamlit-Prozess 15 Minuten zwischengespeichert. Bei einem Fehler wird die
betroffene Quelle mit Fehlermeldung angezeigt; andere Datenbereiche bleiben
weiterhin nutzbar. Mit **Jetzt aktualisieren** kann der Cache manuell geleert
werden.

Die API-Antworten enthalten Lizenzhinweise. Die Preise für DE-LU sind laut
API-Antwort unter CC BY 4.0 von der Bundesnetzagentur / SMARD ausgewiesen;
für die übrigen Daten gilt die von Energy-Charts angegebene Lizenz. Vor einer
öffentlichen Weiterverwendung bitte die jeweiligen Lizenzbedingungen prüfen.

## Projektstruktur

```text
app.py                    Streamlit-Oberfläche und Diagramme
start_dashboard.bat       Windows-Startdatei
strom_dashboard/
  api.py                  Energy-Charts-API und Zeitreihen-Normalisierung
  metrics.py              Kennzahlen und Vergleichsberechnungen
tests/
  test_metrics.py         Tests für Kennzahlen und Grenzfälle
requirements.txt          Python-Abhängigkeiten
.streamlit/config.toml    Theme- und Server-Einstellungen
```

## Tests

```powershell
python -m unittest discover -s tests -v
```

Die Tests prüfen Berechnungen lokal und benötigen keine API-Verbindung.
