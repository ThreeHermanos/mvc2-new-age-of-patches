"""Records the sound of clips already filmed (run.py --file F --video): the same as

    python tools/autotest/run.py --file F -k TEXT --sound

film.py films a clip and records its sound in one go. See sound.py for how it works.
"""
import argparse
import subprocess
import sys
from pathlib import Path


def dsl_mark(name):
    """Tests that mark where their clip starts ask for the mark's file here: the runner marks
    every clip's first frame itself (sound.py), so there is none to write."""
    return None


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--file', required=True)
    ap.add_argument('-k', action='append', default=[])
    a = ap.parse_args()
    sys.exit(subprocess.run([sys.executable, str(Path(__file__).with_name('run.py')), '--file', a.file, '--sound']
                            + [x for k in a.k for x in ('-k', k)]).returncode)
