# The patcher program, in detail

This is for players who just want to apply the patches: you download the
patcher program, open it, locate your disc, paste the command from the website
and press **PATCH!**. The
[README](../README.md#quick-start-for-players) has the short version; this page
covers each step in full, with the exact file names, checking your disc, the
security warnings and what to do when something goes wrong.

Developers, or anyone who'd rather run the source code with Python, should
follow [Building with Python](install-python.md) instead. Both build exactly the
same disc.

## What you need

1. **Your own dump of Marvel vs. Capcom 2 (USA)**, in the Redump format: one
   `.cue` file and three `.bin` tracks, kept together in one folder. Other
   formats such as `.gdi`, `.cdi` or `.chd`, and other regions, won't work.
2. **A Dreamcast emulator.** The patches are tested in
   [Flycast](https://github.com/flyinghead/flycast).
3. About **1.2 GB of free disk space** for the patched copy.

Nothing else: you don't need Python or a terminal. The patcher is a single
program for Windows and Linux. **On a Mac**, or any other computer, there's no program for
now: [build with Python](install-python.md) instead.

## Setup

1. Download the patcher from the
   **[Releases page](https://github.com/ThreeHermanos/mvc2-new-age-of-patches/releases)**:
   under the newest release, click the zip for your computer. Then unzip it: on
   Windows, right-click the zip and choose **Extract All**.

   | Computer | Zip |
   |---|---|
   | Windows | `mvc2-new-age-of-patches-windows-x64.zip` |
   | Linux (x86-64) | `mvc2-new-age-of-patches-linux-x64.zip` |
   | Mac | none for now: [build with Python](install-python.md) |

2. Your disc files can stay wherever they are: the patcher asks for the
   `.cue`. The patcher's folder looks like this. Everything marked *yours* is
   made on your computer:

   ```
   mvc2-new-age-of-patches-windows-x64/
   ├── mvc2-nap.exe          the patcher (mvc2-nap on Linux)
   ├── build/                ← yours: the patched game, made by the patcher
   ├── rom/                  only for building from a terminal (see below)
   ├── patches/              the patches, which the patcher reads (and writes) here
   ├── docs/                 the build command reference
   ├── LICENSE
   └── README.md
   ```

   Keep your emulator in a folder of its own, outside this one.

3. Optional: check that your dump is the right one. The SHA-1 checksums should be:

   | File | Size (bytes) | SHA-1 |
   |---|---|---|
   | Track 1 | 705,600 | `c0b0dda107324ed9027f4fb86c8ca58cd5dfb312` |
   | Track 2 | 1,589,952 | `a3705cb0ce53c7adf906c5af76887406984de6a9` |
   | Track 3 | 1,185,760,800 | `79d9e404f7d98572fee9fcca2a5f7c4bbeb07218` |

   On Windows (PowerShell, in your disc's folder):

   ```powershell
   Get-FileHash -Algorithm SHA1 *.bin
   ```

   On Linux, run `shasum *.bin` in your disc's folder.

   Each patch also checks the bytes it replaces before changing them. A different
   version of the game makes the build stop with an error; it never produces a
   broken disc.

### Security warnings on the first run

The patcher isn't code-signed, so your system may warn about it the first time.
Every release is built from the code in this repository by
[GitHub Actions](../.github/workflows/release.yml). If you'd rather not run it,
[build with Python](install-python.md) instead.

- **Windows:** SmartScreen may say *Windows protected your PC*: click
  **More info**, then **Run anyway**. Some antivirus programs flag programs
  packaged with PyInstaller, as this one is, even when they're harmless. If yours
  deletes or blocks `mvc2-nap.exe`, restore it from its quarantine or allow it.
- **Linux:** if it says *permission denied*, run `chmod +x mvc2-nap`.

## Build the patched game

1. Go to **[threehermanos.com/mvc2-new-age-of-patches](https://threehermanos.com/mvc2-new-age-of-patches)**
   and tick the patches you want. Marvelous Mayhem has its own tab at the top.
   Then click **Generate command**, keep **Patcher program** selected, and click
   **Copy**.
2. **Double-click `mvc2-nap.exe`.** Its window opens. On Linux, run
   `./mvc2-nap` with no command, or double-click it if your file manager
   starts programs.
3. **Locate your disc** in step 1: click **Browse...** and pick your dump's
   `.cue` file. If something is wrong with it, a red line under it says what.
4. **Paste the command** in step 2 with the **Paste** button (or Ctrl+V). A red
   line under the box says what's wrong with it, if anything.
5. **Press PATCH!** It turns green once the disc and the command are both
   right. The build takes from a few seconds to a minute, and ends with *Done*.
   The patched game is in the `build/` folder beside the patcher (**Open
   folder** opens it). The patcher remembers the disc and the command for next
   time.

Your own disc files are never changed, and every build starts again from them,
so you can come back and rebuild with other choices whenever you like.

### Build from a terminal (advanced)

The patcher is also a command-line program, for scripts or if you prefer a
terminal. It builds exactly the same game.

1. Copy your disc files into the **`rom/`** folder inside the patcher's folder,
   named exactly like this:

   ```
   Marvel vs. Capcom 2 (USA).cue
   Marvel vs. Capcom 2 (USA) (Track 1).bin
   Marvel vs. Capcom 2 (USA) (Track 2).bin
   Marvel vs. Capcom 2 (USA) (Track 3).bin
   ```

   If yours are named differently, rename them. The `.cue` file lists the track
   names, so if you rename the tracks, open the `.cue` in a text editor (such as
   Notepad) and change the names there too. Windows may hide the `.cue` and
   `.bin` at the end of file names; that's fine, don't type them again.
2. Open a terminal in the patcher's folder:
   - **Windows:** open the folder in File Explorer, click the address bar, type
     `powershell` and press Enter.
   - **Linux:** right-click in the folder and choose **Open in Terminal**.
3. Paste the command from the website and press Enter. Paste with Ctrl+V or a
   right-click on Windows, or Ctrl+Shift+V on Linux. For New Age of Patches
   alone, run:

   ```
   ./mvc2-nap build
   ```

   When it finishes you'll see:

   ```
   build ready: ...\build\Marvel vs. Capcom 2 (USA).cue
   ```

To type or change the command yourself, see the
[build command reference](command-line.md).

## Update to the newest patches

Download the newest release's zip, unzip it, and build again with the new
patcher. If you build from a terminal, move your `rom/` folder into the new
patcher folder first.

## Play it

In Flycast, open (or add to your game list) this file:

```
build/Marvel vs. Capcom 2 (USA).cue
```

Any emulator or tool that accepts Redump bin/cue images should work, but only
Flycast has been tested. To play on a real Dreamcast, you need to convert the
image to a format your setup can load. This project doesn't cover that.

## Troubleshooting

| Message | What to do |
|---|---|
| `the patches folder is missing beside the patcher` | Unzip the whole zip first (right-click it, **Extract All**) and start `mvc2-nap.exe` from the unzipped folder, not from inside the zip. |
| `... lists 1 track file(s); the Redump dump of Marvel vs. Capcom 2 (USA) has 3`, or *the disc is chosen by its .cue file* | Choose the `.cue` of a Redump dump (one `.cue` and three `.bin` files). `.gdi`, `.cdi` and `.chd` images don't work. |
| `missing: ...` | A track the `.cue` lists isn't beside it. Keep the `.cue` and its three `.bin` files in one folder, with the names the `.cue` lists. |
| `wrong size: ...` | That isn't the Redump dump of the USA version. Check your files against the table in [Setup](#setup). |
| `that is the patched copy in build/` | Choose your original disc, not the patched game. |
| `original bytes do not match at offset ...` | Your disc is a different version or is modified. Start from a clean Redump dump. |
| `unknown feature(s): ...` or another message about features | Copy the command again from the website. See also [Errors](command-line.md#errors) in the build command reference. |
| `The original disc is needed in ...` (terminal) | The four disc files aren't in `rom/`, or aren't named exactly as in [Build from a terminal](#build-from-a-terminal-advanced). The message lists which file is missing or the wrong size. |
| `./mvc2-nap` is not recognized, or *no such file or directory* (terminal) | The terminal isn't in the patcher's folder. Open it there as in [Build from a terminal](#build-from-a-terminal-advanced). In the old Command Prompt (cmd), type `mvc2-nap` without `./`. |
| `mvc2-nap.exe` vanished, or a warning about it | See [Security warnings on the first run](#security-warnings-on-the-first-run). |
| The game in the emulator is unchanged | Make sure you opened the `.cue` inside `build/`, not your original disc. |
