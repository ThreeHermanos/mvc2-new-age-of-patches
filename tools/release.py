"""Build the executable release: the patcher without Python, for this computer's OS.

  pip install pyinstaller
  python tools/release.py

writes dist/mvc2-new-age-of-patches-<os>-<cpu>/ and a .zip of it (the names stay
the same from release to release, so .../releases/latest/download/<zip> links work):

  mvc2-nap.exe (Windows) or mvc2-nap (macOS, Linux)   tools/mvc2.py frozen with PyInstaller
  patches/          features.txt and the hand-written patches (not patches/archive/, and
                    not the generated ones: the program writes those from the player's disc)
  rom/README.md     where the player's disc goes for a terminal build
  docs/             the install guides and the command reference (PLAYER_DOCS), README.md, LICENSE

The executable finds rom/, patches/, build/ and mods/ next to itself (ROOT in
tools/game_files.py when frozen). Double-clicked, with no command, it opens the
patcher window (tools/patcher.py, tkinter); on Windows the console it would open
is hidden then (PyInstaller's --hide-console), and stays when it runs from a
terminal. The program's icon is drawn by patcher.icon_png. Every generator is bundled as a hidden import
(they are imported by name): the tools that write patches (mvc2.GENERATED), which
build runs on the player's disc before applying the patches, and the ones that
take settings (@name in patches/features.txt), and the window. Their own
imports (flight, magic_rom_gen, caves, game_files) follow. So a change to a generator needs a new
executable; a change to a hand-written patch or to features.txt does not.

PyInstaller builds only for the OS it runs on: .github/workflows/release.yml
runs this on Windows and Linux (macOS is left out of releases for now, but
this still builds there). Its work files go in dist/, never in build/, which
is the patched game's folder.
"""
import platform
import shutil
import struct
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
DIST = ROOT / 'dist'
sys.path.insert(0, str(TOOLS))
import mvc2  # noqa: E402

EXE = 'mvc2-nap'                     # the program's name: mvc2-nap.exe on Windows
PLAYER_DOCS = ('install-program.md', 'install-python.md', 'command-line.md')   # docs/ in the zip


def target():
    os_name = {'win32': 'windows', 'darwin': 'macos'}.get(sys.platform, 'linux')
    m = platform.machine().lower()
    cpu = {'amd64': 'x64', 'x86_64': 'x64', 'aarch64': 'arm64'}.get(m, m)
    return f'{os_name}-{cpu}'


def write_icon(path):
    """A Windows .ico of the patcher window's icon (PNG images, 16 to 256 pixels)."""
    import patcher
    sizes = (16, 32, 48, 256)
    pngs = [patcher.icon_png(n) for n in sizes]
    entries, off = b'', 6 + 16 * len(sizes)
    for n, png in zip(sizes, pngs):
        entries += struct.pack('<BBBBHHII', n % 256, n % 256, 0, 0, 1, 32, len(png), off)
        off += len(png)
    path.write_bytes(struct.pack('<HHH', 0, 1, len(sizes)) + entries + b''.join(pngs))


def main():
    gens = sorted(set(mvc2.load_features(files=False)[5].values()) | set(mvc2.GENERATED))
    name = f'mvc2-new-age-of-patches-{target()}'
    out = DIST / name
    work = DIST / '.pyinstaller'
    work.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, '-m', 'PyInstaller', '--onefile', '--console', '--name', EXE,
           '--noconfirm', '--clean', '--paths', str(TOOLS),
           '--distpath', str(work / 'dist'), '--workpath', str(work / 'build'),
           '--specpath', str(work)]
    if sys.platform == 'win32':
        write_icon(work / f'{EXE}.ico')
        cmd += ['--icon', str(work / f'{EXE}.ico'), '--hide-console', 'hide-early']
    for g in gens + ['patcher']:
        cmd += ['--hidden-import', g]
    cmd.append(str(TOOLS / 'mvc2.py'))
    print('generators bundled: ' + ', '.join(gens))
    subprocess.run(cmd, check=True)

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    exe = f'{EXE}.exe' if sys.platform == 'win32' else EXE
    shutil.copy2(work / 'dist' / exe, out / exe)
    shutil.copytree(mvc2.PATCHES, out / 'patches',
                    ignore=lambda d, names: [n for n in names if n == '__pycache__'
                                             or (Path(d) == mvc2.PATCHES and n == 'archive')
                                             or (n.endswith('.patch')
                                                 and mvc2.generated_by(Path(d) / n))])
    (out / 'rom').mkdir()
    shutil.copy2(ROOT / 'rom' / 'README.md', out / 'rom' / 'README.md')
    (out / 'docs').mkdir()
    for doc in PLAYER_DOCS:
        shutil.copy2(ROOT / 'docs' / doc, out / 'docs' / doc)
    for f in ('README.md', 'LICENSE'):
        shutil.copy2(ROOT / f, out / f)

    zip_path = shutil.make_archive(str(out), 'zip', DIST, name)   # keeps the executable bit
    print(f'\nrelease ready: {zip_path}')


if __name__ == '__main__':
    main()
