// Exercise the packed game logic without a display or a saved game on disk.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const THREE=require('./vendor/three.min.js');
const page=fs.readFileSync('index.html','utf8');
const src=page.slice(page.indexOf('const modules={};'),page.indexOf("modules['main']="));
const noop=()=>{};
const canvas={getContext(){return new Proxy({createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)})},{get:(t,k)=>t[k]||noop})}};
const memory=new Map(),storage={getItem:k=>memory.get(k),setItem:(k,v)=>memory.set(k,v)};
const testMath=Object.create(Math);let seed=23;testMath.random=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
const lib=vm.runInNewContext(src+'\nmodules;',{THREE,Math:testMath,document:{createElement:()=>canvas},localStorage:storage,console});
const W=lib.world,scene=new THREE.Scene(),cam=new THREE.PerspectiveCamera(53,1.78,.05,550),g=lib.game.createGame(scene,cam),s=g.s;
function advance(seconds){for(let i=0;i<seconds*60&&!g.mode;i++)g.tick(1/60);}
const cpu=lib.software.softwareRenderer(canvas,()=>g);cpu.setDrawingBufferSize(480,270,1);
const renderAt=new Set([W.fires[0],g.enemies[0].pos,g.enemies[3].pos,g.enemies[6].pos]);
function at(o,d=1.55){
  g.p.set(o.x,W.floorY(o.x,o.z+d),o.z+d);g.camReset=true;g.tick(.016);
  if(renderAt.delete(o)){
    cpu.render(scene,cam);assert(cpu.info.render.triangles>1000);assert(cpu.info.render.calls>10);
    console.log('CPU render OK:',g.region,cpu.info.render.triangles);
  }
}
const act=g.tryAction;
for(const bad of ['bad json','null','{"owned":["sword"],"hp":100,"opened":null,"dead":null,"x":"x"}','{"weapon":"bad","armor":null,"x":9999,"z":1,"drop":true}']){
  const fixed=lib.game.loadSave(bad);assert.equal(fixed.weapon,'sword');assert.equal(fixed.armor,'none');assert.equal(fixed.x,0);assert(Array.isArray(fixed.opened)&&Array.isArray(fixed.dead));
}
const rig=lib.actors.makeHuman('hero'),hand=rig.root.getObjectByName('hand.R'),forearm=rig.root.getObjectByName('elbow.R');
assert.equal(rig.root.getObjectByName('sword').parent,hand);
let maxAngle=0;for(const speed of [0,4,7.45])for(let frame=0;frame<135;frame++){
  rig.animate(1/60,{speed});const dir=forearm.position.clone().sub(hand.position).normalize().applyQuaternion(hand.quaternion.clone().invert());
  maxAngle=Math.max(maxAngle,THREE.MathUtils.radToDeg(Math.acos(dir.z)));
  const blade=new THREE.Vector3(0,1,0).applyQuaternion(hand.quaternion);assert(blade.x>0&&blade.z<0);
}
console.log('Save recovery OK; largest wrist angle while moving:',maxAngle.toFixed(1));assert(maxAngle<48);
// At contact the first two light cuts come diagonally from above and to the side
// (blade points forward and down), the third light cut and the lunge are thrusts.
for(const [action,combo,cut] of [['light',0,true],['light',1,true],['light',2,false],['heavy',0,false],['lunge',0,false]]){
  rig.animate(1/60,{action,combo,progress:.5});const blade=new THREE.Vector3(0,1,0).applyQuaternion(hand.quaternion);
  if(cut){assert(blade.z<-.7&&blade.y<-.2,'diagonal cut '+combo+' '+blade.toArray().map(v=>v.toFixed(2)));}else{assert(blade.z<-.96,'thrust '+action+' '+blade.z.toFixed(2));}
}
// Axe: head-up carry, two hands on the haft without a shield, one hand with a
// shield. The light series, heavy slam and rush are chopping arcs, never thrusts.
const axeRig=lib.actors.makeHuman('hero');axeRig.equip('leather','axe',false);
function axePose(rig,state,steps=0){
  for(let i=0;i<steps;i++)rig.animate(1/60,state);rig.animate(0,state);
  const right=rig.root.getObjectByName('hand.R'),left=rig.root.getObjectByName('hand.L');
  const axis=new THREE.Vector3(0,1,0).applyQuaternion(right.quaternion),edge=new THREE.Vector3(1,0,0).applyQuaternion(right.quaternion);
  const off=left.position.clone().sub(right.position),along=off.dot(axis),perp=off.clone().addScaledVector(axis,-along).length();
  return {right,left,axis,edge,along,perp,headY:right.position.y+50*axis.y+12*edge.y};
}
let ax=axePose(axeRig,{action:'idle',progress:0});
assert(ax.axis.y>.4&&ax.headY>ax.right.position.y+8,'axe must be carried head-up');
assert(ax.perp<.05&&ax.along<-19&&ax.along>-25,'left hand must grip the haft below the right');
assert(ax.left.quaternion.angleTo(ax.right.quaternion)<.01,'left fist must follow the haft');
ax=axePose(axeRig,{action:'idle',progress:0,lock:true},40);
assert(ax.axis.y>.55&&ax.perp<.05,'two-handed guard must keep both hands on the haft');
for(const [action,combo] of [['light',0],['light',1],['light',2],['heavy',0],['lunge',0]]){
  ax=axePose(axeRig,{action,combo,progress:.5,lock:true});
  assert(ax.perp<.08,'axe '+action+' '+combo+' lost the second hand');
  assert(ax.axis.z>-.8,'axe '+action+' '+combo+' must not become a thrust');
  if(action==='heavy'||combo===2)assert(ax.axis.y<-.5&&ax.edge.y<-.5,'overhead axe blow must drive the head down');
  else assert(ax.edge.z<-.1&&ax.edge.y<-.5,'horizontal axe cut must lead with its edge');
}
const shieldAxe=lib.actors.makeHuman('hero');shieldAxe.equip('leather','axe',true);
ax=axePose(shieldAxe,{action:'idle',progress:0});
assert(ax.axis.y>.8&&ax.headY>ax.right.position.y+30&&ax.perp>10,'shielded axe must be carried upright in one hand');
ax=axePose(shieldAxe,{action:'idle',progress:0,block:true},40);
assert(ax.axis.y>.8&&ax.perp>10,'shielded axe must stay one-handed in guard');
ax=axePose(shieldAxe,{action:'light',progress:.5,combo:0});
assert(ax.perp>10&&ax.edge.z<-.1&&ax.axis.z>-.8,'one-handed axe chop');
ax=axePose(axeRig,{action:'idle',progress:0,lock:true});assert(ax.perp<.05);
axeRig.equip('leather','axe',true);ax=axePose(axeRig,{action:'idle',progress:0,lock:true});assert(ax.perp>10,'shield must release the second axe hand');
axeRig.equip('leather','axe',false);ax=axePose(axeRig,{action:'idle',progress:0,lock:true});assert(ax.perp<.05,'removing the shield must return the second hand to the haft');
console.log('Axe carry, two-handed grip, shield switch and chopping moves OK');
assert.equal(W.bounds.right-W.bounds.left,1660);assert.equal(W.bounds.bottom-W.bounds.top,4100);
assert.equal(s.armor,'none');assert.equal(s.shield,false);assert.equal(s.weapon,'sword');
for(const e of g.enemies){assert(Number.isFinite(e.pos.x)&&Number.isFinite(e.pos.z));assert(e.pos.distanceTo(g.p)>40);}
assert(g.enemies.filter(e=>e.kind==='wolf').length>=20);assert(g.enemies.filter(e=>e.kind==='bear').length>=15);
for(const mesh of g.props)assert(Number.isFinite(mesh.position.length()));
g.keys.add('KeyW');advance(3.15);g.keys.clear();assert.equal(g.interact?.kind,'chest');act('use');advance(.65);assert.equal(s.armor,'leather');assert(s.shield);assert.equal(g.chests[0].t,1);
g.equip('shield');assert(!s.shield);g.equip('shield');g.equip('none');assert.equal(s.armor,'none');g.equip('leather');
console.log('Spawn -> walk -> open chest -> equip OK');
// Striking from the guard lowers the shield into the combat stance for the swing;
// the block itself is off during the strike and returns if the button is still held.
g.stamina=100;g.keys.add('KeyK');for(let i=0;i<8;i++)g.tick(1/60);assert(g.block);
act('light');assert(!g.block);assert.equal(g.action,'light');assert(g.keys.has('KeyK'));assert.equal(g.stamina,82);
g.tick(1/60);assert(!g.block);assert(g.combat);
advance(.65);assert.equal(g.action,'idle');assert(g.block);
act('heavy');assert(!g.block);assert.equal(g.action,'light');assert(g.keys.has('KeyK'));assert.equal(g.stamina,64);
advance(.65);assert.equal(g.action,'idle');assert(g.block);
g.keys.delete('KeyK');g.tick(1/60);assert(!g.block);advance(.3);assert(!g.combat);
console.log('Strike from block, shield stays in guard, block returns OK');
// Lunge out of a sprint: costs 22, thrusts ~2.2 m forward along the run.
g.p.set(0,W.floorY(0,0),0);g.keys.clear();g.stamina=100;g.tick(1/60);
g.keys.add('KeyW');g.keys.add('ShiftLeft');for(let i=0;i<12;i++)g.tick(1/60);
g.keys.delete('KeyW');g.keys.delete('ShiftLeft');
let st=g.stamina,z0=g.p.z;act('heavy');assert.equal(g.action,'lunge');assert.equal(g.combo,0);assert.equal(st-g.stamina,22);
advance(.9);assert.equal(g.action,'idle');assert(z0-g.p.z>1.9&&z0-g.p.z<2.4);
// Once the sprint window has passed a plain strike is made instead.
g.stamina=100;g.keys.add('KeyW');g.keys.add('ShiftLeft');for(let i=0;i<12;i++)g.tick(1/60);
g.keys.delete('KeyW');g.keys.delete('ShiftLeft');advance(.45);act('light');assert.equal(g.action,'light');advance(.65);assert.equal(g.action,'idle');
// Attacking out of a roll (buffered during it or pressed right after) also lunges.
g.stamina=100;g.keys.clear();g.p.set(0,W.floorY(0,0),0);g.tick(1/60);
act('roll');for(let i=0;i<12;i++)g.tick(1/60);act('light');
for(let i=0;i<60&&g.action==='roll';i++)g.tick(1/60);
assert.equal(g.action,'lunge');advance(.9);assert.equal(g.action,'idle');
g.stamina=100;act('roll');while(g.action==='roll')g.tick(1/60);assert.equal(g.action,'idle');
let rollZ=g.p.z;act('light');assert.equal(g.action,'lunge');advance(.9);assert.equal(g.action,'idle');assert(rollZ-g.p.z>1.9&&rollZ-g.p.z<2.4);
console.log('Lunge after sprint and after roll OK');
act('roll');advance(.45);assert(g.stamina<100);advance(1.6);assert.equal(g.action,'idle');
at(W.fires[0]);act('use');assert.equal(s.checkpoint,0);advance(1.1);
at(g.enemies[0].pos);act('lock');assert(g.lock);act('heavy');advance(1.1);assert(g.enemies[0].hp===0);assert(s.coins>0);console.log('Roll, rest, target, kill wolf OK');
at(g.enemies[3].pos);advance(35);assert.equal(g.mode,'death');assert(s.drop);g.respawn();advance(.16);assert.equal(s.hp,100);assert(lib.game.dist(g.p,W.fires[0])<3);assert.equal(s.armor,'leather');console.log('Bear attacks, death, drop, respawn OK');
at(g.chests[2]);act('use');assert.equal(s.weapon,'axe');at(g.chests[1]);act('use');assert.equal(s.armor,'steel');g.equip('sword');g.equip('axe');
let shot=false;const archer=g.enemies[6];at(archer.pos,8);for(let i=0;i<150;i++){g.tick(1/60);if(g.arrows.length)shot=true;}assert(shot);console.log('Axe, steel and archer shots OK');
for(let e of g.enemies.filter(x=>x.group==='camp')){
  for(let n=0;e.hp&&n<6;n++){
    while(g.action!=='idle'&&s.hp&&!g.mode)advance(.05);
    g.lock=e;at(e.pos,1.38);g.stamina=100;s.hp=100;act('heavy');advance(1.23);
  }
  assert.equal(e.hp,0);
}
advance(1);assert(s.won);assert.equal(g.mode,'victory');assert(JSON.parse(memory.get('ford.warrior.3')).won);console.log('Cleared camp, victory and autosave OK');
