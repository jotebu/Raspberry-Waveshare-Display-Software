# Lokale Display-Schnittstelle für Produktintegrationen

Der mit 1.1.0 eingeführte Unix-Stream-Socket liegt unter `/run/pi-status-display/control.sock` (root:pi-status-control, 0660). Das Produkt-Backend mit der Zusatzgruppe `pi-status-control` starten. Diese Gruppe darf Einstellungen für das ganze Gerät ändern. Die Hauptanwendung prüft vor jeder Aktion ihre eigenen Benutzerrechte. Browser erhalten keinen direkten Socketzugriff. Das Dashboard lässt sich unabhängig davon deaktivieren.

Pro Verbindung genau ein UTF-8-JSON-Objekt mit abschließendem LF senden (maximal 8192 Bytes einschließlich LF), eine JSON-Zeile lesen, Verbindung schließen. Fehlerantworten enthalten `error` mit einer Meldung. Bei Nichterreichbarkeit Optionen ausblenden, Hauptanwendung weiterbetreiben. Beispiel:

```python
import json
import socket

def display_request(op, **fields):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(45)
        sock.connect('/run/pi-status-display/control.sock')
        sock.sendall(json.dumps(dict(op=op, **fields)).encode() + b'\n')
        with sock.makefile('rb') as stream:
            result = json.loads(stream.readline(524288))
        if 'error' in result:
            raise RuntimeError(result['error'])
        return result
```

| op | Antwort / Wirkung |
|---|---|
| status | available (Zeichengerät /dev/spidev0.0), displayService (true/false/null), monitored (Name auf true/false/null), version |
| read | settings und linuxUser (automatisch ermittelter Benutzer) |
| services | services als Vorschlagsliste von systemd-Units |
| validate | prüft settings und liefert ok=true |
| preview | optionalen Entwurf settings mit Ist-Werten rendern, png als Base64 |
| save | settings atomar ergänzen, bei vorhandenem SPI Displaydienst neu starten, bei Fehler vorherige Datei zurückspielen; ok=true bei Erfolg |

`settings` ist ein partielles Objekt. Unterstützt sind label (1–32 Zeichen), percent (0–100), interval (1–3600 Sekunden), rotation (90/270), username (0–32 Zeichen), tiles (genau vier IDs), services (bis 16 Namen). Kachel-IDs in Leserichtung: ip, uptime, temperature, power als Vorgabe; außerdem username, hostname, cpu, ram, storage, service. Eine leere Dienstliste beendet die Überwachung. Ein optionaler Suffix `|Anzeigename` benennt den Dienst auf dem LCD. Beispiel: `display_request('save', settings={'percent': 60, 'rotation': 270})`. Änderungen unbekannter Felder sind über diese Schnittstelle gesperrt. Vorhandene zusätzliche Konfigurationsfelder bleiben beim Schreiben erhalten.

## Produktzuordnungen für die spätere Integration

| Produkt | Vorgesehener Eintrag in services |
|---|---|
| Lizenzserver | user:lizenzserver:lizenz-server.service |
| KNX-Alarmserver | knx-alarmserver.service |
| Digitaler Bilderrahmen | picture-frame.service |

Dienstnamen und Konten auf der jeweiligen Installation prüfen. Für die Systemdienste sind knx-alarmserver bzw. framebilder als Produktbenutzer vorgesehen. Das Optionsmenü nur bei entsprechender Produktberechtigung und `status.available == true` anzeigen. Der Geräteknoten kann auch bei abgezogenem Kabel bestehen. Überwachte Dienste lassen sich über die API ausschließlich abfragen.
