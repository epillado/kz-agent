#!/usr/bin/env python3
"""Forward durable inbox events to an existing Codex thread of this sister.

Based on the Nemo/Cyrus/Samy inbox-bridge pattern:
- Zero model calls while idle.
- Delivery cursor advances only after app-server accepts turn/start.
- Ambiguous delivery is held in pending.json for review instead of duplicated.
"""
import argparse
import asyncio
import fcntl
import hashlib
import json
import os
from pathlib import Path
import time

import websockets

ROOT = Path(__file__).resolve().parents[1]
SISTER_ID = os.environ.get('CODEX_BRIDGE_NAME') or ('kz' if ROOT.name == 'kz' else 'companion')
STATE = ROOT / 'presence' / 'inbox-bridge'
CONFIG = STATE / 'binding.json'
CURSORS = STATE / 'cursors.json'
PENDING = STATE / 'pending.json'
STATUS = STATE / 'status.json'
LOG = STATE / 'events.jsonl'


class RpcRejected(RuntimeError):
    """A negative response is known not to have accepted the event."""


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(path, obj):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')
    tmp.chmod(0o600)
    tmp.replace(path)


def event(kind, **details):
    with LOG.open('a') as out:
        out.write(json.dumps({'at': time.time(), 'kind': kind, **details}) + '\n')
    save(STATUS, {'at': time.time(), 'state': kind, **details})


def snapshot(path):
    st = path.stat()
    return {'inode': st.st_ino, 'offset': st.st_size}


def scan(cursors):
    changes, new = [], dict(cursors)
    for path in sorted((ROOT / 'presence/social').glob('inbox-*.md')):
        st = snapshot(path)
        old = cursors.get(str(path), {'inode': st['inode'], 'offset': 0})
        start = old['offset'] if old['inode'] == st['inode'] and old['offset'] <= st['offset'] else 0
        if start == st['offset']:
            continue
        with path.open('rb') as stream:
            stream.seek(start)
            data = stream.read(st['offset'] - start)
        if not data.endswith(b'\n'):
            continue
        new[str(path)] = st
        changes.append({'path': str(path), 'start': start, 'end': st['offset'],
                        'sha256': hashlib.sha256(data).hexdigest()})
    return changes, new


async def call(ws, method, params, request_id):
    await ws.send(json.dumps({'id': request_id, 'method': method, 'params': params}))
    while True:
        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=20))
        if msg.get('id') == request_id:
            if 'error' in msg:
                raise RpcRejected(json.dumps(msg['error']))
            return msg['result']


async def connect(binding):
    ws = await websockets.unix_connect(binding['socket'], uri='ws://localhost',
                                      open_timeout=5, max_size=2**24)
    try:
        await call(ws, 'initialize', {
            'clientInfo': {'name': f'{SISTER_ID}_inbox_bridge',
                           'title': f'{SISTER_ID.capitalize()} Inbox Bridge',
                           'version': '1.0.0'},
            'capabilities': {'experimentalApi': True}}, 1)
        await ws.send(json.dumps({'method': 'initialized'}))
        response = await call(ws, 'thread/read', {'threadId': binding['thread_id']}, 2)
        thread = response['thread']
        if Path(thread['cwd']).resolve() != ROOT.resolve():
            raise RuntimeError(f'El hilo registrado no pertenece a {ROOT}')
        if thread['status']['type'] == 'notLoaded':
            response = await call(ws, 'thread/resume', {'threadId': binding['thread_id']}, 20)
            thread = response['thread']
        if thread['status']['type'] in ('notLoaded', 'systemError'):
            raise RuntimeError('Hilo no disponible; abrir sesión en Codex y registrar binding')
        return ws
    except BaseException:
        await ws.close()
        raise


async def watch():
    lock = (STATE / 'bridge.lock').open('w')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    binding = read(CONFIG)
    if not binding:
        raise RuntimeError('Falta registrar el hilo mediante bind')
    cursors = read(CURSORS, {})
    ws = None
    request_id = 100
    while True:
        try:
            if PENDING.exists():
                event('delivery_uncertain', event_id=read(PENDING)['event_id'])
                await asyncio.sleep(10)
                continue
            if ws is None:
                ws = await connect(binding)
                event('connected', thread_id=binding['thread_id'])
            changes, advanced = scan(cursors)
            if not changes:
                try:
                    await asyncio.wait_for(ws.recv(), timeout=2)
                except TimeoutError:
                    pass
                continue
            await asyncio.sleep(1)
            changes, advanced = scan(cursors)
            event_id = hashlib.sha256(json.dumps(changes, sort_keys=True).encode()).hexdigest()[:24]
            output = {
                'event_id': event_id,
                'origin': 'local_inbox_watcher',
                'changes': changes,
                'instructions': (
                    'Novedad del buzón local. Lee los rangos/archivos señalados y procesa sin duplicar. '
                    'P0.43: responder al buzón interno de cualquier miembro de la formación '
                    '(kz, kora, pau, samy, nemo, cyrus) es comunicación interna autorizada. '
                    'P0.51: emisión externa a Slack solo vía Nemo/Cyrus/Tridente o Lalo. '
                    'Un acuse sin pregunta ni encargo se registra sin abrir cadena de acuses. '
                    'No TTS si en_call=yes.'
                ),
            }
            save(PENDING, {'event_id': event_id, 'changes': changes, 'next_cursors': advanced})
            request_id += 1
            try:
                reply = await call(ws, 'turn/start', {
                    'threadId': binding['thread_id'],
                    'input': [],
                    'toolOutput': {'namespace': SISTER_ID, 'name': 'inbox_event',
                                   'output': json.dumps(output, ensure_ascii=False)}}, request_id)
            except RpcRejected:
                PENDING.unlink()
                raise
            cursors = advanced
            save(CURSORS, cursors)
            PENDING.unlink()
            event('accepted', event_id=event_id,
                  turn_id=(reply.get('turn') or {}).get('id'), changes=changes)
        except (OSError, RuntimeError, TimeoutError, websockets.WebSocketException) as exc:
            event('error', error=str(exc)[:400])
            if ws is not None:
                await ws.close()
            ws = None
            await asyncio.sleep(5)


async def bind(args):
    previous = read(CONFIG, {})
    binding = {'thread_id': args.thread or os.environ.get('CODEX_THREAD_ID'),
               'socket': args.socket or previous.get('socket'),
               'bound_at': time.time()}
    if not binding['thread_id']:
        raise RuntimeError('Falta CODEX_THREAD_ID o --thread')
    if not binding['socket']:
        raise RuntimeError('Primera instalación: indicar --socket del app-server activo')
    ws = await connect(binding)
    await ws.close()
    save(CONFIG, binding)
    if not CURSORS.exists():
        save(CURSORS, {str(p): snapshot(p) for p in (ROOT / 'presence/social').glob('inbox-*.md')})
    event('bound', thread_id=binding['thread_id'])
    print('Binding verificado:', binding['thread_id'])


def acknowledge(args):
    lock = (STATE / 'bridge.lock').open('w')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    pending = read(PENDING)
    if not pending or pending['event_id'] != args.event_id:
        raise RuntimeError('El event_id no coincide con la entrega pendiente')
    cursors = read(CURSORS, {})
    for change in pending['changes']:
        path = Path(change['path'])
        expected = pending['next_cursors'][str(path)]
        if snapshot(path)['inode'] != expected['inode']:
            raise RuntimeError('El buzón cambió de archivo; revisar antes de reconocer')
        data = path.read_bytes()[change['start']:change['end']]
        if hashlib.sha256(data).hexdigest() != change['sha256']:
            raise RuntimeError('El contenido pendiente cambió; no se adelanta el cursor')
        current = cursors.get(str(path), {'inode': expected['inode'], 'offset': change['start']})
        if current['inode'] != expected['inode'] or current['offset'] < change['start']:
            raise RuntimeError('Hay bytes anteriores sin resolver')
        cursors[str(path)] = {'inode': expected['inode'], 'offset': max(current['offset'], change['end'])}
    archive = STATE / 'resolved'
    archive.mkdir(exist_ok=True)
    save(archive / (args.event_id + '.json'), {**pending, 'resolved_at': time.time(), 'reason': args.reason})
    save(CURSORS, cursors)
    PENDING.unlink()
    event('manually_processed', event_id=args.event_id, reason=args.reason)
    print('Entrega atendida; los mensajes posteriores conservan su posición pendiente.')


def main():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='mode', required=True)
    b = sub.add_parser('bind')
    b.add_argument('--thread')
    b.add_argument('--socket')
    sub.add_parser('watch')
    sub.add_parser('status')
    ack = sub.add_parser('ack', help='Reconocer entrega procesada; detener el servicio primero')
    ack.add_argument('--event-id', required=True)
    ack.add_argument('--reason', required=True)
    args = parser.parse_args()
    if args.mode == 'bind':
        asyncio.run(bind(args))
    elif args.mode == 'watch':
        asyncio.run(watch())
    elif args.mode == 'ack':
        acknowledge(args)
    else:
        print(json.dumps(read(STATUS, {}), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
