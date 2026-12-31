# The web pages

One React app (TypeScript, [Vite](https://vite.dev/)) with several pages, each
compiled into **one self-contained file**, so it still works when saved and
opened offline:

| Page | Built to | Code |
|---|---|---|
| The patch notes (for players; on the website) | `../patch_notes.html` | `src/` |
| Mod Builder (sets of patches saved by name) | `../mod_builder.html` | `src/builder/` |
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
npm run build          # type-checks, then writes ../patch_notes.html and ../mod_builder.html
npm run build:tools    # type-checks, then writes ../docs/moves.html and ../docs/memory_map.html
npm run build:all      # all three
npm run dev            # a live preview while editing: http://localhost:5173/ (the patch notes),
                       #   /mod_builder.html, /moves.html and /memory_map.html
```

Commit the rebuilt `patch_notes.html` and `mod_builder.html` with the change. A build writes only its
own page and touches nothing else (`vite.config.ts` picks the page by `--mode`).

## Tests

`python tests/web/test_mod_builder.py` (from the top folder) checks Mod Builder's rules in a few
seconds, with no browser and no disc build: every patch with every value of its settings is saved and
loaded back, what doesn't fit is named, and the build reads every command the page writes.

## Publishing the tools as a website

`python tools/build_site.py` (from the top folder) builds all three pages and
copies the move viewer's data beside them into `site/`, a folder any static
file host can serve (git ignores it). There the patch notes link to the tools.
`docs/hosting.md` says how to put it on Amazon S3, and what to think about first:
the sprites are the game's art.

## The move viewer's data

The move viewer draws from data made on your computer from your own disc, so it
is never built into the page: it loads beside the page at run time, from `docs/`.

| File | Made by |
|---|---|
| `sprites/index.js`, `sprites/PLxx.js` | `tools/sprite_dump.py`: sprites, palettes, animations, boxes, hit records. The game's art: git ignores `docs/sprites/` |
| `sprites/select.js` | `tools/select_screen.py`: the character select's portraits, globe and backdrop, for Mod Builder. The game's art too |
| `move_names.js` | Special move and hit record names, from the NAOMI decompilation |
| `move_sequences.js`, `move_sequences_hand.js` | `tools/move_sequences.py` (the animations moves chain, and what each normal's button plays with each stick direction), and hand-read corrections |
| `anim_audit.js` | `tools/anim_audit.py`: what can play each animation |
| `move_list.js` | `tools/move_list.py`: each character's arcade move list (names and inputs from the code's command tables, checked against a public move list) and the animations each move plays |
| `move_effects.js` | `tools/move_effects.py`: the effects each move spawns (projectiles, beams, sparks): their animations, when, where, which way they move, their palette line and layer, and a frame-by-frame timeline from the game's code; and the effects kept with a character all round (Magneto's cape, Ryu's fists) |
| `anim_groups.js` | `tools/anim_groups.py`: every animation sorted the way a player thinks of the character (standing, jumping, specials, getting hit, projectiles ...), named from the code that plays it: the Animation list. With it, the animations read by hand from the code (`tools/anim_verdicts.json`), each saying where and how the game plays it and linked to its move, and the animations nothing plays: the Raw tab, with the duplicates (the same pictures as another animation) hidden unless ticked and listed under the animation they copy, and drawn in the palette lines the game's code gives their pictures where they are played (`lines`) |
| `palette_names.js` | What each palette is for: the six colours of eight lines, the status sets and the effect lines (from the decompilation, names from PalMod) |

`npm run dev` serves those files from `docs/` too, so the preview finds them.
Without `sprites/index.js` the page says how to make it.

## What is where

| File | What it is |
|---|---|
| `src/data/notes.json` | The patch notes' data, written by `tools/patch_notes.py`: never edit it by hand |
| `src/data/assists.json` | The name of each character's three assist moves, written by `tools/assist_names.py` from `docs/move_list.js` |
| `src/data/select.json` | The arcade's select board, written by `tools/select_screen.py` from the disc: never edit it by hand |
| `src/data.ts` | The data's types, and what the page works out from it (cards, build order, every character) |
| `src/model.ts` | The selection (what the build command builds) and its rules: conflicts, character lists, the command, saved selections |
| `src/App.tsx` | The patch notes: the bar with Generate command and the gear menu, the search box and Selected only, the cards |
| `src/release.ts` | The patch set's release this app belongs to: change it with every release, saved mods carry it |
| `src/components/Cards.tsx` | A list of features as cards, with the group card last, and which are expanded: the patch notes, a mod and Mod Builder's panel show it |
| `src/components/CharSelect.tsx` | The arcade's character select, Mod Builder's character picker: `src/data/select.json` says where each portrait stands. Its art is `docs/sprites/select.js`, and without that file it shows names |
| `src/components/CommandPanel.tsx` | Generate command: the button, the command panel and the Custom Combo tip, for the patch notes and Mod Builder |
| `src/components/Card.tsx` | One feature's card. In Mod Builder (`mod` in `ctx.ts`) it has a + Add button in the panel and a Remove link in a mod |
| `src/components/Roster.tsx` | A feature's character list, with each character's style and settings menus |
| `src/components/RowParts.tsx` | Custom stamina's editor, and a row's versions, number setting and options |
| `src/components/Dialogs.tsx` | The Details dialog, the Basics dialog (sheet 'Basics' of `patch_notes.xlsx`) and the character picker |
| `src/text.tsx` | The notes' text (lines with `|` become small tables; "(see Basics)" opens the Basics dialog) |
| `src/styles.css` | The patch notes' styles |
| `src/site.tsx`, `src/site.css` | The three pages and the links between them |
| `src/builder/App.tsx` | Mod Builder: the dashboard, the open mod, saving, files and unsaved changes |
| `src/builder/PatchPanel.tsx` | Its patch panel on the left: New Age of Patches, Marvelous Mayhem, Utility and Search |
| `src/components/Teams.tsx` | Mod Builder's teams of three: the saved ones, dragging them, the editor of a team and the Quick launch bar |
| `src/builder/CreateDialog.tsx` | Create, duplicate and rename a mod, and the templates a new one can start from |
| `src/builder/mod.ts` | The mod format (`mvc2-mod`, version 1): writing it, and reading it with every patch and setting checked |
| `src/builder/library.ts` | The mods in this browser (`mvc2nap.mod.<id>` in local storage) and the one-mod-a-name rule |
| `src/moves/model.ts` | The move viewer's data loading and everything it works out: frame data, the animation audit, sequences, hit records |
| `src/moves/App.tsx` | The move viewer: the left panel's three views (Move list, Animation list, Raw: every animation by the data's own numbering), playback, timeline, stats, effects, frames |
| `src/moves/MoveList.tsx` | The Move list view: the arcade move list |
| `src/moves/Normals.tsx` | The normals grid both views show |
| `src/moves/Colours.tsx` | The colours panel: the colour's eight palette lines, which the animation uses, status and effect lines, and the colour editor |
| `src/moves/showcase.ts` | Showcases: custom moves made of a real move and extra effects from the character's own data (Ryu's electric Hadoukens) |
| `src/moves/Info.tsx` | The ⓘ buttons that hold longer explanations, and the side panel's tabs |
| `src/credits.tsx` | Every outside source, credited once: the move viewer's About tab and the memory map's Sources show it |
| `src/sources/own.ts` | The Sources page's lists of how the project checks its own work, by topic: one tool, test or finding an item |
| `src/moves/Stage.tsx` | The canvas the animation is drawn on: each sprite piece in its own palette line (a sprite's first piece nearest), sized, turned or mirrored by its frame's zoom record, the move's effects behind or in front |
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
