# Arvelaro Linux-Statusanzeige

Entwicklungsstand **1.1.0**. Das Programm läuft auf Linux im eigenen Benutzerkonto. Es bringt ein eigenes deutschsprachiges LAN-Dashboard auf Port 8080 ohne Anmeldung mit. Für den laufenden Betrieb sind weder Konto noch Lizenz oder Internetzugang erforderlich. Der bisherige Hardwaretest auf Raspberry Pi 5 mit Trixie gilt für Version 1.0.0. [Bisherige Veröffentlichung](https://github.com/jotebu/Raspberry-Waveshare-Display-Software/releases/tag/v1.0.0)

## Eigenständig auf Linux starten

Voraussetzungen sind Linux, Python ab 3.9 mit venv, Pillow und die Schrift DejaVu Sans. Im Projektverzeichnis ausführen:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/arvelaro-display
```

Im Browser `http://<Linux-IP>:8080` öffnen. Dieser Start zeigt die Systemdaten des eigenen Rechners und die LCD-Vorschau. Er funktioniert ohne systemd und ohne weitere Anwendung. Die Einstellungen liegen unter `~/.config/arvelaro-display/host.json`. Mit Strg+C beenden und mit demselben Befehl wieder starten. Bei belegtem Port beispielsweise `--port 8081` verwenden. Auf Systemen ohne systemd ist die Liste der systemd-Dienste leer. Für die Offline-Installation können vorab bereitgestellte Python-Pakete und Schriftdateien verwendet werden.

Für das physische LCD benötigt der Rechner einen Linux-SPI-Bus sowie GPIO-Ausgänge für DC, Reset und Hintergrundbeleuchtung. Außerhalb des Pi die tatsächlichen Chip- und Leitungsnummern des Boards ermitteln, in `display.gpio_chip`, `spi_bus`, `spi_device`, `dc_gpio`, `reset_gpio` und `backlight_gpio` eintragen und dem ausführenden Konto Zugriff auf die zugehörigen Geräteknoten geben. Die GPIO-Werte bezeichnen lokale Leitungsnummern des ausgewählten gpiochip. SPI-Pakete mit `.venv/bin/python -m pip install '.[spi]'` installieren und mit `.venv/bin/arvelaro-display --lcd` starten. Beim Pi mit Standardverdrahtung das Extra `.[raspberry]` verwenden und gpio_chip weglassen. Der folgende Anschlussplan gilt für den Pi.

## Hardware und Anschluss

Waveshare 1,9-Zoll-LCD, ST7789V2, SPI, 170 × 320 Pixel im Querformat. Den Pi vor dem Anschluss ausschalten und stromlos machen. Die Beschriftung der Platine ist maßgeblich. [Waveshare-Dokumentation](https://www.waveshare.com/wiki/1.9inch_LCD_Module)

| LCD | BCM/Funktion | Pin am Pi |
|---|---|---:|
| VCC | 3,3 V | 1 |
| GND | Masse | 6 |
| DIN | GPIO10 MOSI | 19 |
| CLK | GPIO11 SCLK | 23 |
| CS | GPIO8 CE0 | 24 |
| DC | GPIO25 | 22 |
| RST | GPIO27 | 13 |
| BL | GPIO18 | 12 |

## Optionaler Systemdienst auf Raspberry Pi OS

Diese Befehle sind für einen freigegebenen Test-Pi mit Raspberry Pi OS Bookworm oder Trixie bestimmt. Für den Download und die Debian-Pakete wird Netzwerkzugriff benötigt. Im Terminal des Pi ausführen:

```sh
sudo apt install git
git clone --branch feature/central-display-dashboard https://github.com/jotebu/Raspberry-Waveshare-Display-Software.git
cd Raspberry-Waveshare-Display-Software
sudo bash install.sh --enable-spi
```

Der letzte Befehl aktiviert bei Bedarf SPI. Einen angezeigten Neustart manuell durchführen. Ohne Dashboard stattdessen `sudo bash install.sh --without-dashboard --enable-spi` ausführen. In beiden Fällen startet systemd beim Booten den LCD-Dienst und den lokalen Kontrollsocket. Ohne SPI bleibt der Kontrollsocket verfügbar.

## Bedienung

Die am Ende der Installation ausgegebene Adresse im Browser öffnen, z. B. `http://192.168.39.50:8080`. Der Kopf zeigt Version und Status des Anzeigedienstes. Alle Teilnehmer mit Zugriff aus dem freigegebenen LAN dürfen Einstellungen ändern. Das Dashboard nur in vertrauenswürdigen Netzen bereitstellen. Keine Portweiterleitung oder öffentliche Reverse-Proxy-Freigabe einrichten.

Helligkeit (0–100 %, Vorgabe 80), Intervall (1–3600 s, Vorgabe 5) und Gerätename (bis 32 Zeichen, Vorgabe Hostname) einstellen. Der Schalter dreht das LCD von 90° auf 270°. Ein leerer Username verwendet den bei der Installation ermittelten Benutzer bzw. das erste reguläre Benutzerkonto mit Login-Shell. Die Vorschau zeigt den logischen Bildinhalt, die Drehung und Leuchtstärke wirken am Gerät. **Speichern und übernehmen** speichert die Werte dauerhaft und startet den laufenden Anzeigedienst neu.

Jede der vier Auswahllisten entspricht einer Kachelposition. Inhalte können mehrfach vorkommen.

| Kachel | Inhalt |
|---|---|
| IP-Adresse | lokale IPv4-Adresse |
| Laufzeit | Zeit seit dem Boot |
| CPU-Temperatur | °C mit Warnfarben |
| Power | Unterspannung, Drosselung und frühere Warnungen |
| Username | automatisch ermittelter oder eingetragener Name |
| Hostname | Linux-Rechnername |
| CPU-Auslastung | aktuelle Auslastung in Prozent |
| RAM-Belegung | belegter Arbeitsspeicher |
| Speicherbelegung | Belegung des Root-Dateisystems |
| Dienststatus | Zustand des ersten überwachten Dienstes |

Die Standardreihenfolge ist IP-Adresse, Laufzeit, CPU-Temperatur, Power. CPU, RAM und Speicher erscheinen zusätzlich immer in der Fußzeile. Der erste Dienst steuert den Statuspunkt (grün aktiv, rot inaktiv, orange unbekannt). Die Liste bietet Systemdienste und erreichbare Benutzerdienste des vorgesehenen Kontos an. Manuell sind auch `process:NAME`, `container:NAME` und `user:BENUTZER:NAME.service` möglich. Ein leeres Dienstfeld beim Entfernen der Auswahl beendet die Überwachung.

## Konfiguration beim Betrieb als Systemdienst

`/opt/pi-status-display/config/host.json` enthält die dauerhaften Einstellungen. Beispiel:

```json
{"host_label":"Werkstatt","refresh_seconds":5,"username":"","tiles":["ip","uptime","temperature","power"],"services":["ssh.service"],"display":{"brightness":0.8,"rotation":90}}
```

Den Port in `/etc/default/pi-status-display` mit `DISPLAY_PORT=8080` ändern (1024–65535), danach `sudo systemctl restart pi-status-dashboard.service`. `DISPLAY_OWNER` legt das bevorzugte reguläre Benutzerkonto fest. Die Dashboard-Einheit verwendet einen dynamischen Systembenutzer. Socketrechte, Nachrichtenformat, Fehler und Produktbeispiele stehen in [INTEGRATION.md](INTEGRATION.md).

## Fehlerbehebung, Update und Deinstallation

- **SPI fehlt:** Mit `ls -l /dev/spidev0.0` prüfen und SPI über `sudo raspi-config` aktivieren. Der Geräteknoten bestätigt die Verfügbarkeit des Busses. Das LCD sendet keine Anwesenheitsbestätigung.
- **Port belegt:** Freien Port in der lokalen Konfiguration wählen oder ohne Dashboard installieren. Den belegenden Dienst weiterlaufen lassen.
- **LCD dunkel:** Helligkeit prüfen, Pi ausschalten und Verkabelung kontrollieren. Dienstfehler mit `journalctl -u pi-status-display.service -b` lesen.
- **Dashboard meldet Fehler:** `systemctl status pi-status-control.socket pi-status-dashboard.service` prüfen. Bei Problemen mit der Übernahme die vorherigen Einstellungen und das Dienstjournal prüfen.
- **Update:** Im Checkout `git pull --ff-only` und denselben Installationsbefehl wie bei der Ersteinrichtung ausführen. Der Installer sichert eine bestehende host.json und geänderte verwaltete Units. Bei fremden Units oder Drop-ins hält er zur manuellen Prüfung an.
- **Deinstallation:** Zuerst `sudo systemctl disable --now pi-status-dashboard.service pi-status-control.socket pi-status-display.service` ausführen. Die vom Installer angelegten vier Unitdateien unter `/etc/systemd/system` entfernen, dann `sudo systemctl daemon-reload`. Gesicherte Units bei Rückkehr zu 1.0.0 vorher wiederherstellen. Die Installation unter `/opt/pi-status-display` sowie `/etc/default/pi-status-display` bis zur Entscheidung über die Datensicherung aufbewahren. Die Gruppe `pi-status-control` kann nach Entfernung aller Integrationen gelöscht werden.
