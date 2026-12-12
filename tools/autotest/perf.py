"""How many Flycasts at once: run the same tests at several --jobs and measure.

    python tools/autotest/perf.py [--jobs 1,2,3,4,6,8] [--file base] [-k name ...]

For each --jobs it runs run.py once and records:
- the wall time and tests a minute;
- sessions that timed out or never reached the fight;
- total CPU (sampled each second) and the Flycasts' memory.

It also compares every test's result and details with the first --jobs, which should
be identical because cached runs start on the same frame (see the boot cache in
README.md); a difference means a result changed under load. It writes
build/autotest/perf.md and perf.json. Run it with a warm boot cache (one run of
the same tests first), or the first level also pays for filling it.
"""
import argparse
import csv
import io
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = ROOT / 'build' / 'autotest'


class Sampler(threading.Thread):
    """Total CPU % (typeperf) and the Flycasts' working sets (tasklist), once a second."""

    def __init__(self):
        super().__init__(daemon=True)
        self.cpu, self.mem, self.count = [], [], []
        self.stop = threading.Event()

    def run(self):
        p = subprocess.Popen(['typeperf', r'\Processor(_Total)\% Processor Time', '-si', '1'],
                             stdout=subprocess.PIPE, text=True, creationflags=0x08000000)
        def cpu():
            for ln in p.stdout:
                m = re.match(r'"[^"]+","([\d.]+)"', ln.strip())
                if m:
                    self.cpu.append(float(m.group(1)))
        threading.Thread(target=cpu, daemon=True).start()
        while not self.stop.wait(1):
            out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq flycast.exe', '/FO', 'CSV', '/NH'],
                                 capture_output=True, text=True, creationflags=0x08000000).stdout
            rows = [r for r in csv.reader(io.StringIO(out)) if len(r) >= 5]
            self.count.append(len(rows))
            self.mem.append(sum(int(re.sub(r'\D', '', r[4])) for r in rows) / 1024)   # MB
        p.kill()


def one(jobs, extra):
    s = Sampler()
    s.start()
    t = time.time()
    r = subprocess.run([sys.executable, str(HERE / 'run.py'), '--jobs', str(jobs), *extra],
                       cwd=ROOT, capture_output=True, text=True)
    wall = time.time() - t
    s.stop.set()
    s.join(3)
    out = r.stdout + r.stderr
    (WORK / f'perf_j{jobs}.txt').write_text(out, encoding='utf-8')
    rows = json.loads((WORK / 'report.json').read_text(encoding='utf-8'))
    ready = [float(x) for x in re.findall(r'ready ([\d.]+)', out)]
    done = [float(x) for x in re.findall(r'done ([\d.]+)', out)]
    busy = [c for c, n in zip(s.cpu, s.count) if n] or s.cpu
    return {
        'jobs': jobs, 'wall_s': round(wall, 1), 'tests': len(rows),
        'tests_per_min': round(len(rows) / wall * 60, 1),
        'sessions': len(done), 'session_s_median': sorted(done)[len(done) // 2] if done else None,
        'ready_s_max': max(ready) if ready else None,
        'never_started': out.count('the fight never started'),
        'errors': sum(1 for x in rows if x['result'] == 'ERROR'),
        'results': {k: sum(1 for x in rows if x['result'] == k) for k in ('PASS', 'FAIL', 'MANUAL', 'ERROR')},
        'cpu_mean': round(sum(busy) / len(busy), 1) if busy else None,
        'cpu_max': round(max(busy), 1) if busy else None,
        'flycasts_max': max(s.count) if s.count else 0,
        'mem_mb_max': round(max(s.mem)) if s.mem else 0,
        'detail': {x['test']: (x['result'], re.sub(r'\d+\.\d+ ?s', '', x['detail'])) for x in rows},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', default='1,2,3,4,6,8')
    ap.add_argument('--file', default='base')
    ap.add_argument('-k', action='append', default=[])
    a = ap.parse_args()
    extra = ['--file', a.file] + [x for k in a.k for x in ('-k', k)]
    runs = []
    for j in [int(x) for x in a.jobs.split(',')]:
        r = one(j, extra)
        first = runs[0]['detail'] if runs else r['detail']
        r['changed'] = sorted(t for t in r['detail'] if r['detail'][t] != first.get(t))
        runs.append(r)
        print(f"jobs {j}: {r['wall_s']} s, {r['tests_per_min']} tests/min, CPU {r['cpu_mean']}% "
              f"(max {r['cpu_max']}), {r['mem_mb_max']} MB, never started {r['never_started']}, "
              f"errors {r['errors']}, changed vs jobs {runs[0]['jobs']}: {len(r['changed'])}", flush=True)
    (WORK / 'perf.json').write_text(json.dumps([{k: v for k, v in r.items() if k != 'detail'} for r in runs],
                                               indent=1), encoding='utf-8')
    md = ['| jobs | wall (s) | tests/min | session median (s) | slowest boot (s) | CPU mean / max % '
          '| Flycast memory (MB) | never started | errors | results changed |', '|' + '---|' * 10]
    for r in runs:
        md.append(f"| {r['jobs']} | {r['wall_s']} | {r['tests_per_min']} | {r['session_s_median']} "
                  f"| {r['ready_s_max']} | {r['cpu_mean']} / {r['cpu_max']} | {r['mem_mb_max']} "
                  f"| {r['never_started']} | {r['errors']} | {len(r['changed'])} |")
    for r in runs:
        if r['changed']:
            md.append(f"\njobs {r['jobs']} changed: " + '; '.join(r['changed']))
    (WORK / 'perf.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print('\n'.join(md))


if __name__ == '__main__':
    main()
