// Build a single offline page. No package install, server or browser module loader required.
const fs = require('fs');
const read = file => fs.readFileSync(file,'utf8');
const published = new Map();
function pack(file){
  const expose = [];
  const js = read(file+'.js')
    .replace(/import\s+\* as THREE from ['"]three['"];?/g,'')
    .replace(/import\s+\* as (\w+) from ['"](.+?)['"];?/g,(_,id,path)=>`const ${id}=modules[${JSON.stringify(name(path))}];`)
    .replace(/import\s*\{([^}]+)\}\s*from\s*['"](.+?)['"];?/g,(_,ids,path)=>`const {${ids.replace(/\s+as\s+/g,':')}}=${path==='three'?'THREE':`modules[${JSON.stringify(name(path))}]`};`)
    .replace(/export\s+(function|const|class|let)\s+(\w+)/g,(_,kind,id)=>{expose.push(id);return `${kind} ${id}`;})
    .replace(/export\s*\{([^}]+)\};?/g,(_,ids)=>{expose.push(ids);return '';});
  published.set(name(file),expose.join(',').split(',').map(id=>id.trim()));
  return `\n// ${file}\nmodules['${name(file)}']=(()=>{\n${js}\nreturn {${expose.join(',')}};})();\n`;
}
function name(path){return path.split('/').pop().replace(/\.js$/,'');}
const js = 'const modules={};\n'+['vendor/BufferGeometryUtils','art','actors','props','world','game','ui','software','main'].map(pack).join('');
for (const [,imports,source] of js.matchAll(/const \{([\w,\s]+)\}=modules\["(\w+)"\]/g)) {
  const exports=published.get(source)||[];
  for(const id of imports.split(',').map(s=>s.trim()))if(id&&!exports.includes(id))throw Error(`Missing export ${source}.${id}`);
}
const font = fs.readFileSync('vendor/spectral.ttf').toString('base64');
const page = read('page.html').replace('/*CSS*/',()=>read('style.css').replace('FONT_URI','data:font/ttf;base64,'+font))
  .replace('/*THREE*/',()=>read('vendor/three.min.js'))
  .replace('/*GAME*/',()=>js)
  .replace('LICENSES',()=>read('vendor/LICENSE')+'\n'+read('vendor/OFL.txt'));
fs.writeFileSync('index.html',page);
console.log('Built index.html: '+Math.round(page.length/1024)+' KiB');
