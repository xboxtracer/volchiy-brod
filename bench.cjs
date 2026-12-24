// Compare CPU time on an identical path. Synthetic canvas: GPU/raster times are not included.
const fs=require('fs'),vm=require('vm'),THREE=require('./vendor/three.min.js');
const page=fs.readFileSync(process.argv[2]||'index.html','utf8');const src=page.slice(page.indexOf('const modules={};'),page.indexOf("modules['main']="));
const noop=()=>{},canvas={getContext(){return new Proxy({createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)})},{get:(t,k)=>t[k]||noop})}};
const lib=vm.runInNewContext(src+'\nmodules;',{THREE,document:{createElement:()=>canvas},performance,console});
let start=performance.now(),scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(53,16/9,.055,550),g=lib.game.createGame(scene,camera);
const cold=Math.round(performance.now()-start),memory=()=>Math.round(process.memoryUsage().arrayBuffers/1048576),firstMb=memory();
let frames=[],worst=[];for(let i=0;i<620;i++){
  let z=i<40?(i%2?-.05:.05):-((i-40)*.118+.01),x=0;
  g.p.set(x,lib.world.floorY(x,z),z);let t=performance.now();g.tick(1/60);g.world.stream?.();g.world.cull?.(camera);let dt=performance.now()-t;frames.push(dt);worst.push([+dt.toFixed(1),+z.toFixed(2)]);
}
frames.sort((a,b)=>a-b);const pct=p=>+frames[Math.floor(frames.length*p)].toFixed(2);
console.log({coldMs:cold,firstMb,lastMb:memory(),median:pct(.5),p95:pct(.95),p99:pct(.99),over16ms:frames.filter(x=>x>16.7).length,worstMsAndZ:worst.sort((a,b)=>b[0]-a[0]).slice(0,5)});
