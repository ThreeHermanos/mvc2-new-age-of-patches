"""The game's sound for test clips: run tests at normal speed while recording what Windows plays,
then put each test's stretch of it under its frame-exact clip (run.py --video).

    python tools/autotest/record_sound.py --file demo_teleport [-k TEXT ...] [--latency MS]

First film the clips as usual (run.py --file F --video): those are the pictures, one screenshot a
frame, with no sound. This runs the same tests again with --realtime and no --video, recording the
sound of the run's own Flycast only (WASAPI process loopback of its process, loopback.cs, compiled
by PowerShell's Add-Type: no download), not other windows or other runs; --whole records everything
the PC plays instead. The runs are muted otherwise: this sets AUTOTEST_VOLUME. A test marks
the frame its clip starts with s.touch(dsl_mark(name)) (a file written on that frame); the
recorder logs the sample each mark appeared at. Each clip <clips>/<feature>/<test>/fixed.mp4 then
gets <clips>/<feature>/<test>/sound.mp4: the same pictures with the sound from its mark, moved
earlier by --latency (the emulator's audio buffer and Windows' own: the sound of a frame is heard
that long after the frame is run).

The inputs are fed frame by frame, so the two runs play the same game.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = ROOT / 'build' / 'autotest'
MARKS = WORK / 'sound' / 'marks'
LATENCY_MS = 80.0


def slug(text):
    import re
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def flycast_pid(exe):
    """The process running this exact flycast.exe (the run's sandbox copy), or None."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    pids = (wintypes.DWORD * 4096)()
    got = wintypes.DWORD()
    ctypes.windll.psapi.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got))
    want = os.path.normcase(str(exe))
    for pid in pids[:got.value // 4]:
        h = k.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
        k.CloseHandle(h)
        if ok and os.path.normcase(buf.value) == want:
            return pid
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', required=True)
    ap.add_argument('-k', action='append', default=[])
    ap.add_argument('--latency', type=float, default=LATENCY_MS, help='ms the sound of a frame lags it')
    ap.add_argument('--whole', action='store_true', help='record everything the PC plays, not only this run')
    ap.add_argument('--keep', action='store_true', help='reuse the last recording (only cut and mux again)')
    args = ap.parse_args()
    snd = WORK / 'sound'
    wav, log = snd / 'game.wav', snd / 'log.txt'
    if not args.keep:
        snd.mkdir(parents=True, exist_ok=True)
        MARKS.mkdir(parents=True, exist_ok=True)
        for f in MARKS.iterdir():
            f.unlink()
        stop = snd / 'stop'
        stop.unlink(missing_ok=True)
        env = dict(os.environ, AUTOTEST_MARKS=str(MARKS), AUTOTEST_VOLUME='100')   # the runs are muted otherwise
        cmd = [sys.executable, str(HERE / 'run.py'), '--file', args.file, '--realtime']
        for k in args.k:
            cmd += ['-k', k]
        run = subprocess.Popen(cmd, env=env, cwd=ROOT)
        pid = 0
        if not args.whole:                          # the run's own Flycast, once it is up
            exe = WORK / 'flycast' / 'flycast.exe'
            while run.poll() is None and not (pid := flycast_pid(exe) or 0):
                time.sleep(0.05)
            if not pid:
                sys.exit('no Flycast came up to record')
        ps = (f"Add-Type -Path '{HERE / 'loopback.cs'}'; "
              f"[Loopback.Recorder]::Run('{wav}', '{MARKS}', '{log}', '{stop}', {pid})")
        rec = subprocess.Popen(['powershell', '-NoProfile', '-MTA', '-Command', ps])   # MTA: the activation's object is free-threaded
        try:
            run.wait()
        finally:
            stop.write_text('stop')
            rec.wait(30)
    rate = None
    marks = {}
    for ln in log.read_text().splitlines():
        p = ln.split()
        if p[0] == 'FORMAT':
            rate = int(p[1])
        elif p[0] == 'MARK':
            marks[p[1]] = int(p[2])
    print(f'{len(marks)} marks in {wav}')
    clips = WORK / 'clips'
    for name, at in marks.items():
        found = list(clips.glob(f'*/{name}/fixed.mp4'))
        if not found:
            print('  no clip for', name)
            continue
        video = found[0]
        dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                    str(video)], capture_output=True, text=True).stdout.strip())
        start = at / rate + args.latency / 1000.0
        out = video.with_name('sound.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-ss', f'{start:.4f}', '-t', f'{dur:.4f}',
                        '-i', str(wav), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                        '-shortest', str(out)], check=True)
        print(f'  {out} (sound from {start:.3f} s)')
    (snd / 'marks.json').write_text(json.dumps({'rate': rate, 'marks': marks}, indent=1))


def dsl_mark(name):
    """the marker file for a test's clip (None when not recording: no touch step)"""
    d = os.environ.get('AUTOTEST_MARKS')
    return str(Path(d) / name) if d else None


if __name__ == '__main__':
    main()
