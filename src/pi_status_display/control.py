"""One bounded JSON request per systemd socket connection."""
from importlib.metadata import version
import base64
import fcntl
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
from .settings import check_patch, linux_user, settings
from .layout import draw_panel
from .status import collect, service_states

CONFIG = Path('/opt/pi-status-display/config/host.json')
SPI = Path('/dev/spidev0.0')
UNIT = 'pi-status-display.service'

def present():
    try:
        return stat.S_ISCHR(SPI.lstat().st_mode)
    except OSError:
        return False

def replace(data, info):
    with tempfile.NamedTemporaryFile(dir=CONFIG.parent, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            os.fchown(tmp.fileno(), info.st_uid, info.st_gid)
            os.fchmod(tmp.fileno(), stat.S_IMODE(info.st_mode))
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(path, CONFIG)
        finally:
            path.unlink(missing_ok=True)


def restart():
    subprocess.run(['/usr/bin/systemctl', 'restart', UNIT], timeout=6, check=True)
    time.sleep(0.7)
    subprocess.run(['/usr/bin/systemctl', 'is-active', '--quiet', UNIT], timeout=1, check=True)


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError('duplicate')
    return obj



def apply(command):
    op = command.get('op')
    if set(command) - {'op', 'settings'} or op not in ('status', 'read', 'validate', 'save', 'preview', 'services'):
        raise ValueError('Unbekannte Anfrage')
    patch = command.get('settings', {})
    check_patch(patch)
    if patch and op not in ('save', 'validate', 'preview'):
        raise ValueError('Unerwartete Einstellungen')
    original = CONFIG.read_bytes()
    obj = json.loads(original, object_pairs_hook=unique)
    values = settings(obj) | patch
    if op == 'read':
        return dict(settings=values, linuxUser=linux_user())
    if op == 'status':
        return dict(version=version('pi-status-display'), available=present(), displayService=service_states([UNIT])[UNIT],
                    monitored=service_states(values['services']))
    if op == 'services':
        choices = []
        owner = linux_user()
        for opts, prefix in [([], '')] + ([(['--user', '--machine='+owner+'@.host'], 'user:'+owner+':')] if owner else []):
            result = subprocess.run(['systemctl', *opts, 'list-unit-files', '--type=service', '--no-legend',
                                     '--no-pager'], capture_output=True, text=True, timeout=4)
            choices.extend(prefix+line.split()[0] for line in result.stdout.splitlines()
                           if line.split() and line.split()[0].endswith('.service'))
        return dict(services=choices)
    if op == 'validate':
        return dict(ok=True)
    if op == 'preview':
        image = draw_panel(values['label'], collect(values['services'], obj.get('show_cpu_ram', True)), values)
        buf = io.BytesIO()
        image.save(buf, format='PNG')
        return dict(png=base64.b64encode(buf.getvalue()).decode())
    panel = obj.setdefault('display', {})
    for key, target in [('label','host_label'), ('interval','refresh_seconds'), ('username','username'),
                        ('tiles','tiles'), ('services','services')]:
        if key in patch:
            obj[target] = patch[key]
    if 'percent' in patch:
        panel['brightness'] = patch['percent']/100
    if 'rotation' in patch:
        panel['rotation'] = patch['rotation']
    data = (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode()
    if len(data) > 65536:
        raise ValueError('Konfiguration zu groß')
    info = CONFIG.stat()
    replace(data, info)
    if present():
        try:
            restart()
        except Exception:
            replace(original, info)
            restart()
            raise ValueError('Übernahme fehlgeschlagen. Vorherige Einstellungen wiederhergestellt.')
    return dict(ok=True)

def main():
    try:
        raw = sys.stdin.buffer.readline(8193)
        if len(raw) > 8192 or not raw.endswith(b'\n'):
            raise ValueError('Anfrage zu groß oder unvollständig')
        with open('/run/pi-status-display/control.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            result = apply(json.loads(raw, object_pairs_hook=unique))
    except ValueError as exc:
        result = dict(error=str(exc))
    except Exception:
        result = dict(error='Displaykonfiguration oder Dienst nicht verfügbar')
    print(json.dumps(result), flush=True)

if __name__ == '__main__':
    main()
