"""Windows release entry point; no writable state is kept in the application bundle."""
import argparse
import getpass
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time
import urllib.request
import webbrowser


def main():
    parser = argparse.ArgumentParser(description='VigilAI local Windows application')
    parser.add_argument('--data-dir', type=Path)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--native', action='store_true', help='Private backend for the native desktop client')
    parser.add_argument('--configure-access', action='store_true')
    parser.add_argument('--update', action='store_true')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--backup', type=Path, help='Create an encrypted backup at this path')
    parser.add_argument('--restore', type=Path, help='Recover an encrypted backup into a new directory')
    parser.add_argument('--destination', type=Path)
    parser.add_argument('--ocr-worker', nargs=4, metavar=('FILE', 'PAGE', 'LANGUAGES', 'MODELS'))
    args = parser.parse_args()
    if args.ocr_worker:
        from vigil.ocr_worker import extract
        path, page, languages, models = args.ocr_worker
        sys.stdout.reconfigure(encoding='utf-8')
        print(extract(path, int(page), languages, models))
        return 0
    config = Path(sys.executable).parent / 'desktop-config.json'
    settings = json.loads(config.read_text(encoding='utf-8-sig')) if getattr(sys, 'frozen', False) and config.exists() else {}
    default = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'VigilAI' / 'data'
    os.environ['VIGIL_DATA'] = str((args.data_dir or Path(os.environ.get('VIGIL_DATA', settings.get('data_directory', str(default))))).resolve())
    from vigil import db
    if args.backup or args.restore:
        if args.backup and args.restore:
            parser.error('Choose backup or restore, not both')
        from vigil.backup import create, restore
        password = getpass.getpass('Backup password (at least 12 characters): ')
        if args.backup:
            if password != getpass.getpass('Confirm backup password: '):
                raise ValueError('Passwords do not match')
            print(create(password, args.backup))
        else:
            if not args.destination:
                parser.error('--destination must name a new recovery folder')
            print(restore(args.restore, password, args.destination))
        return 0
    if args.update:
        from vigil.updater import run
        return run(check_only=args.check)
    if not 1024 <= args.port <= 65535:
        parser.error('Use a port between 1024 and 65535')
    # Reserve the socket before password setup or database work. Never silently
    # open a different service that happens to occupy our port.
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        if not args.configure_access:
            sock.bind(('127.0.0.1', args.port))
            sock.listen(128)
        from vigil.auth import configured, set_password
        if args.native and len(os.environ.get('VIGIL_DESKTOP_TOKEN','')) < 32:
            raise ValueError('Native mode requires a private desktop session token')
        if args.configure_access or (not configured() and not args.native):
            print('Set your local VigilAI password. It is not sent to any provider.')
            old = getpass.getpass('Current password: ') if configured() else None
            password = getpass.getpass('New password (12-256 characters): ')
            if password != getpass.getpass('Confirm password: '):
                raise ValueError('Passwords do not match; no changes made')
            set_password(password, old)
        if args.configure_access:
            return 0
        import uvicorn
        from vigil.app import app
        url = f'http://127.0.0.1:{args.port}'
        if not args.no_browser and not args.native:
            def open_when_ready():
                for _ in range(120):
                    try:
                        with urllib.request.urlopen(url + '/api/auth/status', timeout=1) as response:
                            if response.status == 200:
                                webbrowser.open(url)
                                return
                    except OSError:
                        time.sleep(.5)
            threading.Thread(target=open_when_ready, daemon=True).start()
        print(f'VigilAI: {url}\nData: {db.DATA}\nKeep this window open. Press Ctrl+C to stop.')
        server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=args.port, log_level='warning'))
        app.state.desktop_stop = lambda: setattr(server, 'should_exit', True)
        server.run(sockets=[sock])
        return 0
    finally:
        sock.close()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f'VigilAI could not start: {exc}', file=sys.stderr)
        if sys.stdin.isatty():
            input('Press Enter to close.')
        raise SystemExit(1)
