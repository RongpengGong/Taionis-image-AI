#!/usr/bin/env python3
"""Taionis (太元) image-AI — live Illustrator authoring session (macOS, AppleScript `do javascript`).

  start      --output-root DIR --view-box 0 0 W H [--scale S] [--color-mode rgb|cmyk]
  append-svg --session DIR --svg FRAGMENT.svg [--chunk N] [--delay-ms MS]
  update     --session DIR --svg FIX.svg      (redraw objects with the same ids in place; new ids are added)
  remove     --session DIR --ids ID [ID ...]  (delete objects this session drew)
  doctor     [--fonts Arial "Times New Roman" ...]  (check Illustrator, permissions, fonts)
  draw       --output-root DIR --svg MASTER.svg           (start + one append + finish)
  status     --session DIR
  export     --session DIR --png OUT.png [--scale-percent 200]
  finish     --session DIR [--export-png OUT.png] [--save-ai OUT.ai]   (save only if asked)

Every command prints one JSON object. Drawing never saves the document unless
--save-ai is passed explicitly.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from svg_to_atoms import SvgError, convert  # noqa: E402

BUNDLE = 'com.adobe.illustrator'
RUNTIME = HERE / 'ai_runtime.jsx'


class SessionError(RuntimeError):
    pass


def out(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    return code


def atomic_json(path: Path, value):
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, path)


def call_ai(op: str, workdir: Path, timeout=600, **payload) -> dict:
    """Run the JSX runtime in Illustrator with TAIONIS_CALL = payload."""
    if sys.platform != 'darwin':
        raise SessionError('This bridge drives Illustrator through AppleScript and needs macOS')
    payload['op'] = op
    script = workdir / '.call.jsx'
    body = 'var TAIONIS_CALL = ' + json.dumps(payload, ensure_ascii=True) + ';\n' + RUNTIME.read_text(encoding='utf-8')
    script.write_text(body, encoding='utf-8')
    apple = (f'tell application id "{BUNDLE}"\n'
             f'with timeout of {timeout} seconds\n'
             f'do javascript (POSIX file "{script}" as alias)\n'
             'end timeout\nend tell')
    try:
        proc = subprocess.run(['osascript', '-e', apple], capture_output=True, text=True, timeout=timeout + 30)
    except subprocess.TimeoutExpired:
        raise SessionError(f'Illustrator did not answer within {timeout}s. A modal dialog may be open in '
                           'Illustrator (close it), or Illustrator is still launching. Partial work stays unsaved.')
    if proc.returncode:
        err = proc.stderr.strip()
        hint = ' Allow your terminal/Claude to control Illustrator in System Settings > Privacy & Security > Automation.' \
            if '-1743' in err or 'not allowed' in err.lower() else ''
        raise SessionError(f'AppleScript failed: {err}.{hint}')
    res = proc.stdout.strip()
    if res.startswith('ERROR|'):
        raise SessionError(res[6:])
    if not res.startswith('OK|'):
        raise SessionError('Unexpected Illustrator response: ' + res[:300])
    return json.loads(res[3:])


def new_session_dir(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for n in range(1, 100000):
        d = root / f'taionis_{n}'
        try:
            d.mkdir()
            return d
        except FileExistsError:
            continue
    raise SessionError('No free session directory')


def load(session: Path) -> dict:
    p = session / 'session.json'
    if not p.is_file():
        raise SessionError(f'Not a session directory: {session}')
    return json.loads(p.read_text(encoding='utf-8'))


@contextmanager
def lock(session: Path):
    p = session / '.append.lock'
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise SessionError(f'Another append is running (remove {p} if a producer crashed)')
    os.close(fd)
    try:
        yield
    finally:
        p.unlink(missing_ok=True)


def log_event(session: Path, event: dict):
    event['time'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    with (session / 'events.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps(event, ensure_ascii=False) + '\n')


# ---------------------------------------------------------------- commands
def cmd_start(a) -> dict:
    vb = a.view_box
    if len(vb) != 4 or vb[2] <= 0 or vb[3] <= 0:
        raise SessionError('--view-box needs four numbers with positive width/height')
    session = new_session_dir(a.output_root.resolve())
    (session / 'fragments').mkdir()
    w, h = vb[2] * a.scale, vb[3] * a.scale
    info = call_ai('new', session, width=w, height=h, colorMode=a.color_mode, rootLayer=a.layer)
    state = {'document': info['document'], 'view_box': vb, 'scale': a.scale, 'artboard': [w, h],
             'color_mode': a.color_mode, 'root_layer': a.layer, 'ids': [], 'fragments': 0,
             'status': 'active', 'save_mode': 'manual', 'created': time.strftime('%Y-%m-%dT%H:%M:%S')}
    atomic_json(session / 'session.json', state)
    log_event(session, {'event': 'start', 'document': info['document'], 'artboard': [w, h]})
    return {'ok': True, 'status': 'ready', 'session_dir': str(session), 'document': info['document'],
            'artboard_pt': [w, h], 'note': 'Blank document opened in Illustrator; nothing saved.'}


def cmd_append(a, mode='append') -> dict:
    session = a.session.resolve()
    state = load(session)
    if state['status'] != 'active':
        raise SessionError(f'Session is {state["status"]}; start a new one')
    with lock(session):
        conv = convert(a.svg.resolve(), state['scale'])
        if [round(v, 6) for v in conv['view_box']] != [round(v, 6) for v in state['view_box']]:
            raise SessionError(f'Fragment viewBox {conv["view_box"]} differs from session {state["view_box"]}')
        known = set(state['ids'])
        dupes = [x['id'] for x in conv['atoms'] if x['id'] in known]
        if dupes and mode == 'append':
            conv['errors'].append('IDs already submitted (send only new objects, or use `update` to redraw them): '
                                  + ', '.join(dupes[:10]))
        if conv['errors']:
            raise SessionError('Fragment rejected, nothing drawn: ' + ' | '.join(conv['errors']))
        state['fragments'] += 1
        n = state['fragments']
        frag_copy = session / 'fragments' / f'{n:03d}_{a.svg.name}'
        frag_copy.write_bytes(a.svg.read_bytes())
        atoms = conv['atoms']
        for x in atoms:
            if x.get('layer') is None:
                x['layer'] = state['root_layer']
        drawn, missing, counts, replaced = 0, set(), {}, []
        for i in range(0, len(atoms), a.chunk):
            batch = atoms[i:i + a.chunk]
            try:
                r = call_ai('draw', session, document=state['document'], rootLayer=state['root_layer'],
                            atoms=batch, redrawEvery=a.redraw_every, delayMs=a.delay_ms, mode=mode)
            except SessionError as e:
                state['ids'] += [x['id'] for x in atoms[:i]]
                atomic_json(session / 'session.json', state)
                log_event(session, {'event': 'append_failed', 'fragment': frag_copy.name, 'error': str(e),
                                    'drawn_before_failure': i})
                raise SessionError(f'Drawing stopped after {i} of {len(atoms)} objects (partial work left '
                                   f'visible and unsaved): {e}')
            drawn += r['drawn']
            replaced += r.get('replaced', [])
            missing.update(r.get('missingFonts', []))
            counts = r['counts']
        state['ids'] += [x['id'] for x in atoms if x['id'] not in known]
        atomic_json(session / 'session.json', state)
        log_event(session, {'event': mode, 'fragment': frag_copy.name, 'atoms': len(atoms), 'drawn': drawn,
                            'replaced': replaced, 'counts': counts, 'warnings': conv['warnings']})
    return {'ok': True, 'status': 'active', 'fragment': n, 'drawn': drawn, 'replaced': replaced,
            'document_counts': counts, 'warnings': conv['warnings'], 'missing_fonts': sorted(missing)}


def cmd_update(a) -> dict:
    return cmd_append(a, mode='update')


def cmd_remove(a) -> dict:
    session = a.session.resolve()
    state = load(session)
    foreign = [i for i in a.ids if i not in set(state['ids'])]
    if foreign:
        raise SessionError('Refusing to remove objects this session did not draw: ' + ', '.join(foreign[:10]))
    with lock(session):
        r = call_ai('remove', session, document=state['document'], ids=a.ids)
        state['ids'] = [i for i in state['ids'] if i not in set(r['removed'])]
        atomic_json(session / 'session.json', state)
        log_event(session, {'event': 'remove', **r})
    return {'ok': True, **r}


def cmd_doctor(a) -> dict:
    work = Path(os.environ.get('TMPDIR', '/tmp'))
    report = {'platform': sys.platform, 'python': sys.version.split()[0]}
    app_path = Path('/Applications')
    report['illustrator_installs'] = sorted(p.name for p in app_path.glob('Adobe Illustrator*'))
    try:
        r = call_ai('doctor', work, timeout=a.timeout, fonts=a.fonts)
        report.update(ok=True, illustrator=r['version'], open_documents=r['documents'], fonts=r['fonts'])
        missing = [f for f, ok in r['fonts'].items() if not ok]
        if missing:
            report['hint'] = 'Missing fonts are replaced by Arial: ' + ', '.join(missing)
    except SessionError as e:
        report.update(ok=False, error=str(e),
                      hint='Start Illustrator, close any open dialog, and allow Automation access for your terminal.')
    return report


def cmd_status(a) -> dict:
    session = a.session.resolve()
    state = load(session)
    try:
        info = call_ai('inspect', session, document=state['document'])
    except SessionError as e:
        info = {'error': str(e)}
    return {'ok': True, 'status': state['status'], 'document': state['document'], 'fragments': state['fragments'],
            'submitted_objects': len(state['ids']), 'illustrator': info}


def cmd_export(a) -> dict:
    session = a.session.resolve()
    state = load(session)
    png = a.png.resolve()
    png.parent.mkdir(parents=True, exist_ok=True)
    call_ai('export', session, document=state['document'], png=str(png), scalePercent=a.scale_percent)
    return {'ok': png.is_file(), 'png': str(png), 'note': 'PNG exported; the .ai document was not saved.'}


def cmd_finish(a) -> dict:
    session = a.session.resolve()
    state = load(session)
    info = call_ai('inspect', session, document=state['document'])
    result = {'ok': True, 'document': state['document'], 'counts': info['counts']}
    if a.export_png:
        png = a.export_png.resolve()
        png.parent.mkdir(parents=True, exist_ok=True)
        call_ai('export', session, document=state['document'], png=str(png), scalePercent=a.scale_percent)
        result['png'] = str(png)
    if a.save_ai:
        ai = a.save_ai.resolve()
        ai.parent.mkdir(parents=True, exist_ok=True)
        r = call_ai('save', session, document=state['document'], ai=str(ai))
        state['document'] = r['document']
        result.update(status='completed_saved', ai=r['ai'])
    else:
        result.update(status='completed_unsaved',
                      note='Drawing left open in Illustrator. Save it yourself (Cmd+S); no .ai file exists yet.')
    state['status'] = result['status']
    atomic_json(session / 'session.json', state)
    log_event(session, {'event': 'finish', **result})
    return result


def cmd_draw(a) -> dict:
    root = convert(a.svg.resolve(), a.scale)
    if root['errors']:
        raise SessionError('SVG rejected, nothing drawn: ' + ' | '.join(root['errors']))
    a.view_box = root['view_box']
    started = cmd_start(a)
    a.session = Path(started['session_dir'])
    appended = cmd_append(a)
    a.export_png = a.export_png
    finished = cmd_finish(a)
    return {**finished, 'session_dir': started['session_dir'], 'drawn': appended['drawn'],
            'warnings': appended['warnings'], 'missing_fonts': appended['missing_fonts']}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def common_draw(p):
        p.add_argument('--chunk', type=int, default=12, help='objects per Illustrator call (smaller = more visible steps)')
        p.add_argument('--redraw-every', type=int, default=1)
        p.add_argument('--delay-ms', type=int, default=0)

    def common_start(p):
        p.add_argument('--output-root', type=Path, required=True)
        p.add_argument('--scale', type=float, default=1.0, help='points per viewBox unit')
        p.add_argument('--color-mode', choices=['rgb', 'cmyk'], default='rgb')
        p.add_argument('--layer', default='Taionis')

    p = sub.add_parser('start')
    common_start(p)
    p.add_argument('--view-box', type=float, nargs=4, required=True)
    p = sub.add_parser('append-svg')
    p.add_argument('--session', type=Path, required=True)
    p.add_argument('--svg', type=Path, required=True)
    common_draw(p)
    p = sub.add_parser('update')
    p.add_argument('--session', type=Path, required=True)
    p.add_argument('--svg', type=Path, required=True)
    common_draw(p)
    p = sub.add_parser('remove')
    p.add_argument('--session', type=Path, required=True)
    p.add_argument('--ids', nargs='+', required=True)
    p = sub.add_parser('doctor')
    p.add_argument('--fonts', nargs='*', default=['Arial', 'Times New Roman', 'Helvetica', 'PingFang SC'])
    p.add_argument('--timeout', type=int, default=45)
    p = sub.add_parser('status')
    p.add_argument('--session', type=Path, required=True)
    p = sub.add_parser('export')
    p.add_argument('--session', type=Path, required=True)
    p.add_argument('--png', type=Path, required=True)
    p.add_argument('--scale-percent', type=float, default=200)
    for name in ('finish', 'draw'):
        p = sub.add_parser(name)
        if name == 'finish':
            p.add_argument('--session', type=Path, required=True)
        else:
            common_start(p)
            p.add_argument('--svg', type=Path, required=True)
            common_draw(p)
        p.add_argument('--export-png', type=Path)
        p.add_argument('--scale-percent', type=float, default=200)
        p.add_argument('--save-ai', type=Path, help='only when the user explicitly asked to save')
    a = ap.parse_args()
    fn = {'start': cmd_start, 'append-svg': cmd_append, 'update': cmd_update, 'remove': cmd_remove,
          'doctor': cmd_doctor, 'status': cmd_status, 'export': cmd_export,
          'finish': cmd_finish, 'draw': cmd_draw}[a.cmd]
    try:
        return out(fn(a))
    except (SessionError, SvgError) as e:
        return out({'ok': False, 'error': str(e)}, 1)


if __name__ == '__main__':
    sys.exit(main())
