import * as THREE from 'three';

// All cutting patterns are in metres. The scenery is baked directly into flat
// triangles: a nail, a length of rope and a whole board cost no extra draws.
const PI = Math.PI, TAU = 2 * PI, { sin, cos, min, max, abs } = Math;
const clamp = t => min(1, max(0, t));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = t => (t = clamp(t), t * t * (3 - 2 * t));
const plus = (a, b) => [a[0]+b[0], a[1]+b[1], a[2]+b[2]];
const sub = (a, b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]];
const mul = (a, k) => [a[0]*k, a[1]*k, a[2]*k];
const lerp = (a,b,t) => plus(a,mul(sub(b,a),t));
const norm = v => mul(v, 1/(Math.hypot(...v)||1));
const cross = (a,b) => [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const X=[1,0,0], Y=[0,1,0], Z=[0,0,1], sides=[-1,1];
const iron=0x384047, steel=0x707982, shadow=0x241a18, brass=0xca8732, gilt=0xffcf69;
const bark=0x67412b, cedar=0x945332, oak=0xa96c3d, cut=0xd8a467, rope=0xc19560;
const red=0xb5292a, wine=0x761824, ivory=0xffeac4;
const surface=new THREE.MeshStandardMaterial({vertexColors:true, side:THREE.DoubleSide, roughness:.84});
const ember=new THREE.MeshBasicMaterial({vertexColors:true,side:THREE.DoubleSide,toneMapped:false});
const palette = new Map();
function rgb(c) {
  if (typeof c !== 'number') return c;
  if (!palette.has(c)) palette.set(c,new THREE.Color(c).toArray());
  return palette.get(c);
}
const tint = (c,k) => mul(rgb(c),k);
const blend = (a,b,k) => lerp(rgb(a),rgb(b),k);
const cache = new Map();
function cached(key, make) {
  if (!cache.has(key)) cache.set(key,make());
  return cache.get(key);
}
function group(name) {
  const g=new THREE.Group(); g.name=name; g.castShadow=g.receiveShadow=true; return g;
}
function attach(g,geometry,material=surface) {
  const m=new THREE.Mesh(geometry,material);
  m.castShadow=m.receiveShadow=true; g.add(m); return m;
}
function prop(name, draw) {
  const g=group(name);
  attach(g,cached(name,()=>{ const d=new Cut(); draw(d); return d.finish(); }));
  return g;
}

class Cut {
  constructor() {
    this.v=[]; this.c=[]; this.seed=1243;
    this.skin=null;
  }
  rand() { this.seed=(Math.imul(1664525,this.seed)+1013904223)>>>0; return this.seed/4294967296; }
  vary(c,amount=.16) { return tint(c,1+amount*(this.rand()*2-1)); }
  point(v,c) {
    this.v.push(...v); this.c.push(...rgb(c));
    if (this.skin) {
      const [a,b=a,f=0]=typeof this.skin==='function'?this.skin(v):this.skin;
      this.bones.push(a,b,0,0); this.weights.push(1-f,f,0,0);
    }
  }
  tri(a,b,c,col,cb=col,cc=col) { this.point(a,col); this.point(b,cb); this.point(c,cc); }
  quad(a,b,c,d,col,other=col) { this.tri(a,b,c,col); this.tri(a,c,d,other); }
  // Concave cloth emblems and carved plaques.
  shape(points,project,col) {
    const path=points.map(p=>new THREE.Vector2(...p));
    const plane=points.map(project);
    for (const [a,b,c] of THREE.ShapeUtils.triangulateShape(path,[])) this.tri(plane[a],plane[b],plane[c],col);
  }
  // Join arbitrary cross sections. Each side may be coloured independently;
  // alternating the diagonals keeps long organic forms from looking lathed.
  loft(rings,col,cap=true) {
    const n=rings[0].length, last=rings.length-1;
    const shade=(i,j)=>typeof col==='function'?col(i,j):col;
    for(let i=0;i<last;i++) for(let j=0;j<n;j++) {
      const k=(j+1)%n, a=rings[i][j], b=rings[i][k], c=rings[i+1][k], d=rings[i+1][j], color=shade(i,j);
      if ((i+j)%2) this.quad(b,c,d,a,color); else this.quad(a,b,c,d,color);
    }
    if(cap) for(let j=2;j<n;j++) {
      this.tri(rings[0][0],rings[0][j],rings[0][j-1],shade(0,j));
      this.tri(rings[last][0],rings[last][j-1],rings[last][j],shade(last-1,j));
    }
  }
  // A turned fitting or a tapered log, in any direction.
  rod(a,b,r,col,n=8,end=r,phase=0) {
    const w=norm(sub(b,a)),u=norm(cross(abs(w[1])>.97?Z:Y,w)),v=cross(w,u);
    const rings=[[],[]];
    for(let i=0;i<n;i++) {
      const t=phase+i*TAU/n, d=plus(mul(u,cos(t)),mul(v,sin(t)));
      rings[0].push(plus(a,mul(d,r))); rings[1].push(plus(b,mul(d,end)));
    }
    this.loft(rings,col);
  }
  line(path,r,col,n=6) {
    for(let i=1;i<path.length;i++) this.rod(path[i-1],path[i],r,col,n);
  }
  // A beam with four planed arrises, rolled to keep its face vertical.
  beam(a,b,w,h,col,chamfer=.13,up=Y) {
    const z=norm(sub(b,a)); if(abs(z[1])>.999 && up===Y) up=Z;
    const u=norm(cross(up,z)),v=cross(z,u);
    const x=w/2,y=h/2,r=min(w,h)*chamfer;
    const edge=[[x-r,-y],[x,-y+r],[x,y-r],[x-r,y],[-x+r,y],[-x,y-r],[-x,-y+r],[-x+r,-y]];
    this.loft([a,b].map(p=>edge.map(([s,t])=>plus(p,plus(mul(u,s),mul(v,t))))),(_,j)=>j%2?col:tint(col,1.14));
  }
  board(x,y,z,w,h,l,col) { this.beam([x-w/2,y,z],[x+w/2,y,z],l,h,col); }
  // Rounded cross sections along Y for cauldrons, chests, paws and stones.
  turn(x,z,profile,col,n=12,cap=true,offset=0) {
    this.loft(profile.map(([y,r,s=r,dx=0,dz=0])=>Array.from({length:n},(_,i)=>{
      const a=offset-i*TAU/n; return [x+dx+r*cos(a),y,z+dz+s*sin(a)];
    })),col,cap);
  }
  egg([x,y,z],[rx,ry,rz],col,n=8) {
    this.turn(x,z,[[-.95,.32],[-.4,.93],[.38,.94],[.95,.32]].map(([t,r])=>[y+ry*t,rx*r,rz*r]),col,n);
  }
  stud(p,axis=Z,r=.02,col=steel) {
    this.rod(plus(p,mul(axis,-r*.2)),plus(p,mul(axis,r*.55)),r,col,6,r*.72);
  }
  // Split, elongated grain strokes on the front of a sawn plank.
  grain(x,y,z,w,h,col) {
    for(let i=0;i<4;i++) {
      const s=x+(this.rand()-.5)*w*.62,t=y+(this.rand()-.5)*h*.76;
      const l=w*(.035+this.rand()*.145),p=[s,t,z];
      this.quad([s-l,t+h*.02,z],p,[s+l,t-h*.025,z],[s-l*.2,t-h*(.013+this.rand()*.05),z],tint(col,i===1?1.32:.58));
    }
  }
  finish() {
    const geo=new THREE.BufferGeometry();
    geo.setAttribute('position',new THREE.Float32BufferAttribute(this.v,3));
    geo.setAttribute('color',new THREE.Float32BufferAttribute(this.c,3));
    if(this.bones) {
      geo.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(this.bones,4));
      geo.setAttribute('skinWeight',new THREE.Float32BufferAttribute(this.weights,4));
    }
    geo.computeVertexNormals(); geo.computeBoundingSphere();
    return geo;
  }
}

function arc(d,o,u,v,r,tube,col,start=0,end=TAU,n=14) {
  const w=norm(cross(u,v));
  const rings=Array.from({length:n+1},(_,i)=>{
    const t=mix(start,end,i/n), dir=plus(mul(u,cos(t)),mul(v,sin(t)));
    return Array.from({length:5},(_,j)=>plus(o,plus(mul(dir,r+tube*cos(TAU*j/5)),mul(w,-tube*sin(TAU*j/5)))));
  });
  d.loft(rings,col,false);
}
function wraps(d,x,y,z,r,count=3) {
  for(let i=0;i<count;i++) d.rod([x,y+i*.029,z],[x,y+.027+i*.029,z],r,d.vary(rope,.08),10);
}
function diamond(d,x,y,z,w,h,col) {
  d.quad([x-w,y,z],[x,y-h,z],[x+w,y,z],[x,y+h,z],col,tint(col,1.19));
}

// The fanged blade. Crimson negative space separates the brow / muzzle / jaw;
// the sword continues below the face to the point of the swallowtail.
function heraldry(d,x,y,z,w) {
  const paint=(points,c,depth=0)=>d.shape(points,([a,b])=>[x+a*w,y-b*w,z+depth*w],c);
  for(const s of sides) {
    const mirror=pts=>pts.map(([u,v])=>[s*u,v]);
    paint(mirror([[.012,.25],[.135,.31],[.285,.16],[.25,.432],[.325,.56],[.206,.528],[.274,.66],[.16,.615],[.11,.765],[.084,.569],[.044,.516],[.013,.594]]),ivory);
    paint(mirror([[.248,.264],[.23,.404],[.18,.36]]),red,.003);
    paint(mirror([[.048,.495],[.218,.407],[.156,.511],[.103,.526]]),wine,.004);
    paint(mirror([[.054,.578],[.06,.7],[.012,.734],[.018,.617]]),gilt,.002);
    paint(mirror([[.018,.81],[.228,.749],[.194,.828],[.038,.86]]),gilt);
  }
  paint([[0,.097],[.062,.175],[0,.255],[-.062,.175]],gilt);
  paint([[0,.66],[.041,.834],[.032,.988],[0,1.103],[-.032,.988],[-.041,.834]],ivory,.005);
  paint([[0,.789],[.027,.848],[0,1.062]],0xcca15f,.008);
}
function banner(d,x,top,z,w) {
  const at=(s,t,offset=0)=>[x+s*w,top-t*w,z+w*(offset+max(0,abs(s)-.34)*.35)];
  const hem=[[-.5,1.15],[-.438,1.04],[-.398,1.13],[-.341,.978],[-.277,1.057],[-.253,1.021],[0,1.281],[.242,1.03],[.28,1.064],[.34,.978],[.422,1.12],[.445,1.032],[.5,1.156]];
  for(let i=1;i<hem.length;i++) {
    const [a,h]=hem[i-1],[b,l]=hem[i];
    const c=abs((a+b)/2)>.34?wine:red;
    d.quad(at(a,0),at(a,h),at(b,l),at(b,0),tint(c,.87),tint(c,1.1));
    d.quad(at(a,h-.052,.005),at(a,h-.032,.005),at(b,l-.032,.005),at(b,l-.052,.005),brass);
  }
  for(const s of sides) {
    for(const [a,b] of [[.455,.475],[.414,.422]]) d.quad(at(s*a,0,.005),at(s*a,1.056,.005),at(s*b,1.056,.005),at(s*b,0,.005),gilt);
  }
  heraldry(d,x,top,z+.009*w,w);
  const bar=top+.028*w;
  d.rod([x-.64*w,bar,z],[x+.64*w,bar,z],.034*w,bark);
  for(const s of sides) {
    d.rod([x+s*.561*w,bar,z],[x+s*.633*w,bar,z],w*.053,brass);
    d.rod([x+s*.635*w,bar,z],[x+s*.734*w,bar,z],w*.066,gilt,5,w*.005);
  }
  for(const a of [-.425,-.2,.2,.425]) {
    d.rod([x+(a-.046)*w,bar,z],[x+(a+.046)*w,bar,z],.047*w,red);
    d.stud(at(a,.036,.014),Z,.017*w,gilt);
  }
}

export function makeSign() {
  return prop('Waystone · Fanged blade',d=>{
    d.rod([0,-.09,0],[0,2.88,0],.142,(_,j)=>tint(bark,.79+(j*23%5)*.1),9,.099);
    d.rod([0,0,0],[0,.19,0],.185,iron,9,.16);
    wraps(d,0,.26,0,.157,5);
    d.turn(0,0,[[2.767,.122],[2.81,.137],[2.848,.112],[2.918,.064],[2.992,.109],[3.147,.007]],i=>[iron,brass,steel,brass,gilt][i],8);
    for(const s of sides) {
      const y=s===1?2.543:2.111, tilt=s===1?.046:-.059;
      const contour=[[-.747,.132],[-.54,.16],[.014,.167],[.045,.137],[.067,.164],[.689,.175],[.69,.239],[1.134,.022],[.713,-.228],[.713,-.155],[.423,-.149],[.404,-.112],[.388,-.148],[-.457,-.177],[-.723,-.14],[-.604,-.066],[-.712,-.035],[-.574,.032]];
      const map=([a,b],z)=>[a*s,y+b+a*tilt,z];
      d.loft([.074,.175].map(z=>contour.map(p=>map(p,z))),(_,i)=>tint(cedar,.72+(i%4)*.095),false);
      for(const z of [.074,.175]) d.shape(contour,p=>map(p,z),s===1?oak:0x985630);
      const line=(pts,c,z=.178)=>d.shape(pts,p=>map(p,z),c);
      for(const t of sides) {
        line([[-.51,t*.101],[.65,t*.107],[.695,t*.128],[-.43,t*.12]],cut);
        line([[.215,t*.009],[.622,t*.012],[.782,t*.032],[.722,t*.135],[1.017,.015],[.947,.013],[.79,t*.079],[.827,t*.009],[.622,t*.047],[.338,t*.029]],gilt,.18);
        line([[-.515,t*.025],[-.31,t*.051],[-.24,t*.026],[-.184,0],[-.256,t*.055],[-.322,t*.078]],0x693619);
        d.stud(map([t*.1,t*.065],.183),Z,.029,iron);
      }
      d.grain(0,y,.176,1.24,.235,oak);
      diamond(d,0,y,.179,.062,.097,iron); diamond(d,0,y,.181,.032,.064,brass);
      d.stud(map([.896,0],.184),Z,.024,brass);
    }
    wraps(d,0,1.695,0,.139,5);
    banner(d,0,1.747,.146,.944);
    d.rod([0,1.773,.05],[0,1.773,.15],.056,iron);
    for(let i=0;i<7;i++) {
      const a=i*TAU/7,r=.09+.07*d.rand();
      d.egg([.2*sin(a),.028,.19*cos(a)],[r,r*.73,r*.75],d.vary(0x777265,.33),6);
    }
  });
}

function chestBase(d) {
  d.board(0,.092,0,1.51,.118,.895,bark);
  d.board(0,.163,0,1.53,.041,.92,iron);
  for(const s of sides) {
    for(let i=0;i<3;i++) {
      const y=.252+i*.14,c=d.vary(0xab5829,.28);
      d.board(0,y,s*.409,1.475,.141,.086,c);
      if(s>0) d.grain(0,y,.453,1.36,.135,c);
      d.beam([s*.696,y,-.397],[s*.696,y,.397],.086,.14,d.vary(cedar,.26));
    }
    // Drop handles, riveted shoes and corner bindings
    arc(d,[s*.806,.427,0],Z,Y,.119,.023,brass,PI,TAU,10);
    for(const t of sides) {
      const x=s*.697,z=t*.39;
      d.board(x,.074,z,.166,.148,.158,iron);
      d.board(x,.11,z,.181,.031,.173,brass);
      d.board(x,.383,z,.125,.44,.139,iron);
      d.stud([x,.251,t*.462],mul(Z,t),.022,brass);
      d.stud([x,.49,t*.462],mul(Z,t),.022,brass);
      d.rod([s*.74,.427,t*.119],[s*.823,.427,t*.119],.04,iron,8,.03);
      d.stud([s*.823,.427,t*.119],mul(X,s),.026,gilt);
    }
    d.board(0,.607,s*.42,1.534,.069,.1,iron);
    d.board(0,.627,s*.47,1.516,.017,.01,brass);
    d.beam([s*.723,.607,-.39],[s*.723,.607,.39],.089,.068,iron);
    for(const z of [-.465,.465]) {
      d.board(s*.454,.393,z,.115,.461,.039,iron);
      for(const t of sides) d.board(s*.454+t*.047,.393,z*1.042,.011,.456,.012,brass);
      for(const y of [.215,.389,.56]) d.stud([s*.454,y,z*1.045],mul(Z,Math.sign(z)),.022,gilt);
    }
    d.rod([s*.425,.648,-.454],[s*.616,.648,-.454],.044,brass,9);
    // Pierced brass scrolls pressed onto the wood.
    const map=([a,b])=>[s*a,b,.457];
    for(const t of sides) d.shape([[.19,.388],[.254,.388+t*.094],[.349,.388+t*.111],[.37,.388+t*.061],[.308,.388+t*.074],[.319,.388+t*.038],[.28,.388+t*.074]],map,brass);
    diamond(d,s*.313,.388,.459,.063,.033,gilt);
  }
  // Velvet liner and a hoard of hammered coins and cabochons.
  d.board(0,.454,0,1.31,.062,.736,wine);
  d.egg([0,.489,.01],[.599,.117,.335],brass,11);
  for(let i=0;i<76;i++) {
    const x=(d.rand()-.5)*1.132,z=(d.rand()-.5)*.598;
    const y=.503+.099*max(0,1-(x*x*2.76+z*z*9))+.016*d.rand();
    if(i%9===0) d.turn(x,z,[[y-.056,.018],[y+.027,.068],[y+.063,.035]],()=>d.vary([0xc7373b,0x2bc69b,0x4193cf][i%4%3],.5),6);
    else d.rod([x,y-.052,z],[x,y+.009,z],.048,d.vary(gilt,.27),8);
  }
  // Receiver for the hasp remains on the box when the lid is opened.
  diamond(d,0,.437,.464,.215,.215,iron);
  diamond(d,0,.437,.471,.193,.191,brass);
  diamond(d,0,.437,.474,.164,.17,iron);
  for(const s of sides) d.stud([s*.167,.437,.477],Z,.02,gilt);
  d.rod([0,.418,.47],[0,.418,.515],.102,brass,10,.091);
  d.rod([0,.418,.516],[0,.418,.526],.078,gilt,10);
  d.rod([0,.436,.526],[0,.436,.531],.028,shadow,8);
  d.quad([-.012,.422,.532],[-.026,.365,.532],[.026,.365,.532],[.012,.422,.532],shadow);
}
function chestLid(d) {
  const n=11;
  // Elliptical planks, concentric wrought hoops, polished edge beading.
  const p=(x,a,e)=>[x,(.37+e)*sin(a),.46+(.46+e)*cos(a)];
  function stave(x,w,a,b,e,depth,col) {
    d.loft([x-w/2,x+w/2].map(t=>[p(t,a,e),p(t,b,e),p(t,b,e-depth),p(t,a,e-depth)]),col);
  }
  for(const s of sides) {
    const panel=[[-.46,0],...Array.from({length:n},(_,i)=>[.46*cos(i*PI/n),.37*sin(i*PI/n)])];
    d.shape(panel,([u,v])=>[s*.739,v,.46+u],cedar);
    d.shape(panel,([u,v])=>[s*.691,v,.46+u],bark);
    d.stud([s*.74,.152,.46],mul(X,s),.062,brass);
  }
  for(let i=0;i<n;i++) {
    const a=PI*i/n,b=PI*(i+1)/n;
    stave(0,1.48,a+.003,b-.003,0,.053,d.vary(0xbb682e,.25));
    d.quad(p(-.735,a,-.048),p(.735,a,-.048),p(.735,b,-.048),p(-.735,b,-.048),bark);
    for(const s of sides) {
      for(const x of [.454,.711]) {
        stave(s*x,x>.5?.101:.115,a,b,.023,.085,iron);
        if(i%2===0) d.stud(p(s*x,(a+b)/2,.025),[0,sin((a+b)/2),cos((a+b)/2)],.023,gilt);
      }
      for(const x of [.406,.502,.667,.752]) stave(s*x,.012,a,b,.03,.015,brass);
    }
    if(i<3) stave(0,.101,a,b,.024,.036,brass);
  }
  for(const z of [0,.92]) {
    d.board(0,.023,z,1.534,.071,.068,iron);
    d.board(0,.02,z+(z>0?.035:-.035),1.509,.016,.009,brass);
  }
  d.board(0,-.032,.955,.117,.214,.044,brass);
  d.rod([-.097,.002,.977],[.097,.002,.977],.03,gilt,8);
  d.stud([0,-.088,.978],Z,.028,gilt);
}
export function makeChest() {
  const g=prop('Hoard',chestBase);
  const lid=attach(g,cached('Lid',()=>{ const d=new Cut(); chestLid(d); return d.finish(); }));
  lid.position.set(0,.651,-.46);
  g.userData.open=t=>{ lid.rotation.x=-1.9*clamp(t); };
  return g;
}

export function makeBarrel() {
  return prop('Coopered barrel',d=>{
    const n=14,profile=[[.008,.333],[.054,.344],[.248,.389],[.504,.412],[.76,.389],[.961,.344],[1.006,.333]];
    for(let i=0;i<n;i++) {
      const a=TAU*i/n,b=TAU*(i+1)/n-.017,c=d.vary(oak,.39);
      d.loft(profile.map(([y,r])=>[[a,r],[b,r],[b,r-.04],[a,r-.04]].map(([t,w])=>[w*cos(t),y,w*sin(t)])),(_,j)=>j===0?c:tint(c,.65));
    }
    d.turn(0,0,profile.map(([y,r])=>[y,r-.036]),bark,n);
    for(let i=-3;i<=3;i++) {
      const z=i*.083,l=Math.sqrt(.304**2-z**2)*2;
      d.board(0,.993,z,l,.035,.082,d.vary(0xbd8554,.22));
    }
    d.rod([.154,1.003,0],[.154,1.028,0],.044,bark,9);
    for(const [y,r,s] of [[.072,.351,.37],[.263,.399,.408],[.724,.41,.398],[.929,.371,.354]]) {
      d.turn(0,0,[[y-.04,r-.01],[y-.033,r],[y+.032,s],[y+.04,s-.012]],i=>i===1?iron:steel,n,false);
      for(let i=0;i<n;i+=2) {
        const a=TAU*i/n,v=[cos(a),0,sin(a)];
        d.stud(plus(mul(v,(r+s)/2),[0,y,0]),v,.013,steel);
      }
    }
  });
}

export function makeCart() {
  return prop('Broken road cart',d=>{
    d.rod([-1.1,.613,.032],[1.1,.613,.032],.078,bark,9);
    for(const s of sides) {
      const x=s*.932,o=[x,.613,.032];
      const wheel=(a,r,dx=0)=>[x+s*dx,.613+r*cos(a),.032+r*sin(a)];
      for(let i=0;i<14;i++) {
        const a=TAU*i/14,b=a+TAU/14;
        if(i%2===0) d.beam(wheel(a,.078),wheel(a,.554),.058,.047,d.vary(oak,.35),.15,X);
        const rim=(r,h,width,col)=>d.loft([a,b].map(t=>[
          wheel(t,r+h,width-.007),wheel(t,r+h-.007,width),wheel(t,r-h,width),
          wheel(t,r-h,-width),wheel(t,r+h-.007,-width),wheel(t,r+h,-width+.007)
        ]),col,false);
        rim(.55,.048,.059,d.vary(cedar,.24)); rim(.602,.013,.064,iron);
        if(i%2===0) d.stud(wheel(a,.553,.066),mul(X,s),.024,steel);
      }
      const along=(a,b,r,c)=>d.rod(plus(o,[s*a,0,0]),plus(o,[s*b,0,0]),r,c,12);
      along(-.137,.112,.126,bark); along(.051,.09,.136,iron); along(.089,.149,.093,brass); along(.112,.18,.07,iron);
      d.beam([s*.59,.71,-1.202],[s*.59,.71,.84],.149,.148,bark);
      d.beam([s*.614,.707,.634],[s*.452,.153,2.705],.088,.111,cedar);
      d.rod([s*.468,.209,2.509],[s*.45,.14,2.778],.064,bark,9);
      for(const z of [-1.06,-.055,.93]) {
        d.beam([s*.678,.725,z],[s*.806,1.505+d.rand()*.042,z],.103,.096,bark,.14,Z);
        for(const y of [.934,1.325]) d.stud([s*(.731+(y-.72)*.163),y,z],mul(X,s),.022,steel);
      }
      for(let i=0;i<3;i++) {
        const x=s*(.655+i*.03),y=.941+i*.198;
        d.beam([x,y,-1.18],[x,y,1.037+(i===1?.089:0)],.062,.182,d.vary(oak,.31));
        if(s===1 && i===2) continue;
        const color=d.vary(oak,.28);
        d.board(0,y,s*.999-.068,1.271+i*.061,.182,.071,color);
        if(s===1) d.grain(0,y,.968,1.2,.18,color);
      }
    }
    for(let i=-3;i<=3;i++) d.beam([i*.187,.817,-1.164],[i*.187,.817,1.013],.185,.078,d.vary(oak,.28));
    d.beam([-.472,.332,2.053],[.472,.332,2.053],.093,.089,bark);
    // Coils of a spare hitch rope sitting in the open bed.
    for(let i=0;i<4;i++) arc(d,[-.31,.88+i*.037,.396],X,Z,.202-.008*i,.021,d.vary(rope,.17));
  });
}

export function makeBarricade() {
  return prop('Split pine palisade',d=>{
    for(let i=0;i<14;i++) {
      const x=(i-6.5)*.283,z=.089*(d.rand()-.5),r=.138+d.rand()*.024;
      const top=1.835+(i%2)*.196+d.rand()*.217,dx=.106*(d.rand()-.5),off=d.rand()*TAU;
      const base=d.vary(bark,.32);
      d.turn(x,z,[[-.18,r*1.12],[.32,r],[1.21,.94*r,r,.59*dx],[top-.385,r,r*.93,dx],[top-.283,r*.835,r*.792,dx],[top,.003,.004,dx*1.4,.04]],(k,j)=>{
        if(k>=3) return d.vary(k===3?oak:cut,.28);
        return tint(base,(.79+((j*7+i*19)%5)/10)*(k===0?.71:1));
      },8,true,off);
      for(const s of sides) {
        const a=1.25+.82*d.rand(),y=.32+.26*d.rand();
        d.tri([x+r*cos(a),y,z+r*sin(a)],[x+r*cos(a+.16),y+.08,z+r*sin(a+.16)],[x+dx*.75+r*cos(a),y+.83,z+r*sin(a)],tint(base,s>0?.52:1.52));
      }
      if(i%3===0) {
        d.rod([x,.984,z],[x+.198,1.139,z+.164],.066,cedar,6,.041);
        d.rod([x+.193,1.134,z+.16],[x+.204,1.146,z+.169],.041,cut,6,.039);
      }
    }
    for(const s of sides) for(const y of [.419,1.292]) {
      const z=s*.17,c=d.vary(cedar,.25);
      d.board(0,y,z,3.96,.164,.102,c);
      if(s>0) d.grain(0,y,.222,3.79,.14,c);
      for(let i=0;i<7;i++) d.stud([(i-3)*.587,y,z*1.307],mul(Z,s),.025,iron);
      for(const x of [-1.56,1.56]) for(const t of sides) d.line([[x+t*.085,y-.145,z*.76],[x+t*.036,y-.081,z*1.338],[x-t*.036,y+.082,z*1.338],[x-t*.085,y+.15,z*.76]],.018,rope,5);
    }
    for(const s of sides) d.beam([s*1.79,.077,-.32],[s*.17,1.441,-.257],.094,.124,bark);
  });
}

export function makeTent() {
  return prop('Brigands’ shelter',d=>{
    const sail=0xd0aa75, canvas=0xb48958, trim=0x922426;
    // Transverse sections show the sag of the sailcloth between the ridge,
    // intermediate cords and ground. Sewn seams lie proud of the cloth.
    const fold=[[0,2.983],[.13,2.84],[.44,2.294],[.916,1.548],[1.55,.718],[1.886,.283],[2.028,.088],[2.073,.004]];
    for(const s of sides) {
      const sailPoint=(i,t)=>{
        const [x,y]=fold[i], wave=sin(6*PI*t), slack=sin(PI*t);
        return [s*(x-x*.017*slack+.026*wave*min(x,1)),y-(.045+.098*y/3)*slack+.021*wave,4*t-2];
      };
      for(let j=0;j<12;j++) {
        const face=d.vary(j===0||j===11?red:j%3===2?canvas:sail,.08);
        for(let i=0;i<fold.length-1;i++) {
          const color=d.vary(i===5?wine:i===6?bark:face,.084);
          d.quad(sailPoint(i,j/12),sailPoint(i+1,j/12),sailPoint(i+1,(j+1)/12),sailPoint(i,(j+1)/12),color,tint(color,.939));
        }
      }
      for(const j of [0,1,4,8,11,12]) d.line(fold.map((_,i)=>sailPoint(i,j/12)),.016,j===0||j===12?trim:rope,5);
      // Back and front gables. The door panels are rolled back to reveal
      // the sleeping rolls and a woven carpet on the interior.
      const rear=[...fold.map(([x,y])=>[x*s,y]),[0,.004]];
      d.shape(rear,([x,y])=>[x,y,-1.996],canvas);
      const flap=[[0,2.98],[.13,2.84],[.44,2.294],[.916,1.548],[1.55,.718],[2.073,.004],[1.026,.015],[1.22,.579],[1.047,.767],[.699,1.594],[0,2.301]];
      const front=([x,y])=>[s*x,y,1.997];
      d.shape(flap,front,d.vary(sail));
      const rolled=flap.slice(6).map(front);
      for(let i=1;i<rolled.length;i++) d.rod(rolled[i-1],rolled[i],i===1?.093:.06,trim,8,i===1?.059:.073);
      for(const a of [.558,.627]) d.rod([s*1.129,a,2.07],[s*1.69,a+.1,1.931],.024,rope,6);
      d.beam([s*1.96,-.11,1.93],[-s*.16,3.253,1.93],.096,.101,bark);
      for(const z of [-1.895,0,1.895]) {
        const peg=[s*2.467,.186,z*1.17],peak=[s*.885,1.554-.11*(z===0),z];
        d.rod([s*2.511,-.123,z*1.183],[s*2.424,.312,z*1.165],.056,bark,7);
        d.line([peg,lerp(peg,peak,.44).map((v,i)=>i===1?v-.065:v),peak],.017,rope,5);
        d.rod([peg[0]+s*.024,.135,peg[2]],[peg[0]-s*.014,.23,peg[2]],.071,rope,7);
      }
      // Bedroll with leather straps and end stitching.
      const x=s*.775;
      d.board(x,.113,-.129,.718,.11,1.947,0x74523a);
      d.rod([x-.392,.282,-.935],[x+.392,.282,-.935],.188,s>0?0x795949:0x747052,12);
      for(const sign of sides) {
        d.rod([x+sign*.181,.282,-.935],[x+sign*.238,.282,-.935],.201,0x4a271b,12);
        d.stud([x+sign*.209,.482,-.935],Y,.022,brass);
      }
    }
    d.board(0,.04,.257,2.476,.062,3.463,0x792826);
    for(let j=-3;j<=4;j++) for(const t of sides) {
      d.quad([t*1.141,.072,j*.402],[t*.996,.072,j*.402+.195],[t*1.141,.072,j*.402+.391],[t*1.203,.072,j*.402+.195],0xc09459);
    }
    d.rod([0,2.893,-2.134],[0,2.893,2.214],.092,cedar,9);
    d.rod([0,0,-1.917],[0,3.224,-1.917],.093,bark);
    wraps(d,0,2.907,1.948,.154,5);
    // Banner hangs beside the opening, not across it.
    const x=-1.636;
    d.rod([x,-.093,2.078],[x,2.447,2.078],.072,bark,8,.056);
    d.turn(x,2.078,[[2.317,.072],[2.383,.082],[2.434,.045],[2.531,.086],[2.691,.002]],i=>i===1?iron:brass,7);
    wraps(d,x,2.094,2.078,.085);
    banner(d,x,2.146,2.179,.991);
    // Wind-pulled pennon secured to the rear ridge pole.
    d.rod([0,2.956,-1.918],[0,3.601,-1.918],.046,cedar,7);
    d.egg([0,3.608,-1.918],[.067,.081,.067],brass);
    pennon(d,0,3.525,-1.91,.805);
  });
}

function pennon(d,x,y,z,w) {
  const pt=(t,b)=>[x+t*w,y-w*(b+.116*sin(4.15*t)),z+w*.15*sin(6*t)];
  for(let i=0;i<7;i++) {
    const a=i/7,b=a+1/7;
    d.quad(pt(a,0),pt(a,.58-.37*a),pt(b,.58-.37*b),pt(b,0),d.vary(red,.28),d.vary(red,.28));
    d.rod(pt(a,.039),pt(b,.039),.008*w,brass,4);
  }
  d.tri(pt(1,0),pt(1,.118),pt(1.48,-.141),red);
  d.tri(pt(1,.099),pt(1,.211),pt(1.281,.173),wine);
}

export function makeTower() {
  return prop('High watch',d=>{
    const ray=(i,x,y,z)=>[[x,y,z],[z,y,-x],[-x,y,-z],[-z,y,x]][i];
    for(let i=0;i<4;i++) {
      const p=(...xyz)=>ray(i,...xyz);
      d.rod(p(-1.363,-.197,1.363),p(-1.172,3.983,1.172),.196,(_,j)=>tint(bark,.77+.139*(j%4)),10,.136);
      d.rod(p(-1.326,.449,1.326),p(-1.322,.583,1.322),.214,iron,9);
      d.rod(p(-1.286,1.439,1.286),p(-1.28,1.55,1.28),.19,rope,9);
      d.rod(p(-1.177,3.683,1.177),p(-1.17,5.741,1.17),.128,bark,9);
      d.beam(p(-1.38,1.466,1.406),p(1.38,1.466,1.406),.132,.167,cedar);
      d.beam(p(-1.54,3.491,1.205),p(1.54,3.491,1.205),.232,.243,bark);
      for(const s of sides) {
        d.beam(p(s*1.307,2.763,1.179),p(s*1.691,3.647,1.179),.159,.155,cedar);
        d.beam(p(s*1.249,.312,1.33+s*.064),p(-s*1.172,3.42,1.145+s*.064),.114,.164,d.vary(cedar,.24));
        d.beam(p(s*1.214,4.971,1.127),p(s*.593,5.649,1.127),.101,.133,cedar);
        d.beam(p(s*1.481,3.684,1.481),p(s*1.481,4.784,1.481),.152,.152,bark);
        d.stud(p(s*1.294,1.466,1.478),p(0,0,1),.039,iron);
      }
      d.beam(p(-1.505,5.598,1.179),p(1.505,5.598,1.179),.18,.163,cedar);
      // Raised gallery, with a break in the front rail for the ladder.
      const end=i===0?.444:1.543;
      d.beam(p(-1.562,4.6,1.502),p(end,4.6,1.502),.157,.114,oak);
      for(let k=0;k<3;k++) d.beam(p(-1.532,3.812+.194*k,1.505),p(end,3.812+.194*k,1.505),.079,.192,d.vary(cedar,.26));
      const posts=i===0?8:12;
      for(let k=0;k<posts;k++) {
        const x=-1.416+k*.249, high=4.53+.106*d.rand();
        d.beam(p(x,3.568,1.593),p(x,high,1.593),.105,.219,d.vary(oak,.38),.11,p(1,0,0));
        d.stud(p(x,3.837,1.655),p(0,0,1),.029,iron);
      }
      // Overlapping, slightly mismatched shingle courses. Hip logs finish
      // the corners and the diamond-shaped roof silhouette reads from afar.
      const roof=(r,t,h)=>p((2*t-1)*r,6.978-.737*r+h,r);
      const tiles=[0x5c382a,0x754531,0x67382a,0x874b2d,0x633f33];
      for(let k=0;k<6;k++) {
        const r=.223+.279*k,q=max(.041,r-.323),count=3+k*2;
        for(let j=0;j<count;j++) {
          const t=j/count,u=(j+1)/count,e=r+.218+.064*d.rand();
          const a=roof(e,t,.069),b=roof(e,u,.069),c=roof(q,u,0),f=roof(q,t,0);
          const col=tiles[Math.floor(d.rand()*tiles.length)];
          d.quad(a,b,c,f,col,tint(col,1.06));
          d.quad(a,b,plus(b,[0,-.054,0]),plus(a,[0,-.054,0]),tint(col,.68));
        }
      }
      d.tri(p(-1.86,5.557,1.86),p(1.86,5.557,1.86),p(0,6.941,0),bark);
      d.beam(p(-1.858,5.563,1.858),p(1.858,5.563,1.858),.107,.131,bark);
      d.rod(p(-1.891,5.624,1.891),p(0,7.022,0),.069,cedar,7);
    }
    for(let i=-7;i<=7;i++) d.board(0,3.685,i*.217,3.285,.121,.212,d.vary(oak,.28));
    for(const x of [.499,1.282]) d.rod([x,-.12,2.275],[x,4.387,1.445],.066,oak,7);
    for(let i=0;i<12;i++) {
      const y=.212+.309*i,z=2.253-y*.184;
      d.board(.893,y,z+.044,.93,.078,.089,d.vary(cedar,.25));
      for(const x of [.506,1.279]) d.stud([x,y,z+.095],Z,.018,iron);
    }
    d.rod([0,6.83,0],[0,7.841,0],.075,bark);
    d.turn(0,0,[[6.902,.201],[7.023,.144],[7.144,.063]],i=>i===0?iron:brass,8);
    d.rod([0,7.722,0],[0,7.944,0],.104,brass,6,.005);
    pennon(d,0,7.728,0,1.15);
    banner(d,-.624,4.48,1.691,1.216);
    // A second standard facing the side approach.
    const offset=d.v.length;
    banner(d,0,4.492,1.703,1.403);
    for(let i=offset;i<d.v.length;i+=3) [d.v[i],d.v[i+2]]=[d.v[i+2],-d.v[i]];
  });
}

function hearth(d) {
  d.turn(0,0,[[0,.855],[.059,.783],[.085,.642]],0x292020,17);
  for(let i=0;i<17;i++) {
    const t=i*TAU/17,r=.752+.078*d.rand(),k=.17+.074*d.rand(),c=d.vary(0x776e65,.35);
    d.turn(cos(t)*r,sin(t)*r,[[-.061,k*.68],[.031,k],[.114+d.rand()*.047,k*.92,k*.921,-.026],[.183+d.rand()*.117,k*.556,k*.47,.024]],j=>tint(c,.631+j*.176),7,true,t);
  }
  for(let i=0;i<7;i++) {
    const a=i*TAU/7,point=(r,y)=>[sin(a)*r,y,cos(a)*r];
    const start=point(.635,.126),end=point(.125,.276+.062*d.rand());
    d.rod(start,end,.083,(_,j)=>tint(cedar,.55+.125*(j%4)),8,.062);
    d.rod(lerp(start,end,-.008),lerp(start,end,.014),.067,cut,8);
    d.rod(lerp(start,end,.506),end,.085,0x352122,8,.07);
  }
  // Suspended cast iron stew pot on a lashed tripod.
  for(let i=0;i<3;i++) {
    const t=TAU*i/3-PI/2,a=[cos(t)*.974,-.07,sin(t)*.974],b=[-cos(t)*.245,2.052,-sin(t)*.245];
    d.rod(a,b,.054,d.vary(bark,.28),8,.038);
    d.rod(lerp(a,b,.988),b,.039,cut,8);
  }
  wraps(d,0,1.577,0,.131,5);
  for(let j=0;j<5;j++) arc(d,[0,1.578-.057*j,0],j%2?X:Z,Y,.038,.009,steel,0,TAU,7);
  arc(d,[0,1.018,0],X,Y,.314,.016,iron,0,PI,12);
  for(const s of sides) d.rod([s*.233,1.018,0],[s*.334,1.018,0],.041,steel);
  d.turn(0,0,[[.692,.129],[.741,.227],[.829,.29],[.923,.308],[1.012,.279],[1.04,.254],[1.062,.282],[1.089,.276],[1.085,.244],[1.015,.229]],k=>[0x472523,0x522e24,0x2d2726,0x302f2e,iron,steel,iron,steel,0x24211e][k],16,false);
  d.rod([0,1,0],[0,1.022,0],.24,0x9d4423,16);
  for(let i=0;i<19;i++) {
    const a=TAU*d.rand(),r=.199*d.rand();
    d.egg([r*sin(a),1.017,r*cos(a)],[.034,.016,.027],d.vary([0xda7828,0x71763c,0xe3b972][i%3]),5);
  }
}
export function makeCampfire() {
  const g=prop('Hanging cauldron',hearth),d=new Cut(),motions=[];
  // All fire tongues and cinders share one animated vertex buffer. The
  // radiance is unlit, so no extra scene lights or transparent sorting.
  for(let i=0;i<24;i++) {
    const a=TAU*i/24,r=i%3===0?.156:.35+.094*d.rand(),x=sin(a)*r,z=cos(a)*r;
    const w=.062+.057*d.rand(),h=.247+.3*d.rand()+(i%3===0?.126:0);
    const at=(j,k)=>[x+w*cos(j*TAU/5)*[.591,1,.56,0][k]+[0,.034,-.036,.071][k],.116+h*[0,.275,.601,1][k],z+w*sin(j*TAU/5)*[.591,1,.56,0][k]];
    const start=d.v.length;
    for(let j=0;j<5;j++) {
      const color=[0xed390b,i%2===0?0xffea79:0xffbd29,0xff7113,0xf64108];
      for(let k=0;k<3;k++) {
        d.tri(at(j,k),at(j+1,k),at(j,k+1),color[k],color[k],color[k+1]);
        if(k<2) d.tri(at(j+1,k),at(j+1,k+1),at(j,k+1),color[k],color[k+1],color[k+1]);
      }
    }
    motions.push([start,d.v.length,d.rand()*TAU,6+6*d.rand(),false]);
  }
  for(let i=0;i<38;i++) {
    const a=TAU*i/38,r=.126+.414*d.rand(),x=sin(a)*r,z=cos(a)*r;
    const start=d.v.length;
    if(i%2===0) {
      d.rod([x,.197,z],[x,.236,z],.044,d.vary(0xff560a,.4),6,.032);
    } else {
      d.turn(x,z,[[.206,.001],[.245,.012],[.263,.001]],0xffbc32,4,false);
      motions.push([start,d.v.length,d.rand(),.79+d.rand()*.89,true]);
    }
  }
  const geometry=d.finish(),pos=geometry.attributes.position,rest=pos.array.slice();
  pos.setUsage(THREE.DynamicDrawUsage);
  geometry.boundingSphere=new THREE.Sphere(new THREE.Vector3(0,.882,0),1.26);
  attach(g,geometry,ember);
  g.userData.tick=t=>{
    for(const [start,end,phase,rate,spark] of motions) {
      const angle=phase+rate*t,f=angle%1,amp=spark?f:1+.205*sin(angle)+.119*sin(1.81*angle);
      const dx=spark?.25*f*sin(5*f+phase*TAU):.15*sin(.76*angle),dz=spark?.151*f*cos(6*f+phase*TAU):.097*cos(angle);
      for(let i=start;i<end;i+=3) {
        const u=spark?1:rest[i+1]-.116;
        pos.array[i]=rest[i]+dx*u;
        pos.array[i+1]=spark?.224+(rest[i+1]-.224)*(1-f)+1.31*f:amp*u+.116;
        pos.array[i+2]=rest[i+2]+dz*u;
      }
    }
    pos.needsUpdate=true;
  };
  g.userData.tick(0); return g;
}

// --------------------------------------------------------------------------
// Wildlife. Everything, including eyes, individual claws and the loose locks
// over the shoulder, is bound into a single mesh. Bind-space stations run
// along the spine from negative Z (nose) to positive Z (tail).
const soot=0x201b1b, nose=0x201e22, lip=0x27161c;
const pelts={
  wolf:{back:0x46454a, dark:0x5a5757, coat:0x8d877d, light:0xbfb49e, bib:0xe2d5bb, mask:0x4e4845, tips:0x393538},
  bear:{back:0x75432a, dark:0x45251f, coat:0x673621, light:0xa66a40, bib:0xb88754, mask:0x472c24, tips:0x32201c}
};
// [z, y, x radius, upper depth, lower depth, centre x]
function spine(d,stations,shade,n=12) {
  d.loft(stations.map(([z,y,r,up,down=up,x=0])=>Array.from({length:n},(_,i)=>{
    const a=TAU*i/n;
    return [x+cos(a)*r,y+sin(a)*(i<n/2?up:down),z];
  })),(i,j)=>{
    const h=sin((j+.5)*TAU/n);
    return typeof shade==='function'?shade(i,h,j):shade;
  });
}
// Triangular ridge on a shaped lock of fur. Its buried root avoids a seam
// as the underlying skin stretches; the tips catch the rim light.
function lock(d,start,end,w,h,c,axis=X) {
  const v=norm(sub(end,start));
  const u=norm(cross(v,axis)), side=cross(u,v);
  const p=lerp(start,end,.37),a=plus(p,mul(side,w)),b=plus(p,mul(side,-w));
  const top=plus(p,mul(u,h)),bottom=plus(p,mul(u,-h));
  for(const [m,n,k] of [[a,top,1.13],[top,b,.941],[b,bottom,.82],[bottom,a,.93]]) {
    d.tri(start,m,n,tint(c,k)); d.tri(n,m,end,tint(c,k*.944));
  }
}

function torso(d,bear,p) {
  const stations=bear?[
    [-.815,.749,.162,.172,.165],[-.685,.711,.243,.235,.253],[-.521,.69,.337,.306,.377],
    [-.354,.701,.364,.349,.404],[-.214,.687,.356,.334,.396],[-.059,.63,.351,.309,.358],
    [.133,.594,.339,.304,.317],[.321,.59,.343,.309,.303],[.491,.582,.293,.271,.269],
    [.618,.571,.19,.192,.211],[.652,.567,.077,.088,.111]
  ]:[
    [-.739,.768,.131,.149,.121],[-.611,.722,.184,.174,.167],[-.486,.681,.207,.218,.249],
    [-.384,.65,.219,.237,.309],[-.251,.62,.22,.232,.288],[-.098,.595,.195,.211,.225],
    [.076,.596,.168,.192,.169],[.215,.6,.162,.193,.161],[.364,.599,.187,.213,.188],
    [.474,.581,.166,.188,.182],[.568,.551,.104,.125,.125],[.593,.537,.051,.081,.074]
  ];
  spine(d,stations,(i,h,j)=>{
    let c;
    if(bear) c=h>.72?p.back:h>.32?blend(p.coat,p.back,.48):h>-.42?p.coat:p.dark;
    else if(h>.734 || (h>.36&&i>2&&i<7)) c=h>.944?p.back:p.dark;
    else c=h<-.64?p.bib:h<0?p.light:p.coat;
    return d.vary(c,.139);
  },16);
  // Ragged silver or chestnut mantle, extending past the smooth contour.
  for(const side of sides) {
    for(let i=1;i<stations.length-2;i++) {
      const [z,y,r,h,low]=stations[i];
      for(let k=0;k<(i<4?5:3);k++) {
        const a=1.27-k*.413+.21*(d.rand()-.5),radius=cos(a)*r;
        const base=[side*radius*.82,y+sin(a)*h*.75,z-.035];
        const end=[side*(radius+.026+d.rand()*.018),y+sin(a)*h-.021-.064*d.rand(),z+.082+d.rand()*.083];
        const c=bear?(k<2?p.back:k<4?p.coat:p.dark):[p.back,p.dark,p.coat,p.light,p.bib][k];
        lock(d,base,end,.043+d.rand()*.018,.031+d.rand()*.019,d.vary(c,.26),[cos(a)*-side,sin(a),0]);
      }
      if(i<5) {
        const end=[side*r*.621,y-low-.039-d.rand()*.031,z+.062];
        lock(d,[side*r*.53,y-low*.64,z-.073],end,.061,.037,d.vary(bear?p.dark:p.bib));
      }
    }
    // Gorge and contrasting ruff on the chest.
    for(let k=0;k<4;k++) {
      const x=side*(.031+.038*k)*(bear?1.43:1);
      const top=[x,.688,-.582+k*.012];
      const bottom=[x*1.22,.397+k*.047-(bear?.045:0),-.498-k*.018-(bear?.112:0)];
      lock(d,top,bottom,.073,.054,d.vary(bear?(k<2?p.light:p.coat):k<3?p.bib:p.light,.19));
    }
  }
  for(let i=0;i<6;i++) {
    const [z,y,,h]=stations[i+1];
    lock(d,[0,y+h*.84,z-.071],[.016*sin(i*2),y+h+.034+(i<2?.025:0),z+.145],.078,.049,d.vary(p.back,.237));
  }
}

function face(d,bear,p,bones) {
  const w=bear?1.278:1, f=bear?1.059:1;
  // Broad brow, flat cheek planes and a long, narrowing bridge.
  const skull=[[-.913,.746,.073,.067,.063],[-.871,.771,.115,.099,.109],[-.812,.782,.146,.14,.146],[-.726,.776,.168,.177,.162],[-.648,.769,.153,.154,.147],[-.581,.749,.123,.117,.115]];
  spine(d,skull.map(([z,y,r,u,l])=>[z,y,r*w,u*f,l*f]),(i,h)=>{
    const c=h>.66?p.coat:h>-.24?p.mask:bear?p.coat:p.light;
    return d.vary(c,.145);
  },12);
  const snoutWidth=bear?1.378:1, muzzleZ=bear?.038:0, muzzleY=bear?-.022:0;
  const snout=([z,y,r,u,l])=>[z+muzzleZ,y+muzzleY,r*snoutWidth,u*f,l*f];
  spine(d,[[-1.066,.709,.051,.034,.042],[-1.029,.715,.07,.057,.052],[-.959,.723,.081,.068,.059],[-.886,.729,.096,.091,.072],[-.805,.738,.12,.119,.091]].map(snout),
    (i,h)=>d.vary(h>.67?(bear?p.light:p.coat):h<-.82?lip:h<.16?p.bib:bear?p.bib:p.light,.098));
  spine(d,[[-1.095,.733,.041,.025,.023],[-1.079,.734,.063,.044,.032],[-1.042,.738,.059,.039,.028],[-1.022,.734,.05,.021,.021]].map(snout),
    (_,h)=>h>.76?0x413d40:nose,10);
  // Wet lower lip, tongue, jaw and teeth all move with their respective bones.
  spine(d,[[-1.052,.674,.049,.008,.01],[-.956,.668,.075,.012,.016],[-.838,.666,.084,.028,.046]].map(snout),lip,8);
  for(const s of sides) {
    d.egg([s*.035*snoutWidth,.737+muzzleY,-1.093+muzzleZ],[.012*snoutWidth,.008,.007],0x0e0e11,6);
    for(let i=0;i<3;i++) {
      const r=.014*(i===0?1.22:.63),z=-1.015+i*.048+muzzleZ,x=s*(.057+i*.008)*snoutWidth;
      const a=[x,.679+muzzleY,z],b=[x*.977,.679+muzzleY-(i===0?.063:.032),z+.01];
      d.rod(a,b,r,ivory,6,.001);
      d.egg([s*(.073+.004*i)*snoutWidth,.694+muzzleY+.012*(i%2),z+.021],[.005,.004,.006],p.mask,5);
    }
    // Dark framing, raised brows and amber inset eyes, tilted inwards.
    const plane=([x,y],off=0)=>[s*x*w,.79+(y-.79)*f,-.936+.55*x-off];
    const eye=(points,c,k)=>d.shape(points,v=>plane(v,k),c);
    const mask=[[.036,.791],[.071,.828],[.135,.844],[.153,.812],[.114,.757],[.079,.763]];
    d.loft([.006,-.092].map(z=>mask.map(pt=>plane(pt,z))),p.mask,false);
    eye(mask,soot,.006);
    eye([[.05,.798],[.081,.801],[.129,.827],[.116,.785],[.084,.773]],0xffa31b,.011);
    eye([[.064,.797],[.094,.806],[.113,.812],[.1,.783],[.079,.783]],0xffdf68,.012);
    eye([[.08,.799],[.096,.806],[.098,.794],[.092,.779],[.083,.787]],0x241611,.014);
    eye([[.081,.799],[.086,.805],[.092,.801],[.086,.795]],ivory,.016);
    const brow=[[.032,.794],[.063,.834],[.129,.851],[.156,.878],[.151,.832],[.104,.826],[.064,.804]];
    d.loft([brow.map(pt=>plane(pt,.013)),brow.map(([x,y])=>plane([x*.84,y+.055],-.117))],p.coat,false);
    eye(brow,bear?p.dark:p.mask,.013);
    eye([[.049,.842],[.125,.867],[.102,.843]],p.light,.016);
    const cheek=[[.077,.759],[.118,.765],[.155,.797],[.148,.748],[.108,.737]];
    d.loft([.009,-.089].map(z=>cheek.map(pt=>plane(pt,z))),bear?p.coat:p.light,false);
    eye(cheek,bear?p.coat:p.bib,.009);
    // Feathered cheeks progressively sweep back into the shoulder ruff.
    for(let i=0;i<4;i++) {
      const a=[s*(.093+.008*i)*w,.818-.044*i,-.822+.014*i];
      const b=[s*(.205+(i%2)*.038-.004*i)*w,.807-.063*i,-.616+.033*i];
      const c=bear?[p.mask,p.coat,p.dark,p.coat][i]:[p.mask,p.light,p.bib,p.light][i];
      lock(d,a,b,.069,.049,d.vary(c),Y);
    }
    // The wolf's ears are folded triangular shells, the bear's round cups.
    if(bear) {
      d.egg([s*.165,.929,-.692],[.093,.104,.056],p.dark,10);
      d.egg([s*.174,.934,-.729],[.065,.069,.027],0x3d251f,9);
      d.egg([s*.17,.914,-.749],[.045,.043,.016],0x75503b,8);
    } else {
      const a=[s*.035,.899,-.791],b=[s*.172,.858,-.719],c=[s*.145,1.079,-.666],e=[s*.102,.884,-.604],ridge=[s*.128,.986,-.76];
      d.tri(a,c,e,p.dark); d.tri(b,e,c,p.tips); d.tri(a,e,b,p.coat);
      d.tri(a,b,ridge,p.light); d.tri(b,c,ridge,p.mask); d.tri(a,ridge,c,p.coat);
      const inner=[s*.127,.974,-.769];
      d.tri([s*.066,.913,-.787],inner,[s*.147,.899,-.75],0x604139);
      d.tri([s*.066,.913,-.787],inner,[s*.142,1.04,-.713],0x825e50);
      d.tri([s*.147,.899,-.75],inner,[s*.142,1.04,-.713],0x402c2d);
    }
  }
  d.skin=[bones.jaw];
  spine(d,[[-1.046,.628,.039,.022,.016],[-1.019,.625,.062,.023,.031],[-.92,.618,.073,.026,.041],[-.826,.629,.094,.043,.046],[-.781,.65,.067,.061,.061]].map(snout),(_,h)=>h>.43?lip:h<-.46&& !bear?p.bib:bear?p.mask:p.light,10);
  spine(d,[[-1.021,.647,.023,.009,.006],[-.972,.647,.043,.012,.009],[-.849,.657,.058,.023,.012]].map(snout),0xb55352,8);
  for(const s of sides) {
    const x=s*.051*snoutWidth;
    d.rod([x,.639+muzzleY,-.995+muzzleZ],[x*1.088,.681+muzzleY,-1.006+muzzleZ],.013,ivory,6,.002);
    d.rod([x*.49,.637+muzzleY,-1.033+muzzleZ],[x*.52,.659+muzzleY,-1.041+muzzleZ],.009,ivory,5,.005);
  }
}

function brush(d,bear,p) {
  if(bear) {
    spine(d,[[.554,.643,.058,.059],[.649,.616,.081,.087],[.702,.568,.054,.043],[.716,.529,.022,.016]],()=>d.vary(p.dark),8);
    return;
  }
  const curve=[[.451,.654,.06,.073],[.587,.595,.092,.082],[.708,.494,.111,.123],[.815,.394,.124,.138],[.938,.327,.087,.111],[1.055,.314,.052,.083],[1.138,.344,.007,.008]];
  spine(d,curve,(i,h)=>d.vary(i>=4?p.tips:h>.34?p.dark:h<-.42?p.light:p.coat),10);
  for(const s of sides) for(let i=1;i<5;i++) {
    const [z,y,r,h]=curve[i];
    lock(d,[s*r*.55,y+.01,z-.074],[s*r*1.15,y-h*.777,z+.111],.043,.058,i===4?p.tips:p.dark,Y);
    lock(d,[s*r*.202,y-.012,z-.041],[s*r*.631,y-h-.061,z+.081],.044,.029,i===4?p.tips:p.light);
  }
}

function leg(d,bear,p,L) {
  const {side:s,hind,hip,knee,ankle,upper,lower,paw}=L;
  const [x,y,z]=hip,[,ky,kz]=knee,[,ay,az]=ankle;
  const w=bear?1.436:1, dark=bear?p.tips:p.coat;
  // Shoulder / haunch, elbow, wrist and hock form one continuous surface.
  d.skin=([,v])=>v>ky?[upper,lower,.46*smooth((ky+.099-v)/.099)]:v>ay+.041?[upper,lower,.46+.54*smooth((ky-v)/.092)]:[lower,paw,.63*smooth((ay+.041-v)/.078)];
  const profile=hind?[
    [ay-.039,.052,.055,0,az],[ay+.036,.047,.058,0,az+.018],[.229,.048,.063,0,az+.067],
    [.279,.061,.073,0,az+.057],[ky-.035,.08,.114,0,kz+.081],[ky+.021,.091,.112,0,kz+.027],
    [y-.09,.117,.148,0,z-.009],[y+.025,.116,.152,-s*.013,z+.013],[y+.104,.087,.114,-s*.028,z],[y+.142,.043,.071,-s*.06,z-.009]
  ]:[
    [ay-.044,.051,.051,0,az],[ay+.023,.05,.058,0,az+.009],[.191,.043,.049,0,az+.022],
    [ky-.063,.055,.068,0,kz-.026],[ky,.064,.082,0,kz],[ky+.064,.076,.106,0,kz-.016],
    [y-.066,.091,.138,0,z],[y+.03,.098,.123,-s*.004,z-.022],[y+.113,.078,.104,-s*.027,z-.031],[y+.168,.043,.063,-s*.072,z-.037]
  ];
  d.turn(x,0,profile.map(([a,b,c,dx,dz])=>[a,b*w,c*w,dx,dz]),(i,j)=>{
    const c=bear?(i>4?p.coat:i>2?p.dark:p.tips):(i<2?p.bib:i<4?p.light:j<4?p.coat:p.dark);
    return d.vary(c,.146);
  },10);
  for(let i=0;i<3;i++) {
    lock(d,[x+s*.048*w,y+.076-i*.081,z-.091],[x+s*.123*w,y-.033-i*.074,z+.081],.033,.037,d.vary(i===2?dark:p.coat),Y);
  }
  if(hind) lock(d,[x,.412,kz+.068],[x,.235,az+.158],.069,.047,dark);
  d.skin=[paw];
  const pawColor=bear?p.dark:p.light;
  d.turn(x,az,[[.009,.068*w,.104*w,0,-.035],[.049,.081*w,.108*w,0,-.039],[.098,.061*w,.079*w,0,-.009],[.123,.046*w,.057*w]],(i,j)=>d.vary(pawColor,.14),10);
  const toes=bear?5:4;
  for(let i=0;i<toes;i++) {
    const t=(i/(toes-1)-.5)*2,tx=x+t*.058*w,tz=az+(-.107+.032*t*t)*w;
    d.egg([tx,.043,tz],[(bear?.025:.026)*w,.044,.054*w],d.vary(bear?p.tips:p.bib,.12),6);
    d.rod([tx,.048,tz-.031*w],[tx+t*.009,.013,tz-(bear?.101:.077)*w],.014*w,bear?0xccac7d:soot,5,.001);
  }
}

// Bone origins are specified in bind space, relative transforms are derived
// once per new skeleton. All instances of each species share the buffers.
function anatomy(bear) {
  const d=new Cut(),p=bear?pelts.bear:pelts.wolf,rig=[],legs=[];
  d.bones=[]; d.weights=[];
  function joint(name,parent,pos) {
    return rig.push({name,parent,pos})-1;
  }
  const body=joint('spine',-1,[0,.598,0]),neck=joint('nape',body,[0,.655,-.395]);
  const head=joint('skull',neck,[0,.742,-.661]),jaw=joint('jaw',head,[0,.646,-.812]);
  const tail=joint('tail',body,[0,.617,.505]),tip=joint('brush',tail,[0,.442,.762]);
  d.skin=([,,z])=>[body,neck,smooth((-z-.349)/.312)];
  torso(d,bear,p);
  d.skin=[head]; face(d,bear,p,{jaw});
  d.skin=([,,z])=>[tail,tip,smooth((z-.637)/.288)]; brush(d,bear,p);
  for(const hind of [false,true]) for(const side of sides) {
    const x=side*(bear?.223:.138),z=hind?.348:-.335;
    const hip=[x,.591,z];
    const knee=[x,hind?.369:.341,z+(hind?-.11:.081)];
    const ankle=[x,.113,z+(hind?.039:-.019)];
    const id=(side<0?'left ':'right ')+(hind?'rear ':'front ');
    const upper=joint(id+'upper',body,hip),lower=joint(id+'lower',upper,knee),paw=joint(id+'paw',lower,ankle);
    const a=sub(hip,knee),b=sub(knee,ankle);
    const L={side,hind,hip,knee,ankle,upper,lower,paw,
      lengthA:Math.hypot(...a),lengthB:Math.hypot(...b),restA:Math.atan2(a[2],a[1]),restB:Math.atan2(b[2],b[1])};
    legs.push(L); leg(d,bear,p,L);
  }
  return {geometry:d.finish(),rig,legs,body,neck,head,jaw,tail,tip};
}

const acos=v=>Math.acos(min(1,max(-1,v)));
function poseLeg(b,L,pitch,dy,dz,forward,lift,curl,spread,fall) {
  const {upper,lower,paw,side,hind,hip,ankle,lengthA:a,lengthB:c,restA,restB}=L;
  const sn=sin(pitch),cs=cos(pitch);
  const height=.598+dy+(hip[1]-.598)*cs-hip[2]*sn-ankle[1]-lift;
  const stride=dz+(hip[1]-.598)*sn+hip[2]*cs-ankle[2]+forward;
  const dist=max(.132,Math.hypot(height,stride));
  const target=Math.atan2(stride,height)-pitch, sign=hind?1:-1;
  const thigh=target+sign*acos((dist*dist+a*a-c*c)/(2*dist*a))-restA;
  const shin=target-sign*acos((dist*dist+c*c-a*a)/(2*dist*c))-restB-thigh;
  b[upper].rotation.set(mix(thigh,(hind?-.41:.75)+.159*side,fall),0,mix(side*spread,-.08,fall));
  b[lower].rotation.x=mix(shin,hind?-.56:.2,fall);
  b[paw].rotation.x=mix(-thigh-shin-pitch+curl,-.39,fall);
}

let animalSerial=0;
export function makeBeast(kind) {
  const bear=kind==='bear',name=bear?'bear':'wolf';
  const model=cached(name,()=>anatomy(bear));
  const {rig,geometry,legs,body,neck,head,jaw,tail,tip}=model;
  const root=group(name);
  const mesh=new THREE.SkinnedMesh(geometry,surface.clone());
  mesh.name=bear?'Russet bear':'Silver wolf';
  mesh.castShadow=mesh.receiveShadow=true;
  // Conservative bound covers the leap without doing a CPU skin pass each frame.
  mesh.boundingSphere=new THREE.Sphere(new THREE.Vector3(0,.69,-.211),1.734);
  const b=rig.map(r=>{ const bone=new THREE.Bone(); bone.name=r.name; return bone; });
  rig.forEach(({parent,pos},i)=>{
    b[i].position.fromArray(parent<0?pos:sub(pos,rig[parent].pos));
    (parent<0?mesh:b[parent]).add(b[i]);
  });
  mesh.bind(new THREE.Skeleton(b));
  mesh.scale.setScalar(bear?1.494:.972);
  root.add(mesh);
  let time=(animalSerial++*.721)%TAU,gait=time;

  function animate(dt,{speed=0,action='idle',progress=0}={}) {
    const p=clamp(progress),velocity=clamp(speed/8)*8;
    const dying=action==='dead',hurt=action==='hurt'?sin(PI*Math.sqrt(p)):0;
    const heavy=action==='heavy',attack=heavy||action==='light';
    const fall=dying?smooth((p-.04)/.766):0,relax=1-fall;
    const stagger=dying?sin(PI*smooth(p/.597)):0;
    time+=dt*relax;
    const cadence=bear?.615+.211*velocity:.776+.267*velocity;
    gait=(gait+dt*TAU*cadence)%TAU;
    const run=clamp(velocity/3.79)*relax*(attack?0:1-hurt),gallop=smooth((velocity-2.32)/2.024);
    const breath=sin(time*(bear?2.37:3.62))*relax;
    const watch=sin(time*1.17)*cos(time*.331)*(1-run)*relax;

    // Pull back, crouch, then reach full extension at the hit marker (0.5).
    const prep=attack?sin(PI*smooth(p/.387)):0;
    const thrust=attack?smooth((p-.216)/.284)*(1-smooth((p-.5)/.485)):0;
    const fly=attack?sin(PI*smooth((p-.194)/.561)):0;
    const land=attack?sin(PI*smooth((p-.635)/.256)):0;
    const bite=attack?smooth((p-.069)/.25)*(1-smooth((p-.43)/.112)):0;
    const swipe=bear&&heavy?thrust:0;
    const kick=thrust*(heavy?.549:.291),jump=fly*(heavy?.285:.14);
    const bob=run*(.026*sin(gait*2-.8)+gallop*.036*sin(gait+.814));
    const dy=.006*breath+bob+jump-.087*prep-.074*land-.047*hurt-.073*stagger;
    const dz=.095*prep-kick+.103*hurt;
    const pitch=run*.063*sin(gait)*gallop-.118*prep+.114*fly-.163*thrust+.106*hurt-.066*land+.22*swipe;
    const roll=run*(1-gallop)*.039*cos(gait)+.13*hurt-.137*swipe;
    const rollLift=(bear?.196:.137)*sin(PI*fall);
    b[body].position.set(-fall*(bear?.26:.186),mix(.598+dy,bear?.394:.246,fall)+rollLift,dz);
    b[body].rotation.set(mix(pitch,-.026,fall),.035*run*cos(gait)-.147*hurt+.157*swipe,mix(roll,1.561,fall));
    b[neck].rotation.set(.036*breath-.089*run+.143*prep-.071*thrust+.181*hurt-.2*fall,.069*watch,0);
    b[head].rotation.set(.036*watch-.572*pitch+.08*prep+.216*bite-.125*thrust+.136*hurt-.19*fall,.097*watch-.252*hurt+.172*fall,.089*watch+.217*swipe);
    b[jaw].rotation.x=-.075-.029*breath-.167*run-(heavy?.68:.56)*bite-.309*hurt-.147*fall;
    b[tail].rotation.set(.048*breath-.39*run-.4*fly+.258*prep+.213*fall,(.139*sin(time*2.169)+run*.142*sin(gait+.7))*relax,0);
    b[tip].rotation.set(.152*sin(time*2.45)*relax-.106*run,.193*sin(time*2.169-.621)*relax,0);

    for(const L of legs) {
      const {side,hind}=L,front=!hind;
      // Opposed diagonals in a trot converge into an offset pair in a gallop.
      const phase=gait+(hind?PI:0)+(side>0?mix(PI,.764,gallop):0);
      const swing=max(0,cos(phase));
      const track=run*(.201+.124*gallop)*sin(phase),step=run*(.109+.048*gallop)*swing;
      const reach=front?(heavy?.392:.251):-.159;
      const rake=front&&side>0?swipe:0;
      const forward=track+kick+reach*thrust+.035*side*thrust+.088*rake;
      const lift=step+jump+(front?.116:.074)*thrust+.357*rake+.042*land;
      const curl=-.401*swing*run+thrust*(front?.234:-.639)+.451*rake;
      const spread=.047*thrust+.267*rake*(1.5-p*2.88);
      poseLeg(b,L,pitch,dy,dz,forward,lift,curl,spread,fall);
    }
  }
  animate(0);
  return {root,animate};
}
