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
for(const action of ['light','heavy'])for(const combo of [0,1,2]){rig.animate(1/60,{action,combo,progress:.5});assert(new THREE.Vector3(0,1,0).applyQuaternion(hand.quaternion).z<-.96);}
assert.equal(W.bounds.right-W.bounds.left,830);assert.equal(W.bounds.bottom-W.bounds.top,4100);
assert.equal(s.armor,'none');assert.equal(s.shield,false);assert.equal(s.weapon,'sword');
for(const e of g.enemies){assert(Number.isFinite(e.pos.x)&&Number.isFinite(e.pos.z));assert(e.pos.distanceTo(g.p)>40);}
for(const mesh of g.props)assert(Number.isFinite(mesh.position.length()));
g.keys.add('KeyW');advance(3.15);g.keys.clear();assert.equal(g.interact?.kind,'chest');act('use');advance(.65);assert.equal(s.armor,'leather');assert(s.shield);assert.equal(g.chests[0].t,1);
g.equip('shield');assert(!s.shield);g.equip('shield');g.equip('none');assert.equal(s.armor,'none');g.equip('leather');
console.log('Spawn -> walk -> open chest -> equip OK');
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
