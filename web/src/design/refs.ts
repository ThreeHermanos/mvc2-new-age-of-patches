/* The design document's outside sources, numbered in this order. The code is the authority:
   where a source and the code disagree, the document says so and goes with the code. */
export interface Ref { name: string; by?: string; url: string; what: string; video?: boolean }

const SC_NOTE = ' Read through search-engine extracts: the wiki refuses automated reads, so check the page itself before relying on a detail.';

export const REFS = {
  decomp: { name: 'mvc2-naomi-dc and its HOW_THE_GAME_WORKS.md', by: 'gibletto', url: 'https://github.com/gibletto/mvc2-naomi-dc/blob/6315d0ef96d45d50d8f07c0b88af37c714e30d38/docs/HOW_THE_GAME_WORKS.md',
    what: 'The byte-matching decompilation this document reads the rules from; its tour of the frame loop, commands, hits and teams.' },
  anotak: { name: 'MvC2 Attack and Animation data', by: 'Anotak (code) and Preppy, crediting Insanius, Mountainmanjed, Magnetro and others', url: 'http://zachd.com/mvc2/data/anotak/',
    what: 'Every character\'s hit records and animation fields read from the game\'s files: damage, hit stop, guard flags, damage taken (Ryu 0x20, Magneto 0x22), and the per-animation ProximityBlock field.' },
  anotakMag: { name: 'Magneto\'s attack data (PL2C)', by: 'Anotak', url: 'http://zachd.com/mvc2/data/anotak/PL2C_DAT_atk.html',
    what: 'Magneto\'s records, used here to check the hit stop of his normals (10) and his throws.' },
  scSystem: { name: 'Marvel vs Capcom 2: System', by: 'SuperCombo wiki', url: 'https://wiki.supercombo.gg/w/Marvel_vs_Capcom_2/System',
    what: 'Push block (23 frames), throws on frame 1, crossover counter, snapback, assists, team hypers, red life, rolls and OTG.' + SC_NOTE },
  scGloss: { name: 'Marvel vs Capcom 2: Glossary', by: 'SuperCombo wiki', url: 'https://wiki.supercombo.gg/w/Marvel_vs_Capcom_2/Glossary',
    what: 'The wiki\'s frame-data convention: start-up written as the frames before the first active frame, plus one.' + SC_NOTE },
  scMag: { name: 'Marvel vs Capcom 2: Magneto and Magneto/Strategy', by: 'SuperCombo wiki', url: 'https://wiki.supercombo.gg/w/Marvel_vs_Capcom_2/Magneto/Strategy',
    what: 'The tri-jump (super jump, air dash down-forward), his assists (β described as the HK Hyper Grav), ROM, his throws and resets.' + SC_NOTE },
  magnetro: { name: 'Magnetro Presents: MvC2 Magneto Tech', by: 'Magnetro (David Avila), Hit Box blog', url: 'https://hitboxarcade.com/blogs/hit-box/magnetro-presents-mvc2-magneto-tech',
    what: 'Magneto\'s cr.LK as a 1-frame start-up, the 5-frame instant overhead, super-jump-cancel high/low mix-ups, Hyper Grav mash-out.' },
  combovid: { name: 'Five Questions with David "Magnetro" Avila', by: 'ComboVid', url: 'https://combovid.com/?p=4214',
    what: 'Who Magnetro is: combo videos, glitch compilations, tutorials.' },
  palmod: { name: 'PalMod README', by: 'Preppy', url: 'https://github.com/Preppy/PalMod',
    what: 'PalMod was made in 2007 by DrewDos with Magnetro, eidrian and Preppy.' },
  faq3p: { name: 'Marvel vs Capcom 2 Magneto FAQ v1.52 (2001)', by: '3pwood', url: 'https://www.video-games-museum.com/en/faqs/Dreamcast/8171-Marvel-vs-Capcom-2-New-Age-of-Heroes.pdf',
    what: 'Magneto\'s assists (α EM Disruptor, β short Hyper Grav, γ launcher), team hypers and crossover counters, his throws.' },
  faqMaz: { name: 'Marvel vs Capcom 2 Advanced Strategies (2001)', by: 'Mazroth', url: 'https://www.video-games-museum.com/en/faqs/Dreamcast/8180-Marvel-vs-Capcom-2-New-Age-of-Heroes.pdf',
    what: 'The normal-jump guard break, Magneto\'s "triangle jump" and dash, Psylocke\'s anti-air assist with Magneto on point.' },
  ludo: { name: 'Marvel vs Capcom 2 FAQ, parts 42 to 44', by: 'ludo.guide (a re-hosted system FAQ)', url: 'https://www.ludo.guide/guide/marvel-vs-capcom-2-new-age-of-heroes/marvel-vs-capcom-2-new-age-of-heroes-part-42',
    what: 'Throw, tech and recovery-roll inputs, the 8-way air dash types, a wall jump called a "triangle jump", a DHC\'s 25% lower damage.' },
  infil: { name: 'The Fighting Game Glossary', by: 'Infil', url: 'https://glossary.infil.net/',
    what: 'Definitions used here: meaty, reversal, option select, shimmy, proximity guard, push block, tri-jump, OTG.' },
  sirlin: { name: 'Playing to Win (Spies of the Mind)', by: 'David Sirlin', url: 'https://www.sirlin.net/ptw-book/7-spies-of-the-mind',
    what: 'Yomi: the layered guessing game a wake-up is, and why throws beat a player who only blocks.' },
  seaLeaf: { name: 'Option Selects [Fighting Game Mechanisms]', by: 'Sea Leaf Dojo', url: 'https://www.youtube.com/watch?v=rBLpz369i7Q', video: true,
    what: 'What an option select is: one input whose result depends on what the game sees.' },
  ghetto: { name: '3-Minute Fundamentals: Option Selects', by: 'Ghetto Shampoo', url: 'https://www.youtube.com/watch?v=aHHoGHcgK9k', video: true,
    what: 'Option selects, explained in general.' },
  jojoSys: { name: 'JoJo\'s Bizarre Adventure: Heritage for the Future/In-depth System Info', by: 'SuperCombo wiki', url: 'https://wiki.supercombo.gg/w/JoJo%27s_Bizarre_Adventure:_Heritage_for_the_Future/In-depth_System_Info',
    what: 'Another Capcom game of the same era: hurt boxes change to their air versions on the first pre-jump frame, so some lows whiff during the pre-jump.' + SC_NOTE },
  toolAssisted: { name: 'TOOLASSISTED explores how to properly time meaty attacks to beat jumping on wake up in Marvel vs. Capcom: Infinite', by: 'Shoryuken.com', url: 'http://shoryuken.com/2017/10/07/toolassisted-explores-how-to-property-time-meaty-attacks-to-beat-jumping-on-wake-up-in-marvel-vs-capcom-infinite/',
    what: 'The same wake-up jump in a later Marvel game: jumps can\'t be hit by lows during their start-up. Read through search-engine extracts.' },
  coreA: { name: 'Analysis: What Makes a Move Overpowered?', by: 'Core-A Gaming', url: 'https://www.youtube.com/watch?v=uQnfm911Xoc', video: true,
    what: 'How a move\'s speed, reach, safety and reward make it dominate: the frame of mind for weighing the Shoryuken against Magneto\'s options.' },
  magTut: { name: 'MvC2 - Magneto Tutorial (2007)', by: 'magnetro2k', url: 'https://www.youtube.com/watch?v=IWW2IkIsfGk', video: true,
    what: 'Magnetro\'s Magneto tutorial: dashes, tri-jumps, resets.' },
  romneto: { name: 'MvC2: Magneto 2-hit (lk, hp) Trijump Infinite', by: 'Romneto', url: 'https://www.youtube.com/watch?v=IujO6xvVGSk', video: true,
    what: 'The tri-jump j.LK, j.HP loop.' },
  unfly: { name: 'MvC2: Magneto Unfly to Rom', by: 'Romneto', url: 'https://www.youtube.com/watch?v=q0Gwh0gWlu0', video: true,
    what: 'Flight, unfly, and the ROM that follows.' },
  turbo: { name: 'Turbo Speed Mechanics', by: 'Sonic Hurricane', url: 'https://sonichurricane.com/?p=1864',
    what: 'How Capcom\'s turbo speeds work across its fighting games: extra internal frames at a fixed interval by speed, not more pictures, and what that does to 1-frame links.' },
} satisfies Record<string, Ref>;

export type RefKey = keyof typeof REFS;
const ORDER = Object.keys(REFS) as RefKey[];
export const refNo = (k: RefKey) => ORDER.indexOf(k) + 1;
export const refList = () => ORDER.map(k => ({ k, n: refNo(k), ...(REFS[k] as Ref) }));
