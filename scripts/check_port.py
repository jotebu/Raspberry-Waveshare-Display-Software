import socket
import sys

def check(port):
    if not 1024 <= port <= 65535:
        raise ValueError('Dashboard-Port muss zwischen 1024 und 65535 liegen.')
    with socket.socket() as sock:
        try:
            sock.bind(('0.0.0.0', port))
        except OSError as exc:
            raise ValueError(f'Port {port} ist belegt oder nicht verfügbar.') from exc

if __name__ == '__main__':
    try:
        check(int(sys.argv[1]))
    except ValueError as exc:
        sys.exit(str(exc))
