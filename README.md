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

Unter **EVMS-Zentrale → Programme** lädt EVMS die offiziellen ONLYOFFICE Desktop Editors automatisch als Linux-DEB und bietet das geprüfte Paket zur Installation mit GDebi an. Die manuelle Herstellerseite bleibt unter **Office** erreichbar. Die vier EVMS-Verknüpfungen werden beim nächsten EVMS-Anmelden im Anwendungsmenü und auf dem Desktop angelegt, ohne vorhandene Dateien zu überschreiben. Vor der ONLYOFFICE-Installation öffnen die drei Editor-Verknüpfungen die Programmverwaltung. Das Dock-Kontextmenü öffnet die Office-Zentrale und bei installiertem Editor die drei Dokumenttypen. EVMS Note steht unabhängig von ONLYOFFICE zur Verfügung: lokale Notizbücher, Abschnitte und Seiten, Textformatierung, Suche über alle Seiten, Aufzählungen, Aufgaben, Texttabellen, Dateianhänge, Freihandzeichnungen, Rückgängig/Wiederholen, HTML-Export sowie ZIP-Sicherungen und Import als Kopie. Bestehende einfache Notizen werden automatisch migriert. Alles bleibt im Benutzerprofil. Es ist kein Microsoft OneNote-Client; .one-Import, OCR, Handschrifterkennung und Cloud-Synchronisation werden nicht unterstützt. ONLYOFFICE bleibt ein eigenständiges Programm; das signierte UI-Update installiert keine Fremdsoftware ohne bewusste Bestätigung und ändert keine Dateizuordnungen.

Nach der Anmeldebegrüßung zeigt die Notch dauerhaft den EVMS-Troll mit seinen animierten Augen. Beim Darüberfahren öffnet sich die Notch und zeigt rechts ausschließlich den roten Ausschaltknopf. Nur ein Klick auf diesen Knopf öffnet die Bestätigung; die Augen selbst lösen kein Herunterfahren aus.

## Automatische Programmverwaltung (ab 2.3.6)

Beim Anmelden und regelmäßig in der EVMS-Sitzung prüft die integrierte Programmverwaltung die explizit in `surface.SOFTWARE` definierten Softwarequellen. Die einmal täglich abgefragten Herstellerpakete werden automatisch mit isoliertem APT in das Benutzerprofil geladen. Hersteller-Herkunft, signierter Paketindex, SHA-256, Paketname, Architektur und Version werden geprüft. Die Quelle und der Schlüssel werden nicht global registriert. Keine Root-Aktion beim Download. Die Installationsschaltfläche startet GDebi erst nach Bestätigung; die System-Paketverwaltung fordert die nötigen Rechte an. Bei Fehlern wird frühestens nach einer Stunde erneut geprüft. Downloads lassen sich pausieren; ein bereits laufender Download kann noch beendet werden.

`surface.SOFTWARE` ist die erweiterbare Liste für künftige freigegebene Debian-Pakete; jedes benötigt eine geprüfte Quelle, einen verifizierten Herstellerschlüssel, unterstützte Architekturen und ein Größenlimit. Nicht unterstützte Software (z. B. fremde Betriebssysteme) wird nicht automatisch installiert. Neue Definitionen kommen über den bestehenden signierten Updatekanal. Individuelle Daten, lokale DEB-Dateien und heruntergeladene Herstellerpakete bleiben auf dem Rechner; sie werden nicht zu GitHub hochgeladen. Die Freigabe auf GitHub testet zusätzlich eine lokal signierte APT-Quelle und lehnt manipulierte Downloads sowie unsignierte Quellen ab.

## Systemautomation (ab EVMS UI 2.3.7)

Unter **EVMS-Zentrale → Programme** steht das getrennte, signierte Systempaket
`evms-system-automation` bereit. EVMS lädt und prüft das kleine Paket
automatisch im Benutzerkonto. **Einmalig** wählt der Benutzer „Geprüftes
Systempaket einmalig installieren …“ und bestätigt GDebi beziehungsweise
die Administratoranmeldung. Ohne GDebi kann der Administrator nach der
Signaturprüfung das lokal vorbereitete Paket mit
`sudo apt install "$HOME/.config/evms-desktop/system-automation/system.deb"`
installieren. Die Benutzeroberfläche installiert niemals selbst einen
Root-Dienst ohne diese Bestätigung.

Das Paket enthält einen root-eigenen, nicht aus dem Benutzerprofil geladenen
Python-Dienst und einen systemd-Timer. Er prüft rund zwei Minuten nach dem
Start des Timers und danach alle sechs Stunden genau das Herstellerpaket
`onlyoffice-desktopeditors` für amd64. Der Dienst authentifiziert den
Herstellerschlüssel per fest hinterlegter Schlüssel-ID und HTTPS, lädt
ausschließlich über einen isolierten APT-Paketindex, prüft SHA-256,
Paketname, Architektur und Version und installiert das verifizierte Paket
mit der normalen Debian-Paketverwaltung. Nötige Paketabhängigkeiten
werden über die bereits eingerichteten Systemquellen aufgelöst.
Es werden keine Fremdquellen global hinzugefügt, keine allgemeinen
System-Upgrades, keine erzwungenen Downgrades, keine automatischen
Paketentfernungen und keine Änderungen an gehaltenen Paketen vorgenommen.
Erkennt der Dienst einen laufenden ONLYOFFICE-Prozess, wartet er bis zur
nächsten Prüfung. Import, Download und Paketinstallation laufen ohne
Zugriff auf das Benutzerprofil.

Der Systemdienst ist absichtlich nicht Teil der automatisch eingespielten
vier UI-Dateien. Der bestehende GitHub-Workflow signiert und veröffentlicht
das Systempaket separat als `system-automation.json`. Eine Änderung der
Root-Programmlogik oder Freigabe weiterer Systempakete benötigt eine neue
bewusste Administratorfreigabe. Der Dienst und seine Quellen werden nicht
durch Änderungen an `surface.SOFTWARE` fernsteuerbar. Bereits freigegebene
ONLYOFFICE-Versionen brauchen keine weitere Bestätigung.

Status: EVMS-Zentrale → Programme oder
`systemctl status evms-system-automation.timer`.
Protokoll: `journalctl -u evms-system-automation.service`.
Pause: `sudo systemctl disable --now evms-system-automation.timer`.
Wieder aktivieren: `sudo systemctl enable --now evms-system-automation.timer`.
Ein laufender Installationsvorgang darf beim Pausieren fertig werden.
Die UI bietet dieselben Aktionen mit Administratorbestätigung an.
Das Entfernen von `evms-system-automation` beendet die Automatik,
nicht das installierte Office-Paket. Debian-Sicherheitsupdates und Treiber
bleiben separat in der Systemverwaltung.

## Dock-Stabilität (EVMS UI 2.3.8)

Beim Wechsel zur EVMS-Leiste und beim Live-Update wird die Xfce-Leiste über ihren Sitzungs-D-Bus beendet. Eine bereits beendete oder gleichzeitig verschwindende Leiste wird ohne Popup behandelt; beim Abschalten des EVMS-Docks wird die native Leiste nur bei fehlendem D-Bus-Namen gestartet. Die Systemautomation bleibt unverändert.

## Troll und Ton (EVMS UI 2.3.9)

Die animierten Troll-Augen aus EVMS 2.3.4 sind dauerhaft wieder sichtbar. Blinzeln, Blickbewegung, Schlafmodus, Aufwachen beim Darüberfahren und sanfte Öffnungsanimation bleiben erhalten. Die Einstellung zur Begrüßung betrifft nur die Anmeldung, nicht die Anwesenheit des Trolls.

Unter **EVMS-Zentrale → System → Ton prüfen und Ausgabegerät wählen** zeigt EVMS die erkannten PulseAudio-kompatiblen oder WirePlumber/PipeWire-Ausgänge. Der Benutzer kann ausdrücklich den erkannten internen PCI-Analog-Lautsprecher oder einen anderen Ausgang wählen, auf 35 Prozent stellen und entstummen, einen kurzen leisen Testton abspielen, vorhandene Benutzerdienste starten oder eine lokale Hardwarediagnose kopieren. EVMS installiert keine konkurrierenden Audioserver, ändert keine Kernelmodule und überträgt keine Diagnosedaten. Geräte, die als Dummy-Ausgabe erscheinen, werden nicht als echte Lautsprecher angeboten. Fehlende Hardware oder Treiber müssen anhand der Diagnose geklärt werden.
