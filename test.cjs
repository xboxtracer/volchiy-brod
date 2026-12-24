// Smoke-test the offline page in an isolated headless browser, without touching an open user profile.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{spawn}=require('node:child_process'),{pathToFileURL}=require('node:url');
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'ford-test-'));
const exe=process.env.BROWSER_EXE||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const mode=process.argv[2];
const graphics=mode==='nogl'?['--disable-webgl']:mode==='native'||mode==='probe'?[]:['--use-angle=swiftshader','--enable-unsafe-swiftshader'];
const browser=spawn(exe,['--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--disable-sync',...graphics,'--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{stdio:'ignore'});
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const timeout=setTimeout(()=>{browser.kill();process.exit(2)},150000);
async function run(){
  const file=path.join(profile,'DevToolsActivePort');for(let i=0;i<100&&!fs.existsSync(file);i++)await wait(100);
  const port=fs.readFileSync(file,'utf8').split('\n')[0].trim();
  let tabs=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();const ws=new WebSocket(tabs.find(x=>x.type==='page').webSocketDebuggerUrl);
  await new Promise(r=>ws.onopen=r);let k=0,pending={};function rpc(method,params={}){return new Promise(resolve=>{pending[++k]=resolve;ws.send(JSON.stringify({id:k,method,params}));});}
  ws.onmessage=({data})=>{let msg=JSON.parse(data);if(msg.id)pending[msg.id](msg.result||msg.error);if(msg.method==='Runtime.exceptionThrown')console.error(msg.params.exceptionDetails.exception?.description);if(msg.method==='Runtime.consoleAPICalled')console.log(...msg.params.args.map(x=>x.value||x.description));};
  await rpc('Runtime.enable');await rpc('Page.enable');let width=+(process.argv[3]||1366),height=+(process.argv[4]||768);await rpc('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
  const evaluate=async expression=>{let e=await rpc('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(e.exceptionDetails)throw new Error(e.exceptionDetails.exception?.description);return e.result?.value;};
  const shot=async name=>{const result=await rpc('Page.captureScreenshot',{format:'png',fromSurface:true});fs.writeFileSync('test-'+name+'.png',Buffer.from(result.data,'base64'));};
  if(mode==='probe'){
    console.log('Edge default context:',await evaluate(`['webgl2','webgl'].map(type=>{const c=document.createElement('canvas');let status='';c.onwebglcontextcreationerror=e=>status=e.statusMessage;const gl=c.getContext(type,{alpha:false,stencil:false,antialias:false,powerPreference:'high-performance'});if(!gl)return {type,status};const ext=gl.getExtension('WEBGL_debug_renderer_info');return {type,renderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'hidden',version:gl.getParameter(gl.VERSION),lost:gl.isContextLost()};})`));
    await rpc('Page.addScriptToEvaluateOnNewDocument',{source:`addEventListener('webglcontextcreationerror',e=>console.log('WebGL creation error:',e.statusMessage),true);`});
  }
  if(process.argv[2]==='perf')await rpc('Page.addScriptToEvaluateOnNewDocument',{source:`window.__start=performance.now(); window.__frames=[]; function sample(t){if(window.ready)window.__frames.push(performance.now()); if(window.__frames.length<12)requestAnimationFrame(sample);}requestAnimationFrame(sample);`});
  if(process.argv[2]==='recover')await rpc('Page.addScriptToEvaluateOnNewDocument',{source:`localStorage.setItem('ford.warrior.3',JSON.stringify({owned:['sword','shield'],shield:true,hp:77,opened:null,dead:null,x:'bad',z:NaN}));localStorage.setItem('ford.quality','detail');`});
  await rpc('Page.navigate',{url:pathToFileURL(path.resolve('index.html')).href});
  for(let i=0;i<90;i++){if(await evaluate('!!window.ready'))break;await wait(150);}
  console.log(await evaluate('document.body.innerText.slice(0,450)'));
  if(mode==='probe'){console.log(await evaluate('window.ready?.stats() || document.getElementById("load").innerText'));await rpc('Browser.close');ws.close();clearTimeout(timeout);return;}
  if(!await evaluate('!!window.ready'))throw Error('Game did not reach ready');
  if(mode==='native'||mode==='nogl'){
    const result=await evaluate(`new Promise(resolve=>{let n=0;function again(){if(++n<14){requestAnimationFrame(again);return;}const s=window.ready.stats(),c=document.getElementById('software-view');let colors=0;if(c){const p=c.getContext('2d').getImageData(0,0,c.width,c.height);const a=new Uint32Array(p.data.buffer),u=new Set();for(let i=0;i<a.length;i+=23)u.add(a[i]);colors=u.size;}resolve({...s,colors,visible:document.getElementById('load').hidden});}again();})`);
    console.log(result);if(!result.visible||result.framesDrawn<5||!result.draws||mode==='nogl'&&result.backend!=='cpu'||result.backend==='cpu'&&result.colors<60)throw Error('Missing playable view');
    await shot(mode);
    const menus=await evaluate(`['KeyI','KeyB','KeyM','KeyH','Escape'].map(code=>{window.dispatchEvent(new KeyboardEvent('keydown',{code}));window.dispatchEvent(new KeyboardEvent('keyup',{code}));return window.ready.stats().mode;})`);
    if(menus.join(',')!=='inventory,book,map,pause,')throw Error('Menu transition failed: '+menus);
    console.log('Menus OK',menus);
    const movement=await evaluate(`new Promise(resolve=>{dispatchEvent(new KeyboardEvent('keydown',{code:'KeyW'}));function walk(){const s=window.ready.stats();if(s.z > -12){requestAnimationFrame(walk);return;}dispatchEvent(new KeyboardEvent('keyup',{code:'KeyW'}));dispatchEvent(new KeyboardEvent('keydown',{code:'KeyE'}));resolve(window.ready.stats());}walk();})`);
    console.log('Walk and loot:',movement.z,movement.armor,movement.shield);if(!movement.shield||movement.armor!=='leather')throw Error('Failed to equip');
  }else if(process.argv[2]==='perf'){
    console.log(await evaluate(`new Promise(resolve=>{function done(){const f=window.__frames;if(f.length<12){requestAnimationFrame(done);return;}resolve({firstReady:Math.round(f[0]-window.__start),msPerFrame:Math.round((f[11]-f[2])/9),...window.ready.stats()});}done();})`));
  }else if(process.argv[2]==='recover'){
    const initial=await evaluate('window.ready.stats()');console.log('Malformed save boot:',initial);
    if(initial.hp!==77||!initial.shield||initial.fast||initial.x!==0)throw Error('Unexpected restored state');
    const restore=await evaluate(`new Promise(resolve=>{const c=document.getElementById('game'),gl=c.getContext('webgl2')||c.getContext('webgl'),ext=gl.getExtension('WEBGL_lose_context');if(!ext){resolve('Unavailable');return;} c.addEventListener('webglcontextlost',()=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve({hidden:document.getElementById('load').hidden,...window.ready.stats()}))),{once:true});ext.loseContext();})`);
    console.log('Fallback after context loss:',restore);if(!restore.hidden||!restore.fast||restore.backend!=='cpu'||restore.hp!==77||!restore.shield||!restore.draws)throw Error('Context not recovered');
  }else if(process.argv[2]==='world'){await shot('world');}else{
    async function key(code){await evaluate(`window.dispatchEvent(new KeyboardEvent('keydown',{code:'${code}'}));window.dispatchEvent(new KeyboardEvent('keyup',{code:'${code}'}))`);}
    await evaluate('document.fonts.ready.then(()=>true)');await shot('start');console.log(await evaluate('window.ready?.stats()'));
    if(process.argv[2]!=='start'){await key('KeyI');await wait(400);await shot('inventory');await key('KeyB');await wait(320);await shot('book');await key('KeyM');await wait(320);await shot('map');await key('Escape');}
    if(process.argv[2]==='play'){console.log(await evaluate(fs.readFileSync('play-test.js','utf8')));await wait(500);await shot('camp');}
  }
  await rpc('Browser.close');ws.close();clearTimeout(timeout);
}
run().catch(e=>{console.error(e);browser.kill();clearTimeout(timeout);process.exitCode=1;});
