"""Layout adapter for pi-status-display 1.0.0. Keep acquisition and SPI in the original app."""
import json
import socket
from PIL import ImageDraw
from . import render
from .settings import DEFAULT_TILES, linux_user

BOXES = ((6, 33, 157, 83), (163, 33, 314, 83),
         (6, 89, 157, 139), (163, 89, 314, 139))


def draw_panel(label, status, settings):
    image = render.render_status(label, status)
    if settings['tiles'] == DEFAULT_TILES:
        return image
    # Copy from the original frame so warnings, colors and duplicates survive reordering.
    original = image.copy()
    draw = ImageDraw.Draw(image)
    active = next(iter(status.services.values()), None)
    state = ('Aktiv', render.GREEN) if active else (
        ('Inaktiv', render.RED) if active is False else ('Unbekannt', render.ORANGE))
    values = {
        'cpu': ('CPU', render._percent(status.cpu_percent)),
        'ram': ('RAM', render._percent(status.ram_percent)),
        'storage': (status.storage_label, render._percent(status.storage_percent)),
        'hostname': ('HOSTNAME', socket.gethostname()),
        'service': ('DIENST', *state),
        'username': ('USERNAME', settings['username'] or linux_user() or '–'),
    }
    for box, tile in zip(BOXES, settings['tiles']):
        if tile in DEFAULT_TILES:
            left, top, right, bottom = BOXES[DEFAULT_TILES.index(tile)]
            image.paste(original.crop((left, top, right + 1, bottom + 1)), box[:2])
        else:
            render._card(draw, box, *values[tile])
    return image


