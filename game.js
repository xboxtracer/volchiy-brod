import * as THREE from 'three';
import {makeHuman} from './actors.js';
import {makeBeast,makeChest,makeSign,makeTent,makeCampfire,makeBarricade,makeTower,makeBarrel,makeCart} from './props.js';
import {floorY,road,bounds,campZ,campX,boxes,fires,region,sign,edge,makeWorld} from './world.js';

export const names={none:'Льняная рубаха',leather:'Доспех следопыта',steel:'Латы стражника',sword:'Дорожный меч',axe:'Бородатый топор',shield:'Щит дозорного',flask:'Травяной настой',coin:'Серебро',wolf:'Серый волк',bear:'Бурый медведь',bandit:'Разбойник',archer:'Лучник'};
const {sin,cos,abs,min,max,atan2,hypot,PI}=Math;
const clamp=THREE.MathUtils.clamp,V=THREE.Vector3;
export const dist=(a,b)=>hypot(a.x-b.x,a.z-b.z);
export const angle=(a,b)=>atan2(a.x-b.x,a.z-b.z);
export const wrap=a=>atan2(sin(a),cos(a));
const turn=(a,b,f)=>a+wrap(b-a)*min(1,f);
const saveKey='ford.warrior.3';
const defaults=()=>({armor:'none',weapon:'sword',shield:false,owned:['none','sword','flask'],coins:0,opened:[],checkpoint:-1,dead:[],hp:100,flasks:3,won:false,x:0,z:0,drop:null});
export function loadSave(raw){
  const s=defaults();let v;
  try{v=JSON.parse(raw);}catch{return s;}
  if(!v||typeof v!=='object')return s;
  const valid=(n,lo,hi)=>Number.isFinite(n)&&n>=lo&&n<=hi;
  const ids=(xs,n)=>Array.isArray(xs)?[...new Set(xs.filter(i=>Number.isInteger(i)&&i>=0&&i<n))]:[];
  s.opened=ids(v.opened,boxes.length);s.dead=ids(v.dead,8+(fires.length-3)*2);
  s.won=v.won===true;
  if(s.won)for(let i=4;i<8;i++)if(!s.dead.includes(i))s.dead.push(i);
  if(valid(v.hp,1,100))s.hp=Math.ceil(v.hp);
  if(valid(v.x,bounds.left,bounds.right)&&valid(v.z,bounds.top,bounds.bottom)){s.x=v.x;s.z=v.z;}
  if(valid(v.flasks,0,3))s.flasks=Math.floor(v.flasks);
  if(Number.isInteger(v.checkpoint)&&valid(v.checkpoint,-1,fires.length-1))s.checkpoint=v.checkpoint;
  if(valid(v.coins,0,Number.MAX_SAFE_INTEGER))s.coins=Math.floor(v.coins);
  if(v.drop&&valid(v.drop.x,bounds.left,bounds.right)&&valid(v.drop.z,bounds.top,bounds.bottom)&&valid(v.drop.amount,1,Number.MAX_SAFE_INTEGER))s.drop={x:v.drop.x,z:v.drop.z,kind:'drop',amount:Math.floor(v.drop.amount)};
  for(const [id,i] of [['leather',0],['shield',0],['steel',1],['axe',2]])if(s.opened.includes(i)||Array.isArray(v.owned)&&v.owned.includes(id))s.owned.push(id);
  if(s.owned.includes(v.armor)&&['steel','leather'].includes(v.armor))s.armor=v.armor;
  if(s.owned.includes('axe')&&v.weapon==='axe')s.weapon='axe';
  s.shield=v.shield===true&&s.owned.includes('shield');return s;
}
export function createGame(scene,camera,fast=false){
  const world=makeWorld(scene,fast),keys=new Set(), obstacles=[],props=[],enemies=[],arrows=[],particles=[];
  let save=defaults();try{save=loadSave(localStorage.getItem(saveKey));}catch{}
  const player=makeHuman(),p=player.root.position;scene.add(player.root);p.set(save.x,floorY(save.x,save.z),save.z);player.equip(save.armor,save.weapon,save.shield);
  const g={s:save,world,keys,player,p,props,enemies,arrows,stamina:100,time:0,mode:'',yaw:0,pitch:.22,zoom:4.25,lock:null,target:null,interact:null,action:'idle',progress:0,block:false,combat:false,speed:0,combo:0,notice:null,flash:0,shake:0,camReset:true,region:region(p.x,p.z),notify(text,icon,life=2.65){g.notice={text,icon,end:g.time+life};},spinning:0};
  const s=save;
  let heading=0,rest=0,comboT=0,actLength=0,delay=0,spent=false,activeHit=false,rollDir=0,queued='',bufferT=0,inv=0,autoSave=0,nearby=[],menuQueued='',respawnT=0,runT=0,rollT=0,stanceT=0;
  const marker=new THREE.Mesh(new THREE.RingGeometry(.18,.25,20),new THREE.MeshBasicMaterial({color:0xe3ba69,side:THREE.DoubleSide}));marker.rotation.x=-PI/2;scene.add(marker);
  function persist(){if(!s.hp)return;try{localStorage.setItem(saveKey,JSON.stringify({...s,x:p.x,z:p.z,dead:enemies.filter(e=>!e.hp).map(e=>e.id)}));}catch{}}
  function prop(mesh,x,z,w=0,h=1,a=0){let y=floorY(x,z);mesh.position.set(x,y-.035,z);mesh.rotation.y=a;scene.add(mesh);props.push(mesh);if(w)obstacles.push({x,z,w,h,y});return mesh;}
  const chests=boxes.map((b,i)=>{const m=prop(makeChest(),b.x,b.z,.77,1,i===0?.3:0),opened=s.opened.includes(i);m.userData.open(+opened);return {...b,i,kind:'chest',m,t:+opened};});
  const camps=fires.map((f,i)=>({...f,i,kind:'fire',m:prop(makeCampfire(),f.x,f.z,.77,1.5)}));
  const glow=new THREE.PointLight(0xff8229,0,7,1.6);scene.add(glow);
  prop(makeSign(),sign.x,sign.z,.2,2.9,-.27);
  for(const [x,z,a]of [[-7,-6,.55],[0,-9,.02],[8,1,-1.32],[-8,4,1.88]])prop(makeTent(),campX+x,campZ+z,1.94,3,a);
  prop(makeTower(),campX+9,campZ+8,1.7,7.7,-.37);prop(makeCart(),campX-5,campZ+9,1.15,1.5,-1.12);
  for(const [x,z]of [[-5,2],[-5.8,2.7],[6,-6],[6.2,-5],[7,6],[-4,-7]])prop(makeBarrel(),campX+x,campZ+z,.38,1);
  for(let side of [-1,1])for(let i=0;i<3;i++){
    let x=campX+side*(4+3.84*i),z=campZ+12.4-i*.32;prop(makeBarricade(),x,z,0,2,.09*side);
    for(let j=-2;j<=2;j++)obstacles.push({x:x+j*.82,z,w:.42,h:2,y:floorY(x,z)});
  }
  const stash=prop(makeBarrel(),boxes[2].x+1.2,boxes[2].z+.5,.42,1);prop(makeCart(),boxes[2].x+2.9,boxes[2].z-.2,1.28,1.55,.6);
  for(let i=3;i<camps.length;i++){let f=camps[i];prop(makeSign(),f.x-2,f.z,.21,3);if(i%2)prop(makeTent(),f.x+4,f.z-3,1.8,3,-.55);}
  function actor(kind,x,z,group){
    const animal=kind==='wolf'||kind==='bear',rig=animal?makeBeast(kind):makeHuman(kind),maxHp={wolf:48,bear:194,bandit:83,archer:61}[kind],id=enemies.length;
    const e={kind,id,rig,root:rig.root,home:{x,z},group,maxHp,w:kind==='bear'?.73:animal?.43:.39,pos:rig.root.position,phase:0};
    enemies.push(e);scene.add(e.root);reset(e,s.dead.includes(id));return e;
  }
  function reset(e,dead=false){e.pos.set(e.home.x,floorY(e.home.x,e.home.z),e.home.z);e.root.rotation.y=PI;Object.assign(e,{hp:dead?0:e.maxHp,action:dead?'dead':'idle',cool:.48+e.id%3*.29,progress:dead?1:0,dur:1,speed:0,aggro:false,stun:0,hurt:0,life:0});e.rig.animate(0,e);}
  for(let [x,z] of [[-1,-57],[2.5,-62],[-1.8,-66]])actor('wolf',road(z)+x,z,'wolves');
  actor('bear',road(-98)+8,-98,'bear');
  for(let [kind,x,z] of [['bandit',-2,10],['bandit',4,3],['archer',-5,-2],['archer',3,-6]])actor(kind,campX+x,campZ+z,'camp');
  for(let i=3;i<camps.length;i++){
    const z=camps[i].z+38;actor(i%3===0?'bear':i%2?'bandit':'wolf',road(z),z,'north'+i);if(i%3!==0)actor(i%2?'archer':'wolf',road(z-4)+2,z-4,'north'+i);
  }
  // Extra beasts in the thicket and bear hollow, plus packs roaming the wide forest on both flanks.
  for(const [kind,dx,z] of [
    ['wolf',-34,-50],['wolf',22,-56],['wolf',-38,-64],['wolf',34,-70],['wolf',-52,-76],['wolf',58,-60],
    ['bear',-26,-92],['bear',38,-96],['bear',-44,-108],['bear',62,-104],['bear',-70,-90],
    ['wolf',-90,-160],['wolf',110,-250],['wolf',-160,-430],['wolf',230,-640],['wolf',-320,-820],['wolf',380,-1100],['wolf',-520,-1320],['wolf',640,-1640],['wolf',-680,-1980],
    ['bear',150,-320],['bear',-240,-560],['bear',420,-900],['bear',-480,-1250],['bear',600,-1700],['bear',-720,-2100],['bear',350,-2600],['bear',-450,-3100],['bear',700,-3500],
  ])actor(kind,road(z)+dx,z,'wild');
  const arrowGeo=new THREE.CylinderGeometry(.017,.029,.94,5),arrowMat=new THREE.MeshStandardMaterial({color:'#795234'}),chipGeo=new THREE.TetrahedronGeometry(.05);
  const hitMat=new THREE.MeshBasicMaterial({color:'#eaa755'}),bloodMat=new THREE.MeshBasicMaterial({color:'#7c2213'});
  function spark(at,metal=false){for(let i=0;i<11;i++){
    let mesh=new THREE.Mesh(chipGeo,metal?hitMat:bloodMat);mesh.position.copy(at);mesh.position.y+=.9;mesh.scale.set(.61,1.31,.59);let v=new V((Math.random()-.5)*4,Math.random()*3,(Math.random()-.5)*4);scene.add(mesh);particles.push({mesh,v,t:.18+Math.random()*.29});}}
  function collide(q,r,other){let dx=q.x-other.x,dz=q.z-other.z,range=r+other.w;if(abs(dx)>range||abs(dz)>range)return;let d=hypot(dx,dz);if(d<range){let a=d<.00001?.5:atan2(dx,dz);q.x+=sin(a)*(range-d);q.z+=cos(a)*(range-d);}}
  function move(q,a,l,r,self=null){
    q.x-=sin(a)*l;q.z-=cos(a)*l;
    for(const o of world.solid)collide(q,r,o);for(const o of obstacles)collide(q,r,o);
    for(const e of nearby)if(e.hp&&e!==self)collide(q,r,{x:e.pos.x,z:e.pos.z,w:e.w});if(self)collide(q,r,{x:p.x,z:p.z,w:.34});
    q.x=clamp(q.x,bounds.left,bounds.right);q.z=clamp(q.z,bounds.top,bounds.bottom);q.y=floorY(q.x,q.z);
  }
  function spend(n){g.stamina=max(0,g.stamina-n);delay=.68;if(!g.stamina)spent=true;}
  function action(type,len){g.action=type;g.progress=0;actLength=len;activeHit=false;g.block=false;}
  function axes(){let f=+keys.has('KeyW')-keys.has('KeyS'),x=+keys.has('KeyD')-keys.has('KeyA');return f||x?g.yaw+atan2(-x,f):null;}
  function nearest(range=18,frontal=true){let best=null,score=Infinity;for(let e of nearby){if(!e.hp)continue;let d=dist(e.pos,p),a=abs(wrap(angle(p,e.pos)-g.yaw)),s=d+a*2;if(d<range&&s<score&&(!frontal||a<1.37)){best=e;score=s;}}return best;}
  function tryAction(a){
    if(g.mode||!s.hp)return;
    if(a==='lock'){g.lock=g.lock?null:nearest(24)||nearest(8,false);return;}
    if(a==='use'){use();return;}
    if(g.action!=='idle'){if(g.progress>(g.action==='roll'?.08:.43)){queued=a;bufferT=g.action==='roll'?1.3:.4;}return;}
    const axe=s.weapon==='axe',steel=s.armor==='steel';
    // While the block button is held the guard can still throw a strike: the
    // shield lowers into the fighting stance for the swing and rises again when
    // the strike ends if the button is still down.
    const guarding=s.shield&&(keys.has('Mouse2')||keys.has('KeyK'))&&!spent;
    // Attacking out of a sprint or straight out of a roll becomes a fencing
    // lunge; if the stamina left is only enough for a plain swing, fall back to it.
    const lungeCost=axe?28:22;
    const lunge=(a==='light'||a==='heavy')&&!guarding&&(runT>0||rollT>0)&&g.stamina>=lungeCost;
    if(lunge)a='lunge';
    let cost={light:axe?24:18,heavy:axe?39:32,lunge:lungeCost,roll:steel?32:23,heal:0,parry:14}[a];
    if(cost==null||g.stamina<cost)return;
    if(a==='heal'){if(!s.flasks||s.hp>=100){g.notify(!s.flasks?'Настой закончился. Найдите костёр.':'Здоровье полное','flask',1.5);return;}action(a,1.16);}
    if(a==='parry'){if(!s.shield){g.notify('Для парирования нужен щит','shield',1.7);return;}action(a,.65);}
    if(a==='roll'){rollDir=axes()??heading;heading=rollDir;action(a,steel?.81:.66);}
    if(a==='lunge'){
      // Aim at the locked or nearest enemy ahead, otherwise carry on along the
      // current movement (or the direction the roll finished in).
      runT=rollT=0;
      const target=g.lock||nearest(4.6)||nearest(2.6,false);
      heading=target?angle(p,target.pos):axes()??heading;
      g.combo=0;comboT=0;action('lunge',.82*(axe?1.1:1));
    }
    if(a==='light'||a==='heavy'){
      if(guarding){if(a==='heavy'){a='light';cost=axe?24:18;}comboT=0;stanceT=.72;}
      let target=g.lock||nearest(3.6)||nearest(2.1,false);heading=target?angle(p,target.pos):axes()??g.yaw;
      g.combo=comboT>0&&a==='light'?(g.combo+1)%3:0;comboT=1.22;action(a,(a==='light'?.59:1.01)*(axe?1.18:1));
    }
    if(cost)spend(cost);
  }
  function equip(id){if(!s.owned.includes(id)||g.action!=='idle')return false;
    if(id==='shield')s.shield=!s.shield;else if(['sword','axe'].includes(id))s.weapon=id;else if(['leather','steel','none'].includes(id))s.armor=id===s.armor?'none':id;else return false;
    player.equip(s.armor,s.weapon,s.shield);persist();return true;
  }
  const campLeft=()=>enemies.filter(e=>e.group==='camp'&&e.hp).length;
  function objective(){if(!s.opened.includes(0))return [chests[0],'Сундук у тропы'];if(!s.won)return [{x:campX,z:campZ},`Разбойничий стан · ${4-campLeft()} / 4`];if(!s.opened.includes(1))return [chests[1],'Трофеи стражника'];return [null,'Тракт свободен'];}
  function use(){
    if(g.action!=='idle'||!g.interact)return;
    let o=g.interact;
    if(o.kind==='chest'){
      if(s.opened.includes(o.i))return;s.opened.push(o.i);
      let loot=o.item==='leather'?['leather','shield']:o.item==='cache'?[]:[o.item];s.owned.push(...loot);
      if(o.item==='leather'){s.armor='leather';s.shield=true;}if(o.item==='steel')s.armor='steel';if(o.item==='axe')s.weapon='axe';
      if(!loot.length){s.coins+=50;s.flasks=min(s.flasks+1,3);}
      player.equip(s.armor,s.weapon,s.shield);g.notify(loot.length?loot.map(x=>names[x]).join('  ·  '):'Припасы  ·  50 серебра',loot[0]||'coin',4);
    }else if(o.kind==='fire'){
      if(nearby.some(e=>e.hp&&e.aggro&&dist(p,e.pos)<17)){g.notify('Сначала оторвитесь от врагов','campfire',1.75);return;}
      s.checkpoint=o.i;s.flasks=3;s.hp=100;g.stamina=100;rest=1.05;for(let e of enemies)if(!(s.won&&e.group==='camp'))reset(e);clearArrows();g.lock=null;g.notify('Привал  ·  запас настоя восстановлен','campfire');
    }else if(o.kind==='drop'){s.coins+=s.drop.amount;g.notify('Возвращено серебро · '+s.drop.amount,'coin');s.drop=null;}
    g.interact=null;persist();
  }
  function hurtPlayer(n,source,ranged=false){
    if(!s.hp||inv>0||g.action==='roll'&&g.progress>.075&&g.progress<.74)return;
    const front=abs(wrap(angle(p,source.pos)-heading))<1.43;
    if(front&&g.action==='parry'&&g.progress>.09&&g.progress<.62){if(!ranged){foeAction(source,'hurt',1.9);source.stun=1.8;}spark(p,true);g.shake=.064;inv=.32;return;}
    if(g.block&&front){spark(p,true);spend(n*1.17);g.shake=.03;if(g.stamina>0)return;action('hurt',.93);}
    else if(g.action!=='heavy'||g.progress<.24)action('hurt',.39);
    n=Math.ceil(n*({none:1,leather:.76,steel:.54}[s.armor]));s.hp=max(0,s.hp-n);g.flash=.52;g.shake=.11;inv=.49;spark(p);queued='';
    if(s.hp===0){s.drop=s.coins?{kind:'drop',x:p.x,z:p.z,amount:s.coins}:null;s.coins=0;action('dead',1.22);g.lock=null;g.notice=null;respawnT=1.62;}
  }
  function respawn(){
    const o=camps[s.checkpoint]||{x:0,z:-2};p.set(o.x,floorY(o.x,o.z+2),o.z+2);s.hp=100;s.flasks=3;g.stamina=100;g.block=false;g.lock=null;g.shake=0;runT=rollT=stanceT=0;action('idle',1);inv=1.8;
    for(const e of enemies)reset(e,s.won&&e.group==='camp');clearArrows();g.camReset=true;heading=g.yaw=0;g.pitch=.22;g.mode='';persist();
  }
  function strike(){let heavy=g.action==='heavy',lunge=g.action==='lunge',axe=s.weapon==='axe';
    for(let e of nearby){let d=dist(p,e.pos);if(!e.hp||d>e.w+(lunge?2.3:heavy?2.32:1.95)||abs(wrap(angle(p,e.pos)-heading))>(lunge?.9:heavy?1.12:1.41))continue;
      const damage=Math.round((axe?37:27)*(lunge?1.42:heavy?1.81:1)*(e.stun>0?2:g.combo===2?1.25:1));e.hp=max(0,e.hp-damage);e.aggro=true;e.hurt=.47;e.damage=damage;e.stun=0;g.shake=.05;spark(e.pos);
      if(!e.hp){foeAction(e,'dead',.95);e.life=0;if(g.lock===e)g.lock=null;s.coins+=e.kind==='bear'?62:e.kind==='wolf'?9:24;
        if(e.group==='camp'&&!campLeft()&&!s.won){s.won=true;g.notify('Северный тракт свободен','crest',5);menuQueued='victory';}
        persist();
      }else if((heavy||lunge||e.kind!=='bear')&&!(e.action==='heavy'&&e.progress>.34))foeAction(e,'hurt',lunge?.72:heavy?.64:.35);
    }
  }
  function tickHero(dt){
    let a=axes(),running=(keys.has('ShiftLeft')||keys.has('ShiftRight'))&&a!==null&&!spent&&g.stamina>0;
    inv-=dt;delay-=dt;comboT-=dt;bufferT-=dt;rest-=dt;runT-=dt;rollT-=dt;stanceT-=dt;g.shake*=Math.exp(-12*dt);g.flash=max(0,g.flash-dt);
    if(!s.hp){g.progress=min(1,g.progress+dt/actLength);g.speed=0;respawnT-=dt;if(respawnT<0)g.mode='death';player.animate(dt,g);return;}
    if(g.lock&&(!g.lock.hp||dist(g.lock.pos,p)>30))g.lock=null;
    if(g.lock){g.yaw=turn(g.yaw,angle(p,g.lock.pos),dt*9);g.pitch=THREE.MathUtils.lerp(g.pitch,.28,min(1,dt*5));}
    if(keys.has('ArrowLeft'))g.yaw+=dt*2.3;if(keys.has('ArrowRight'))g.yaw-=dt*2.3;
    if(keys.has('ArrowUp'))g.pitch-=dt;if(keys.has('ArrowDown'))g.pitch+=dt;g.pitch=clamp(g.pitch,-.18,.96);
    g.block=g.action==='idle'&&s.shield&&(keys.has('Mouse2')||keys.has('KeyK'))&&!spent;
    g.combat=stanceT>0;
    g.speed=0;
    if(g.action!=='idle'){
      g.progress=min(1,g.progress+dt/actLength);
      if(g.action==='roll')move(p,rollDir,dt*(s.armor==='steel'?4.2:5.8)*sin(PI*g.progress)*1.38,.34);
      if(g.action==='lunge'&&g.progress>.05&&g.progress<.57){
        // Explosive start, then the body settles onto the planted front foot;
        // the whole thrust covers 2.2 m.
        const x=(g.progress-.05)/.52;
        move(p,heading,dt*(2.2*PI/(1.04*actLength))*sin(PI*x),.34);
      }
      if((g.action==='light'||g.action==='heavy')&&g.progress>.23&&g.progress<.55)move(p,heading,dt*1.65,.34);
      if(!activeHit&&g.progress>=.5){activeHit=true;if(g.action==='light'||g.action==='heavy'||g.action==='lunge')strike();if(g.action==='heal'){s.flasks--;s.hp=min(100,s.hp+56);persist();}}
      if(g.progress>=1){if(g.action==='roll')rollT=.62;g.action='idle';g.progress=0;if(bufferT>0&&queued)tryAction(queued);queued='';}
    }else{
      if(a!==null&&rest<0){let velocity=(g.block?1.81:running?7.45:3.96)*(edge(p.x,p.z)<0?.56:1)*(s.armor==='steel'?.9:1);g.speed=velocity;move(p,a,velocity*dt,.34);if(running&&!g.block){runT=.34;spend(dt*12.2);}}
      if(g.lock||g.block||a!==null)heading=turn(heading,g.lock||g.block?g.yaw:a,dt*14);
    }
    if(delay<=0&&g.action==='idle'){g.stamina=min(100,g.stamina+dt*(g.block?12:32));if(g.stamina>28)spent=false;}
    player.root.rotation.y=heading;player.animate(dt,g);
  }
  function foeAction(e,a,d){e.action=a;e.dur=d;e.progress=0;e.didHit=false;e.speed=0;}
  function shoot(e){const mesh=new THREE.Mesh(arrowGeo,arrowMat);mesh.position.copy(e.pos);mesh.position.y+=1.45;const v=p.clone().add(new V(0,1,0)).sub(mesh.position).normalize().multiplyScalar(19);mesh.quaternion.setFromUnitVectors(new V(0,1,0),v.clone().normalize());arrows.push({mesh,v,owner:e,t:2});scene.add(mesh);}
  function clearArrows(){for(let a of arrows)scene.remove(a.mesh);arrows.length=0;}
  function tickEnemy(e,dt){
    let d=dist(e.pos,p),k=e.kind,wolf=k==='wolf',bear=k==='bear',archer=k==='archer',a=angle(e.pos,p),reach=bear?2.6:wolf?1.86:1.94;
    e.hurt-=dt;e.cool-=dt;e.stun-=dt;e.speed=0;
    if(!e.hp){e.life+=dt;e.progress=min(1,e.progress+dt/e.dur);if(e.life>12)e.root.visible=false;else e.rig.animate(dt,e);return;}
    if(d<(archer?19:bear?11:13.5))e.aggro=true;
    if(d>34||dist(e.home,e.pos)>44)e.aggro=false;
    if(e.action!=='idle'){
      e.progress=min(1,e.progress+dt/e.dur);
      if(e.action!=='hurt'){
        if(e.progress<.28)e.root.rotation.y=turn(e.root.rotation.y,a,dt*9);
        if((wolf||bear)&&e.progress>.28&&e.progress<.51)move(e.pos,e.root.rotation.y,dt*(wolf?3.1:1.38),e.w,e);
        if(e.progress>=.5&&!e.didHit){e.didHit=true;if(e.action==='shoot'){shoot(e);}else if(d<reach+.52&&abs(wrap(a-e.root.rotation.y))<1.32)hurtPlayer((bear?32:wolf?16:21)*(e.action==='heavy'?1.32:1),e);}
      }
      if(e.progress>=1){e.action='idle';e.cool=.34+Math.random()*(wolf?.93:archer?1.2:.66);e.progress=0;}
    }else if(e.aggro){
      e.root.rotation.y=turn(e.root.rotation.y,a,dt*8);
      if(e.cool<=0&&((archer&&d<21)||d<reach+(wolf?.52:.1))){let heavy=!archer&&!wolf&&Math.random()<.39;foeAction(e,archer?'shoot':heavy?'heavy':'light',archer?1.84:heavy?1.5:bear?1.24:wolf?.93:1.08);}
      else if(d>(archer?16:reach-.21)||archer&&d<6){let v=archer&&d<6?-1.69:wolf?4.73:bear?3.97:3.11;let flank=wolf&&d>4?.21*(e.id%3-1):0;e.speed=abs(v);move(e.pos,a+flank,dt*v,e.w,e);}
    }else{
      const home={x:e.home.x+sin(g.time*.5+e.id)*1.53,z:e.home.z+cos(g.time*.42+e.id)*1.1};
      if(dist(home,e.pos)>.41){let b=angle(e.pos,home);e.root.rotation.y=turn(e.root.rotation.y,b,dt*4);e.speed=1;move(e.pos,b,dt,e.w,e);}
    }
    e.rig.animate(dt,e);
  }
  function effects(dt){
    for(let list of [particles,arrows])for(let i=list.length-1;i>=0;i--){let o=list[i];o.t-=dt;o.mesh.position.addScaledVector(o.v,dt);let q=o.mesh.position;
      if(list===arrows){if(hypot(q.x-p.x,q.z-p.z,q.y-p.y-1)<.62){hurtPlayer(17,o.owner,true);o.t=0;}
        if(q.y<floorY(q.x,q.z)||obstacles.some(b=>q.y<b.y+b.h&&dist(b,q)<b.w)||world.solid.some(b=>q.y<b.y+b.h&&dist(b,q)<b.w))o.t=0;
      }else{o.v.y-=8*dt;o.mesh.scale.multiplyScalar(Math.exp(-dt*3));}
      if(o.t<=0){scene.remove(o.mesh);list.splice(i,1);}
    }
  }
  function decorations(dt){
    g.interact=null;let reach=2.76;glow.intensity=0;
    for(let m of props)m.visible=dist(m.position,p)<85;
    for(let o of [...chests,...camps,...(s.drop?[s.drop]:[])]){
      let d=dist(o,p);if(o.kind==='chest'&&s.opened.includes(o.i)){if(o.t<1){o.t=min(1,o.t+dt*2);o.m.userData.open(o.t);}continue;}
      if(o.kind==='fire'&&d<45){o.m.userData.tick(g.time);if(d<15){glow.position.copy(o.m.position);glow.position.y+=1;glow.intensity=4.3+sin(g.time*9)*.42;}}
      if(d<reach){reach=d;g.interact=o;}
    }
    marker.visible=!!s.drop;if(s.drop)marker.position.set(s.drop.x,floorY(s.drop.x,s.drop.z)+.12,s.drop.z);
  }
  function follow(dt){
    let target=new V(p.x,p.y+1.41,p.z),horizontal=cos(g.pitch),v=new V(sin(g.yaw)*horizontal,sin(g.pitch),cos(g.yaw)*horizontal);
    let l=g.zoom;
    for(let o of [world.solid,obstacles])for(let b of o){let x=b.x-p.x,z=b.z-p.z,d=(x*v.x+z*v.z)/horizontal;if(d<.6||d>l+.5||b.h+b.y<target.y+d*v.y)continue;if(abs(v.z*x-v.x*z)/horizontal<b.w+.19)l=max(.97,d-b.w-.28);}
    const pos=target.clone().addScaledVector(v,l);pos.y=max(pos.y,floorY(pos.x,pos.z)+.34);let rate=g.camReset||l<g.zoom?1:1-Math.exp(-dt*22);camera.position.lerp(pos,rate);g.camReset=false;
    camera.lookAt(target.x+(Math.random()-.5)*g.shake,target.y+(Math.random()-.5)*g.shake,target.z);camera.updateMatrixWorld();
  }
  function tick(dt,visual=true,frameTime=dt){
    g.time+=dt;
    if(visual){world.update(p.x,p.z,g.time);nearby.length=0;for(const e of enemies){const dx=e.pos.x-p.x,dz=e.pos.z-p.z,d2=dx*dx+dz*dz;e.root.visible=d2<3600&&(e.hp>0||e.life<12);if(d2<2704)nearby.push(e);}}
    tickHero(dt);if(s.hp){for(let e of nearby)tickEnemy(e,dt);effects(dt);}
    if(visual){decorations(frameTime);g.region=region(p.x,p.z);follow(frameTime);}
    g.aggro=nearby.some(e=>e.hp&&e.aggro);
    if(menuQueued&&g.action==='idle'&&!g.aggro){g.mode=menuQueued;menuQueued='';}
    if(g.time>autoSave){persist();autoSave=g.time+5;}
  }
  function clear(){keys.clear();queued='';g.block=false;runT=rollT=stanceT=0;}
  function newRun(){g.restarting=true;try{localStorage.removeItem(saveKey);}catch{}location.reload();}
  Object.assign(g,{tick,tryAction,equip,respawn,persist,newRun,objective,clear,chests,camps});
  tick(0);return g;
}
