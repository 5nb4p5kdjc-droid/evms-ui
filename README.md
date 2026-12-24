# EVMS UI

Die Oberfläche setzt die separat installierte Basis EVMS Desktop 2.3 und Debian 13 mit Xfce voraus.
Dieses Projekt enthält nur die Oberfläche und die Paketverwaltung. Bilder und Benutzerprofile bleiben lokal.

## Automatische Prüfung

Bei Änderungen an der Oberfläche prüft GitHub Actions die Python-Syntax, baut das Debian-Paket und vergleicht den Paketindex mit seinem Inhalt. Diese Prüfung braucht keinen Signaturschlüssel. Sie installiert nichts auf dem Zielrechner.

## Freigaben

Änderungen an der Oberfläche gehören in ui/usr/lib/evms-ui. Im selben geprüften Commit die Version in ui/DEBIAN/control erhöhen.
Die Veröffentlichung ist anfangs ausgeschaltet. Sie setzt einen eigenen Signaturschlüssel im GitHub-Actions-Secret `EVMS_SIGNING_KEY` und die Repository-Variable `EVMS_RELEASE_ENABLED` mit dem Wert `true` voraus. Den privaten Schlüssel niemals in das Projekt oder einen Chat kopieren. Vor der ersten Aktivierung muss der öffentliche Schlüssel am Zielrechner geprüft und ausschließlich dieser Paketquelle zugeordnet werden.
Nach der Aktivierung den Workflow für main einmal manuell starten. Danach veröffentlicht er bei Änderungen an den Paketdateien auf main die Version im Zweig apt. Nur vertrauenswürdige Personen dürfen main oder die Workflows ändern.
Wer diesen Code und den Signiervorgang kontrolliert, kann Software mit Systemrechten auf verbundenen Rechnern installieren. Das GitHub-Konto mit Zwei-Faktor-Anmeldung schützen.
Keine fremden Pull Requests ungeprüft übernehmen. Keine persönlichen Daten, privaten Bilder oder Schlüssel einchecken.
Der Workflow signiert die Release-Metadaten wöchentlich neu. Sie sind 45 Tage gültig. Bei deaktivierten Zeitplänen vor der nächsten Veröffentlichung den Workflow auf main starten.

## Lokaler Test

Im Stammverzeichnis mit installiertem dpkg-dev und Python 3 den Befehl python3 repository.py /tmp/evms-apt-test ausführen.
Das Zielverzeichnis darf noch nicht existieren. Nur eine signierte Ausgabe darf an die Paketverwaltung gehen.
