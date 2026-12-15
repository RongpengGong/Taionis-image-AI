"""Scoped ScreenCaptureKit helper. Only invoked for an explicit --record-window."""
from __future__ import annotations

import os
from pathlib import Path
import select
import subprocess
import tempfile
import time

CAPTURE = Path(__file__).with_name('cursor_window.swift')


class WindowCapture:
    """Fail before rendering if the named window isn't available.

    Keep publication separate from drawing. A full disk or a filename conflict
    must never cause the session to forget already-created Illustrator objects.
    """
    def __init__(self, path: Path, document: str, edge: int, fps: int):
        self.target, self.document = path, document
        self.edge, self.fps = edge, fps

    def __enter__(self):
        # Background Illustrator can repaint the artboard while leaving its
        # docked Layers panel frozen. Only foreground it for explicit recording.
        try:
            front = subprocess.run(
                ['osascript', '-e', 'tell application id "com.adobe.illustrator" to activate'],
                text=True, capture_output=True, timeout=15)
        except subprocess.TimeoutExpired as e:
            raise RuntimeError('Illustrator did not come to the front for recording') from e
        if front.returncode:
            raise RuntimeError(front.stderr.strip()[-600:] or 'Cannot activate Illustrator for recording')
        self.temp = tempfile.TemporaryDirectory(dir=self.target.parent)
        self.movie = Path(self.temp.name) / 'window.mp4'
        try:
            self.process = subprocess.Popen(
                ['swift', '-suppress-warnings', str(CAPTURE), self.document, str(self.movie),
                 str(self.edge), str(self.fps)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, start_new_session=True)
            try:
                ready = select.select([self.process.stdout], [], [], 40)[0]
                if not ready:
                    raise RuntimeError('Timed out waiting for Illustrator window capture')
                if self.process.stdout.readline().strip() != 'READY':
                    raise RuntimeError(self.process.stderr.read().strip()[-600:] or 'Window capture failed')
            except BaseException:
                if self.process.poll() is None:
                    self.process.kill()
                self.process.communicate()
                raise
            return self
        except BaseException:
            self.temp.cleanup()
            raise

    def __exit__(self, kind, value, traceback):
        try:
            if kind is None:
                # The last app.redraw() and the final window-server repaint are asynchronous.
                time.sleep(.35)
            try:
                self.report, self.error = self.process.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.communicate()
                self.error = 'Could not finish window recording within 30 seconds'
        finally:
            if self.process.poll() is None:
                self.process.kill()
                self.process.communicate()
            if kind is not None:
                self.temp.cleanup()

    def publish(self):
        try:
            if self.process.returncode or not self.movie.is_file() or not self.movie.stat().st_size:
                raise RuntimeError(self.error.strip()[-600:] or 'Cannot encode Illustrator window')
            frames, seconds, size = self.report.split()
            result = {'source': 'illustrator_window', 'path': str(self.target), 'size': size,
                      'target_fps': self.fps, 'frames': int(frames), 'seconds': round(float(seconds), 3)}
            os.link(self.movie, self.target)
            return result
        finally:
            self.temp.cleanup()
