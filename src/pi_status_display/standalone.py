"""Run the dashboard and optional hardware worker as the current Linux user."""
import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from . import control
from .dashboard import Handler, ThreadingHTTPServer

class DisplayWorker:
    def __init__(self, path):
        self.path = path
        self.process = None

    def active(self):
        return self.process is not None and self.process.poll() is None

    def stop(self):
        if self.active():
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

    def start(self):
        self.stop()
        self.process = subprocess.Popen([sys.executable, '-m', 'pi_status_display.app',
                                         '--config', str(self.path)])
        time.sleep(0.8)
        if not self.active():
            raise ValueError('LCD-Treiber konnte nicht gestartet werden.')

def main():
    parser = argparse.ArgumentParser(description='Arvelaro Linux-Statusanzeige')
    default_path = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'arvelaro-display'/'host.json'
    parser.add_argument('--config', type=Path, default=default_path)
    parser.add_argument('--port', type=int, default=int(os.environ.get('DISPLAY_PORT', 8080)))
    parser.add_argument('--lcd', action='store_true', help='SPI-Ausgabe zusätzlich zur Vorschau starten')
    args = parser.parse_args()
    args.config.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    worker = DisplayWorker(args.config)
    lock = threading.Lock()
    def dispatch(msg):
        with lock:
            return control.apply(msg, args.config, worker.active, worker.start)
    with args.config.with_suffix('.lock').open('a') as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, 'Diese Displaykonfiguration wird bereits verwendet.\n')
        if not args.config.exists():
            with args.config.open('x') as out:
                json.dump({}, out)
        try:
            server = ThreadingHTTPServer(('0.0.0.0', args.port), Handler)
        except OSError as exc:
            parser.exit(1, f'Dashboard-Port {args.port} nicht verfügbar: {exc}\n')
        def terminate(*_):
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, terminate)
        with server:
            server.control = dispatch
            try:
                if args.lcd:
                    worker.start()
                print(f'Dashboard auf Port {server.server_port}', flush=True)
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                worker.stop()

if __name__ == '__main__':
    main()
