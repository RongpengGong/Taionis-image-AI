#!/usr/bin/env python3
"""Taionis (太元) image-AI — live Illustrator authoring session (macOS, AppleScript `do javascript`).

  start      --output-root DIR --view-box 0 0 W H [--scale S] [--color-mode rgb|cmyk]
  append-svg --session DIR --svg FRAGMENT.svg [--chunk N] [--delay-ms MS]
  update     --session DIR --svg FIX.svg      (redraw objects with the same ids in place; new ids are added)
  remove     --session DIR --ids ID [ID ...]  (delete objects this session drew)
  doctor     [--fonts Arial "Times New Roman" ...]  (check Illustrator, permissions, fonts)
  draw       --output-root DIR --svg MASTER.svg           (start + one append + finish)
  status     --session DIR
  stop       --session DIR (stop an active multi-cursor drawing after this frame)
  export     --session DIR --png OUT.png [--scale-percent 200]
  finish     --session DIR [--export-png OUT.png] [--save-ai OUT.ai]   (save only if asked)

Add --cursors [N] to draw, append-svg or update for simultaneous drawing.
Set --duration SECONDS for playback. --record-window OUT.mp4 records Illustrator
with docked panels. --video OUT.mp4 exports only the artboard, frame by frame.

Every command prints one JSON object. Drawing never saves the document unless
--save-ai is passed explicitly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from svg_to_atoms import SvgError, convert  # noqa: E402
import cursor_timeline  # noqa: E402
from cursor_capture import WindowCapture  # noqa: E402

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
    body = 'var TAIONIS_CALL = ' + json.dumps(payload, ensure_ascii=True, separators=(',', ':')) + ';\n'
    if payload.get('cursorPlan'):
        body += (HERE / 'cursor_player.jsx').read_text(encoding='utf-8') + '\n'
    body += RUNTIME.read_text(encoding='utf-8')
    script.write_text(body, encoding='utf-8')
    quoted = str(script).replace('\\', '\\\\').replace('"', '\\"')
    apple = (f'tell application id "{BUNDLE}"\n'
             f'with timeout of {timeout} seconds\n'
             f'do javascript (POSIX file "{quoted}" as alias)\n'
             'end timeout\nend tell')
    try:
        # Ctrl-C requests a clean stop via the marker file. Keep osascript
        # alive until Illustrator has removed its preview and returned all IDs.
        proc = subprocess.run(['osascript', '-e', apple], capture_output=True, text=True,
                              timeout=timeout + 30, start_new_session=bool(payload.get('cursorPlan')))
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
        raise SessionError(f'Another operation is running (remove {p} if a producer crashed)')
    os.close(fd)
    try:
        yield
    finally:
        p.unlink(missing_ok=True)


def log_event(session: Path, event: dict):
    event['time'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    with (session / 'events.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps(event, ensure_ascii=False) + '\n')


def movie_target(movie: Path) -> Path:
    """Validate before opening a document. The encoder also refuses to overwrite."""
    if not shutil.which('swift'):
        raise SessionError('MP4 export needs Swift (Xcode Command Line Tools)')
    if movie.suffix.lower() != '.mp4' or movie.exists() or movie.is_symlink():
        raise SessionError('Supply a new .mp4 path. Existing files are left untouched.')
    movie = movie.resolve()
    movie.parent.mkdir(parents=True, exist_ok=True)
    return movie


def validate_draw(a):
    if a.chunk <= 0 or a.redraw_every < 0 or a.delay_ms < 0:
        raise SessionError('Use a positive --chunk and non-negative --redraw-every and --delay-ms')
    if a.cursors is not None and not 1 <= a.cursors <= len(cursor_timeline.PENS):
        raise SessionError(f'--cursors must be between 1 and {len(cursor_timeline.PENS)}')
    if a.duration is not None and not 1 <= a.duration <= 600:
        raise SessionError('--duration must be from 1 to 600 seconds')
    if a.record_window and a.video:
        raise SessionError('Choose --record-window (Illustrator UI) or --video (artboard only)')
    if a.video_size is None:
        a.video_size = 2560 if a.record_window else 1440
    if not .4 <= a.cursor_scale <= 3 or not 2 <= a.fps <= 60 or not 320 <= a.video_size <= 3840:
        raise SessionError('Use --cursor-scale 0.4–3, --fps 2–60 and --video-size 320–3840')
    if a.keep_frames and not a.video:
        raise SessionError('--keep-frames requires --video')
    movie = a.video or a.record_window
    if movie:
        movie = movie_target(movie)
        if any(other and other.resolve() == movie for other in
               (getattr(a, 'save_ai', None), getattr(a, 'export_png', None))):
            raise SessionError('Use separate paths for the movie, Illustrator file and preview')
        if a.record_window:
            a.record_window = movie
        else:
            a.video = movie
    if a.cursors is None and (a.duration is not None or movie or a.cursor_mode == 'drag'
                              or a.no_cursor_labels or a.cursor_scale != 1):
        a.cursors = 12


def encode_video(a, directory, frames):
    # Publish only a complete movie. Retain the numbered frames on any error.
    with tempfile.TemporaryDirectory(dir=a.video.parent) as temp:
        dest = Path(temp) / 'capture.mp4'
        proc = subprocess.run(['swift', str(HERE / 'cursor_movie.swift'), str(directory),
                               str(dest), str(frames), str(a.fps)], capture_output=True, text=True)
        if proc.returncode or not dest.is_file() or not dest.stat().st_size:
            raise SessionError('MP4 encoding failed. ' + proc.stderr.strip()[-450:])
        # Both paths share a volume. An exclusive link also protects a movie
        # created while Illustrator was still exporting the frames.
        os.link(dest, a.video)
    result = {'source': 'artboard', 'path': str(a.video), 'size': proc.stdout.strip(), 'fps': a.fps,
              'frames': frames, 'seconds': frames / a.fps}
    if a.keep_frames:
        result['frames_dir'] = str(directory)
    else:
        try:
            shutil.rmtree(directory)
        except OSError:
            result['frames_dir'] = str(directory)
    return result


@contextmanager
def cursor_control(session):
    marker = session / '.cursor-running'
    stop = session / '.cursor-stop'
    stop.unlink(missing_ok=True)
    marker.touch()
    previous = signal.signal(signal.SIGINT, lambda *_: stop.touch())
    try:
        yield str(stop)
    finally:
        signal.signal(signal.SIGINT, previous)
        marker.unlink(missing_ok=True)
        stop.unlink(missing_ok=True)


def cmd_stop(a):
    session = a.session.resolve()
    load(session)
    if not (session / '.cursor-running').is_file():
        raise SessionError('No multi-cursor drawing is running in this session')
    (session / '.cursor-stop').touch()
    return {'ok': True, 'status': 'stop_requested'}


# ---------------------------------------------------------------- commands
def cmd_start(a) -> dict:
    vb = a.view_box
    if not math.isfinite(a.scale) or a.scale <= 0:
        raise SessionError('--scale must be positive')
    if len(vb) != 4 or not all(map(math.isfinite, vb)) or vb[2] <= 0 or vb[3] <= 0:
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


def cmd_append(a, mode='append', converted=None) -> dict:
    session = a.session.resolve()
    extra = {}
    with lock(session):
        state = load(session)
        if state['status'] != 'active':
            raise SessionError(f'Session is {state["status"]}; start a new one')
        conv = converted or convert(a.svg.resolve(), state['scale'])
        if [round(v, 6) for v in conv['view_box']] != [round(v, 6) for v in state['view_box']]:
            raise SessionError(f'Fragment viewBox {conv["view_box"]} differs from session {state["view_box"]}')
        known = set(state['ids'])
        dupes = [x['id'] for x in conv['atoms'] if x['id'] in known]
        if dupes and mode == 'append':
            conv['errors'].append('IDs already submitted (send only new objects, or use `update` to redraw them): '
                                  + ', '.join(dupes[:10]))
        if conv['errors']:
            raise SessionError('Fragment rejected, nothing drawn: ' + ' | '.join(conv['errors']))
        if a.cursors and not conv['atoms']:
            raise SessionError('No drawable objects for cursor playback')
        state['fragments'] += 1
        n = state['fragments']
        frag_copy = session / 'fragments' / f'{n:03d}_{a.svg.name}'
        frag_copy.write_bytes(a.svg.read_bytes())
        # Re-submitting an interrupted SVG must place missing shapes behind
        # any foreground objects that neighbouring cursors already committed.
        signature = hashlib.sha256(frag_copy.read_bytes()).hexdigest()
        recover = state.get('interrupted_svg') == signature
        atoms = conv['atoms']
        for x in atoms:
            if x.get('layer') is None:
                x['layer'] = state['root_layer']
        drawn, missing, counts, replaced = 0, set(), {}, []
        # Cursor lanes span the whole fragment, even when the ordinary draw
        # path uses small chunks. All motions run inside one Illustrator call.
        stride = len(atoms) if (a.cursors or recover) and atoms else a.chunk
        for i in range(0, len(atoms), stride):
            batch = atoms[i:i + stride]
            payload = dict(document=state['document'], rootLayer=state['root_layer'],
                           atoms=batch, redrawEvery=a.redraw_every, delayMs=a.delay_ms, mode=mode)
            if recover:
                payload['recover'] = True
            completed = []
            try:
                if a.cursors:
                    timeline = cursor_timeline.plan(batch, state['artboard'], a.cursors, a.duration,
                                                    a.cursor_mode, not a.no_cursor_labels, a.cursor_scale, a.fps)
                    timeout = max(600, int(timeline['duration'] * 3))
                    if a.video:
                        directory = Path(tempfile.mkdtemp(prefix=f'frames-{n:03d}-', dir=session))
                        timeline['record'] = dict(dir=str(directory), percent=100 * a.video_size / max(state['artboard']))
                        timeout += timeline['frames']
                    capture = (WindowCapture(a.record_window, state['document'], a.video_size, a.fps)
                               if a.record_window else nullcontext())
                    try:
                        with cursor_control(session) as timeline['cancel'], capture:
                            r = call_ai('draw', session, timeout=timeout, cursorPlan=timeline, **payload)
                            if r.get('interrupted'):
                                completed = r.get('drawnIds', [])
                                raise SessionError(r['interrupted'])
                    except (RuntimeError, OSError) as exc:
                        raise SessionError(str(exc)) from exc
                    extra['playback'] = dict(mode=a.cursor_mode, cursors=len(timeline['lanes']),
                                             seconds=timeline['duration'], **r['playback'])
                else:
                    r = call_ai('draw', session, **payload)
            except SessionError as e:
                confirmed = [x['id'] for x in atoms[:i]] + completed
                state['ids'] += [v for v in confirmed if v not in known]
                if a.cursors and (mode == 'append' or recover):
                    state['interrupted_svg'] = signature
                atomic_json(session / 'session.json', state)
                log_event(session, {'event': 'append_failed', 'fragment': frag_copy.name, 'error': str(e),
                                    'drawn_before_failure': len(confirmed), 'completed_ids': confirmed})
                raise SessionError(f'Drawing stopped after {len(confirmed)} of {len(atoms)} confirmed objects '
                                   f'(partial work left visible and unsaved in {session}): {e}')
            drawn += r['drawn']
            replaced += r.get('replaced', [])
            missing.update(r.get('missingFonts', []))
            counts = r['counts']
        state['ids'] += [x['id'] for x in atoms if x['id'] not in known]
        state.pop('interrupted_svg', None)
        atomic_json(session / 'session.json', state)
        log_event(session, {'event': mode, 'fragment': frag_copy.name, 'atoms': len(atoms), 'drawn': drawn,
                            'replaced': replaced, 'counts': counts, 'warnings': conv['warnings'], **extra})
        if a.record_window:
            try:
                extra['video'] = capture.publish()
            except (OSError, RuntimeError, ValueError) as e:
                raise SessionError(f'Drawing complete and unsaved. Window recording failed: {e}')
        if a.video:
            try:
                extra['video'] = encode_video(a, directory, timeline['frames'])
            except (OSError, SessionError) as e:
                raise SessionError(f'Drawing complete and unsaved. PNG frames retained at {directory}. {e}')
        if 'video' in extra:
            log_event(session, {'event': 'video', **extra['video']})
    return {'ok': True, 'status': 'active', 'fragment': n, 'drawn': drawn, 'replaced': replaced,
            'document_counts': counts, 'warnings': conv['warnings'], 'missing_fonts': sorted(missing), **extra}


def cmd_update(a) -> dict:
    return cmd_append(a, mode='update')


def cmd_remove(a) -> dict:
    session = a.session.resolve()
    with lock(session):
        state = load(session)
        known = set(state['ids'])
        foreign = [i for i in a.ids if i not in known]
        if foreign:
            raise SessionError('Refusing to remove objects this session did not draw: ' + ', '.join(foreign[:10]))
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
    if (session / '.cursor-running').exists():
        # A second Apple event would wait for playback to finish.
        return {'ok': True, 'status': 'stop_requested' if (session / '.cursor-stop').exists() else 'drawing',
                'document': state['document'], 'note': 'Use stop --session DIR to stop after the current frame.'}
    try:
        with lock(session):
            info = call_ai('inspect', session, document=state['document'])
    except SessionError as e:
        info = {'error': str(e)}
    return {'ok': True, 'status': state['status'], 'document': state['document'], 'fragments': state['fragments'],
            'submitted_objects': len(state['ids']), 'illustrator': info}


def cmd_export(a) -> dict:
    session = a.session.resolve()
    with lock(session):
        state = load(session)
        png = a.png.resolve()
        png.parent.mkdir(parents=True, exist_ok=True)
        call_ai('export', session, document=state['document'], png=str(png), scalePercent=a.scale_percent)
        return {'ok': png.is_file(), 'png': str(png), 'note': 'PNG exported; the .ai document was not saved.'}


def cmd_finish(a) -> dict:
    session = a.session.resolve()
    with lock(session):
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
    if a.cursors and not root['atoms']:
        raise SessionError('No drawable objects for cursor playback')
    a.view_box = root['view_box']
    started = cmd_start(a)
    a.session = Path(started['session_dir'])
    appended = cmd_append(a, converted=root)
    finished = cmd_finish(a)
    return {**finished, 'session_dir': started['session_dir'], 'drawn': appended['drawn'],
            'warnings': appended['warnings'], 'missing_fonts': appended['missing_fonts'],
            **{k: appended[k] for k in ('playback', 'video') if k in appended}}


def run(argv=None):
    """Run one CLI operation. The two-stage demo uses the same validation and session state."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def common_draw(p):
        p.add_argument('--chunk', type=int, default=12, help='objects per Illustrator call (smaller = more visible steps)')
        p.add_argument('--redraw-every', type=int, default=1)
        p.add_argument('--delay-ms', type=int, default=0)
        g = p.add_argument_group('multi-cursor drawing (one timeline per SVG, overrides chunk and delays)')
        g.add_argument('--cursors', type=int, nargs='?', const=12, help='1–24 coloured pointers (default when enabled: 12)')
        g.add_argument('--cursor-mode', choices=['trace', 'drag'], default='trace')
        g.add_argument('--duration', type=float, help='playback seconds, 1–600 (default: fit geometry)')
        g.add_argument('--cursor-scale', type=float, default=1, help='pointer and label scale, 0.4–3')
        g.add_argument('--no-cursor-labels', action='store_true', help='show pointers only')
        g.add_argument('--record-window', type=Path, help='record the visible Illustrator window with its UI to a new MP4')
        g.add_argument('--video', type=Path, help='render only the artboard to a new H.264 MP4 (enables cursors)')
        g.add_argument('--video-size', type=int, help='long edge in pixels, 320–3840 (window 2560, artboard 1440)')
        g.add_argument('--fps', type=int, default=30, help='target frames per second, 2–60')
        g.add_argument('--keep-frames', action='store_true', help='retain the PNG sequence after MP4 encoding')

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
    p = sub.add_parser('stop')
    p.add_argument('--session', type=Path, required=True)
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
    a = ap.parse_args(argv)
    fn = {'start': cmd_start, 'append-svg': cmd_append, 'update': cmd_update, 'remove': cmd_remove,
          'doctor': cmd_doctor, 'status': cmd_status, 'stop': cmd_stop, 'export': cmd_export,
          'finish': cmd_finish, 'draw': cmd_draw}[a.cmd]
    if a.cmd in ('draw', 'append-svg', 'update'):
        validate_draw(a)
    return fn(a)


def main():
    try:
        return out(run())
    except (OSError, SessionError, SvgError, ValueError) as e:
        return out({'ok': False, 'error': str(e)}, 1)


if __name__ == '__main__':
    sys.exit(main())
