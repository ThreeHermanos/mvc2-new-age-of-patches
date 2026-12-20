"""Armor type: the generator behind the Marvelous Mayhem feature `armor_type`.

  python tools/mvc2.py build armor.zangief armor_type.zangief=heavy armor.colossus armor_type.colossus=hyper

Picks the type of armour a character gets from armor.<character> (tools/armor.py):
  armor_type.<character>=super   Super Armor (the default): Juggernaut's, Hulk's
                                 and Sentinel's. On the ground, hits don't stagger
                                 the character until they add up to the limit
  armor_type.<character>=hyper   Hyper Armor: Colossus's during his Super Armor.
                                 No hit staggers the character, anywhere; they
                                 can still block
  armor_type.<character>=heavy   Heavy Armor: Mecha Zangief's. Hyper Armor, and
                                 the character can't block
Each character's type is its byte in armor's piece armor.kind (0, 1, 2); a
character without armor.<character> has no armour, whatever its type. Needs
armor.core.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import NAMES, slug  # noqa: E402
from caves import Sym  # noqa: E402
import char_table  # noqa: E402
import armor  # noqa: E402

BY_SLUG = {slug(i): i for i in char_table.IDS}
LABELS = {'super': 'Super Armor', 'hyper': 'Hyper Armor', 'heavy': 'Heavy Armor'}


def edits(params):
    """{character: type} -> patch entries (file, address, old, new, where)."""
    out = []
    for k, text in params.items():
        i = BY_SLUG.get(k)
        if i is None:
            sys.exit(f'armor_type.{k}: unknown character (armor_type.<character>={"|".join(armor.KINDS)})')
        if text not in armor.KINDS:
            sys.exit(f'armor_type.{k}={text}: expected one of {", ".join(armor.KINDS)}')
        v = armor.KINDS[text]
        if v != armor.SUPER:
            out.append((armor.FILE, Sym('armor.kind', i), b'\0', bytes([v]),
                        f'armor_type.{k}={text} ({NAMES[i]}: {LABELS[text]})'))
    return out


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    return {slug(i): 'heavy' for i in char_table.IDS}


def row_char_setting():
    """Armor's per-character Type menu on patch_notes.html (tools/patch_notes.py)."""
    return {'feature': 'armor_type', 'suffix': '', 'name': 'Type', 'default': 'super',
            'options': [[LABELS[k], k] for k in ('super', 'hyper', 'heavy')]}
