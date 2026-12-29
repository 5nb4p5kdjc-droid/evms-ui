# EVMS Gerätekanäle

Diese Entwicklung bleibt auf den Zweigen `devices/acer` und `devices/mac-mini`.
Der bestehende Hauptzweig und die gemeinsame Veröffentlichung `updates` werden
nicht geändert. Die beiden neuen Zielzweige sind wegen der Git-Referenz
`updates` bewusst `updates-acer` und `updates-mac-mini`.

| Gerät | Quellzweig | Veröffentlichungszweig |
| --- | --- | --- |
| Acer | devices/acer | updates-acer |
| Mac mini mit Debian | devices/mac-mini | updates-mac-mini |

Die Freigabe über `.github/workflows/device-release.yml` läuft ausschließlich bei
Pushes auf diese beiden Quellzweige oder einer dort gestarteten manuellen
Ausführung. Sie prüft Repository-ID, Quellzweig, Zielgerät, Tests und Paketbau.
Die Signaturidentitäten enthalten jeweils den vollständigen Quellzweig. Das
signierte UI-Dokument enthält zusätzlich das Zielgerät und verwendet Schema 2.
Der Updater akzeptiert nur den eigenen Kanal und nutzt einen getrennten Cache.
Es gibt keinen Rückfall auf die gemeinsame GitHub-Quelle. Ein beschädigter
Cache führt zur vorhandenen lokalen Basis. Nach bewusstem Reset bleiben die
höchste akzeptierte Version und die Sperre gegen wiederverwendete Versionsnummern
erhalten. UI-Dateien laufen weiterhin ausschließlich als angemeldeter Benutzer.

Der gemeinsame Design- und Layoutabruf wird im Geräteprofil abgeschaltet; die
lokalen Einstellungen und Inhalte werden nicht gelöscht. Gerätebezogene
Designänderungen können als signierte UI-Änderungen in den jeweiligen Zweig
aufgenommen werden. Debian- und Herstellerupdates bleiben von EVMS unabhängig.
Das getrennte Systempaket für ONLYOFFICE bleibt eine ausdrücklich per
Administratorfreigabe installierbare Komponente. Zukünftige Root-Änderungen
sind nicht Teil der automatisch eingespielten UI.

## Einmalig umstellen (erst nach erfolgreicher Gerätefreigabe)

1. Auf dem jeweiligen Computer als normaler Benutzer bei EVMS anmelden.
   Das Debian-Paket `cosign` muss bereits aus den Debian-Quellen installiert sein.
2. Die geprüfte Datei `client/enroll-device.py` aus einem der beiden Gerätezweige
   lokal herunterladen und prüfen. Beide Zweige enthalten dieselbe Hilfsdatei.
   Aus dem Download-Ordner mit `python3 enroll-device.py` starten.
3. Das Skript erkennt den Hersteller lokal anhand von DMI, prüft die
   Repository-ID, die Gerätesignatur des Updaters und das aktuelle signierte UI.
   Erst nach Eingabe von `ja` wird die UI im getrennten Benutzer-Cache
   bereitgestellt und der bisherige Updater unter
   `/usr/lib/evms-desktop/updates.py.evms-shared-backup` gesichert.
   Einmalig wird sudo für den Austausch der geschützten Updater-Datei benötigt.
4. Neu starten. In der EVMS-Zentrale unter Updates das angezeigte Geräteprofil
   kontrollieren und Programmupdates wieder aktivieren. Der Neustart beendet
   den möglicherweise noch aus der alten Sitzung laufenden gemeinsamen Watcher.

Der gemeinsame Cache bleibt unangetastet. Programmupdates und der alte
Designabruf bleiben während der Umstellung pausiert. Die automatische
Prüfung läuft in der EVMS-Sitzung weiterhin alle 15 Minuten.
Es wird keine eingehende Fernsteuerung, kein SSH-Zugang, kein Token und kein
Root-Dienst eingerichtet. Das Skript überträgt keine Hardwarekennung.

Die lokale Basis kann bei ausdrücklichem Wunsch weiterhin über die bekannte
EVMS-Funktion verwendet werden. Die ältere Basis kennt eventuell noch den
gemeinsamen Designabruf; diesen bitte in der wiederhergestellten Basis
pausiert lassen. Eine manuelle Neuinstallation des Basispakets
`evms-desktop` kann die ersetzte Updater-Datei überschreiben. Danach muss die
Gerätezuordnung erneut geprüft bzw. einmalig installiert werden. Eine Rückkehr
zur gesicherten gemeinsamen Updater-Datei ist als bewusste lokale
Administratoraktion möglich: zuvor beide Abrufe pausieren, die Sicherung
wiederherstellen und neu starten.

## Tests und Veröffentlichung

`python3 -IB tests/test_device.py` prüft lokal die Kanalidentitäten, falsche
Geräte, fehlgeschlagene Signaturprüfung (simuliert), beschädigte Caches,
Pausieren, Rollback, Bootstrap-Metadaten und den ausgeschalteten Designabruf.
`python3 -IB repository.py NEUES_VERZEICHNIS acer` bzw. `mac-mini`
baut die Artefakte des jeweils passenden Zweiges. Lokale Builds sind unsigniert.

Der GitHub-Workflow signiert UI, Systempaket und Bootstrap auf Debian 13,
prüft die echten Signaturen, lehnt veränderte Bytes, die fremde
Zweigidentität und sogar ein korrekt signiertes Dokument mit falschem
Gerät ab. Erst dann schreibt er in genau den zugeordneten Zielzweig.
Die bereits installierte UI bleibt bei Fehlern aktiv.

Signaturen haben wie im bisherigen Kanal eine Aktualitätsgrenze von 45 Tagen.
GitHub führt Zeitpläne nur aus dem Standardzweig aus. Da der Hauptzweig
unverändert bleiben soll, wird die Erneuerung in diesen Zweigen über einen
neuen Push ausgelöst. Für dauerhaft automatische Erneuerung ohne neue
Entwicklungsänderungen ist später eine gesondert eingerichtete Zeitplanung
erforderlich. Die vorhandene Installation bleibt auch ohne Erneuerung nutzbar.
