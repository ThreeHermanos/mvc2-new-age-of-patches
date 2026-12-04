# MvC2: New Age of Patches

A patch set for **Marvel vs. Capcom 2 (USA)** on the Sega Dreamcast. It fixes
long-standing bugs and rough edges in the game. A second, optional set called
**Marvelous Mayhem** adds new mechanics such as Magic ROM air dashes, flight for
every character, custom stamina and more.

You choose which patches you want. The tool applies them to **your own copy** of
the game and writes a new disc image you can play in an emulator.

**[Pick your patches at threehermanos.com/mvc2-new-age-of-patches](https://threehermanos.com/mvc2-new-age-of-patches)**.
The page explains what every patch does and why. Tick the ones you want and it
gives you the command to build them.

> **No game data or emulator is included.** This repository has only the patch
> files and the tools that apply them. You supply two things yourself: your own
> dump of the game disc, which goes in the `rom/` folder, and an emulator, which
> lives wherever you install it.

## What you need

1. **Your own dump of Marvel vs. Capcom 2 (USA)**, in the Redump format: one
   `.cue` file and three `.bin` tracks. Other formats such as `.gdi`, `.cdi` or
   `.chd`, and other regions, won't work.
2. **Python 3.8 or newer**. Get it from [python.org](https://www.python.org/downloads/).
   On Windows, tick *Add python.exe to PATH* in the installer. No extra Python
   packages are needed.
3. **A Dreamcast emulator.** The patches are tested in
   [Flycast](https://github.com/flyinghead/flycast).
4. About **1.2 GB of free disk space** for the patched copy.

## Setup

1. Download this repository: use **Code → Download ZIP** on GitHub and unzip it,
   or `git clone` it.
2. Copy your disc files into the **`rom/`** folder. Name them exactly like this:

   ```
   Marvel vs. Capcom 2 (USA).cue
   Marvel vs. Capcom 2 (USA) (Track 1).bin
   Marvel vs. Capcom 2 (USA) (Track 2).bin
   Marvel vs. Capcom 2 (USA) (Track 3).bin
   ```

   The repository folder then looks like this (its own name depends on how you
   downloaded it). Everything marked *yours* comes from you or is made on your
   computer, and git never picks it up:

   ```
   (repository folder)/
   ├── rom/                  ← yours: your disc dump goes here
   │   ├── Marvel vs. Capcom 2 (USA).cue
   │   ├── Marvel vs. Capcom 2 (USA) (Track 1).bin
   │   ├── Marvel vs. Capcom 2 (USA) (Track 2).bin
   │   ├── Marvel vs. Capcom 2 (USA) (Track 3).bin
   │   └── README.md
   ├── build/                ← yours: the patched game, made by the build
   ├── docs/                 the build command reference
   ├── patches/              the patches
   ├── tools/                the tools that apply them
   ├── patch_notes.html      the patch notes page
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
   and tick the patches you want. Marvelous Mayhem has its own tab at the top.
   Then click **Generate command** and **Copy**.
2. Open a terminal in the repository folder. On Windows, open the folder in File
   Explorer, click the address bar, type `powershell` and press Enter.
3. Paste the command and press Enter.

To skip choosing and just get every bug fix and balance patch (New Age of
Patches), which is what most people want, run:

```
python tools/mvc2.py build
```

The build takes from a few seconds to a minute. When it finishes you'll see:

```
build ready: ...\build\Marvel vs. Capcom 2 (USA).cue
```

The patched game is in the `build/` folder. Your original files in `rom/` are
never changed, and every build starts again from them, so you can come back and
rebuild with other choices whenever you like.

> On macOS and Linux, use `python3` in place of `python` if `python` isn't found.

To type or change the command yourself, see the
[build command reference](docs/command-line.md).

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
| `unknown feature(s): ...` or another message about features | See [Errors](docs/command-line.md#errors) in the build command reference. |
| `python` is not recognized | Python isn't installed or isn't on PATH. Reinstall it and tick *Add python.exe to PATH*, or try `py tools/mvc2.py build`. |
| The game in the emulator is unchanged | Make sure you opened the `.cue` inside `build/`, not your original in `rom/`. |

## For developers

- [`docs/command-line.md`](docs/command-line.md) covers every build command and
  option.
- [`patches/README.md`](patches/README.md) explains the patch file format and
  how features are defined in `patches/features.txt`.
- [`tools/README.md`](tools/README.md) lists every tool: the builder, the
  generators for Magic ROM and flight, and the research tools used to study the
  game in a running Flycast.
- `python tools/mvc2.py check` confirms that every patch applies on its own and
  that no two patches touch the same bytes. Run it after changing any patch.
- The patch notes are edited in `patch_notes.xlsx`. Running
  `python tools/patch_notes.py` rebuilds `patch_notes.html` from it, which
  needs `pip install openpyxl`. That file is the page published on the website;
  saved to your computer, it also works offline in any browser.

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
