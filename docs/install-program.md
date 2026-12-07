# The patcher program, in detail

This is for players who just want to apply the patches: you download the
patcher program, add your game and build. The
[README](../README.md#quick-start-for-players) has the short version; this page
covers each step in full, with the exact file names, checking your disc, the
security warnings and what to do when something goes wrong.

Developers, or anyone who'd rather run the source code with Python, should
follow [Building with Python](install-python.md) instead. Both build exactly the
same disc.

## What you need

1. **Your own dump of Marvel vs. Capcom 2 (USA)**, in the Redump format: one
   `.cue` file and three `.bin` tracks. Other formats such as `.gdi`, `.cdi` or
   `.chd`, and other regions, won't work.
2. **A Dreamcast emulator.** The patches are tested in
   [Flycast](https://github.com/flyinghead/flycast).
3. About **1.2 GB of free disk space** for the patched copy.

Nothing else: you don't need Python. The patcher is a single program for
Windows, macOS (Apple silicon) and Linux. On other computers, such as an Intel
Mac, [build with Python](install-python.md) instead.

## Setup

1. Download the patcher from the
   **[Releases page](https://github.com/ThreeHermanos/mvc2-new-age-of-patches/releases)**:
   under the newest release, click the zip for your computer. Then unzip it: on
   Windows, right-click the zip and choose **Extract All**; on a Mac, double-click
   it.

   | Computer | Zip |
   |---|---|
   | Windows | `mvc2-new-age-of-patches-windows-x64.zip` |
   | Mac with Apple silicon (M1 and later) | `mvc2-new-age-of-patches-macos-arm64.zip` |
   | Linux (x86-64) | `mvc2-new-age-of-patches-linux-x64.zip` |

2. Copy your disc files into the **`rom/`** folder inside it. Name them exactly
   like this:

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

   The patcher's folder then looks like this. Everything marked *yours* comes
   from you or is made on your computer:

   ```
   mvc2-new-age-of-patches-windows-x64/
   ├── mvc2.exe              the patcher (mvc2 on macOS and Linux)
   ├── rom/                  ← yours: your disc dump goes here
   │   ├── Marvel vs. Capcom 2 (USA).cue
   │   ├── Marvel vs. Capcom 2 (USA) (Track 1).bin
   │   ├── Marvel vs. Capcom 2 (USA) (Track 2).bin
   │   ├── Marvel vs. Capcom 2 (USA) (Track 3).bin
   │   └── README.md
   ├── build/                ← yours: the patched game, made by the build
   ├── patches/              the patches, which the patcher reads from here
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

   On Windows (PowerShell, in the patcher's folder):

   ```powershell
   Get-FileHash -Algorithm SHA1 rom\*.bin
   ```

   On macOS or Linux, run `shasum rom/*.bin`.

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
  deletes or blocks `mvc2.exe`, restore it from its quarantine or allow it.
- **macOS:** if it says *"mvc2" cannot be opened* or *Apple could not verify*,
  run this once in the patcher's folder, then try again:

  ```
  xattr -dr com.apple.quarantine .
  ```

  Or open **System Settings → Privacy & Security** and click **Open Anyway**.
- **Linux:** if it says *permission denied*, run `chmod +x mvc2`.

## Build the patched game

1. Go to **[threehermanos.com/mvc2-new-age-of-patches](https://threehermanos.com/mvc2-new-age-of-patches)**
   and tick the patches you want. Marvelous Mayhem has its own tab at the top.
   Then click **Generate command**, keep **Patcher program** selected, and click
   **Copy**.
2. Open a terminal in the patcher's folder (the one with `mvc2.exe` or `mvc2`
   in it):
   - **Windows:** open the folder in File Explorer, click the address bar, type
     `powershell` and press Enter.
   - **macOS:** in Finder, right-click the folder and choose
     **New Terminal at Folder** (or open Terminal, type `cd `, drag the folder
     into the window and press Enter).
   - **Linux:** right-click in the folder and choose **Open in Terminal**.
3. Paste the command and press Enter. Paste with Ctrl+V or a right-click on
   Windows, Cmd+V on a Mac, or Ctrl+Shift+V on Linux.

To skip choosing and just get every bug fix and balance patch (New Age of
Patches), which is what most people want, run:

```
./mvc2 build
```

The build takes from a few seconds to a minute. When it finishes you'll see:

```
build ready: ...\build\Marvel vs. Capcom 2 (USA).cue
```

The patched game is in the `build/` folder. Your original files in `rom/` are
never changed, and every build starts again from them, so you can come back and
rebuild with other choices whenever you like.

To type or change the command yourself, see the
[build command reference](command-line.md).

## Update to the newest patches

Download the newest release's zip, unzip it, and move your `rom/` folder into
the new patcher folder. Then build again.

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
| `The original disc is needed in ...` | The four disc files aren't in `rom/`, or aren't named exactly as in [Setup](#setup). The message lists which file is missing or the wrong size. |
| `wrong size: ...` | That isn't the Redump dump of the USA version. Check your files against the table in [Setup](#setup). |
| `original bytes do not match at offset ...` | Your disc is a different version or is modified. Start from a clean Redump dump. |
| `unknown feature(s): ...` or another message about features | See [Errors](command-line.md#errors) in the build command reference. |
| `./mvc2` is not recognized, or *no such file or directory* | The terminal isn't in the patcher's folder. Open it there as in [Build the patched game](#build-the-patched-game). In the old Command Prompt (cmd), type `mvc2` without `./`. |
| `mvc2.exe` vanished, or a warning about it | See [Security warnings on the first run](#security-warnings-on-the-first-run). |
| The game in the emulator is unchanged | Make sure you opened the `.cue` inside `build/`, not your original in `rom/`. |
