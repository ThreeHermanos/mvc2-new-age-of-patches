"""The game's sound for a filmed clip (run.py --sound).

A clip's pictures are taken one frame at a time, with the emulator held, so they have no sound.
run.py plays the same tests once more at normal speed, with no pictures, and this records what
that Flycast plays and nothing else (WASAPI process loopback of its process, loopback.cs, compiled
by PowerShell's Add-Type: no download), so other windows and other runs don't get into it and
several can be recorded at once. The inputs are fed frame by frame, so both plays are the same
fight. The runner writes a file on the clip's first frame and another after its last; the
recorder logs the sample each appeared at, and that stretch, moved by how late the sound runs (the
emulator's audio buffer and Windows' own), goes under the pictures as sound.mp4. That delay is
different on every start of Flycast, so each recording measures its own: the sound chip is muted up
to the clip's first frame and after its last, so the recording's sound begins one delay after the
first mark and is exactly as long as the clip.

That length is also the check. On a busy PC the sound can slip: from some point in the clip on it
plays 23 ms later (one buffer of 1024 samples at 44.1 kHz), or a few times that, and it is that much
longer than the clip's frames. A clean take is within 2 ms of them, so a take more than
SLIP_MS off is recorded again. The marks can't tell: they come up to about 17 ms off the sound's own
clock, and a play that is held up holds them up too.

Where a slip comes from: Flycast is held up for a moment, its sound output runs dry and plays a block
of silence, and all the sound after it is that much later. Nothing is lost, so a take is put right by cutting
the block out (_blocks), but only when the holes found in the sound add up to all of the slip. Any other
is recorded again.

The sound's two ends are where it rises above and falls below a share (EDGE) of how loud it is there,
not where the recording is silent: some recordings have a faint ringing around the cut, about 5 ms
before it and 13 ms after it, at 1% of the sound's level.
"""
from __future__ import annotations

import array
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
DELAY_MS = 80              # where it can't be measured: a usual delay
LATEST = .5                # the longest delay looked for, in seconds (the runner mutes 45 frames after a clip)
SLIP_MS = 6                # a take whose sound is this much longer or shorter than its clip is recorded again
SAME_MS = 2                # two takes of a clip that begins or ends quiet agree to this
EDGE, HEAD_MS, TAIL_MS = .04, 10, 18   # the sound's ends: over this share of its loudest in the first and last ms
BLOCK_MS = 512 / 44.1       # Flycast's sound comes in blocks of this: a slip is a whole number of them
HOLE, BESIDE = 40, 200      # a hole's samples are all under the first, and the sound right beside it is over the second
MOST_HOLES = 3              # a take with more than this is recorded again
FPS = 59.94                # the game's frames a second, at normal speed
OFF_MS = 50                # a play this far off normal speed, by the marks, where the sound can't be measured


class Recorder:
    """Records one Flycast's sound: flycast.Sandbox starts it with the process, and lets the
    tests begin once it is up."""

    def __init__(self, folder: Path):
        self.dir = folder
        self.marks = folder / 'marks'
        self.wav, self.log, self.stop_file = folder / 'game.wav', folder / 'log.txt', folder / 'stop'
        self.p = None
        self.cuts = {}          # clip: the blocks of silence to cut from its take, [(first sample, samples)]
        self.lengths = {}       # clip: how long each take's sound was, in ms more than its frames (problem)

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
        return rate, {k: (v, at.get(k + '.end')) for k, v in at.items() if not k.endswith(('.end', '.early'))}

    def early(self, clip: str) -> bool:
        """The clip starts on a state load, which brings the volume back a frame before it."""
        return any(ln.startswith(f'MARK {clip}.early ') for ln in self._lines())


def _pcm(rec: Recorder) -> array.array:
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(rec.wav), '-ac', '1', '-f', 's16le', '-'], capture_output=True)
    return array.array('h', r.stdout[:len(r.stdout) // 2 * 2])


def _heard(rec: Recorder, clip: str) -> tuple[int, int] | None:
    """The sample the clip's sound begins at and the one after its last (the sound chip is muted
    before and after it, but for the frame before a clip that starts on a state load). None: no sound, or some that is not the clip's (it was not muted)."""
    rate, spans = rec.spans()
    pcm, (first, end) = _pcm(rec), spans[clip]
    lo, hi = max(0, first - int(rate * .02)), min(len(pcm), end + int(rate * LATEST))
    loud = lambda k, least=1: abs(pcm[k]) > least                           # noqa: E731
    a = next((k for k in range(lo, hi) if loud(k)), None)
    if a is None or a < first:
        return None
    b = next(k for k in range(hi - 1, a - 1, -1) if loud(k)) + 1
    if b > hi - int(rate * .1):
        return None
    head = range(a, min(b, a + rate * HEAD_MS // 1000))
    tail = range(b - 1, max(a, b - rate * TAIL_MS // 1000) - 1, -1)
    high, low = (EDGE * max(abs(pcm[k]) for k in part) for part in (head, tail))
    early = round(rate / FPS) if rec.early(clip) else 0
    return next(k for k in head if loud(k, high)) + early, next(k for k in tail if loud(k, low)) + 1


def _blocks(pcm, a: int, b: int, rate: int, slip: float) -> list[tuple[int, int]] | None:
    """The blocks of silence in the clip's sound (samples a to b) that make it slip ms too long:
    [(first sample, samples)]. None: what is there does not explain the slip."""
    total = round(slip / BLOCK_MS)
    if total < 1 or abs(slip - total * BLOCK_MS) > SAME_MS:
        return None
    ms, holes, k = rate / 1000, [], a
    while k < b:
        if abs(pcm[k]) > HOLE:
            k += 1
            continue
        end = k
        while end < b and abs(pcm[end]) <= HOLE:
            end += 1
        beside = round(3 * ms)
        if end - k > 7 * ms and k - a > beside and b - end > beside and \
                min(max(abs(x) for x in pcm[k - beside:k]), max(abs(x) for x in pcm[end:end + beside])) > BESIDE:
            holes.append((k, end, max(1, round(((end - k) / ms + 1.5) / BLOCK_MS))))
        k = end
    alone = [h for h in holes if h[2] == total]
    if sum(h[2] for h in holes) != total:      # the game's own silences are holes too: one that fits, and only one
        if len(alone) != 1 or any(h[2] < total for h in holes):
            return None
        holes = alone
    if len(holes) > MOST_HOLES:
        return None
    cuts = []
    for k, end, n in holes:
        long = round(n * BLOCK_MS * ms)
        cuts.append((max(a, (k + end - long) // 2), long))
    return cuts


def _cut(rec: Recorder, clip: str) -> Path:
    """The recording with the clip's blocks of silence cut out, each join faded over 1 ms."""
    import wave
    with wave.open(str(rec.wav)) as w:
        how, pcm = w.getparams(), array.array('h', w.readframes(w.getnframes()))
    ch, fade = how.nchannels, how.framerate // 1000
    for first, n in sorted(rec.cuts[clip], reverse=True):
        for i in range(fade):
            for c in range(ch):
                x, y = (first - fade + i) * ch + c, (first + n - fade + i) * ch + c
                pcm[x] = round((pcm[x] * (fade - i) + pcm[y] * i) / fade)
        del pcm[first * ch:(first + n) * ch]
    out = rec.dir / 'cut.wav'
    with wave.open(str(out), 'wb') as w:
        w.setparams(how)
        w.writeframes(pcm.tobytes())
    return out


def problem(rec: Recorder, clip: str, frames: int) -> str | None:
    """Why this clip's sound can't be used (None: it can)."""
    if rec.error:
        return rec.error
    rec.cuts.pop(clip, None)
    rate, spans = rec.spans()
    a, b = spans.get(clip, (None, None))
    if a is None or b is None:
        return 'the clip was not played to its end'
    at = _heard(rec, clip)
    if at is None:
        off = (b - a) / rate * 1000 - frames / FPS * 1000
        return f'played {off:+.0f} ms off normal speed' if abs(off) > OFF_MS else None
    long = (at[1] - at[0]) / rate * 1000 - frames / FPS * 1000
    others = rec.lengths.setdefault(clip, [])
    alike, shortest = any(abs(long - x) <= SAME_MS for x in others), min([long, *others])
    others.append(long)
    if long > SLIP_MS:
        cuts = _blocks(_pcm(rec), *at, rate, long)
        if cuts:
            rec.cuts[clip] = cuts
            return None
        return f'the sound slipped: it is {long:.0f} ms longer than the clip'
    # Shorter: the game was quiet on the clip's first or last frames, which every take shows alike
    if long < -SLIP_MS and not (alike and long <= shortest + SAME_MS):
        return f'the sound is {-long:.0f} ms shorter than the clip, and no two takes agree on that yet'
    return None


def mux(rec: Recorder, clip: str, video: Path, frames: int) -> tuple[Path, float, float | None]:
    """video + its sound -> sound.mp4 beside it, how loud it gets (dB) and its delay (None: not measured)."""
    rate, spans = rec.spans()
    out = video.with_name('sound.mp4' if video.stem == 'fixed' else f'{video.stem}_sound.mp4')
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                str(video)], capture_output=True, text=True).stdout.strip())
    wav = _cut(rec, clip) if rec.cuts.get(clip) else rec.wav
    at, usual, late = _heard(rec, clip), spans[clip][0] / rate + DELAY_MS / 1000, None
    start = usual
    if at:
        start, full = at[0] / rate, at[1] / rate - frames / FPS      # by the sound's beginning, by its end
        if full < start - SLIP_MS / 1000 and abs(full - usual) < abs(start - usual):
            start = full                                             # the clip's first frames were quiet
        late = start - spans[clip][0] / rate
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-ss', f'{start:.4f}', '-t', f'{dur:.4f}',
                    '-i', str(wav), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'apad', '-c:a', 'aac',
                    '-b:a', '192k', '-shortest', str(out)], check=True)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(out), '-vn', '-af', 'volumedetect', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.search(r'max_volume: (-?[\d.]+|-inf)', r.stderr)
    return out, float(m.group(1)) if m else float('-inf'), late
