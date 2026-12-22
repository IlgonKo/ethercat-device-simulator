"""Local operator control. Only the snapshot owner mutates the runtime."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
from queue import Empty, Queue
import socket
import struct
from threading import Event, Thread
from time import monotonic


def handle(runtime, request):
    # The CLI never acquires the model/IPC lock. A request that timed out in
    # the queue must not execute much later when the process resumes.
    answer = Queue(maxsize=1)
    deadline = monotonic() + 1

    def apply(recovery):
        try:
            if monotonic() >= deadline:
                return
            action = request['action']
            if action == 'execute':
                recovery.execute()
            elif action == 'accept-position':
                recovery.accept(request['axis'], request['ticket'])
            elif action != 'status':
                raise ValueError('Unknown action')
            answer.put(recovery.status())
        except (KeyError, ValueError, TypeError, RuntimeError, OverflowError, struct.error) as exc:
            answer.put(dict(rejected=str(exc)))

    if not runtime.client or not runtime.time:
        return dict(rejected='No simulation clock')
    if not runtime.management.empty():
        return dict(rejected='Management busy')
    runtime.management.put(apply)
    try:
        return answer.get(timeout=1.1)
    except Empty:
        return dict(rejected='Profile runtime unavailable. Check status before retrying.')


@contextmanager
def listen(runtime, path):
    path = Path(path)
    if path.parent.stat().st_mode & 0o077:
        raise ValueError('Recovery socket requires a private directory')
    stop = Event()
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as listener:
        listener.bind(str(path))
        path.chmod(0o600)
        listener.settimeout(.1)
        listener.listen(2)

        def worker():
            while not stop.is_set():
                try:
                    conn, _ = listener.accept()
                    with conn:
                        conn.settimeout(.5)
                        req = json.loads(conn.recv(2048))
                        conn.sendall(json.dumps(handle(runtime, req)).encode())
                except (OSError, ValueError, RecursionError):
                    continue

        thread = Thread(target=worker, name='DTC-local-management', daemon=True)
        thread.start()
        try:
            yield
        finally:
            stop.set()
            thread.join(2)
            path.unlink(missing_ok=True)


def call(path, action, axis=None, ticket=None):
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as conn:
        conn.settimeout(2)
        conn.connect(str(path))
        conn.sendall(json.dumps(dict(action=action, axis=axis, ticket=ticket)).encode())
        return json.loads(conn.recv(131072))


def main():
    parser = argparse.ArgumentParser(description='Inspect or recover the DTC model session')
    parser.add_argument('--socket', type=Path)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('status')
    sub.add_parser('execute')
    accept = sub.add_parser('accept-position')
    accept.add_argument('axis')
    accept.add_argument('ticket', help='Current ticket from status')
    args = parser.parse_args()
    try:
        paths = [args.socket] if args.socket else list(Path('/tmp').glob('dtc-*/recovery.sock'))
        if len(paths) != 1:
            parser.error('Expected one DTC runtime. Check the container or specify --socket.')
        result = call(paths[0], args.action, getattr(args, 'axis', None), getattr(args, 'ticket', None))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int('rejected' in result)


if __name__ == '__main__':
    raise SystemExit(main())
