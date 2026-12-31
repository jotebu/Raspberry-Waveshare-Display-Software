# Lokale Display-Schnittstelle für Produktintegrationen

Der mit 1.1.0 eingeführte Unix-Stream-Socket liegt unter `/run/pi-status-display/control.sock` (root:pi-status-control, 0660). Ein lokal autorisiertes Backend mit der Zusatzgruppe `pi-status-control` starten. Diese Gruppe darf Einstellungen für das ganze Gerät ändern. Die Hauptanwendung prüft vor jeder Aktion ihre eigenen Benutzerrechte. Browser erhalten keinen direkten Socketzugriff. Das Dashboard lässt sich unabhängig davon deaktivieren.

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
| status | displayService (true/false/null), monitored (Name auf true/false/null), version |
| read | settings und linuxUser (automatisch ermittelter Benutzer) |
| services | services als Vorschlagsliste von systemd-Units |
| validate | prüft settings und liefert ok=true |
| preview | optionalen Entwurf settings mit Ist-Werten rendern, png als Base64 |
| save | settings atomar ergänzen, laufenden Displaydienst neu starten, bei Fehler vorherige Datei zurückspielen; ok=true bei Erfolg |

`settings` ist ein partielles Objekt. Unterstützt sind label (1–32 Zeichen), percent (0–100), interval (1–3600 Sekunden), rotation (90/270), username (0–32 Zeichen), tiles (genau vier IDs), services (bis 16 Namen). Kachel-IDs in Leserichtung: ip, uptime, temperature, power als Vorgabe; außerdem username, hostname, cpu, ram, storage, service. Eine leere Dienstliste beendet die Überwachung. Ein optionaler Suffix `|Anzeigename` benennt den Dienst auf dem LCD. Beispiel: `display_request('save', settings={'percent': 60, 'rotation': 270})`. Änderungen unbekannter Felder sind über diese Schnittstelle gesperrt. Vorhandene zusätzliche Konfigurationsfelder bleiben beim Schreiben erhalten.

## Versionspflege

Eine Suite übernimmt bei der einmaligen Integration einen festgelegten Stand in ihre eigene Auslieferung. Aktualisierungen dieses Repositorys lösen dort weder Änderungen noch Installationen aus. Eine spätere Übernahme erfolgt ausschließlich auf ausdrücklichen Auftrag. Der eigenständige Start mit `arvelaro-display` verwendet keinen Socketdienst.
