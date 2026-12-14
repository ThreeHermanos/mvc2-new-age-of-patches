# Your disc goes here

This folder is for **your own dump** of Marvel vs. Capcom 2 (USA), when you build
from a terminal (`./mvc2-nap build` or `python tools/mvc2.py build`). The patcher
window doesn't use it: it asks for your `.cue` wherever it is. Nothing in this
folder except this README is part of the project, and git ignores everything else
in it.

Put the Redump-format files here, named exactly like this:

```
rom/
├── Marvel vs. Capcom 2 (USA).cue
├── Marvel vs. Capcom 2 (USA) (Track 1).bin
├── Marvel vs. Capcom 2 (USA) (Track 2).bin
└── Marvel vs. Capcom 2 (USA) (Track 3).bin
```

The tools only read these files; the patched game is written to `build/`. See the
[install guide](../docs/install-program.md#setup) to check that your dump is the right one
(or the [Python guide](../docs/install-python.md#setup)).
