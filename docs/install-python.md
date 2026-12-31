# Building with Python, in detail

This is for developers, for anyone who'd rather run the source code than a
downloaded program, and for **Mac players**: there's no Mac download for now,
so this is how to build on a Mac. You get the code with git (or as a zip) and
run the patcher as a Python script, `tools/mvc2.py`. It builds exactly the same
disc as the [patcher program](install-program.md), and it runs on any computer
with Python, including Macs and Linux on ARM.

The [README](../README.md#quick-start-with-python-for-developers) has the short
version.

## What you need

1. **Your own dump of Marvel vs. Capcom 2 (USA)**, in the Redump format: one
   `.cue` file and three `.bin` tracks. Other formats such as `.gdi`, `.cdi` or
   `.chd`, and other regions, won't work.
2. **Python 3.8 or newer.** The patcher uses only Python's standard library, so
   no extra packages are needed to build.
3. **A Dreamcast emulator.** The patches are tested in
   [Flycast](https://github.com/flyinghead/flycast).
4. About **1.2 GB of free disk space** for the patched copy.
5. Optional: **[git](https://git-scm.com/downloads)**, to get the code and
   update it later with one command.

## Setup

1. **Install Python** if you don't have it:
   - **Windows:** get it from [python.org](https://www.python.org/downloads/).
     In the installer, tick *Add python.exe to PATH*.
   - **macOS:** get it from [python.org](https://www.python.org/downloads/), or
     run `brew install python` if you use Homebrew.
   - **Linux:** it's usually installed already. If not, install your
     distribution's `python3` package.

   Check it in a terminal with `python --version` (on macOS and Linux,
   `python3 --version`). It should say 3.8 or newer.

2. **Get the code.** With git:

   ```
   git clone https://github.com/ThreeHermanos/mvc2-new-age-of-patches.git
   cd mvc2-new-age-of-patches
   ```

   Without git, use **Code → Download ZIP** on the GitHub page and unzip it.

3. **Add your game.** Copy your disc files into the repository's **`rom/`**
   folder, named exactly like this:

   ```
   Marvel vs. Capcom 2 (USA).cue
   Marvel vs. Capcom 2 (USA) (Track 1).bin
   Marvel vs. Capcom 2 (USA) (Track 2).bin
   Marvel vs. Capcom 2 (USA) (Track 3).bin
   ```

   If yours are named differently, rename them, and change the track names
   inside the `.cue` (a text file) to match. The patcher's window
   (`python tools/mvc2.py window`, below) doesn't need this step: it asks for
   your `.cue` wherever it is.

   The repository folder then looks like this. Everything marked *yours* comes
   from you or is made on your computer, and git never picks it up:

   ```
   mvc2-new-age-of-patches/
   ├── rom/                  ← yours: your disc dump goes here
   │   ├── Marvel vs. Capcom 2 (USA).cue
   │   ├── Marvel vs. Capcom 2 (USA) (Track 1).bin
   │   ├── Marvel vs. Capcom 2 (USA) (Track 2).bin
   │   ├── Marvel vs. Capcom 2 (USA) (Track 3).bin
   │   └── README.md
   ├── build/                ← yours: the patched game, made by the build
   ├── docs/                 these guides and the build command reference
   ├── patches/              the patches
   ├── tools/                the tools that apply them (mvc2.py is the patcher)
   ├── patch_notes.html      the patch notes page (built from web/)
   ├── web/                  the patch notes page's source (a React app)
   ├── LICENSE
   └── README.md
   ```

4. Optional: **check that your dump is the right one.** The SHA-1 checksums
   should be:

   | File | Size (bytes) | SHA-1 |
   |---|---|---|
   | Track 1 | 705,600 | `c0b0dda107324ed9027f4fb86c8ca58cd5dfb312` |
   | Track 2 | 1,589,952 | `a3705cb0ce53c7adf906c5af76887406984de6a9` |
   | Track 3 | 1,185,760,800 | `79d9e404f7d98572fee9fcca2a5f7c4bbeb07218` |

   On Windows (PowerShell, in the repository folder):

   ```powershell
   Get-FileHash -Algorithm SHA1 rom\*.bin
   ```

   On macOS or Linux, run `shasum rom/*.bin`.

   Each patch also checks the bytes it replaces before changing them. A different
   version of the game makes the build stop with an error; it never produces a
   broken disc.

## Build the patched game

1. Go to **[threehermanos.com/mvc2-new-age-of-patches](https://threehermanos.com/mvc2-new-age-of-patches)**
   and tick the patches you want. Marvelous Mayhem and Utility have their own tabs at the top.
   Then click **Generate command**, choose **Python**, and click **Copy**. The
   page remembers that choice.
2. Open a terminal in the repository folder and paste the command.

To skip choosing and just get every bug fix and balance patch (New Age of
Patches), run:

```
python tools/mvc2.py build
```

On macOS and Linux, use `python3` in place of `python` if `python` isn't found.
On Windows, `py` works too (`py tools/mvc2.py build`).

`python tools/mvc2.py window` opens the patcher's window instead: locate your
disc's `.cue`, paste the command there and press **PATCH!**. It needs
Python's tkinter, which the python.org installers include; on Linux, install
your distribution's `python3-tk` package if the window doesn't open.

The build takes from a few seconds to a minute. When it finishes you'll see:

```
build ready: ...\build\Marvel vs. Capcom 2 (USA).cue
```

The patched game is in the `build/` folder. Your original files in `rom/` are
never changed, and every build starts again from them, so you can rebuild with
other choices whenever you like. Every command and option is in the
[build command reference](command-line.md).

## Update to the newest patches

With git, run `git pull` in the repository folder, then build again. Without
git, download the zip again and move your `rom/` folder into the new copy.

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
| `python` is not recognized, or *command not found* | Python isn't installed or isn't on PATH. Reinstall it and tick *Add python.exe to PATH*, or try `py` (Windows) or `python3` (macOS, Linux) in its place. |
| `can't open file ... tools/mvc2.py` | The terminal isn't in the repository folder. Use `cd` to go there first. |
| `The original disc is needed in ...` | The four disc files aren't in `rom/`, or aren't named exactly as in [Setup](#setup). The message lists which file is missing or the wrong size. |
| `wrong size: ...` | That isn't the Redump dump of the USA version. Check your files against the table in [Setup](#setup). |
| `original bytes do not match at offset ...` | Your disc is a different version or is modified. Start from a clean Redump dump. |
| `unknown feature(s): ...` or another message about features | See [Errors](command-line.md#errors) in the build command reference. |
| The game in the emulator is unchanged | Make sure you opened the `.cue` inside `build/`, not your original in `rom/`. |

## Working on the patches

- [`patches/README.md`](../patches/README.md) explains the patch file format and
  how features are defined in `patches/features.txt`.
- [`tools/README.md`](../tools/README.md) lists every tool, including the
  generators and the research tools used to study the game in a running Flycast.
- `python tools/mvc2.py check` confirms that every patch applies on its own and
  that no two patches touch the same bytes. Run it after changing any patch.
- [`AGENTS.md`](../AGENTS.md) has the project's ground rules, for people and AI
  assistants alike.
