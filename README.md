# MvC2: New Age of Patches

A patch set for **Marvel vs. Capcom 2 (USA)** on the Sega Dreamcast. It offers gameplay and quality of life bug fixes. Another included patch set called **Marvelous Mayhem** adds new mechanics such as 8 way air dash, ROM, flight, parrying, custom stamina and more.

**[Pick your patches at threehermanos.com/mvc2-new-age-of-patches](https://threehermanos.com/mvc2-new-age-of-patches)**.
The page explains what every patch does and why.
Tick the ones you want and it gives you the command to build them.

There are two ways to apply them, and both build exactly the same game:

- **[Players: the patcher program](#quick-start-for-players)**. Download it,
  add your game, build. No Python or other setup.
- **[Developers: Python](#quick-start-with-python-for-developers)**. Get the
  code with git and run the patcher as a Python script, to change patches or
  follow the newest work.

> **No game data or emulator is included.** This repository has only the patch
> files and the tools that apply them. You supply two things yourself: your own
> dump of the game disc, which goes in the `rom/` folder, and an emulator, which
> lives wherever you install it.

## Quick start for players

<a name="setup"></a>

You need your own copy of the game, a dump of **Marvel vs. Capcom 2 (USA)** made
of one `.cue` file and three `.bin` files, and the [Flycast](https://github.com/flyinghead/flycast) emulator to play it.

1. **Download the patcher.** On the
   [Releases page](https://github.com/ThreeHermanos/mvc2-new-age-of-patches/releases),
   click the zip for your computer under the newest release:
   - Windows: `mvc2-new-age-of-patches-windows-x64.zip`
   - Linux: `mvc2-new-age-of-patches-linux-x64.zip`

   Unzip it.

   **On a Mac?** There's no Mac download for now: follow the
   [quick start with Python](#quick-start-with-python-for-developers) instead.
   It builds exactly the same game.

2. **Add your game.** Copy your four game files into the `rom` folder inside the
   patcher's folder. They must be named:

   ```
   Marvel vs. Capcom 2 (USA).cue
   Marvel vs. Capcom 2 (USA) (Track 1).bin
   Marvel vs. Capcom 2 (USA) (Track 2).bin
   Marvel vs. Capcom 2 (USA) (Track 3).bin
   ```

3. **Pick your patches** at
   **[threehermanos.com/mvc2-new-age-of-patches](https://threehermanos.com/mvc2-new-age-of-patches)**.
   Pick what you want, click **Generate command**, then **Copy**.

4. **Open a terminal in the patcher's folder.**
   - **Windows:** open the folder, click the address bar at the top of the
     window, type `powershell` and press Enter.

5. **Paste the command and press Enter.** Paste with Ctrl+V (or right-click) on
   Windows, or Ctrl+Shift+V on Linux. After a few seconds to a minute, you'll see
   `build ready`.

6. **Play.** In Flycast, open `Marvel vs. Capcom 2 (USA).cue` from the `build`
   folder inside the patcher's folder.

Your own game files are never changed.

<a name="security-warnings-on-the-first-run"></a>
**If Windows or your antivirus warns about `mvc2.exe`:** that's because the
patcher isn't code-signed. Click **More info**, then **Run anyway**, or allow it
in your antivirus. [More about these warnings](docs/install-program.md#security-warnings-on-the-first-run).

<a name="troubleshooting"></a>
**Something went wrong?** See [Troubleshooting](docs/install-program.md#troubleshooting).
**[The patcher program, in detail](docs/install-program.md)** covers every step
in full, including how to check your game files.

## Quick start with Python (for developers)

<a name="run-it-with-python-instead"></a>

The patcher is also a Python script, `tools/mvc2.py`. Use it to work on the
patches, to get changes before they're released, or on a computer the program
doesn't cover: **any Mac**, for now.

1. **Install [Python](https://www.python.org/downloads/) 3.8 or newer.** No
   extra packages are needed. On Windows, tick *Add python.exe to PATH* in the
   installer.
2. **Get the code:**

   ```
   git clone https://github.com/ThreeHermanos/mvc2-new-age-of-patches.git
   ```

   Or use **Code → Download ZIP** on this page and unzip it.
3. **Add your game:** copy your four game files into the repository's `rom`
   folder, named as in the [players' quick start](#quick-start-for-players).
4. **Build:** pick your patches on the
   [website](https://threehermanos.com/mvc2-new-age-of-patches), choose
   **Python** under **Generate command**, and run the command in a terminal in
   the repository folder. For every bug fix, run:

   ```
   python tools/mvc2.py build
   ```

   On macOS and Linux, use `python3` if `python` isn't found.
5. **Play:** in Flycast, open `build/Marvel vs. Capcom 2 (USA).cue`.

**[Building with Python, in detail](docs/install-python.md)** covers every step
in full, with troubleshooting. To change the patches, see
[For developers](#for-developers).

## For developers

- [Building with Python](docs/install-python.md) sets up the code and builds
  with it.
- [`docs/command-line.md`](docs/command-line.md) covers every build command and
  option.
- [`patches/README.md`](patches/README.md) explains the patch file format and
  how features are defined in `patches/features.txt`.
- [`tools/README.md`](tools/README.md) lists every tool: the builder, the
  generators that write most of the patches, and the research tools used to
  study the game in a running Flycast.
- `python tools/mvc2.py check` confirms that every patch applies on its own and
  that no two patches touch the same bytes. Run it after changing any patch.
- `python tools/release.py` builds the patcher program for the computer it runs
  on (it needs `pip install pyinstaller`). Pushing a tag such as `v1.0` makes
  [GitHub Actions](.github/workflows/release.yml) build it for Windows and Linux
  and attach the zips to a draft release, to check and publish by hand. (macOS
  is left out of releases for now; Macs build with Python.)
  The program reads the `patches/` folder shipped beside it in the zip (the
  hand-written patches and `features.txt`) and writes the generated patches
  from the player's disc with the generators built into it, so make a new
  release after changing patches or generators.
- The patch notes are edited in `patch_notes.xlsx`. Running
  `python tools/patch_notes.py` rebuilds `patch_notes.html` from it, which
  needs `pip install openpyxl` and [Node.js](https://nodejs.org/): the page is a
  React app in [`web/`](web/README.md), built into that one file. That file is
  the page published on the website; saved to your computer, it also works
  offline in any browser.

## Credits

This work stands on other people's. Most of all on gibletto's
[mvc2-naomi-dc](https://github.com/gibletto/mvc2-naomi-dc), a byte-matching
decompilation of the game that the patch generators and tools read for how the
game works. Every outside source is credited on the
[Sources page](https://threehermanos.com/mvc2-new-age-of-patches/docs/sources.html)
(`web/src/credits.tsx`).

## Made with AI

This project was programmed with heavy use of AI. Most of the reverse
engineering of the game, the patch code, the tools and this documentation were
written by an AI coding assistant (Anthropic's Claude). Three Hermanos Games
decided what to change and play-tested the results in the game.

## Legal

This is an unofficial fan project. It isn't affiliated with, endorsed by or
sponsored by Capcom, Marvel or Sega. *Marvel vs. Capcom 2* and its characters
belong to their respective owners.

The repository contains no disc images, graphics or sound. It holds only the
tools and the patch files. A patch file is a short list of byte changes, each
with the few original bytes it replaces so the build can check them. Use it only
with a copy of the game you own and dumped yourself.

## License

The tools and patches are released under the [MIT License](LICENSE). The license
covers this project's own work only, not the game itself.
