# The web pages

One React app (TypeScript, [Vite](https://vite.dev/)) with three pages, each
compiled into **one self-contained file**, so it still works when saved and
opened offline:

| Page | Built to | Code |
|---|---|---|
| The patch notes (for players; on the website) | `../patch_notes.html` | `src/` |
| The move viewer (developer tool) | `../docs/moves.html` | `src/moves/` |
| The memory map (developer tool) | `../docs/memory_map.html` | `src/memory/` |

They share `src/site.tsx` (the links between the pages) and `src/site.css`. The
tool pages show a strip of links to all three at the top; the patch notes link to
the tools in their footer only when opened from this computer (a file or a local
server), since the website doesn't have them. Only the patch notes' web fonts load
from outside.

## Building

Needs [Node.js](https://nodejs.org/) (20 or later).

```
python tools/patch_notes.py        # from the top folder: data from patch_notes.xlsx, then the patch notes build
```

or, after changing only the code here:

```
cd web
npm ci                 # once: installs React, Vite and TypeScript into web/node_modules
npm run build          # type-checks, then writes ../patch_notes.html
npm run build:tools    # type-checks, then writes ../docs/moves.html and ../docs/memory_map.html
npm run build:all      # all three
npm run dev            # a live preview while editing: http://localhost:5173/ (the patch notes),
                       #   /moves.html and /memory_map.html
```

Commit the rebuilt `patch_notes.html` with the change. A build writes only its
own page and touches nothing else (`vite.config.ts` picks the page by `--mode`).

## The move viewer's data

The move viewer draws from data made on your computer from your own disc, so it
is never built into the page: it loads beside the page at run time, from `docs/`.

| File | Made by |
|---|---|
| `sprites/index.js`, `sprites/PLxx.js` | `tools/sprite_dump.py`: sprites, palettes, animations, boxes, hit records. The game's art: git ignores `docs/sprites/` |
| `move_names.js` | Special move and hit record names, from the NAOMI decompilation |
| `move_sequences.js`, `move_sequences_hand.js` | `tools/move_sequences.py` (the animations moves chain, and what each normal's button plays with each stick direction), and hand-read corrections |
| `anim_audit.js` | `tools/anim_audit.py`: what can play each animation |

`npm run dev` serves those files from `docs/` too, so the preview finds them.
Without `sprites/index.js` the page says how to make it.

## What is where

| File | What it is |
|---|---|
| `src/data/notes.json` | The patch notes' data, written by `tools/patch_notes.py`: never edit it by hand |
| `src/data.ts` | The data's types, and what the page works out from it (cards, build order, every character) |
| `src/model.ts` | The selection (what the build command builds) and its rules: conflicts, character lists, the command, saved selections |
| `src/App.tsx` | The patch notes: the bar with Generate command and the gear menu, the search box and Selected only, the cards |
| `src/components/Card.tsx` | One feature's card |
| `src/components/Roster.tsx` | A feature's character list, with each character's style and settings menus |
| `src/components/RowParts.tsx` | Custom stamina's editor, and a row's versions, number setting and options |
| `src/components/Dialogs.tsx` | The Details dialog and the character picker |
| `src/text.tsx` | The notes' text (lines with `|` become small tables) |
| `src/styles.css` | The patch notes' styles |
| `src/site.tsx`, `src/site.css` | The three pages and the links between them |
| `src/moves/model.ts` | The move viewer's data loading and everything it works out: frame data, the animation audit, sequences, hit records |
| `src/moves/App.tsx` | The move viewer: moves list, playback, timeline, stats, frames |
| `src/moves/Stage.tsx` | The canvas the animation is drawn on |
| `src/moves/CharPicker.tsx` | The character box (type to filter) |
| `src/memory/data.ts` | The memory map's data: struct fields, globals, tables, routines, actions, data file layout |
| `src/memory/items.ts` | Every known place in RAM as a range, and the lookups links use |
| `src/memory/App.tsx` | The memory map: tabs, tables, the struct byte grid, search, links and Back |
| `src/memory/RamBar.tsx` | The zoomable RAM bar (draws itself, like a canvas, as it redraws on every frame of a drag) |
| `src/memory/Linked.tsx` | Turns every address and `+0x` offset in the text into a link to its place in the map |

Every change to the patch notes' selection goes through `act` (in `ctx.ts`): it
hands a copy of the selection to a function that changes it with the helpers in
`model.ts` (`add`, `toggle`, `rSync`, `fromSel`), so the rules stay in one place.

Selections are kept in the browser's local storage under the same keys and in
the same form as the page before React (`mvc2nap.last`, `mvc2nap.preferred`), so
players' saved selections still load. The tool pages keep their place in the
address, as before (`moves.html#7/21/3`, `memory_map.html#char+1A1`), so old
links still work.
