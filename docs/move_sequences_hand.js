/* Hand-read animation sequences. They replace the generated ones in move_sequences.js for
   the characters listed here. Read from the NAOMI decompilation of Marvel vs. Capcom 2
   (github.com/gibletto/mvc2-naomi-dc, src/s_plXX.c) and checked against the Dreamcast code.
   Same layout as move_sequences.js. Used by moves.html, loaded after move_sequences.js.
   A character in the Object.assign below is replaced whole; fix() below replaces (or adds)
   one move of a character the generator otherwise gets right. */
(function(){
// alternate two animations, n steps in all, starting with a
const alt=(n,a,b)=>Array.from({length:n},(_,k)=>k&1?b:a);
// Tornado Claw's spins: the first n of 21/1, 21/1, 21/2, 21/1, 21/2, 21/1
const spins=m=>Array.from({length:m+1},(_,n)=>[[21,1],[21,1],[21,2],[21,1],[21,2],[21,1]].slice(0,n));
Object.assign(window.MVC2_SEQUENCES=window.MVC2_SEQUENCES||{},{
// ---- Bone Wolverine (s_pl39.c) ----
57:{
normals:[
  {name:'Stand MP, again on hit',note:'stand_punch_move: MP pressed again while the first slash hits plays the second slash (7/4, hit record 0x1C) when the animation has marked the follow-up; otherwise 7/1 starts again.',
   variants:[{label:'7/1 → 7/4',steps:[[7,1],[7,4]]}]},
  {name:'Stand MK, held',note:'stand_kick_move: MK held when the animation reaches its follow-up point adds the second kick (8/4, hit record 0x1B).',
   variants:[{label:'8/1 → 8/4',steps:[[8,1],[8,4]]}]},
  {name:'Super jump MP, again on hit',note:'jump_punch_move: in a super jump, MP pressed again on a hit plays the second slash (11/4, hit record 0x1D).',
   variants:[{label:'11/1 → 11/4',steps:[[11,1],[11,4]]}]},
  {name:'Jump HK with down (dive)',note:'jump_kick: HK with the stick down, high enough above the floor (more than 240), is a dive (12/5). On a miss it lands with 1/3; on a hit he bounces off into a normal jump instead.',
   variants:[{label:'12/5 → land',steps:[[12,5],[1,3]]}]},
],
15:[
  {name:'Punch throw',note:'nml_p_catch: 15/0 grabs and holds the opponent while the buttons are mashed; when the hold ends (the opponent mashes free or the hits run out) 15/1 plays.',
   variants:[{label:'15/0 → 15/1',steps:[[15,0],[15,1]]}]},
  {name:'Kick throw',note:'nml_k_catch: 15/2 leaps up with the opponent and slams him down; 15/3 plays when the hold ends.',
   variants:[{label:'15/2 → 15/3',steps:[[15,2],[15,3]]}]},
  {name:'Air throw',note:'jump_p_catch: 15/4 grabs in the air; 15/5 plays when the hold ends.',
   variants:[{label:'15/4 → 15/5',steps:[[15,4],[15,5]]}]},
],
18:[
  {name:'Entrance',note:'appear_jump: 18/0 jumps in, 18/1 while still in the air after 32 frames, 18/2 on landing, then standing.',
   variants:[{label:'18/0 → 18/1 → 18/2',steps:[[18,0],[18,1],[18,2]]}]},
],
21:[
  {name:'Tornado Claw',note:'tornado_*: 21/0 rises; each punch press adds a spin (21/1, then 21/1 and 21/2 in turn, pl_w->type flips each time), up to 2, 4 or 6 for L, H and level 2 (assists, the computer) (timer1 = strength × 2 + 3); then the last hit 21/3, the fall 21/4, and the landing 21/5, 21/6 or 21/7 by strength. With no presses it goes straight from 21/0 to the last hit.',
   variants:[
    {label:'L',steps:[[21,0],{opts:spins(2),counts:[0,1,2],def:0},[21,3],[21,4],[21,5]]},
    {label:'H',steps:[[21,0],{opts:spins(4),counts:[0,1,2,3,4],def:0},[21,3],[21,4],[21,6]]},
    {label:'level 2',steps:[[21,0],{opts:spins(6),counts:[0,1,2,3,4,5,6],def:0},[21,3],[21,4],[21,7]]}]},
  {name:'Drill Claw',note:'drill_*: a start-up (21/8 on the ground, 21/9 in the air), then the dash for the direction (drill_dir_set: 21/10 up, 21/12 up-forward, 21/14 forward, 21/16 down-forward, 21/18 down; the backward directions use the same animations turned round), then that dash\'s recovery, the next number. A hit bounces off with 21/19; a wall stops the dash with 21/20 and the floor with 21/21, and from either a new direction can be dashed (drill_wall, drill_land).',
   variants:[
    {label:'up',steps:[[21,8],[21,10],[21,11]]},
    {label:'up-forward',steps:[[21,8],[21,12],[21,13]]},
    {label:'forward',steps:[[21,8],[21,14],[21,15]]},
    {label:'down-forward (air)',steps:[[21,9],[21,16],[21,17]]},
    {label:'down (air)',steps:[[21,9],[21,18],[21,19]]},
    {label:'hit',steps:[[21,8],[21,14],[21,19]]},
    {label:'wall, then up',steps:[[21,9],[21,14],[21,20],[21,10],[21,11]]},
    {label:'floor, then up-forward',steps:[[21,9],[21,18],[21,21],[21,12],[21,13]]}]},
  {name:'Berserker Barrage',note:'berserker_*: 21/22 starts, then pairs of slashes (21/25 and 21/28 for L, 26 and 29 for H, 27 and 30 for level 2) and 21/31 to end. Without punch pressed it stops after one pair; pressing punch during the slashes keeps it going, up to 2, 4 or 6 pairs (L, H, level 2) (timer0 = strength × 4 + 4, one less each slash). Running into a wall ends it after the first slash.',
   variants:[
    {label:'L',steps:[[21,22],{rep:[[21,25],[21,28]],counts:[1,2],def:1},[21,31]]},
    {label:'H',steps:[[21,22],{rep:[[21,26],[21,29]],counts:[1,2,3,4],def:1},[21,31]]},
    {label:'level 2',steps:[[21,22],{rep:[[21,27],[21,30]],counts:[1,2,3,4,5,6],def:1},[21,31]]},
    {label:'L, wall',steps:[[21,22],[21,25],[21,31]]},
    {label:'H, wall',steps:[[21,22],[21,26],[21,31]]},
    {label:'level 2, wall',steps:[[21,22],[21,27],[21,31]]}]},
  {name:'Berserker Slash',note:'slash_*: 21/36 crouches, 21/39 dashes back, 21/40 stops, then 21/41, 42 or 43 by strength.',
   variants:[
    {label:'L',steps:[[21,36],[21,39],[21,40],[21,41]]},
    {label:'H',steps:[[21,36],[21,39],[21,40],[21,42]]},
    {label:'level 2',steps:[[21,36],[21,39],[21,40],[21,43]]}]},
  {name:'Team jump-in kick',note:'pl39_t_kick (the partner\'s jump-in attack, hit record 0x4A): 21/34 in the air, 21/35 on landing.',
   variants:[{label:'21/34 → 21/35',steps:[[21,34],[21,35]]}]},
],
22:[
  {name:'Weapon X',note:'weapon_x_*: 22/0 is the flash and dash; a hit on an opponent who can be caught gives the barrage 22/1, then 22/2, a float that ends in the fall of jump animation 1/1 from frame 4, and the landing 22/3. A miss or a block ends with 22/4; reaching the wall, with 22/3.',
   variants:[
    {label:'hit',steps:[[22,0],[22,1],[22,2],[1,1,4],[22,3]]},
    {label:'miss',steps:[[22,0],[22,4]]},
    {label:'wall',steps:[[22,0],[22,3]]}]},
  {name:'Berserker Barrage X',note:'berserker_x_*: 22/5 starts (22/6 in a team hyper), then 17 slashes in turn (22/7 and 22/8), then 22/10. The count is fixed: buttons do not change it.',
   variants:[
    {label:'alone',steps:[[22,5],...alt(17,[22,7],[22,8]),[22,10]]},
    {label:'team hyper',steps:[[22,6],...alt(17,[22,7],[22,8]),[22,10]]}]},
  {name:'Fatal Claw',note:'fatal_*: 22/11 on the ground or 22/12 in the air, the leap 22/13, the fall (jump animation 1/1 from frame 8) and the landing 1/4.',
   variants:[
    {label:'ground',steps:[[22,11],[22,13],[1,1,8],[1,4]]},
    {label:'air',steps:[[22,12],[22,13],[1,1,8],[1,4]]}]},
],
},
});
const S=window.MVC2_SEQUENCES;
// replace the move of that name in a character's group of sequences, or add it
const fix=(id,group,m)=>{
  const c=S[id]=S[id]||{}; const l=c[group]=c[group]||[];
  const k=l.findIndex(x=>x.name===m.name); if(k>=0) l[k]=m; else l.push(m);
};
// ---- Spider-Man (s_pl0c.c): the web throws go on when the web (an effect) catches or misses,
// which the generator cannot see
fix(12,21,{name:'Web Throw',note:'webthrow_*: 21/18 (L) or 21/19 (H) shoots the web. If the web misses, 21/25 or 21/26 and he stands. If it catches, 21/21 or 21/22 pulls the opponent in, 15/3 swings them round (once, more while the buttons are mashed), 15/4 throws and 21/24 ends.',
 variants:[
  {label:'L, hit',steps:[[21,18],[21,21],[15,3],[15,4],[21,24]]},
  {label:'H, hit',steps:[[21,19],[21,22],[15,3],[15,4],[21,24]]},
  {label:'L, miss',steps:[[21,18],[21,25]]},
  {label:'H, miss',steps:[[21,19],[21,26]]}]});
fix(12,22,{name:'Ultimate Web Throw (hyper)',note:'hwebthrow_*: 22/32 jumps and shoots the web. If it catches, 22/35 pulls, 22/36 throws and he lands with 22/37. If it misses, 22/34 and he lands with 1/3.',
 variants:[
  {label:'hit',steps:[[22,32],[22,35],[22,36],[22,37]]},
  {label:'miss',steps:[[22,32],[22,34],[1,3]]}]});
})();
