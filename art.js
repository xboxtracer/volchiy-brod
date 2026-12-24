// Painted in a 100-unit square. Only the paints an illustration uses go in its defs.
const paints = {
  gild: 'd 74411b fff0b2 dea854 9d5921 522708 f3bf64 78421b',
  gold: 'd fff4bb fbd47b d48a34 7b3b13 3c1c0a',
  bronze: 'v 3d1d0f d39542 ffdf82 b3702e 6b391b 311607',
  brass: 'h 48210f d89740 ffe197 a85e26 633011 36190b b97236',
  amber: 'r fff4bd e9a94a 884817 401b0c',
  ruby: 'r b74839 862421 54131a 29080f 12080a',
  iron: 'd 24232b b0bdbe fffded a4aeb3 495460 212633 8e9898',
  plate: 'r fffbe3 b6c1c5 727e88 384451 1b202c',
  silver: 'd fff8d9 d8dfe0 8a959f 485360 21232e',
  blued: 'v 14171e 49505b 6f808c 282f3b 151820 474750',
  blade: 'v 5e7383 d2dddd fffdf1 909da7 55616c c5cdd2 596774',
  oak: 'h 31170c 723514 b06830 d69850 83421f 522611 2e140a',
  timber: 'v bf8043 9b5221 743514 56250e 311507',
  grain: 'd e5a768 b5662b 803a17 552513 210f0b',
  hide: 'r d68b48 9c5427 723419 431f13 24100c',
  cord: 'h 2b100e 844521 ac6a36 5b2c1a 2c1108 100a08',
  wine: 'd d05532 982c21 68151a 3f1014 1b080a',
  linen: 'r ffebbb e0c99c ac8d64 6c4e39 453127',
  vellum: 'd f6d28e e0b575 ffe5ab d49c55 945023',
  roll: 'v 582812 c58a45 ffe5a4 f4cb86 b47532 502211',
  glass: 'r fff9d6 af9d78 725642 433229 291a16 966142',
  tonic: 'r ff7442 ee261a b1090a 75000d 31040a 8d1010',
  fire: 'v ffd459 ff7e1c ed3605 9f1000 490b02',
  flame: 'v fffde6 fff58c ffc22b fc5812',
  fur: 'd f8deaa cab087 9e886e 55473c 29201e',
  pelt: 'r c78c4f 946137 5e361e 351c14 150d0c',
  face: 'r f5bf83 ca824f 965333 4a231b 210f0e'
};

const ink = '#170f0c', bright = '#ffe6a4', pale = '#fffae2';
const repeat = (n, fn) => Array.from({length: n}, (_, i) => fn(i)).join('');
const g = (transform, content) => `<g transform="${transform}">${content}</g>`;
const mirror = content => content + g('translate(100 0) scale(-1 1)', content);
const rotate = (angle, content, x=50, y=50) => g(`rotate(${angle} ${x} ${y})`, content);
const turn = (n, content, start=0) => repeat(n, i => rotate(start + 360*i/n, content));
const fade = (opacity, content) => `<g opacity="${opacity}">${content}</g>`;
const stroke = (s, w) => s ? ` stroke="${s}" stroke-width="${w}"` : '';
const path = (d, fill, s, w=1.5) => `<path d="${d}" fill="${fill}"${stroke(s,w)}/>`;
const line = (d, s, w=1) => path(d, 'none', s, w);
const stitch = (d, s='#d79c5e', w=.65) => `<g stroke-dasharray="1.5 1.4">${line(d,s,w)}</g>`;
const circle = (x, y, r, f, s, w=1) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"${stroke(s,w)}/>`;
const oval = (x,y,rx,ry,f,s,w=1) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${f}"${stroke(s,w)}/>`;
const studs = (points, r=1.45, f='@amber') => points.map(([x,y]) => circle(x,y,r,f,ink,.55)).join('');

function paint(name, key) {
  const [type, ...colors] = paints[name].split(' ');
  const tag = type === 'r' ? 'radialGradient' : 'linearGradient';
  const axis = {r:'cx="32%" cy="22%" r="82%"', v:'x2="0" y2="1"', h:'x2="1"', d:'x2=".65" y2="1"'}[type];
  const stops = colors.map((c,i) => `<stop offset="${(i/(colors.length-1)).toFixed(3)}" stop-color="#${c}"/>`).join('');
  return `<${tag} id="${key}${name}" ${axis}>${stops}</${tag}>`;
}

// A raised profile: recesses between the locks of fur are cut into the metal.
function wolfHead(gilt) {
  const hi = gilt ? bright : pale, mid = gilt ? '#e2a34a' : '#c7b28e';
  const dark = gilt ? '#683314' : '#473b32', deep = gilt ? '#361903' : '#271d18';
  const coat = gilt ? '@gold' : '@fur', mane = gilt ? '@amber' : '@fur';
  const shape = 'M17 63Q19 55 27 48L19 51Q22 43 32 37L25 38 33 31Q30 24 30 16L44 23 48 14 56 26 64 30 68 36 81 37Q87 36 85 42L81 49 77 51 75 58 72 52 63 51 72 61 76 57 78 63 77 68 73 71 62 69 54 73 56 82 51 79 47 87 40 78 37 82 32 74 26 76 29 66 19 70 23 61Z';
  return path(shape,deep,ink,3.4) + path(shape,coat,mid,1.2)
    + path('M41 25 48 14 56 28 50 26 48 20 46 29Z',dark)
    + line('M44 23 48 14 55 25 62 29',hi,1.1)
    + path('M19 63 32 51 23 54 39 40 26 46 34 36 42 32 52 40 52 59 39 73 34 66 28 73 30 62 22 67 26 60Z',dark)
    + path('M18 61Q23 51 35 44L30 50 44 41Q42 47 35 52L41 51 24 62 29 55Z',mane)
    + path('M20 50Q24 43 35 37L28 38 36 31 42 36 36 39 39 39Z',mane)
    + line('M21 48Q26 42 34 38M20 59L28 52M27 58 39 47M30 35 35 32',hi,.85)
    + path('M43 41Q39 35 35 31L30 16Q42 20 49 29L60 28 66 34 65 38 79 39 77 47 63 49 53 45 55 55 43 68 46 59 33 65 38 59 29 62 40 52 36 53 47 43Z',mane)
    + path('M39 37 35 29 34 21 44 29 46 34 42 31 44 37 38 30 41 38Z',deep)
    + path('M39 32 36 25 42 30 39 29 41 34Z',mid)
    + line('M35 31 30 16Q41 21 48 29L54 27 63 30M39 37L35 29M44 26 48 31',hi,1.15)
    + path('M49 33 60 36 66 43 57 40 55 42 49 38 54 39Z',deep)
    + path('M53 35.7 60 37.8Q54 41 53 35.7Z',pale)
    + circle(56.8,37.6,.86,ink)
    + path('M46 29 54 32 59 31 65 37 55 34 58 36 49 33Z',coat)
    + line('M48 29 54 32 60 31 66 37 70 38 78 38',hi,1.1)
    + path('M63 33 69 37 65 36 70 40 61 36Z',dark)
    + path('M76 38Q86 34 85 41L81 47 79 43 75 42Z',deep)
    + line('M77 38Q84 36 84 39L82 41M78 44 79 46',mid,1.2)
    + path('M50 43Q57 45 63 44Q71 42 79 47L78 50 67 50 73 62 76 60 77 66 70 68 61 64 53 51Z','#1a0b07')
    + path('M56 49Q66 55 72 64L65 61 62 62Z',gilt ? '#853f14' : '#973b2c')
    + path('M62 47 66 47 65 51ZM66 46 71 46 70 52ZM71 46 78 48 75 57Q75 51 71 46M60 54 64 57 66 54 68 60 71 58 72 63 76 56 76 65 69 65 62 60Z',gilt ? '@gold' : '@linen',deep,.6)
    + line('M72 47 77 48 75 55M75 60 73 64M68 47 70 49',hi,.95)
    + path('M52 42Q61 45 67 42L64 40 74 42 80 47 78 50Q72 45 66 47L61 49Z',coat)
    + line('M57 44 64 45 69 44 76 45M63 39 67 41M69 39 72 40',hi,.8)
    + path('M53 46 62 61Q68 66 77 64L74 70 62 67 53 63 56 67 50 64Z',coat)
    + line('M56 53Q65 68 76 65',hi,1.2)
    + path('M52 47 55 57 53 55Q54 65 63 68L55 70 52 75 53 69 47 81 44 74 41 77 41 70 34 74 38 65 47 59Z',dark)
    + path('M51 43Q40 55 35 56L41 55 30 66 42 61 35 73 46 64 41 73Q54 64 52 51L56 58Z',coat)
    + path('M48 44 42 49 46 47 41 53 51 45 47 46 50 42 45 40 48 43M46 53 40 58 47 55 42 61 50 54 45 65 52 54 51 48Z',dark)
    + path('M28 72 36 65 34 72 40 68 37 77 32 72 31 66ZM43 73 50 66 45 76 48 74 47 84 42 77Z',coat)
    + line('M35 62 44 57 40 62M40 67 48 59M46 67 50 61M23 65 28 61M42 53 52 44M45 72 48 69M33 69 31 73M39 56 35 57',hi,.8);
}

function crest() {
  const bezel = circle(50,50,49.5,'@gild',ink,.9) + circle(50,50,47.9,'@bronze',bright,.55)
    + circle(50,50,46.5,'#401e0e','#2a1308',.9) + circle(50,50,45.9,'@gild')
    + circle(50,50,42.1,'#52290d','#ffe89d',.65) + circle(50,50,41,'@gild',ink,.5);
  const band = turn(12, path('M52 6Q57 4 60 8L56 7 54 8ZM48 6Q43 4 40 8L44 7 46 8Z','#54290f')
    + line('M53 6Q57 4.6 60 7.8M47 6Q43 4.6 40 7.8',bright,.56)
    + circle(50,6,2.45,'@gild',ink,.45) + circle(50,6,1.64,'@amber','#4b260f',.6));
  const field = circle(50,50,39.9,'@ruby',ink,1.5)
    + fade(.4,turn(36, path('M49 12 50 10.9 51 12 50 34Z','#e27b4e') + line('M50 12V27','#450717',.6)))
    + fade(.35,circle(50,50,34,'none','#f7b976',.65) + circle(50,50,32.6,'none','#ea995e',.4))
    + turn(20,path('M49 12 50 10.5 51 12 50 14Z','@gold'));
  return bezel + band + field + wolfHead(true);
}

function sword() {
  const steel = path('M50 -14 55 4 58 74 42 74 45 4Z','@blade',ink,1.9)
    + path('M50 -14 49 4 47 73 42 73 45 4Z','@iron')
    + path('M50 -14 53 4 56 74 50 74Z','@silver')
    + path('M50 -12 50 72 47 72 49 4Z',pale)
    + path('M50 5 53 71 50 69Z','#31404f')
    + line('M50 -12 45 5 42.5 71M55 5 57.7 63',pale,1)
    + path('M44 66 49 52 46 67ZM53 32 56 24 54 39Z','#fdf8db')
    + line('M44 24 48 19M54 55 56 52M52 61 56 57M46 51 48 49',pale,.65);
  const grip = path('M44 76 56 76 54 105 46 105Z','@cord',ink,2)
    + repeat(6,i=>g(`translate(0 ${i*3.5})`, line('M45.5 82 54.5 79', ink,1.3) + line('M46 83 54.5 80','#d4904a',.7)))
    + path('M44 76H56V81H44ZM45 100H55V104H45Z','@brass',ink,1)
    + path('M45 103 55 103 58 110 55 115 50 117 45 115 42 110Z','@gild',ink,1.6)
    + circle(50,109,5,'@bronze','#643113',.7) + circle(50,109,3,'@ruby',bright,.7) + circle(49,108,1,pale);
  const guard = mirror(path('M50 67Q38 70 26 61L21 60 20 67 23 69Q32 70 42 77L50 80Z','@gold',ink,1.7)
    + path('M22 65 27 65 47 72 44 76 32 70 22 67Z','#6b3512')
    + line('M22 62 27 63 40 68 45 68M22 65 35 69 43 73',bright,1)
    + path('M28 63 26 69 23 69 25 62Z','@gild','#482515',.8))
    + path('M50 62 61 72 50 82 39 72Z','@gild',ink,1.4)
    + path('M50 65 57 72 50 79 43 72Z','@bronze','#592811',1)
    + path('M50 67 54 72 50 77 46 72Z','@ruby',bright,.8) + line('M48 71 50 69',bright,.9);
  return g('translate(2 -2)',rotate(45,steel + grip + guard));
}

function axe() {
  const haft = path('M40 3 50 3Q53 47 48 74L47 107Q42 111 36 107L39 71Q44 41 40 3Z','@oak',ink,2)
    + line('M43 5Q47 38 41 72M47 28Q49 43 44 67','#db8b49',1.1)
    + path('M38 73 49 74 47 102 36 101Z','@cord',ink)
    + repeat(7,i=>g(`translate(${-i*.25} ${3.3*i})`, line('M38 78 48 75',ink,1.4) + line('M39 79 46 77','#cb8446',.7)))
    + path('M37 71 49 72 49 77 37 76ZM35 100 48 101 48 107 35 106Z','@brass',ink,1.2)
    + studs([[43,74],[41,104]],1.25,'@plate');
  const steel = path('M31 12Q66 17 78 1 94 21 88 52L73 42Q64 29 48 29L31 30Z','@plate',ink,2)
    + path('M32 19Q65 24 77 12L82 37Q60 21 32 27Z','@blued')
    + path('M69 9 78 1Q94 21 88 52L77 44Q82 22 69 9Z','@blade',ink,1.4)
    + path('M76 5 78 3Q93 24 87 50L85 46Q89 25 76 5Z',pale)
    + line('M55 14Q68 12 77 3M71 11Q81 23 78 40M77 18 81 14M82 33 86 29M33 14 39 15',pale,1.15)
    + line('M80 34 84 31M77 16 79 14M87 23 90 22','#495764',.75)
    + path('M26 9 34 10 34 31 26 32Z','@iron',ink,1.7)
    + line('M28 10 32 11V29',pale,.85)
    + path('M38 8 51 8 54 33 48 45 41 35Z','@brass',ink,1.6)
    + path('M40 12 50 12 52 31 47 39 43 32Z','@blued',ink,1)
    + studs([[45,16],[47,30]],2.3)
    + path('M55 19Q65 18 70 15L74 28Q64 22 55 24L65 20Z','@gild','#40200e',.6)
    + line('M39 9 50 9M42 13 44 29M28 14V23',bright,.9);
  return g('translate(0 3) scale(.95)',rotate(36,haft + steel));
}

function eagle() {
  return mirror(path('M50 47 40 39 40 33 28 27 20 19Q19 29 31 35L20 30Q20 37 32 41L21 39Q23 46 35 47L26 49Q29 53 40 52L35 58 45 54 38 64 33 62 35 66 33 69 42 67 50 59Z','@gold','#52200f',1)
    + line('M23 25 34 34 38 42M24 34 35 41 39 48M25 42 33 45',bright,.85))
    + path('M49 28Q39 25 38 32L44 31 48 34 42 44 48 58 40 74 47 71 50 79 54 71 60 74 52 58 58 44 53 30 57 26Z','@gild','#542411',1)
    + circle(47,30,1.1,ink) + path('M45 44 50 48 55 44 50 55Z','#77411d');
}

function shield() {
  const edge = 'M50 4Q66 15 89 13C91 59 76 79 50 96 24 79 9 59 11 13Q34 15 50 4Z';
  const wood = 'M50 12Q67 21 82 20C81 53 73 69 50 88 27 69 19 53 18 20Q33 21 50 12Z';
  return rotate(7,path(edge,'@iron',ink,2) + path(wood,'@wine',ink,2)
    + mirror(line('M25 20 26 57M36 18 36 74M49 14V86','#43110a',1.15)
      + line('M26 21 27 52M37 20V72M49 17V82','#cf6539',.55)
      + path('M19 23Q26 22 35 20L32 23 35 27 32 25 28 28 30 24 23 30 24 26Z','#572312')
      + line('M20 20Q33 20 50 12M18 23Q20 61 48 85','#d59a58',.8)
      + studs([[16,17],[31,16],[45,11],[16,31],[19,46],[25,60],[33,73],[44,86]],1.45,'@plate'))
    + g('translate(5 2) scale(.9 .96)',eagle())
    + fade(.23,path('M50 4Q65 15 89 13L82 20Q66 21 50 12Z','#fef1d2',ink,.6))
    + line('M12 14Q34 16 50 5L64 11M12 20Q13 46 24 62M63 85Q80 68 84 49',pale,1)
    + line('M14 30 23 23M23 61 31 54M67 39 79 27M64 44 71 38M46 77 59 65','#f6cb84',.75)
    + path('M50 5 55 9 50 16 45 9ZM50 83 55 88 50 95 45 88Z','@gild',ink,.95));
}

function bow() {
  const limb = path('M34 44Q10 24 47 8L58 0 61 -5 64 -3 60 6Q16 32 42 43L41 49Z','@grain',ink,1.8)
    + line('M32 40Q17 24 47 10L59 2M29 35Q24 25 42 15','#f6bd68',.9)
    + path('M30 40 37 37 44 43 36 48ZM50 6 59 0 61 5 55 9Z','@gild',ink,1.15)
    + line('M54 6 56 8M34 41 39 39',bright,1.2);
  const shaft = path('M5 50 23 43 20 48 95 48 95 52 20 52 23 57Z','@oak',ink,1.2)
    + path('M5 50 25 42 20 50 25 58Z','@silver',ink,1.4) + path('M6 50H20L24 44Z',pale)
    + path('M73 48 81 42H96L91 49 96 58H81L73 52Z','@wine',ink,1.3)
    + line('M22 49H95M79 48 85 43M86 52 91 57',bright,.85);
  return g('translate(-3 -6)',rotate(36,line('M62 0V100','#e4bc7d',1.2) + limb + g('translate(0 100) scale(1 -1)',limb)
    + path('M34 42H44V58H34Z','@cord', ink) + repeat(4,i => line(`M35 ${46+3*i}l8 -3`,'#c38344',1.1)) + shaft));
}

function none() {
  const outline = 'M36 10Q49 16 64 10L68 15 84 21 97 65 83 73 70 43 71 65 78 87Q51 96 22 87L28 65 30 43 17 73 3 65 16 21 32 15Z';
  return path(outline,'@linen',ink,2.3)
    + mirror(path('M26 25 21 36 15 41 12 53 20 46 12 63 16 61 19 63 27 38 26 49 30 42 33 49 34 26 30 37Z','#755638')
      + path('M25 87 29 66 31 35 42 57 35 51 39 65 34 79 40 74 38 91Z','#72512f')
      + path('M27 84 31 71 31 81 35 74 33 87ZM33 20 29 35 28 26 24 33 21 31ZM15 29 16 23 29 18 22 25Z','#fce0ab')
      + path('M3 65 5 58 20 66 17 73Z','@grain',ink,1.3)
      + stitch('M5 63 17 69M25 85 48 89','#ffdda0')
      + line('M17 24 9 50M30 23 27 31M29 62 32 67M41 45 45 52',bright,1.1))
    + path('M35 13 38 8Q50 13 62 8L65 13 54 24 50 39 46 24Z','#381d10',ink,1.2)
    + mirror(path('M38 9 33 13 40 27 47 24Z','@linen','#634428',1.2) + line('M34 14 40 25 44 23',pale,.9))
    + repeat(3,i=>line(`M45 ${24+i*4}l10 4m0 -4-10 4`,'#532a19',1.45))
    + path('M42 86 45 65 48 71 47 89ZM52 61 59 44 58 56 63 53 55 70 59 81Z','#936e49')
    + line('M40 84 45 63 40 59M49 85 52 78 51 64',bright,1.3);
}

function belt(y) {
  return g(`translate(0 ${y})`, path('M26 0Q50 6 74 0L75 10Q49 17 25 10Z','@cord',ink,1.6)
    + line('M27 1Q48 7 73 1','#dc9353',1.1)
    + path('M41 1H58V15H41Z','@gild',ink,1.1)
    + path('M44 4H55V12H44Z','#4f2513',ink,.75) + line('M50 8H60','#f3c369',1.8)
    + studs([[31,6],[37,7],[63,7],[69,6]],1.25));
}

function leather() {
  const gorget = path('M31 13 36 6Q50 3 64 6L69 13 65 33 50 42 35 33Z','@cord',ink,2)
    + oval(50,11,14,4,'#140e0b','#e39952',1.6)
    + path('M33 14Q50 23 67 14L64 26 50 33 36 26Z','@hide',ink,1.4)
    + line('M34 15Q50 24 66 15M37 25 49 30 62 25','#d69455',1.1)
    + studs([[41,22],[50,25],[59,22]]);
  const torso = path('M18 23 34 15 50 36 66 15 82 23 70 64 82 87 60 95 50 83 40 95 18 87 30 64Z','@hide',ink,2)
    + mirror(path('M17 27 29 29 36 44 48 49 48 62 27 59Z','@grain',ink)
      + path('M24 42 49 51V65L29 60ZM27 52 49 60V68L30 63Z','@hide',ink,1.3)
      + path('M31 70 45 73 38 94 19 87Z','@grain',ink,1.2)
      + path('M21 84 38 90 37 93 20 87ZM29 76 34 76 27 85 24 84Z','#492010')
      + stitch('M23 85 36 90 42 77M28 53 46 60M27 46 45 52M31 36 47 46')
      + studs([[29,49],[34,58],[31,82],[37,85],[42,55]]))
    + path('M31 16 50 29 69 16 77 35 50 50 23 35Z','@hide',ink,1.5)
    + stitch('M28 35 50 47 72 35M31 20 50 34 69 20') + studs([[50,40],[40,36],[60,36]],1.8);
  const pads = mirror(path('M29 15 14 24 5 51 22 56 36 27Z','@cord',ink,1.9)
    + path('M10 32 31 22 25 44 6 50Z','@grain',ink,1.6)
    + path('M9 29 32 18 29 36 6 43Z','@hide',ink,1.55)
    + path('M7 36Q8 12 32 13L38 26Q24 27 7 36Z','@grain',ink,1.8)
    + line('M10 28Q14 15 30 15M11 35 25 29M10 41 26 35','#f5b871',1)
    + stitch('M11 31 33 24 30 15M9 48 22 43') + studs([[15,26],[27,22],[17,46],[14,38]]));
  const sling = path('M65 16 77 25 35 66 27 60Z','@grain',ink,1.55)
    + stitch('M69 21 31 60M73 25 36 63',bright) + studs([[64,30],[43,52]],1.6)
    + rotate(44, path('M45 35H61V47H45Z','@gild',ink,1) + path('M48 38H58V44H48Z','#592413',ink,.7)
      + line('M53 41V48',bright,1.2),53,41);
  return torso + gorget + pads + sling + belt(60);
}

function helmet() {
  return path('M31 26Q31 3 50 3 69 3 69 26L66 40 50 51 34 40Z','@plate',ink,2)
    + mirror(path('M31 19 44 14 49 14 50 41 34 37Z','@blued',ink,1)
      + path('M32 21 50 17V28L33 25Z','#0a0a0b',ink,.8)
      + path('M31 21 50 15V19L32 24Z','@iron',ink,1)
      + path('M50 28 31 24 34 40 50 50Z','@silver',ink,1.35)
      + path('M36 31 37 36 39 37 38 31ZM40 32 41 38 43 39 42 32ZM44 33 45 40 47 41 46 33Z','#24242a')
      + line('M32 24 47 28M33 19 44 16M34 28 36 38M36 13 42 8',pale,1.1)
      + studs([[33,23]],1.6))
    + path('M50 2 54 6 52 16 53 26 50 48 47 26 48 16 46 6Z','@brass',ink,1.1)
    + line('M49 5V24L50 42',bright,.85);
}

function steel() {
  const hauberk = path('M10 44 28 27 72 27 90 44 81 68 71 71 78 91 50 95 22 91 29 71 19 68Z','@blued',ink,2)
    + mirror(repeat(4,i=>line(`M${15+i} ${55+i*3}l10 4`,'#8b9390',1))
      + path('M20 60 31 53 50 70 50 85 26 88Z','@wine',ink));
  const torso = path('M25 36 36 25 64 25 75 36 68 68 50 76 32 68Z','@plate',ink,2)
    + path('M50 43 67 33 69 50 66 66 50 75Z','@iron')
    + path('M27 42Q34 57 50 59 65 57 73 42L69 62 50 71 31 62Z','@blued',ink,1.1)
    + mirror(path('M28 47 35 40 50 47 48 56 39 54Z','@plate')
      + line('M33 45 38 41 47 47M31 53 36 59 49 63',pale,1.1)
      + path('M26 60 50 68V80L28 72Z','@blade',ink,1.3)
      + path('M30 72 50 76 50 89 24 86ZM27 82 50 85V96L20 92Z','@iron',ink,1.4)
      + line('M27 84 47 86M28 90 48 93M30 73 49 77',pale,.95)
      + studs([[28,88],[40,90],[32,79],[34,65]],1.4))
    + path('M50 45 54 56 50 69 46 56Z','@gild',ink,1.1);
  const pads = mirror(path('M9 39 20 31 33 38 26 59 9 65Z','@iron',ink,1.7)
    + path('M9 37 22 29 34 39 29 52 8 59Z','@plate',ink,1.6)
    + path('M8 34 26 26 33 41 29 46 5 53Z','@iron',ink,1.75)
    + path('M4 45Q3 25 27 24L37 36 30 41 21 38Z','@plate',ink,2)
    + path('M5 42 20 34 31 37 36 33 37 37 30 42 21 39 4 46Z','@gild',ink,1.1)
    + line('M8 37Q12 27 25 26M11 48 25 44M11 55 27 50M13 60 25 56',pale,1.1)
    + studs([[15,32],[27,33],[12,48],[13,55],[16,60]],1.4));
  return hauberk + torso + belt(66) + pads + helmet();
}

function flask() {
  const body = path('M35 18H65L63 33Q63 37 71 41C102 57 86 95 56 95H44C14 95 -2 57 29 41Q37 37 37 33Z','@glass',ink,2.5)
    + path('M23 51Q32 45 48 49T78 51C97 80 69 93 50 93S5 80 23 51Z','@tonic','#520909',1.6)
    + path('M22 52Q35 45 51 49T78 51Q70 56 50 52T22 52Z','#ff7d4a')
    + line('M27 50Q35 47 47 49M22 65Q20 78 37 85','#ffba7a',1.4)
    + line('M39 33Q39 37 29 43T17 59M64 38 73 44M41 30V22',pale,1.7)
    + line('M75 45Q84 52 84 62M41 90Q59 94 70 86','#ffc47b',1.35)
    + oval(30,57,4.3,2.45,'#ffdab3') + circle(24,61,1.45,pale)
    + fade(.65,circle(57,60,2,'none','#fa7440',.85) + circle(35,77,1.4,'#ff9e65') + circle(62,58,.9,pale));
  const stopper = path('M35 6Q48 2 65 6L62 23H38Z','@oak',ink,1.8)
    + line('M39 9 40 15M46 11V16M51 12V15M58 11 57 17','#4d210b',1)
    + oval(50,6.5,15,3.7,'@grain',ink,1.5) + line('M38 6Q46 3 57 5',bright,1)
    + path('M32 16Q50 20 68 16V24Q50 28 32 24Z','@brass',ink,1.6)
    + line('M34 18Q49 22 66 18M35 23 48 24',bright,.9)
    + path('M36 27Q50 31 64 27L65 34Q50 38 35 34Z','@cord',ink,1.5)
    + line('M37 29Q50 32 62 29','#ce904c',1.15) + studs([[41,32],[50,33],[59,32]]);
  const straps = mirror(path('M35 34Q10 45 12 67L20 66Q19 48 42 36Z','@grain',ink,1.55)
    + path('M13 62Q30 71 50 72V81Q28 80 13 71Z','@cord',ink,1.7)
    + stitch('M16 63Q16 47 35 38M16 67 41 74',bright) + studs([[17,58],[29,73],[19,69]],1.8))
    + circle(50,75,11,'@gild',ink,1.9) + circle(50,75,8.2,'@ruby','#672806',1.15)
    + path('M47 69H53L52 73 56 72V78L52 77 53 82H47L48 77 44 78V72L48 73Z','@gold','#5d180a',.7);
  return g('translate(3 0)',rotate(12,body + stopper + straps));
}

function coin() {
  const ring = circle(50,51,48.5,'@iron',ink,1.7) + circle(50,49,47,'@silver',ink,1.15)
    + circle(50,49,44,'@blued',pale,.7) + circle(50,49,41,'@iron','#1e232e',1)
    + circle(50,49,38.5,'@plate','#e1e7df',1) + circle(50,49,30,'@iron','#28313c',1.2)
    + circle(50,49,28,'@blued',pale,.7);
  const dies = g('translate(0 -1)',turn(44, line('M50 5 51 8','#cfdbdc',1.9))
    + turn(16, path('M47 14 50 12 53 14 50 18Z','@silver','#263443',.85))
    + turn(16,circle(50,16,1.25,pale,'#404c5a',.8),11.25));
  const crown = path('M28 34 41 44 50 30 59 44 72 34 64 59H36Z','@silver',ink,1.7)
    + path('M32 41 41 48 49 37V54H37ZM54 43 59 49 67 41 63 54H54Z','#56606c')
    + path('M35 53Q50 50 65 53L66 61H34Z','@iron',ink,1.25)
    + path('M50 39 45 47 50 54 55 47Z','@plate','#253443',1.1)
    + studs([[28,34],[50,30],[72,34]],2.4,'@plate') + studs([[40,57],[50,56],[60,57]],1.7,'@plate')
    + path('M50 62 53 68 60 69 50 73 40 69 47 68Z','@silver',ink,.7)
    + line('M29 35 41 45 49 33M35 54 50 52M38 60H63',pale,1.2);
  return rotate(-10,ring + dies + crown + line('M11 27 18 20M75 21 84 13M17 71 25 63M72 85 83 72',pale,.65));
}

function map() {
  const paper = path('M14 17 84 14 86 31 81 34 86 35 84 66 88 79 73 85 17 88 10 80 13 56 20 53 13 53Z','@vellum',ink,2)
    + path('M14 22 32 24 22 26 18 40 17 27 14 36ZM80 43 77 49 78 57 83 52 83 71 76 66 58 73 68 57 75 56Z','#bd864d')
    + line('M17 27 17 49M17 57 15 74M21 27 19 67M81 25 78 68','#7f4324',.8)
    + path('M34 25 39 36 35 41 43 45 47 57 40 61 41 71 47 81H51L44 66 53 60 46 44 40 40 42 33 41 24Z','#648686')
    + line('M34 27 38 35 34 41 42 46 47 57 39 61 41 70','#355d5f',.8)
    + repeat(3,i=>path(`M${48+i*7} ${40-i*2}l6 -12 8 12-8 -7-2 4-1 -1Z`,'#623114'))
    + repeat(4,i=>path(`M${18+i*5} ${46+i%2*3}l4 -9 4 9-3 -1v3h-2v-3Z`,'#625227'))
    + stitch('M27 66Q18 55 33 52T53 51Q57 43 68 46','#8a251b',1.8)
    + line('M64 42 73 51M64 51 74 41','#a22415',2.5)
    + circle(64,64,8,'none','#76371c',.8)
    + path('M64 51 66 61 74 64 66 66 64 76 61 66 53 64 61 61Z','#6a3920')
    + path('M64 53 64 64 62 62ZM64 71V64L66 66Z',bright);
  const curls = path('M14 9 80 6Q90 7 88 25L19 27Q8 26 14 9Z','@roll',ink,1.75)
    + oval(14,18,6,9,'@grain',ink,1.2) + oval(14,18,3.5,5.6,'#57290f',bright,1.1)
    + path('M13 71Q20 76 43 72L41 79 47 72 81 69Q90 73 90 87L24 94Q10 93 13 71Z','@roll',ink,1.8)
    + oval(87,78,6,9,'@grain',ink,1.4) + oval(87,78,3.7,5,'#57290f',bright,1.1)
    + line('M21 12 77 9M23 78 40 76M48 77 78 73',pale,1.25)
    + line('M24 24 43 23M53 88 77 85M61 20 83 19M22 89 49 86','#9e542d',.8);
  return rotate(-9,paper + curls);
}

function book() {
  const binding = path('M12 25 69 6 90 74 28 97 17 94Z','@cord',ink,2)
    + path('M15 21 76 7 89 69 30 92 21 88Z','@vellum',ink,1.7)
    + line('M30 89 84 69M40 83 84 66M54 75 83 64M80 27 85 55','#926538',1)
    + path('M54 79 68 74 70 92 61 88 55 96Z','@wine',ink,1.15)
    + path('M10 24 70 4 85 63 24 85Z','@wine',ink,2)
    + path('M10 24Q6 26 11 40L21 89Q23 95 30 96L26 82 17 23Z','@cord',ink,1.6)
    + path('M11 31 18 28 20 34 12 37ZM19 70 25 67 26 73 20 76Z','@gild',ink,.8);
  const tooling = line('M23 24 68 10 80 60 33 76Z','#da9a50',1.25)
    + line('M26 26 66 14 76 58 35 72Z','#8e5025',.9)
    + path('M23 19 40 14 24 34ZM54 10 70 4 74 22ZM28 65 30 83 46 77ZM80 46 85 63 67 69Z','@gild',ink,1.1)
    + studs([[27,22],[67,10],[34,76],[80,60]],1.65,'@plate')
    + rotate(-16,circle(50,43,16,'@gild',ink,1) + circle(50,43,13,'@ruby','#431b0b',1.25)
      + path('M45 24H55L53 34 65 32V42L53 40 55 62H45L47 40 35 42V32L47 34Z','@gild',ink,1.2)
      + circle(50,37,4,'@amber',ink,.9),50,43)
    + path('M72 34 81 31 84 42 72 46 66 42 66 39Z','@brass',ink,1.55) + studs([[72,40]],2,'@plate');
  return binding + tooling;
}

function bag() {
  const sash = path('M13 51C-4 26 34 1 69 6Q94 10 85 53L76 48Q85 14 64 15C35 13 8 39 23 48Z','@grain',ink,2.1)
    + stitch('M14 43C4 26 44 3 69 9Q83 11 84 26',bright,1)
    + path('M32 10 37 22 47 18 42 6Z','@gild',ink,1.1) + line('M36 12 39 18','#331608',2.8);
  const pack = path('M11 37Q50 27 87 33L94 77 87 89Q51 99 15 90L6 81Z','@hide',ink,2)
    + path('M11 40 18 60 14 85 8 81ZM87 38 80 63 85 87 93 77Z','@cord',ink,1.45)
    + path('M18 59Q50 67 82 59L85 88Q50 98 15 89Z','@grain',ink,1.9)
    + path('M18 61 82 57 81 68 52 79 17 70Z','#321209')
    + stitch('M18 68 19 87Q49 95 81 86L81 68')
    + path('M11 38Q10 31 22 31L75 27Q91 25 88 36L84 58 54 71 44 71 15 61Z','@hide',ink,1.9)
    + path('M15 39 19 33 75 29 84 32 51 37Z','#bd7340')
    + line('M16 37 30 34 63 31M15 57 39 65','#f5be7d',1.1)
    + stitch('M15 41 18 58 45 68 53 68 81 56 85 35',bright,.85)
    + mirror(path('M24 30 34 29 33 81 28 86 23 81Z','@cord',ink,1.4)
      + stitch('M26 32 25 79','#c3864c') + studs([[29,37],[28,49],[28,77]],1.65)
      + path('M20 55H36V69H20Z','@gild',ink,1.3) + path('M23 58H33V66H23Z','#502210',ink,.85)
      + line('M28 59V69',bright,1.65))
    + path('M43 37H57L61 51 50 60 39 51Z','@grain','#482112',1.1)
    + path('M50 40 57 49 50 56 43 49Z','@gild',ink,1.1) + studs([[50,49]],2.1,'@plate');
  return rotate(-7,sash + pack);
}

function chest() {
  const timber = path('M4 42Q4 14 25 14H75Q96 14 96 42L92 86Q50 93 8 86Z','@timber',ink,2.25)
    + path('M5 43 12 31 90 31 95 43 93 50 7 50Z','@grain',ink,1.1)
    + line('M10 25H90M8 62H92M9 74H91M6 45H94','#3c1a0d',1.8)
    + line('M12 27H86M8 36H90M8 64H90M13 76H84','#cc8849',1.05)
    + line('M9 41 23 39 43 40M25 34H47L58 37 76 35M24 80 45 78 55 81 74 80M53 22 72 21M34 69H67M25 58 36 57M15 22 31 21 43 22','#60270e',.9)
    + oval(59,39,6,1.7,'none','#7a3013',.8) + oval(37,68,4,1.65,'none','#e79a4a',.65);
  const fittings = mirror(path('M7 45Q4 16 22 14H34Q23 20 24 44L25 86H12Z','@iron',ink,1.7)
      + path('M8 44H24L25 82 14 84Z','@blued',ink,1)
      + line('M10 41Q10 19 27 15M20 39V30M13 56 15 78',pale,1.3)
      + studs([[21,20],[16,32],[17,58],[18,72]],2.1))
    + path('M4 42H96V53H4ZM7 81Q49 86 93 81L92 89Q50 94 8 89Z','@iron',ink,1.85)
    + line('M6 43H94M9 82Q50 87 91 82',pale,1.1)
    + studs([[12,47],[27,47],[73,47],[88,47],[16,86],[37,88],[63,88],[84,86]],1.8)
    + path('M43 36H57L59 47 64 52 63 68 51 75 37 68 36 52 41 47Z','@gild',ink,2)
    + path('M41 52H59V66L51 70 41 66Z','@bronze','#5a2e16',1.2)
    + circle(50,57,3.35,ink) + path('M50 57 54 66H46Z',ink)
    + path('M41 38H59V45H41Z','@brass',ink,1.3) + line('M43 39H56M39 54V65',bright,1.1);
  return timber + fittings;
}

function campfire() {
  const log = path('M14 73H83Q92 80 85 90H15Z','@timber',ink,1.9)
    + line('M18 76H48L58 78 77 76M24 84 63 81 80 84M33 79 49 81','#422008',1.3)
    + line('M24 74H77M24 82 40 80','#ea9744',1.2)
    + oval(15,81.5,7.5,8.8,'@grain',ink,1.6) + oval(15,81,4.5,5.7,'none','#542a17',1)
    + path('M11 74 15 82 16 77Z','#502218');
  return mirror(rotate(-15,log,50,80))
    + path('M46 80Q12 75 20 46L19 31Q24 47 35 45 25 27 46 18L51 3Q69 22 60 33 80 24 72 11 83 19 77 39L71 52Q82 47 85 35 91 71 55 80Z','@fire','#761c07',1.85)
    + path('M27 38Q39 53 34 60 18 52 27 38ZM41 42Q33 27 48 19L51 7Q58 20 45 30ZM69 41 72 34 57 44 63 31 57 38 51 23Q49 37 41 46T34 65L24 57Q29 75 51 78 75 77 79 51L64 62Q63 52 69 41Z','@flame')
    + path('M50 77Q35 74 41 59L47 63 52 41Q62 49 57 64L68 53Q68 73 50 77Z',pale)
    + path('M13 37 10 28 15 34ZM27 26 25 14 30 21ZM68 20 66 9 70 15ZM87 29 91 18 92 24ZM16 63 10 54 16 57Z','@flame')
    + line('M35 76 42 78M77 72 84 66M21 70 26 72M33 87 41 83M61 86 69 89','#f66322',1.5);
}

function bear() {
  const ears = mirror(path('M13 39C-4 20 20 3 33 20L28 35Z','@pelt',ink,2)
    + path('M15 32C5 21 21 12 27 22L18 24 22 26Z','#281513')
    + line('M10 23Q16 13 25 18','#dba767',1.3));
  const head = path('M10 39 15 39Q21 12 50 10 79 12 85 39L90 39 88 48 95 60 87 57 92 72 82 69 82 78 65 84 57 94H43L35 84 18 78 18 69 8 72 13 57 5 60 12 48Z','@pelt',ink,2.25)
    + mirror(path('M10 55 21 38 24 25 32 21 26 28 31 26 23 39 26 41 16 49 23 47 18 56Z','#9d6035')
      + path('M19 54 32 47 26 62 33 57 27 76 23 67 20 73 22 63 14 66Z','#311810')
      + path('M28 24 41 15 36 24 47 15 41 29 48 35 39 31 44 39 31 31 33 28Z','#a76d3d')
      + line('M15 44 26 31M22 51 16 60M26 51 22 55M30 25 34 20M37 23 41 19','#dc9754',1.3)
      + path('M19 38 34 36 45 44 37 52 28 50 23 43Z','#1d1210')
      + path('M24 38 32 36 44 44 38 43 28 40Z','#eaac65')
      + path('M29 42 39 45Q32 51 29 42Z','#e98a2d') + circle(34,44.7,1.9,ink) + circle(32.6,44,1,pale)
      + path('M16 59 29 49 35 52 31 63 29 56 25 60 26 55Z','#764525'));
  const muzzle = path('M38 51 46 36 52 42 58 39 63 53Q79 63 67 76 56 89 33 77 22 62 38 51Z','@fur','#371b13',1.4)
    + path('M30 67 50 64 70 67 62 86 50 91 36 84Z','#1b0b0a',ink,1.3)
    + path('M39 82Q50 73 61 82L52 88 46 87Z','@wine')
    + mirror(path('M30 68 39 69 36 81 33 75ZM40 71 46 71 43 76ZM36 82 40 77 43 85Z','@linen',ink,.9)
      + path('M29 69Q32 55 49 55L50 65 43 71 38 69Z','@fur','#5b3a25',.75)
      + circle(38,64,.95,'#5b3728') + circle(42,66,.8,'#5b3728') + line('M32 66 36 60M40 50 43 46','#f5cd8d',1.15))
    + path('M37 53Q51 47 63 53 68 60 51 65 34 60 37 53Z','#221c1e',ink,1.5)
    + line('M40 54Q51 50 59 54','#afa797',1.9)
    + mirror(oval(43,57.5,3.2,2.2,'#090707')) + line('M42 87 49 90 57 87','#96603b',1.6);
  return ears + head + muzzle;
}

function bandit() {
  const hood = path('M12 74 16 44Q17 11 45 6L58 4 75 17Q85 28 83 48L89 74 97 86 73 92 49 96 15 90 4 85Z','@blued',ink,2)
    + path('M16 65 25 39Q37 18 50 19 76 25 79 62L69 82 39 86Z','#0e0d0f',ink,1.55)
    + path('M14 70 23 37Q30 22 57 8L41 12 28 21 31 15Q17 25 19 48L18 60Z','@silver')
    + path('M46 14 57 6 72 20 63 16 76 31 71 30 79 54 64 30 50 20Z','#737a7e')
    + line('M18 53Q23 19 53 8M57 7 68 14M28 32 44 20','#b4b4a6',1.25);
  const face = path('M27 39 50 23 70 38 66 66 48 77 30 68Z','@face',ink,1.8)
    + path('M27 39 49 22 69 37 54 32 61 38 45 35 34 40Z','#381b12')
    + path('M27 43 32 37 47 43 53 43 68 36 68 47 59 53 53 48 47 49 34 50Z','#27100d')
    + mirror(path('M33 43 45 46 38 48 34 46Z','@linen','#0c0808',.75) + circle(40,45.5,2.12,'#140a07')
      + circle(39.5,45,.65,'#cebd85') + line('M34 38 46 42M35 49 41 50','#d08553',1))
    + path('M46 40 51 42 54 54 49 59 44 55Z','@face') + line('M47 46 45 54 48 55','#edac71',1.15)
    + line('M59 32 58 39M57 48 55 55','#792f25',1.25);
  const scarf = path('M23 48 31 56 49 51 69 55 75 45 77 66 94 84 63 93 42 96 9 84 24 67Z','@wine',ink,2)
    + path('M26 53 45 66 56 61 41 65 35 60 49 54 68 58 73 53 69 65 50 75 62 66 44 70Z','#b54d2f')
    + path('M24 60 49 73 75 57 65 70 83 78 64 74 51 87 57 77 38 86 17 79 39 80 45 75 26 70Z','#381015')
    + line('M30 56 48 52 65 55M29 69 44 76M56 72 69 65M23 78 40 81','#eb8050',1.15)
    + path('M18 57 24 60 30 73 19 71 37 86 44 95 6 85Z','@blued',ink,1.6)
    + path('M78 54 68 71 84 66 55 93 95 85Z','@blued',ink,1.6)
    + line('M19 60 25 68 14 80M79 61 74 69 84 67','#b5bab3',1.1)
    + circle(73,81,6.7,'@gild',ink,1.3) + circle(73,81,4.3,'@blued',ink,.9)
    + line('M71 83 77 78',bright,1.4);
  return hood + face + scarf;
}

const drawings = { crest, sword, axe, shield, bow, none, leather, steel, flask, coin, map, book, bag, chest, campfire, bear, bandit,
  wolf: () => g('translate(-11 -13) scale(1.22)', wolfHead(false)) };

let serial = 0;
export function art(id) {
  const key = `etch${++serial}-`;
  const used = new Set();
  const content = Object.prototype.hasOwnProperty.call(drawings, id) ? drawings[id]() : '';
  const body = content.replace(/@(\w+)/g, (_, name) => {
    used.add(name);
    return `url(#${key}${name})`;
  });
  const defs = Array.from(used, name => paint(name,key)).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100%" height="100%" aria-hidden="true" stroke-linejoin="round" stroke-linecap="round"><defs>${defs}</defs>${body}</svg>`;
}
