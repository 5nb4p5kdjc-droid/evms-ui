# EVMS UI

Die Oberfläche für EVMS Desktop auf Debian 13 mit Xfce. Persönliche Einstellungen, Notizen und Bilder gehören nicht in dieses öffentliche Projekt.

## So kommen Änderungen an

EVMS Desktop ab 2.3.3 enthält den Updater und die lokale Basis. Die Installation erfolgt einmalig in der EVMS-Zentrale unter **Updates → Neues EVMS-Paket auswählen**. Nach der nächsten Anmeldung prüft EVMS neue Oberflächen im Benutzerkonto. Der Stand ist unter **Updates** sichtbar. Dort lassen sich Programmupdates und Designänderungen unabhängig pausieren.

Das System lädt vier signierte Programmdateien. Sie laufen mit den Rechten des angemeldeten Benutzers und haben damit Zugriff auf dessen Dateien. Nur Vertrauenspersonen dürfen Änderungen an main oder den Workflows vornehmen. Das GitHub-Konto mit Zwei-Faktor-Anmeldung schützen. Firmware, Systemstart, Debian-Pakete und der Updater selbst werden über diesen Weg nicht verändert.

## Freigabe

1. Geprüfte Änderungen an den vier Dateien unter `ui/usr/lib/evms-ui` zusammen mit einer höheren Version in `ui/DEBIAN/control` auf main übernehmen.
2. GitHub Actions prüft den Paketbau und signiert die Nutzdaten mit Sigstore über die Identität des Workflows auf main. Ein Negativtest verändert das signierte Dokument und muss fehlschlagen.
3. Der Zweig `updates` enthält die aktuelle Version samt Signaturnachweis in einer Datei. Die Signatur wird im öffentlichen Transparenzprotokoll registriert. Der Zeitplan erneuert den Nachweis wöchentlich. Bei längerem Stillstand den Workflow erneut starten.
4. Zum Zurücknehmen einer Veröffentlichung die letzte funktionierende Oberfläche mit einer höheren Version freigeben. Der Empfänger verwirft veraltete, falsch signierte oder unbekannte Inhalte.

Zur lokalen Paketprüfung im Projektverzeichnis mit Python 3 und dpkg-dev `python3 repository.py /tmp/evms-apt-test` ausführen. Der Zielordner muss neu sein. Die lokalen Testergebnisse sind unsigniert und werden nicht verteilt.


## EVMS Office

Unter **EVMS-Zentrale → Office** die offiziellen ONLYOFFICE Desktop Editors als Linux-DEB herunterladen und lokal mit GDebi installieren. Die vier EVMS-Verknüpfungen werden beim nächsten EVMS-Anmelden im Anwendungsmenü und auf dem Desktop angelegt, ohne vorhandene Dateien zu überschreiben. Vor der ONLYOFFICE-Installation öffnen die drei Editor-Verknüpfungen die Installationshilfe. Das Dock-Kontextmenü öffnet die Office-Zentrale und bei installiertem Editor die drei Dokumenttypen. EVMS Note steht unabhängig von ONLYOFFICE zur Verfügung: lokale Notizbücher, Abschnitte und Seiten, Textformatierung, Suche über alle Seiten, Aufzählungen, Aufgaben, Texttabellen, Dateianhänge, Freihandzeichnungen, Rückgängig/Wiederholen, HTML-Export sowie ZIP-Sicherungen und Import als Kopie. Bestehende einfache Notizen werden automatisch migriert. Alles bleibt im Benutzerprofil. Es ist kein Microsoft OneNote-Client; .one-Import, OCR, Handschrifterkennung und Cloud-Synchronisation werden nicht unterstützt. ONLYOFFICE bleibt ein eigenständiges Programm; das signierte UI-Update installiert keine Fremdsoftware und ändert keine Dateizuordnungen.

Nach der Anmeldebegrüßung zeigt die Notch ausschließlich einen roten Ausschaltknopf. Ein Klick öffnet eine Bestätigung, anschließend wird regulär über die Xfce-Sitzung heruntergefahren.
