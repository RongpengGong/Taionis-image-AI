#!/usr/bin/env python3
"""Replay the cell drawing and a two-path colour change in one Illustrator session."""
import argparse
from contextlib import nullcontext
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'scripts'))
import ai_session as ai  # noqa: E402


def demo(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root', type=Path, default=Path('out'), help='session directory parent')
    parser.add_argument('--cursors', type=int, default=12, help='1–24 coloured pointers')
    parser.add_argument('--duration', type=float, default=54, help='seconds for the first drawing')
    parser.add_argument('--record-window', type=Path, help='optional new .mp4 for both stages, silent')
    parser.add_argument('--video-size', type=int, default=2560, help='long edge in pixels')
    a = parser.parse_args(argv)
    if not 1 <= a.cursors <= len(ai.cursor_timeline.PENS) or not 1 <= a.duration <= 600:
        raise ai.SessionError('Use --cursors 1–24 and --duration 1–600')
    if not 320 <= a.video_size <= 3840:
        raise ai.SessionError('Use --video-size 320–3840')
    target = ai.movie_target(a.record_window) if a.record_window else None
    opened = ai.run(['start', '--output-root', str(a.output_root), '--view-box', '0', '0', '1200', '1100'])
    session = opened['session_dir']
    print('Session:', session, file=sys.stderr, flush=True)
    capture = ai.WindowCapture(target, opened['document'], a.video_size, 30) if target else nullcontext()
    common = ['--session', session, '--cursor-scale', '1.32']
    with capture:
        time.sleep(.65)
        drawn = ai.run(['append-svg', *common, '--svg', str(HERE / 'cell.svg'),
                        '--cursors', str(a.cursors), '--duration', str(a.duration), '--fps', '10'])
        time.sleep(.6)
        edited = ai.run(['update', *common, '--svg', str(HERE / 'blue-nucleus.svg'),
                         '--cursors', str(min(2, a.cursors)), '--duration', '4.8', '--fps', '15'])
        if target:
            time.sleep(2.8)
    report = ai.run(['finish', '--session', session])
    report.update(session_dir=session, drawn=drawn['drawn'], replaced=edited['replaced'],
                  drawing=drawn['playback'], edit=edited['playback'])
    if target:
        report['video'] = capture.publish()
        ai.log_event(Path(session), {'event': 'video', **report['video']})
    return report


if __name__ == '__main__':
    try:
        sys.exit(ai.out(demo()))
    except (OSError, RuntimeError, ai.SvgError, ValueError) as exc:
        sys.exit(ai.out({'ok': False, 'error': str(exc)}, 1))
    except KeyboardInterrupt:
        sys.exit(ai.out({'ok': False, 'error': 'Demo stopped. Any partial document remains unsaved.'}, 130))
