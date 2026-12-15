"""Portable checks for the cursor planner and the Illustrator session boundary."""
import contextlib
import copy
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import ai_session as session
from cursor_timeline import contours, plan
from svg_to_atoms import convert


class TimelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.small = convert(ROOT / 'examples' / 'smoke.svg')
        cls.cell = convert(ROOT / 'examples' / 'cursors' / 'cell.svg')

    def test_native_geometry_unchanged(self):
        drawing = copy.deepcopy(self.small)
        t = plan(drawing['atoms'], drawing['artboard'], 12, duration=6, fps=25)
        self.assertEqual(self.small, drawing)
        self.assertEqual(len(t['lanes']), 8)
        self.assertEqual(t['frames'], 150)
        self.assertEqual(t, plan(drawing['atoms'], drawing['artboard'], 12, 6, fps=25))

    def test_compound_path_pen_lifts_and_curve_lengths(self):
        ring = self.small['atoms'][1]
        parts = contours(ring, .05)
        self.assertEqual(len(parts), 2)
        for points, radius in zip(parts, (45, 25)):
            self.assertEqual(points[0][:2], points[-1][:2])
            self.assertAlmostEqual(points[-1][2] - points[0][2], math.tau * radius, delta=.25)
            self.assertTrue(all(b[2] > a[2] for a, b in zip(points, points[1:])))
        self.assertEqual(parts[0][-1][2], parts[1][0][2])
        self.assertNotEqual(parts[0][-1][:2], parts[1][0][:2])
        self.assertGreater(len(contours(self.small['atoms'][2], .1)[0]), 10)

    def test_balanced_regions_finish_all_objects_once(self):
        self.assertFalse(self.cell['errors'])
        self.assertEqual(len(self.cell['atoms']), 616)
        for n in (1, 7, 12, 24):
            p = plan(self.cell['atoms'], self.cell['artboard'], n, duration=18)
            self.assertEqual(len({lane['name'] for lane in p['lanes']}), n)
            self.assertEqual(len({tuple(lane['origin']) for lane in p['lanes']}), n)
            indices = []
            for lane in p['lanes']:
                prev = 0
                for job in lane['jobs']:
                    indices.append(job['i'])
                    self.assertLess(prev, job['begin'])
                    self.assertLess(job['begin'], job['finish'])
                    prev = job['finish']
                self.assertGreater(prev, p['duration'] * .75)
                self.assertLess(prev, p['duration'])
            self.assertEqual(sorted(indices), list(range(len(self.cell['atoms']))))

    def test_drag_image_and_rotated_text(self):
        atoms = self.small['atoms'] + [dict(kind='image', box=[4, 7, 90, 60])]
        p = plan(atoms, self.small['artboard'], mode='drag', labels=False)
        self.assertFalse(p['labels'])
        jobs = {j['i']: j for lane in p['lanes'] for j in lane['jobs']}
        self.assertTrue(all(not j['curves'] for j in jobs.values()))
        self.assertEqual(jobs[8]['start'], [4, 7])
        self.assertEqual(jobs[8]['end'], [94, 67])
        self.assertAlmostEqual(jobs[7]['start'][0], jobs[7]['end'][0])
        self.assertLess(jobs[7]['end'][1], jobs[7]['start'][1])

    def test_scaled_nonzero_viewbox_and_zero_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'offset.svg'
            src.write_text('<svg viewBox="5 -10 200 200"><path d="M5 -10 L15 0 L15 0 L25 0"/>'
                           '<line x1="20" y1="5" x2="20" y2="5"/></svg>')
            drawing = convert(src, 2)
        p = plan(drawing['atoms'], drawing['artboard'], count=2)
        jobs = {j['i']: j for lane in p['lanes'] for j in lane['jobs']}
        self.assertEqual(jobs[0]['start'], [0, 0])
        self.assertEqual(jobs[0]['end'], [40, 20])
        self.assertEqual(jobs[1]['start'], jobs[1]['end'])
        self.assertFalse(jobs[1]['curves'])

    def test_empty_input_and_invalid_counts(self):
        for count in (0, -1, 25):
            with self.assertRaises(ValueError):
                plan(self.small['atoms'], self.small['artboard'], count)
        with self.assertRaises(ValueError):
            plan([], [10, 10])


class SessionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.start = ['draw', '--svg', str(ROOT / 'examples' / 'smoke.svg'), '--output-root', str(self.folder)]
        self.calls = []
        self.failure = False

        def fake_ai(op, directory, **kw):
            self.calls.append((op, kw))
            self.assertNotEqual(op, 'save')
            if op == 'new':
                return {'document': 'Demo'}
            if op == 'draw':
                atoms = kw['atoms']
                res = {'counts': {}, 'drawn': len(atoms)}
                if 'cursorPlan' in kw:
                    p = kw['cursorPlan']
                    self.assertTrue((directory / '.cursor-running').is_file())
                    if self.failure:
                        return dict(interrupted='stopped', drawnIds=[atoms[1]['id'], atoms[6]['id']])
                    res['playback'] = dict(frames=p['frames'], peak=len(p['lanes']))
                return res
            if op == 'inspect':
                return {'counts': {}}
            self.fail(op)

        bridge = patch.object(session, 'call_ai', side_effect=fake_ai)
        bridge.start()
        self.addCleanup(bridge.stop)

    def run_cli(self, args):
        result = io.StringIO()
        with patch.object(sys, 'argv', ['ai_session.py', *args]), contextlib.redirect_stdout(result):
            code = session.main()
        payload = json.loads(result.getvalue())
        self.assertEqual(code, 0 if payload['ok'] else 1)
        return payload

    def test_ordinary_commands_still_chunk(self):
        r = self.run_cli(self.start + ['--chunk', '3'])
        batches = [kw for op, kw in self.calls if op == 'draw']
        self.assertEqual([len(x['atoms']) for x in batches], [3, 3, 2])
        self.assertFalse(any('cursorPlan' in b for b in batches))
        self.assertEqual(r['status'], 'completed_unsaved')
        self.assertNotIn('playback', r)

    def test_one_call_for_all_lanes(self):
        r = self.run_cli(self.start + ['--cursors', '4', '--duration', '3', '--fps', '24', '--chunk', '2'])
        self.assertEqual([op for op, _ in self.calls], ['new', 'draw', 'inspect'])
        self.assertEqual(r['playback']['frames'], 72)
        self.assertEqual(r['playback']['cursors'], 4)
        self.assertEqual(r['status'], 'completed_unsaved')
        self.assertFalse((Path(r['session_dir']) / '.cursor-running').exists())

    def test_invalid_args_before_opening_illustrator(self):
        movie = self.folder / 'existing.mp4'
        movie.write_bytes(b'preserve me')
        for args in (['--cursors', '0'], ['--cursors', '25'], ['--duration', 'nan'],
                     ['--cursor-scale', '0'], ['--fps', '61'], ['--video-size', '0'],
                     ['--video', str(movie)], ['--keep-frames']):
            self.assertFalse(self.run_cli(self.start + args)['ok'])
        self.assertEqual(movie.read_bytes(), b'preserve me')
        self.assertFalse(self.calls)

    def test_stopped_lanes_record_nonconsecutive_ids(self):
        self.failure = True
        r = self.run_cli(self.start + ['--cursors'])
        self.assertFalse(r['ok'])
        self.assertIn('2 of 8', r['error'])
        folder = self.folder / 'taionis_1'
        state = session.load(folder)
        self.assertEqual(state['ids'], ['ring', 't2'])
        self.assertEqual(state['status'], 'active')
        for item in ('.append.lock', '.cursor-stop', '.cursor-running'):
            self.assertFalse((folder / item).exists())

    def test_status_and_stop_do_not_queue_an_apple_event(self):
        session.atomic_json(self.folder / 'session.json', {'document': 'Demo'})
        (self.folder / '.append.lock').touch()
        with session.cursor_control(self.folder) as stop:
            status = self.run_cli(['status', '--session', str(self.folder)])
            self.assertEqual(status['status'], 'drawing')
            self.assertFalse(Path(stop).exists())
            result = self.run_cli(['stop', '--session', str(self.folder)])
            self.assertTrue(result['ok'])
            self.assertTrue(Path(stop).exists())
            status = self.run_cli(['status', '--session', str(self.folder)])
            self.assertEqual(status['status'], 'stop_requested')
            for arg in (['finish'], ['export', '--png', 'demo.png']):
                self.assertFalse(self.run_cli(arg + ['--session', str(self.folder)])['ok'])
        self.assertFalse(self.run_cli(['stop', '--session', str(self.folder)])['ok'])
        self.assertFalse(self.calls)

    def test_invalid_svg_rejected_before_application_call(self):
        invalid = self.folder / 'bad.svg'
        invalid.write_text('<svg viewBox="0 0 10 10"><use href="#unknown"/></svg>')
        r = self.run_cli(['draw', '--svg', str(invalid), '--output-root', str(self.folder), '--cursors'])
        self.assertFalse(r['ok'])
        self.assertFalse(self.calls)

    def test_video_encoder_failure_keeps_drawing(self):
        args = self.start + ['--video', str(self.folder / 'out.mp4')]
        with patch.object(session.shutil, 'which', return_value='/usr/bin/swift'), \
             patch.object(session, 'encode_video', side_effect=session.SessionError('test failure')):
            r = self.run_cli(args)
        self.assertFalse(r['ok'])
        self.assertIn('frames retained', r['error'])
        self.assertEqual(len(session.load(self.folder / 'taionis_1')['ids']), 8)
        self.assertFalse((self.folder / 'out.mp4').exists())

    def test_record_window_is_explicit_and_distinct_from_frame_export(self):
        target = self.folder / 'window.mp4'
        with patch.object(session.shutil, 'which', return_value='/usr/bin/swift'), \
             patch.object(session, 'WindowCapture') as capture:
            cap = capture.return_value
            cap.publish.return_value = {'source': 'illustrator_window', 'path': str(target)}
            self.run_cli(self.start + ['--cursors', '3'])
            capture.assert_not_called()
            self.assertFalse(self.run_cli(self.start + ['--record-window', str(target),
                                                        '--video', str(target)])['ok'])
            capture.assert_not_called()
            r = self.run_cli(self.start + ['--record-window', str(target), '--fps', '20'])
            capture.assert_called_once_with(target.resolve(), 'Demo', 2560, 20)
            cap.publish.assert_called_once_with()
        self.assertEqual(r['video']['source'], 'illustrator_window')
        self.assertEqual(r['playback']['cursors'], 8)
        self.assertNotIn('record', next(k['cursorPlan'] for op, k in reversed(self.calls) if op == 'draw'))

    def test_window_capture_failure_before_drawing_cleans_markers(self):
        target = self.folder / 'window.mp4'
        with patch.object(session.shutil, 'which', return_value='/usr/bin/swift'), \
             patch.object(session, 'WindowCapture') as capture:
            capture.return_value.__enter__.side_effect = RuntimeError('No matching window')
            r = self.run_cli(self.start + ['--record-window', str(target)])
        self.assertFalse(r['ok'])
        self.assertIn('No matching window', r['error'])
        self.assertEqual([x for x, _ in self.calls], ['new'])
        folder = self.folder / 'taionis_1'
        self.assertFalse(list(folder.glob('.cursor-*')))
        self.assertFalse((folder / '.append.lock').exists())
        self.assertEqual(session.load(folder)['ids'], [])
        self.assertFalse(target.exists())

    def test_window_publish_failure_keeps_confirmed_objects(self):
        target = self.folder / 'window.mp4'
        with patch.object(session.shutil, 'which', return_value='/usr/bin/swift'), \
             patch.object(session, 'WindowCapture') as capture:
            capture.return_value.publish.side_effect = OSError('disk error')
            r = self.run_cli(self.start + ['--record-window', str(target)])
        self.assertFalse(r['ok'])
        self.assertIn('Drawing complete and unsaved', r['error'])
        self.assertEqual(len(session.load(self.folder / 'taionis_1')['ids']), 8)
        self.assertFalse(target.exists())

    def test_recover_interrupted_append_in_one_batch(self):
        self.failure = True
        self.assertFalse(self.run_cli(self.start + ['--cursors'])['ok'])
        self.failure = False
        folder = self.folder / 'taionis_1'
        self.calls.clear()
        r = self.run_cli(['update', '--session', str(folder), '--svg', self.start[2], '--chunk', '1'])
        self.assertTrue(r['ok'])
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(self.calls[0][1]['recover'])
        state = session.load(folder)
        self.assertEqual(len(set(state['ids'])), 8)
        self.assertNotIn('interrupted_svg', state)

    def test_cell_demo_preserves_ids_and_uses_two_cursors_for_the_edit(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('cell_demo', ROOT / 'examples' / 'cursors' / 'demo.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.object(module.time, 'sleep'), contextlib.redirect_stderr(io.StringIO()), \
             patch.object(session, 'WindowCapture') as capture:
            r = module.demo(['--output-root', str(self.folder), '--cursors', '24'])
            capture.assert_not_called()
        self.assertEqual(r['status'], 'completed_unsaved')
        self.assertEqual((r['drawing']['peak'], r['edit']['peak']), (24, 2))
        self.assertEqual(len(session.load(Path(r['session_dir']))['ids']), 616)
        stages = [k for op, k in self.calls if op == 'draw']
        self.assertEqual([s['mode'] for s in stages], ['append', 'update'])
        self.assertEqual({a['id'] for a in stages[1]['atoms']}, {'nuclear-membrane', 'nucleus-body'})


class WindowTests(unittest.TestCase):
    def test_publication_refuses_late_overwrite_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'new.mp4'
            capture = session.WindowCapture(path, 'Untitled-1', 1280, 30)
            capture.temp = tempfile.TemporaryDirectory(dir=tmp)
            capture.movie = Path(capture.temp.name) / 'window.mp4'
            capture.movie.write_bytes(b'new recording')
            capture.process = Mock(returncode=0)
            capture.report = '123 4.1\n1280x720\n'
            path.write_bytes(b'created by someone else')
            with self.assertRaises(FileExistsError):
                capture.publish()
            self.assertEqual(path.read_bytes(), b'created by someone else')
            self.assertFalse(capture.movie.parent.exists())

    def test_activation_failure_stops_before_screen_capture(self):
        with patch('cursor_capture.subprocess.run', return_value=Mock(returncode=1, stderr='not active')), \
             patch('cursor_capture.subprocess.Popen') as recorder:
            with self.assertRaisesRegex(RuntimeError, 'not active'):
                with session.WindowCapture(Path('demo.mp4'), 'Untitled-1', 1280, 30):
                    self.fail('unexpected capture')
            recorder.assert_not_called()


if __name__ == '__main__':
    unittest.main()
