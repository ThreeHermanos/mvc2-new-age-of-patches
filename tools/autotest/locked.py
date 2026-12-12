"""Run a command that rewrites patches/ while holding the autotest build lock.

    python tools/autotest/locked.py python tools/mvc2.py check
    python tools/autotest/locked.py python tools/patch_notes.py

`tools/mvc2.py check`, `tools/patch_notes.py` and builds regenerate the generated
patches in patches/. Autotest runs (any session's) build while holding
build/autotest_build.lock, so running one of these commands under the same lock
keeps a run's build from reading half-written patches.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import ROOT, _BuildLock  # noqa: E402


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    with _BuildLock():
        sys.exit(subprocess.run(sys.argv[1:], cwd=ROOT).returncode)


if __name__ == '__main__':
    main()
