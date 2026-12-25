import * as THREE from 'three';
import {createGame} from './game.js';
import {createUI} from './ui.js';
import {softwareRenderer} from './software.js';

const canvas=document.getElementById('game'),loader=document.getElementById('load');
const started=performance.now();
const read=(k,def)=>{try{return localStorage.getItem(k)??def;}catch{return def;}};
const store=(k,v)=>{try{localStorage.setItem(k,v);}catch{}};
const paint=()=>new Promise(resolve=>requestAnimationFrame(resolve));
let stage='Запуск',lost=false,failed=false,game,renderer,readyAt=0;
let surface=canvas,backend='',reason='',framesDrawn=0,shaderError=false;
// Never request two different context types on the same canvas. Keep the original
// element as the input target so pointer lock and all existing listeners survive.
let requested=location.hash==='#cpu'?'cpu':'auto';
try{if(sessionStorage.getItem('ford.renderer')==='cpu')requested='cpu';}catch{}
function restart(cpu){
  game?.persist();
  try{sessionStorage.setItem('ford.renderer',cpu?'cpu':'auto');}catch{}
  if(!cpu&&location.hash==='#cpu')location.hash='';
  if(cpu)location.hash='cpu';
  location.reload();
}
function status(text){stage=text;loader.hidden=false;loader.querySelector('b').textContent=text;}
function recovery(text){
  if(document.pointerLockElement)document.exitPointerLock();
  status(text);if(loader.querySelector('button'))return;
  const b=document.createElement('button');b.className='primary';b.style.cssText='font-size:16px;margin:20px auto';b.textContent='Перезапустить без WebGL';
  b.onclick=()=>restart(true);loader.appendChild(b);
}
function fail(error){
  if(failed||lost)return;failed=true;console.error('Волчий брод: '+stage,error);
  recovery('Ошибка на этапе «'+stage+'»: '+String(error?.message||error).slice(0,160));
}
canvas.addEventListener('webglcontextcreationerror',e=>{reason=e.statusMessage||'Браузер отклонил создание WebGL';});
canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();if(!renderer?.software)lost=true;});
async function boot(){
  status('Подготовка графики…');await paint();
  const preference=read('ford.quality','auto');
  let fast=preference==='fast'||(preference==='auto'&&((navigator.deviceMemory||8)<=4||(navigator.hardwareConcurrency||8)<=4));
  const glOptions={alpha:false,stencil:false,antialias:false,powerPreference:'default'};
  let gl=null;
  if(requested!=='cpu')for(const type of ['webgl2','webgl']){
    for(const options of [glOptions,undefined]){
      try{gl=canvas.getContext(type,options);}catch(e){reason=e.message;}
      if(gl)break;
    }
    if(gl){backend=type;break;}
  }
  if(gl&&!gl.isContextLost())try{
    const info=gl.getExtension('WEBGL_debug_renderer_info');
    if(preference==='auto'&&info&&/swiftshader|llvmpipe|software|basic render|HD Graphics 6[12]0/i.test(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)))fast=true;
    renderer=new THREE.WebGLRenderer({canvas,context:gl,...glOptions});
    renderer.debug.onShaderError=()=>{shaderError=true;};
    renderer.shadowMap.type=THREE.PCFShadowMap;renderer.shadowMap.enabled=!fast;
    reason='';
  }catch(e){reason=e.message;renderer=null;}
  const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(53,1,.055,550);
  let scale=1;
  function resize(){
    const w=Math.max(1,innerWidth),h=Math.max(1,innerHeight);camera.aspect=w/h;camera.updateProjectionMatrix();
    const budget=renderer.software?(fast?310000:465000):(fast?590000:1510000);
    const ratio=Math.min(devicePixelRatio||1,Math.sqrt(budget/(w*h)),fast?1:1.35)*scale;
    renderer.setDrawingBufferSize(w,h,ratio);
  }
  function switchToCPU(why){
    if(renderer?.software)return;
    lost=false;shaderError=false;reason=why;backend='cpu';fast=true;scale=1;
    const old=renderer;
    surface=document.createElement('canvas');surface.id='software-view';surface.setAttribute('aria-hidden','true');
    surface.style.cssText='position:fixed;inset:0;width:100%;height:100%;pointer-events:none;display:block';
    canvas.after(surface);renderer=softwareRenderer(surface,()=>game);resize();
    if(game){game.fast=true;game.software=true;game.world.quality(true);game.world.update(game.p.x,game.p.z,game.time);game.clear();}
    try{old?.dispose();}catch{}
    if(why)console.warn('Волчий брод: программный режим — '+why);
  }
  if(!renderer||lost)switchToCPU(requested==='cpu'?'':reason||'Недоступен графический контекст');
  resize();status('Волчий брод · лес и река…');await paint();
  const before=performance.now(),g=game=createGame(scene,camera,fast),buildMs=performance.now()-before;
  if(lost)switchToCPU('Графический контекст потерян при загрузке');
  g.fast=fast;g.software=!!renderer.software;g.changeRenderer=()=>restart(!g.software);
  g.quality=value=>{
    fast=g.fast=value;g.world.quality(fast||g.software);renderer.shadowMap.enabled=!fast&&!g.software;scale=1;resize();if(!g.software)store('ford.quality',fast?'fast':'detail');
  };
  status('Снаряжение и первый кадр…');await paint();
  const ui=createUI(g,camera),fpsNode=document.createElement('div');fpsNode.hidden=true;
  fpsNode.style.cssText='position:fixed;left:1em;top:23%;background:#0b130dcc;color:#ffe6b5;border:1px solid #c1a47080;padding:.4em .7em;font:13px/1.5 monospace;pointer-events:none';document.body.appendChild(fpsNode);
  const samples=new Float32Array(120);let count=0,index=0,elapsed=0,adaptive=0,frames=0,slow=0;
  function stats(){
    const set=samples.slice(0,count).sort(),sum=set.reduce((a,b)=>a+b,0),mean=sum/(count||1);
    return {backend,reason,framesDrawn,draws:renderer.info.render.calls,triangles:renderer.info.render.triangles,mode:g.mode,x:g.p.x,z:g.p.z,armor:g.s.armor,shield:g.s.shield,weapon:g.s.weapon,action:g.action,progress:+g.progress.toFixed(3),combo:g.combo,combat:g.combat,block:g.block,lock:!!g.lock,hp:g.s.hp,
      fps:mean?+(1000/mean).toFixed(1):0,frameMs:+mean.toFixed(2),p95:+(set[Math.floor(count*.95)]||0).toFixed(1),bootMs:Math.round(readyAt-started),buildMs:Math.round(buildMs),pixelRatio:+renderer.getPixelRatio().toFixed(2),fast,pending:g.world.pending()};
  }
  function monitor(ms){
    samples[index]=ms;index=(index+1)%samples.length;count=Math.min(count+1,samples.length);
    elapsed+=ms;adaptive+=ms;frames++;
    if(elapsed>=500){if(!fpsNode.hidden){const st=stats();fpsNode.textContent=`${backend.toUpperCase()} · ${st.fps} FPS  ·  ${st.frameMs} мс  ·  ${surface.width}×${surface.height}`;}elapsed=0;}
    if(adaptive>1800&&frames>=12){
      const average=adaptive/frames;adaptive=frames=0;
      if(average>25)slow++;else slow=0;
      const next=slow>=2?Math.max(.68,scale-.1):average<17.7?Math.min(1,scale+.04):scale;
      if(next!==scale){scale=next;resize();slow=0;}
    }
  }
  const menus={KeyI:'inventory',Tab:'inventory',KeyB:'book',KeyM:'map',KeyH:'pause'},actions={KeyQ:'lock',KeyJ:'light',KeyL:'heavy',KeyR:'heal',Digit1:'heal',KeyF:'parry',Space:'roll',KeyE:'use'};
  const held=['KeyW','KeyA','KeyS','KeyD','ShiftLeft','ShiftRight','ArrowLeft','ArrowRight','ArrowUp','ArrowDown','KeyK'];
  addEventListener('keydown',e=>{
    if(e.ctrlKey||e.altKey||e.metaKey||lost||failed)return;
    const k=e.code;if(held.includes(k)||menus[k]||actions[k]||k==='F3')e.preventDefault();if(e.repeat)return;
    if(k==='F3'){fpsNode.hidden=!fpsNode.hidden;return;}
    if(g.mode==='death'){if(k==='Enter'||k==='Space'){g.respawn();ui.renderMenu();}return;}
    if(k==='Escape'){ui.mode(g.mode?'':'pause');return;}
    if(menus[k]){ui.mode(menus[k]);return;}
    if(g.mode)return;g.keys.add(k);if(actions[k])g.tryAction(actions[k]);
  });
  addEventListener('keyup',e=>g.keys.delete(e.code));
  let holding=false;
  canvas.addEventListener('contextmenu',e=>e.preventDefault());
  // mousedown/mouseup rather than pointerdown/pointerup: pointer events only
  // fire when the first button goes down and the last comes up, so a second
  // button (e.g. LMB while RMB holds the shield) would otherwise be ignored.
  canvas.addEventListener('mousedown',e=>{
    if(g.mode||lost||failed)return;e.preventDefault();holding=true;
    if(e.button===0){if(document.pointerLockElement!==canvas){try{canvas.requestPointerLock?.()?.catch(()=>{});}catch{}}g.tryAction(e.shiftKey?'heavy':'light');}
    if(e.button===1)g.tryAction('lock');if(e.button===2)g.keys.add('Mouse2');
  });
  addEventListener('mouseup',e=>{holding=e.buttons>0;if(e.button===2)g.keys.delete('Mouse2');});
  addEventListener('mousemove',e=>{if(g.mode||g.lock||!(holding||document.pointerLockElement===canvas))return;g.yaw-=e.movementX*.0031;g.pitch=THREE.MathUtils.clamp(g.pitch+e.movementY*.0024,-.18,.96);});
  canvas.addEventListener('wheel',e=>{g.zoom=THREE.MathUtils.clamp(g.zoom+e.deltaY*.003,2.8,6.9);},{passive:true});
  addEventListener('blur',()=>{g.clear();holding=false;});
  document.addEventListener('visibilitychange',()=>{if(document.hidden&&!g.mode&&g.s.hp){g.persist();ui.mode('pause');}});
  addEventListener('pagehide',()=>{if(!g.restarting)g.persist();});
  addEventListener('resize',resize);
  let last=0,paused=false;
  function draw(){
    if(!renderer.software){
      try{
        if(lost||gl.isContextLost())throw Error('Потерян контекст WebGL');
        g.world.cull(camera);renderer.render(scene,camera);
        if(shaderError||gl.isContextLost())throw Error('Сбой первой отрисовки или шейдера WebGL');
      }catch(e){switchToCPU(e.message);}
    }
    if(renderer.software)renderer.render(scene,camera);
    framesDrawn++;ui.draw();
  }
  function frame(now){
    if(failed)return;
    try{
      if(document.hidden){last=0;return;}
      if(lost){switchToCPU('Видеодрайвер прервал отрисовку');draw();last=0;}
      if(g.mode){if(!paused){ui.draw();paused=true;}last=0;return;}
      const ms=last?Math.max(0,now-last):0;last=now;paused=false;
      if(ms)monitor(ms);
      // Split long frames evenly, but aim the camera, stream tiles and draw only once.
      const dt=Math.min(.1,ms/1000),steps=Math.max(1,Math.ceil(dt*40));
      for(let i=0;i<steps&&!g.mode;i++)g.tick(dt/steps,i===steps-1,dt);
      g.world.stream(fast?1.65:2.05);draw();
    }catch(e){fail(e);}finally{if(!failed)requestAnimationFrame(frame);}
  }
  draw();await paint();
  if(!renderer.software&&(lost||gl.isContextLost())){switchToCPU('Драйвер потерял контекст на первом кадре');draw();}
  readyAt=performance.now();stage='Игра';loader.hidden=true;window.ready={stats};
  requestAnimationFrame(frame);
}
boot().catch(fail);
