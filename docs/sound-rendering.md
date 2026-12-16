# Playing the game's sounds

`tools/sounds.py` plays the game's sound effects and voices as its sound driver asks for them,
mixes them on a timeline and writes WAV files or puts them under a video. It goes with
`tools/sprites.py` (see `docs/sprite-rendering.md`): a `Stage` saves with a `Mix` under it.

The sounds come from your own disc, through `tools/game_files.py` (`game/`, or the disc in
`rom/`). What it writes is the game's audio: keep it out of the repo.

## Quick start

```
python tools/sounds.py se 42 -o pickup.wav             common sound 42
python tools/sounds.py voice mega 33 -o eddie.wav      Mega Man's voice 33
python tools/sounds.py --list se                       every common request and what it plays
python tools/sounds.py --list voice mega               every voice request of a character
python tools/sounds.py --anim mega 10/2                the sounds an animation's frames ask for
```

| Option | Meaning |
|---|---|
| `se N` | common sound N, as `pl_se_req( w, N )` and `com_se_req( N )` ask for it |
| `voice CHARACTER N` | a character's voice N (an id or a name), as `pl_voice_req( w, N )` asks for it |
| `-o FILE` | the WAV to write (48 kHz, 16-bit, mono) |
| `--list se`, `--list voice CHARACTER` | each request: its events, records, samples, rates and volumes, or nothing |
| `--anim CHARACTER G/I` | the frames of an animation that ask for a sound (`cg_se`), and the sound |

## As a library

```python
import sounds as A

s = A.se(42)                     # a Sound: s.samples float32 -1..1 at A.RATE (48000) a second
s = A.voice('mega', 33)          # s.seconds, s.name, s.save('v.wav')
A.cg_sound('mega', 0x83)         # what a frame's cg_se byte plays (common sound 3), or None
A.anim_sounds('mega', 10, 2)     # [(game frame, cg_se, Sound)] in the animation's first pass

mix = A.Mix(6.0)                                  # seconds of stereo
mix.add(2.15, s, db=-9, pan=A.screen_pan(x))      # from 2.15 s, 9 dB down, panned -1..1
mix.at_frame(129, s)                              # at a game frame (60 a second)
mix.save('sfx.wav'); mix.peak()
A.mux('picture.mp4', mix, 'out.mp4')              # the picture with the mix under it

st.save('scene.mp4', audio=mix)                   # a sprites.Stage, its sounds from its frame t0
```

- `request(file, bank, n)` plays any request of any bank file (`SE_STAF.BIN` bank 0x3F,
  `SE_SYUK.BIN` bank 0x3E, the common bank's second group 0x3D).
- `bank(file)` gives the `Bank`: `banks()`, `count(bank)`, `track(bank, n)` (its bytes),
  `events(bank, n)` (`[(ms, record, volume)]`), `record(k)` (sample, rate in Hz, pan byte),
  `sample(k)` (offset, format, loop, size) and `pcm(k)` (the sample at its own rate).
- `screen_pan(x, width=640)` is the game's pan for something at x on a screen `width` wide:
  (x − 320) / 5 of 64.
- `Mix.add` pans with equal power and cuts what runs past the end.

## How it works

A request names a bank and a number. The bank file's request group for that bank lists a track
per request: events that each play a playback record at a volume, chained by delays in
milliseconds. A playback record names a sample and the rate to play it at; a sample is 4-bit
Yamaha ADPCM, or 8- or 16-bit PCM. `docs/memory-layout.md` (Sound banks) has the layout, which
follows DTPKDump (github.com/Preppy/DTPKDump).

`request()` decodes each event's sample, resamples it to 48 kHz at its record's rate, scales it
by the event's volume and adds it at its delay. ADPCM decoding starts from 0, as the sound chip
does; the sample's mean is taken off.

## What isn't played

- The records' envelopes, filters, LFOs and effects sends: a sample plays at its own level from
  start to end.
- Loops: a sample plays once.
- The other voice type (`Sys->voice_type`, `voice_tbl`), which swaps some characters' voice
  numbers.
- Songs (`song_req`): only sound requests (kind 0xA9).

## How it is checked

- **Delays against lengths**: in chained requests, each delay equals the length of the sample
  before it (Sentinel's voice 0: record 0 lasts 0.408 s, then 406 ms; request 50 of bank 0x3D
  in `SE_COMN.BIN`: 3.98 s, then 3980 ms), which fixes the delay's unit and the rates.
- **Rates against DTPKDump's table**: 0xE800 is 11025 Hz and 0xED1D about 15000 Hz there.
- **Every request of every bank parses**: `--list` runs through `SE_COMN.BIN` and each
  `PLxx_VOI.BIN` without an unknown track byte (2831 requests, every record and sample in range).
