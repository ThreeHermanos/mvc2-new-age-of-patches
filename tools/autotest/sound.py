"""The game's sound for a filmed clip (run.py --sound).

A clip's pictures are taken one frame at a time, with the emulator held, so they have no sound.
run.py plays the same tests once more at normal speed, with no pictures, and this records what
that Flycast plays and nothing else (WASAPI process loopback of its process, loopback.cs, compiled
by PowerShell's Add-Type: no download), so other windows and other runs don't get into it and
several can be recorded at once. The inputs are fed frame by frame, so both plays are the same
fight. The runner writes a file on the clip's first frame and another after its last; the
recorder logs the sample each appeared at, and that stretch, moved by how late the sound runs (the
emulator's audio buffer and Windows' own), goes under the pictures as sound.mp4. That delay is
different on every start of Flycast and can slip while a clip plays on a busy PC, so each recording
measures its own at both ends: the sound chip is muted up to the clip's first frame and after its
last, so the recording's sound begins and ends one delay after the marks. A take whose two delays
disagree is recorded again.
"""
from __future__ import annotations

import array
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
DELAY_MS = 80              # where it can't be measured: the clip begins and ends in silence
LATEST = .5                # the longest delay looked for, in seconds (the runner mutes 45 frames after a clip)
SLIP_MS = 12               # a take whose delay changes more than this between its ends is recorded again
FPS = 59.94                # the game's frames a second, at normal speed
OFF_MS = 50                # a play this far off normal speed over a clip is recorded again


class Recorder:
    """Records one Flycast's sound: flycast.Sandbox starts it with the process, and lets the
    tests begin once it is up."""

    def __init__(self, folder: Path):
        self.dir = folder
        self.marks = folder / 'marks'
        self.wav, self.log, self.stop_file = folder / 'game.wav', folder / 'log.txt', folder / 'stop'
        self.p = None

    def start(self, pid: int):
        self.marks.mkdir(parents=True, exist_ok=True)
        for f in [*self.marks.iterdir(), self.wav, self.log, self.stop_file]:
            f.unlink(missing_ok=True)
        ps = (f"Add-Type -Path '{HERE / 'loopback.cs'}'; [Loopback.Recorder]::Run('{self.wav}', "
              f"'{self.marks}', '{self.log}', '{self.stop_file}', {pid})")
        self.p = subprocess.Popen(['powershell', '-NoProfile', '-MTA', '-Command', ps],   # MTA: the activation's object is free-threaded
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                  creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))

    def _lines(self):
        try:
            return self.log.read_text().splitlines()
        except OSError:
            return []

    def up(self) -> bool:
        return self.p.poll() is not None or any(ln.startswith('START') for ln in self._lines())

    def stop(self):
        self.stop_file.write_text('stop')
        try:
            err = self.p.communicate(timeout=30)[1]
        except subprocess.TimeoutExpired:
            self.p.kill()
            err = 'the recorder did not stop'
        self.error = err.strip().splitlines()[0] if err and err.strip() else None

    def spans(self) -> tuple[int, dict]:
        """(samples a second, {clip: (its first frame's sample, the sample after its last)})"""
        rate, at = 48000, {}
        for ln in self._lines():
            p = ln.split()
            if p[0] == 'FORMAT':
                rate = int(p[1])
            elif p[0] == 'MARK':
                at[p[1]] = int(p[2])
        return rate, {k: (v, at.get(k + '.end')) for k, v in at.items() if not k.endswith('.end')}


def _pcm(rec: Recorder) -> array.array:
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(rec.wav), '-ac', '1', '-f', 's16le', '-'], capture_output=True)
    return array.array('h', r.stdout[:len(r.stdout) // 2 * 2])


def delays(rec: Recorder, clip: str) -> tuple[float | None, float | None]:
    """How late the sound runs at the clip's first frame and after its last, in seconds: the sound
    chip is muted up to the one and from the other. None where the game itself was quiet there."""
    rate, spans = rec.spans()
    pcm, (first, end) = _pcm(rec), spans[clip]
    far, quiet, tick = int(rate * LATEST), int(rate * .1), int(rate * .02)
    loud = lambda k: abs(pcm[k]) > 1                                        # noqa: E731
    began = next((k for k in range(max(0, first - tick), min(len(pcm), first + far)) if loud(k)), None)
    if began is not None and (began < first or any(loud(k) for k in range(max(0, began - quiet), began))):
        began = None
    ended = next((k for k in range(min(len(pcm), end + far) - 1, end, -1) if loud(k)), None)
    if ended is not None and (end + far - ended < quiet or not any(loud(k) for k in range(ended - tick, ended))):
        ended = None
    return (began and (began - first) / rate), (ended and (ended + 1 - end) / rate)


def problem(rec: Recorder, clip: str, frames: int) -> str | None:
    """Why this clip's sound can't be used (None: it can)."""
    if rec.error:
        return rec.error
    rate, spans = rec.spans()
    a, b = spans.get(clip, (None, None))
    if a is None or b is None:
        return 'the clip was not played to its end'
    off = (b - a) / rate * 1000 - frames / FPS * 1000
    if abs(off) > OFF_MS:
        return f'played {off:+.0f} ms off normal speed'
    d0, d1 = delays(rec, clip)
    if d0 is not None and d1 is not None and abs(d1 - d0) * 1000 > SLIP_MS + abs(off):
        return f'the sound slipped {(d1 - d0) * 1000:+.0f} ms during the clip'
    return None


def mux(rec: Recorder, clip: str, video: Path) -> tuple[Path, float, float | None]:
    """video + its sound -> sound.mp4 beside it, how loud it gets (dB) and its delay (None: not measured)."""
    rate, spans = rec.spans()
    out = video.with_name('sound.mp4' if video.stem == 'fixed' else f'{video.stem}_sound.mp4')
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                str(video)], capture_output=True, text=True).stdout.strip())
    late = next((d for d in delays(rec, clip) if d is not None), None)
    start = spans[clip][0] / rate + (DELAY_MS / 1000 if late is None else late)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-ss', f'{start:.4f}', '-t', f'{dur:.4f}',
                    '-i', str(rec.wav), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'apad', '-c:a', 'aac',
                    '-b:a', '192k', '-shortest', str(out)], check=True)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(out), '-vn', '-af', 'volumedetect', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.search(r'max_volume: (-?[\d.]+|-inf)', r.stderr)
    return out, float(m.group(1)) if m else float('-inf'), late
