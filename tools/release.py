"""Build the executable release: the patcher without Python, for this computer's OS.

  pip install pyinstaller
  python tools/release.py

writes dist/mvc2-new-age-of-patches-<os>-<cpu>/ and a .zip of it (the names stay
the same from release to release, so .../releases/latest/download/<zip> links work):

  mvc2.exe (Windows) or mvc2 (macOS, Linux)   tools/mvc2.py frozen with PyInstaller
  patches/          the patches (not patches/archive/), read from beside the executable
  rom/README.md     where the player's disc goes
  docs/*.md (install guide, command reference), README.md, LICENSE

The executable finds rom/, patches/, build/ and mods/ next to itself (mvc2.py's
ROOT when frozen), so the patches stay plain files players can read, and a patch
change needs no new executable unless it adds a generator (@name in
patches/features.txt): generators are imported by name, so each is bundled as a
hidden import; their own imports (flight, magic_rom_gen, caves) follow.

PyInstaller builds only for the OS it runs on: .github/workflows/release.yml
runs this on Windows and Linux (macOS is left out of releases for now, but
this still builds there). Its work files go in dist/, never in build/, which
is the patched game's folder.
"""
import platform
import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
DIST = ROOT / 'dist'
sys.path.insert(0, str(TOOLS))
import mvc2  # noqa: E402


def target():
    os_name = {'win32': 'windows', 'darwin': 'macos'}.get(sys.platform, 'linux')
    m = platform.machine().lower()
    cpu = {'amd64': 'x64', 'x86_64': 'x64', 'aarch64': 'arm64'}.get(m, m)
    return f'{os_name}-{cpu}'


def main():
    gens = sorted(set(mvc2.load_features()[5].values()))
    name = f'mvc2-new-age-of-patches-{target()}'
    out = DIST / name
    work = DIST / '.pyinstaller'
    cmd = [sys.executable, '-m', 'PyInstaller', '--onefile', '--console', '--name', 'mvc2',
           '--noconfirm', '--clean', '--paths', str(TOOLS),
           '--distpath', str(work / 'dist'), '--workpath', str(work / 'build'),
           '--specpath', str(work)]
    for g in gens:
        cmd += ['--hidden-import', g]
    cmd.append(str(TOOLS / 'mvc2.py'))
    print('generators bundled: ' + ', '.join(gens))
    subprocess.run(cmd, check=True)

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    exe = 'mvc2.exe' if sys.platform == 'win32' else 'mvc2'
    shutil.copy2(work / 'dist' / exe, out / exe)
    shutil.copytree(mvc2.PATCHES, out / 'patches',
                    ignore=lambda d, names: [n for n in names if n == '__pycache__'
                                             or (Path(d) == mvc2.PATCHES and n == 'archive')])
    (out / 'rom').mkdir()
    shutil.copy2(ROOT / 'rom' / 'README.md', out / 'rom' / 'README.md')
    (out / 'docs').mkdir()
    for doc in sorted((ROOT / 'docs').glob('*.md')):
        shutil.copy2(doc, out / 'docs' / doc.name)
    for f in ('README.md', 'LICENSE'):
        shutil.copy2(ROOT / f, out / f)

    zip_path = shutil.make_archive(str(out), 'zip', DIST, name)   # keeps the executable bit
    print(f'\nrelease ready: {zip_path}')


if __name__ == '__main__':
    main()
