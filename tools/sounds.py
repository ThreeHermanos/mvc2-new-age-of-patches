"""Play the game's sounds as its sound driver asks for them: common sound effects, each character's
voices, the sounds animation frames ask for, mixed on a timeline and written as WAV or put under a
video. See docs/sound-rendering.md.

  python tools/sounds.py se 42 -o pickup.wav             common sound 42 (pl_se_req, com_se_req)
  python tools/sounds.py voice mega 33 -o eddie.wav      voice 33 of Mega Man (pl_voice_req)
  python tools/sounds.py --list se                       every request of a bank, what it plays
  python tools/sounds.py --list voice mega
  python tools/sounds.py --anim mega 10/2                the sounds an animation's frames ask for

As a library:

  import sounds as A
  s = A.se(42)                      # a Sound: s.samples (float32, -1..1, s.rate a second)
  s = A.voice('mega', 33)
  mix = A.Mix(5.0)                  # seconds
  mix.add(1.2, s, db=-6, pan=A.screen_pan(x))      # pan -1 (left) .. 1 (right)
  mix.save('sfx.wav')
  A.mux('picture.mp4', 'sfx.wav', 'out.mp4')        # or Stage.save('x.mp4', audio=mix)

The sounds are the game's: they come from your own disc (game/ or rom/, tools/game_files.py). Keep
what this writes out of the repo.
"""
import argparse
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_files  # noqa: E402

COMMON = 0x3C           # the common bank's number (sound.c BANK_COMMON): SE_COMN.BIN
RATE = 48000            # what Sound and Mix hold


# ---- the bank file (DTPK) ------------------------------------------------------------------

class Bank:
    """A DTPK sound bank: SE_COMN.BIN (common sounds, bank 0x3C), PLxx_VOI.BIN (character xx's
    voices, bank xx), SE_STAF.BIN (0x3F), SE_SYUK.BIN (0x3E).

    The header's words at 0x2C, 0x30 and 0x3C give its request groups, playback records and
    samples. A sound request (sound.c sound_req) names a bank and a request number; the bank's
    group of kind 0xA9 for that bank number lists, per request, a track: C0, then events
    DF nn vv (play playback record nn at volume vv of 0x7F), each ended by 8h (the last; h adds
    0x80 x h to nn) or by 00 and a delay in milliseconds (7 bits a byte, the high bit set on all
    but the last) before the next event; FF ends it. C0 A0 00 80 FF plays nothing."""

    def __init__(self, name):
        self.name = name
        self.b = game_files.read(name)
        if self.b[:4] != b'DTPK':
            raise ValueError(f'{name} is not a DTPK sound bank')
        self.seq_at, self.play_at = struct.unpack_from('<II', self.b, 0x2C)
        self.samp_at, = struct.unpack_from('<I', self.b, 0x3C)
        n = struct.unpack_from('<I', self.b, self.seq_at)[0] + 1
        self.groups = {}                       # (kind, bank) -> the group's file offset
        for i in range(n):
            d = struct.unpack_from('<I', self.b, self.seq_at + 4 + 4 * i)[0]
            self.groups[(d >> 24, (d >> 16) & 0xFF)] = self.seq_at + (d & 0xFFFF)
        self.records = (struct.unpack_from('<H', self.b, self.play_at + 0x10)[0] + 1)
        self.n_samples = struct.unpack_from('<I', self.b, self.samp_at)[0] + 1
        self._pcm = {}

    def banks(self):
        return sorted(bank for kind, bank in self.groups if kind == 0xA9)

    def count(self, bank):
        g = self.groups[(0xA9, bank)]
        return struct.unpack_from('<I', self.b, g)[0] + 1

    def track(self, bank, n):
        """Request n's track bytes, C0 to FF."""
        g = self.groups[(0xA9, bank)]
        c = struct.unpack_from('<I', self.b, g)[0] + 1
        if not 0 <= n < c:
            raise IndexError(f'{self.name}: bank 0x{bank:02X} has requests 0 to {c - 1}')
        s = self.seq_at + struct.unpack_from('<I', self.b, g + 4 + 4 * n)[0]
        return self.b[s:s + 2 + _track_len(self.b, s + 1)]

    def events(self, bank, n):
        """[(ms from the request, playback record, volume 0..1)] of request n; [] if it plays nothing."""
        t = self.track(bank, n)
        out, ms, k = [], 0, 1
        while k < len(t) and t[k] != 0xFF:
            op = t[k]
            if op == 0xA0:                       # a system event: nothing to hear
                k += 3
                continue
            if op not in (0xDC, 0xDD, 0xDE, 0xDF):
                raise ValueError(f'{self.name} 0x{bank:02X}/{n}: unknown track byte {op:02X} in {t.hex(" ")}')
            rec, vol, end = t[k + 1], t[k + 2], t[k + 3]
            k += 4
            if end & 0x80:
                out.append((ms, rec + 0x80 * (end & 0x0F), vol / 0x7F))
                continue
            out.append((ms, rec, vol / 0x7F))
            d = 0
            while t[k] & 0x80:
                d = (d << 7) | (t[k] & 0x7F)
                k += 1
            ms += (d << 7) | t[k]
            k += 1
        return out

    def record(self, k):
        """Playback record k: its sample, rate (Hz) and pan byte."""
        o = self.play_at + 0x50 + 0x40 * k
        r = self.b[o:o + 0x40]
        semis, detune = struct.unpack('bb', r[10:12])
        return dict(sample=r[2], rate=44100 * 2 ** ((semis + detune / 64) / 12), pan=r[6], raw=r)

    def sample(self, k):
        """Sample k: where it is, its format, loop and size in bytes."""
        word, lsa, lea, ch, size = struct.unpack_from('<IHHII', self.b, self.samp_at + 4 + 16 * k)
        fmt = 'adpcm' if word & 0x01000000 else 'pcm8' if word & 0x00800000 else 'pcm16'
        return dict(at=word & 0x7FFFFF, fmt=fmt, loop=(lsa, lea), stereo=bool(ch & 0x80), size=size)

    def pcm(self, k):
        """Sample k as float32 -1..1 at its own rate (mono)."""
        if k not in self._pcm:
            s = self.sample(k)
            data = self.b[s['at']:s['at'] + s['size']]
            if s['fmt'] == 'adpcm':
                x = adpcm(data).astype(np.float32) / 32768
                x -= x.mean()                  # the decoder starts from 0, which leaves an offset
            elif s['fmt'] == 'pcm8':
                x = np.frombuffer(data, np.int8).astype(np.float32) / 128
            else:
                x = np.frombuffer(data[:len(data) // 2 * 2], '<i2').astype(np.float32) / 32768
            self._pcm[k] = x
        return self._pcm[k]


def _track_len(b, s):
    """Bytes from s to the track's FF."""
    k = s
    while b[k] != 0xFF:
        op = b[k]
        if op == 0xA0:
            k += 3
        elif op in (0xDC, 0xDD, 0xDE, 0xDF):
            end = b[k + 3]
            k += 4
            if not end & 0x80:
                while b[k] & 0x80:
                    k += 1
                k += 1
        else:
            k += 1
    return k - s


def adpcm(data):
    """Yamaha AICA 4-bit ADPCM, low nibble first, to int16."""
    scale = (0xE6, 0xE6, 0xE6, 0xE6, 0x133, 0x199, 0x200, 0x266)
    q, x = 0x7F, 0
    out = np.empty(len(data) * 2, np.int16)
    j = 0
    for byte in data:
        for n in (byte & 15, byte >> 4):
            d = ((n & 7) * 2 + 1) * q >> 3
            x = max(-32768, min(32767, x - d if n & 8 else x + d))
            q = max(0x7F, min(0x6000, (q * scale[n & 7]) >> 8))
            out[j] = x
            j += 1
    return out


_banks = {}


def bank(name):
    if name not in _banks:
        _banks[name] = Bank(name)
    return _banks[name]


# ---- sounds --------------------------------------------------------------------------------

class Sound:
    """A sound at RATE a second: samples float32 -1..1, mono."""

    def __init__(self, samples, name=''):
        self.samples = np.asarray(samples, np.float32)
        self.rate = RATE
        self.name = name

    def __len__(self):
        return len(self.samples)

    @property
    def seconds(self):
        return len(self.samples) / RATE

    def save(self, path):
        write_wav(path, self.samples[:, None])


def resample(x, hz, to=RATE):
    t = np.arange(int(len(x) * to / hz)) * (hz / to)
    return np.interp(t, np.arange(len(x)), x).astype(np.float32)


def request(name, bank_no, n):
    """Request n of bank bank_no in the bank file `name`, as a Sound: its events mixed at their
    volumes and delays."""
    B = bank(name)
    ev = B.events(bank_no, n)
    parts = []
    for ms, rec, vol in ev:
        r = B.record(rec)
        parts.append((int(ms * RATE / 1000), resample(B.pcm(r['sample']), r['rate']) * vol))
    size = max([a + len(p) for a, p in parts] + [0])
    out = np.zeros(size, np.float32)
    for a, p in parts:
        out[a:a + len(p)] += p
    return Sound(out, f'{name} 0x{bank_no:02X}/{n}')


def se(n):
    """Common sound n, as pl_se_req(w, n) and com_se_req(n) ask for it."""
    return request('SE_COMN.BIN', COMMON, n)


def voice(who, n):
    """Voice n of a character (an id or a name), as pl_voice_req(w, n) asks for it. The game's
    other voice type (Sys->voice_type, voice_tbl) is not applied."""
    cid = _char_id(who)
    return request(f'PL{cid:02X}_VOI.BIN', cid, n)


def cg_sound(who, cg_se):
    """The sound an animation frame's cg_se byte asks for (sound.c cg_se_req): 1 to 63 a voice of
    the character, 0x80 to 0xD0 common sound cg_se - 0x80; None for none."""
    if not cg_se or (cg_se < 0x80 and cg_se > 63) or (cg_se >= 0x80 and cg_se - 0x80 > 80):
        return None
    return voice(who, cg_se) if cg_se < 0x80 else se(cg_se - 0x80)


def anim_sounds(who, g, i):
    """[(game frame, cg_se, Sound)] the frames of animation G/I ask for in its first pass
    (sprites.Anim), as pl_char_set and pl_char_move request them when a frame starts."""
    import sprites
    A = sprites.Anim(who, g, i)
    out, t = [], 0
    for f in A.frames + A.loop:
        if f[0] and f[5]:
            s = cg_sound(A.C.id, f[5])
            if s is not None:
                out.append((t, f[5], s))
        t += f[0]
    return out


def _char_id(who):
    if isinstance(who, int):
        return who
    import sprites
    return sprites.char_id(who)


def screen_pan(x, width=640):
    """The game's pan for something at x of a screen `width` wide (sound.c: (x - 320) / 5,
    -64 to 63), as -1..1."""
    return max(-64, min(63, (x * 640 / width - 320) / 5)) / 64


# ---- mixing --------------------------------------------------------------------------------

class Mix:
    """A stereo timeline `seconds` long at RATE a second."""

    def __init__(self, seconds):
        self.samples = np.zeros((int(round(seconds * RATE)), 2), np.float32)

    def add(self, t, sound, db=0.0, gain=1.0, pan=0.0):
        """Sound (or float samples at RATE) from t seconds, db louder (or quieter), panned -1..1
        with equal power; what runs past the end is cut."""
        x = sound.samples if isinstance(sound, Sound) else np.asarray(sound, np.float32)
        a = int(round(t * RATE))
        if a >= len(self.samples):
            return self
        x = x[:len(self.samples) - max(a, 0)] * (gain * 10 ** (db / 20))
        if a < 0:
            x, a = x[-a:], 0
        th = (max(-1.0, min(1.0, pan)) + 1) * np.pi / 4
        self.samples[a:a + len(x), 0] += x * np.cos(th) * np.sqrt(2)
        self.samples[a:a + len(x), 1] += x * np.sin(th) * np.sqrt(2)
        return self

    def at_frame(self, t, sound, fps=60, **kw):
        """add() at game frame t (60 a second)."""
        return self.add(t / fps, sound, **kw)

    def peak(self):
        return float(np.abs(self.samples).max()) if len(self.samples) else 0.0

    def save(self, path):
        write_wav(path, self.samples)
        return path


def write_wav(path, x):
    """float -1..1, (n, channels), as 16-bit WAV at RATE."""
    x = np.atleast_2d(np.asarray(x, np.float32).T).T
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


def mux(video, audio, out, aac='192k'):
    """The video's picture with a WAV (or a Mix) under it, cut to the picture's length."""
    if isinstance(audio, Mix):
        tmp = Path(out).with_suffix('.audio.wav')
        audio.save(tmp)
        audio = tmp
    ff = shutil.which('ffmpeg')
    if not ff:
        raise SystemExit('ffmpeg is needed')
    subprocess.run([ff, '-v', 'error', '-y', '-i', str(video), '-i', str(audio), '-map', '0:v', '-map', '1:a',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', aac, '-shortest', '-movflags', '+faststart', str(out)],
                   check=True)
    return out


# ---- command line --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('kind', nargs='?', choices=('se', 'voice'))
    ap.add_argument('args', nargs='*', help='se N, or voice CHARACTER N')
    ap.add_argument('-o', '--out', help='the WAV to write')
    ap.add_argument('--list', action='store_true', help="every request of the common bank (se) or a character's voices")
    ap.add_argument('--anim', nargs=2, metavar=('CHARACTER', 'G/I'), help="the sounds an animation's frames ask for")
    a = ap.parse_args()
    if a.anim:
        g, i = map(int, a.anim[1].split('/'))
        for t, c, s in anim_sounds(a.anim[0], g, i):
            print(f'frame {t:4d}: cg_se 0x{c:02X} -> {s.name} ({s.seconds:.2f} s)')
        return
    if a.list:
        if a.kind == 'voice':
            cid = _char_id(a.args[0])
            name, bank_no = f'PL{cid:02X}_VOI.BIN', cid
        else:
            name, bank_no = 'SE_COMN.BIN', COMMON
        B = bank(name)
        for n in range(B.count(bank_no)):
            ev = B.events(bank_no, n)
            what = ', '.join(f'{ms} ms: record {r} sample {B.record(r)["sample"]} at {B.record(r)["rate"]:.0f} Hz, '
                             f'volume {v:.2f}' for ms, r, v in ev) or 'nothing'
            print(f'{n:3d}: {what}')
        return
    if a.kind == 'se':
        s = se(int(a.args[0], 0))
    elif a.kind == 'voice':
        s = voice(a.args[0], int(a.args[1], 0))
    else:
        ap.error('se N or voice CHARACTER N (or --list, --anim)')
    print(f'{s.name}: {s.seconds:.3f} s, peak {np.abs(s.samples).max():.2f}')
    if a.out:
        s.save(a.out)
        print('wrote', a.out)


if __name__ == '__main__':
    main()
