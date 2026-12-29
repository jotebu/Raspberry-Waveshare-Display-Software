import math
import os
import pwd
import re
import socket
import unicodedata

DEFAULT_TILES = ['ip', 'uptime', 'temperature', 'power']
TILES = DEFAULT_TILES + ['username', 'cpu', 'ram', 'storage', 'service', 'hostname']



def linux_user():
    accounts = sorted(pwd.getpwall(), key=lambda entry: entry.pw_uid)
    candidates = [entry.pw_name for entry in accounts if 1000 <= entry.pw_uid < 60000
                  and entry.pw_shell and not entry.pw_shell.endswith(('/nologin', '/false'))]
    preferred = os.environ.get('DISPLAY_OWNER', '')
    current = next((entry.pw_name for entry in accounts if entry.pw_uid == os.getuid()), '')
    return next((name for name in (preferred, current, *candidates) if name in candidates), '')


def layout(obj):
    tiles = obj.get('tiles', DEFAULT_TILES)
    username = obj.get('username', '')
    rotation = obj.get('display', {}).get('rotation', 90)
    if (not isinstance(tiles, list) or len(tiles) != 4 or any(t not in TILES for t in tiles)
            or type(rotation) is not int or rotation not in (90, 270)
            or not isinstance(username, str) or len(username) > 32
            or any(unicodedata.category(c) in ('Cc', 'Cf', 'Cs') for c in username)):
        raise ValueError('layout')
    return dict(tiles=tiles, username=username.strip(), rotation=rotation)


def validate(label, percent, interval):
    if (not isinstance(label, str) or not 1 <= len(label.strip()) <= 32
            or any(unicodedata.category(c) in ('Cc', 'Cf', 'Cs') for c in label)):
        raise ValueError('label')
    for n, low, high in ((percent, 0, 100), (interval, 1, 3600)):
        if type(n) not in (int, float) or not math.isfinite(n) or not low <= n <= high:
            raise ValueError('number')



SERVICE = re.compile(r'(?:user:[a-z_][a-z0-9_-]{0,31}:)?[A-Za-z0-9_][A-Za-z0-9_.@:-]{0,160}\.service|(?:process|container):[A-Za-z0-9_][\w.-]{0,120}')

def check_patch(patch):
    fields = {'label', 'interval', 'percent', 'username', 'tiles', 'rotation', 'services'}
    if not isinstance(patch, dict) or set(patch) - fields:
        raise ValueError('Unzulässiges Einstellungsfeld')
    validate(patch.get('label', 'Pi'), patch.get('percent', 80), patch.get('interval', 5))
    layout(dict(patch, display={'rotation': patch.get('rotation', 90)}))
    if 'services' in patch:
        names = patch['services']
        if not isinstance(names, list) or len(names) > 16:
            raise ValueError('Dienstliste ungültig')
        for name in names:
            if not isinstance(name, str) or not SERVICE.fullmatch(name.partition('|')[0]):
                raise ValueError('Dienstname ungültig')
            if len(name) > 200 or not name.isprintable():
                raise ValueError('Dienstbezeichnung ungültig')

def settings(obj):
    panel = obj.get('display', {})
    return dict(label=obj.get('host_label', socket.gethostname()[:32]), interval=obj.get('refresh_seconds', 5),
                percent=round(panel.get('brightness', .8)*100, 6), services=obj.get('services', []), **layout(obj))
