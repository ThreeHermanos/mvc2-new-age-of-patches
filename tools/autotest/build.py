"""Build a disc for a test session into a folder of its own (not build/).

  python tools/autotest/build.py OUTDIR FEATURE ... [FEATURE.KEY=VALUE ...]
  python tools/autotest/build.py --generate          (only write the generated patches)
  python tools/autotest/build.py --no-generate OUTDIR FEATURE ...   (use them as they are)

The same as `python tools/mvc2.py build`, but the disc goes to OUTDIR, so your own
build/ (the disc you play) is left alone. The first build there copies the disc
(about 1.2 GB); later ones only rewrite the files the features change.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import mvc2  # noqa: E402


def main():
    args = sys.argv[1:]
    if args[:1] == ['--generate']:
        mvc2.generate()
        return
    if args[:1] == ['--no-generate']:       # run.py generated them once for the whole run
        mvc2.generate = lambda *a, **k: None
        args = args[1:]
    if not args:
        sys.exit(__doc__)
    mvc2.BUILD = Path(args[0]).resolve()
    mvc2.cmd_build(args[1:])


if __name__ == '__main__':
    main()
