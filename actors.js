import * as THREE from 'three';

// The sculpt and the rig use centimetres. A single, fixed conversion below root
// keeps every public transform in metres (including the origin under the feet).
const V = THREE.Vector3;
const {sin, cos, sqrt, PI, abs, pow, max, min} = Math;
const TAU = PI * 2, sides = [-1, 1];
const mix = (a,b,t) => a + (b-a)*t;
const clamp = x => max(0,min(x,1));
const smooth = t => (t=clamp(t), t*t*(3-2*t));
const ramp = (a,b,x) => smooth((x-a)/(b-a));
const blend = (a,b,t) => a.map((x,i)=>mix(x,b[i],t));
const signedPow = (v,p) => Math.sign(v)*pow(abs(v),p);
const down = new V(0,-1,0), up = new V(0,1,0), across = new V(1,0,0);
const skin=0xc78a67, blush=0xa96446, hair=0x39241e, hairLight=0x573326;
const linen=0xe1d2b0, shade=0xb9a483, cream=0xf7e4bc, flax=0xd7b885;
const hide=0x70402a, russet=0x975634, walnut=0x4b2a20, dark=0x321f1a, seam=0xb07a47;
const red=0x852536, scarlet=0xb7352a, wine=0x521c26, gold=0xd7a255, brass=0xa16a35;
const iron=0x465057, steel=0x8797a2, light=0xc4cfd0, edge=0xe4e7dc, black=0x1c1a1c;
const cloth=0x3c3938, blue=0x234361;
const standard = new THREE.MeshStandardMaterial({vertexColors:true,flatShading:true,roughness:.8,metalness:.06,side:THREE.DoubleSide});
const polished = new THREE.MeshStandardMaterial({vertexColors:true,flatShading:true,roughness:.4,metalness:.34,side:THREE.DoubleSide});
const library = new Map();

// Emit coloured triangles straight into one buffer per articulated piece. No
// individual rivet, seam, plate, buckle or strand of hair becomes a draw call.
class Sculpt {
  constructor(){ this.p=[]; this.c=[]; this.paint=new THREE.Color(); }
  tri(a,b,c,col,t=1){
    this.p.push(...a,...b,...c);
    const {r,g,b:z}=this.paint.setHex(col).multiplyScalar(t);
    for(let i=0;i<3;i++) this.c.push(r,g,z);
  }
  quad(a,b,c,d,col,t=1){ this.tri(a,b,d,col,t); this.tri(b,c,d,col,t); }
  join(a,b,col,t=1){
    for(let i=0;i<a.length;i++){
      const j=(i+1)%a.length;
      this.quad(a[i],a[j],b[j],b[i],typeof col==='function'?col(i):col,t);
    }
  }
  cap(ring,col){for(let i=2;i<ring.length;i++) this.tri(ring[0],ring[i-1],ring[i],col);}
  // Cross-sections: [height, half width, half depth, centre x, centre z].
  loft(rows,col,n=12,warp=null,power=1,caps=true){
    let prev;
    rows.forEach(([y,w,d,x=0,z=0],j)=>{
      const loop=Array.from({length:n},(_,i)=>{
        const a=TAU*i/n;
        const pt=[x+w*signedPow(sin(a),power),y,z+d*signedPow(cos(a),power)];
        return warp ? warp(pt,a,j,i) : pt;
      });
      const tone=Array.isArray(col)?col[max(j-1,0)]:col;
      if(prev) this.join(prev,loop,tone);
      else if(caps) this.cap(loop.slice().reverse(),tone);
      if(j===rows.length-1 && caps) this.cap(loop,tone);
      prev=loop;
    });
  }
  oval([x,y,z],[w,h,d],col,n=8,b=4){
    const rows=[];
    for(let i=0;i<b;i++){
      const a=(i/(b-1)-.5)*2.57;
      rows.push([y+h*sin(a),w*cos(a),d*cos(a),x,z]);
    }
    this.loft(rows,col,n);
  }
  rod(a,b,r,col,r2=r,n=6){
    const dir=new V(...b).sub(new V(...a)).normalize();
    const u=new V().crossVectors(dir,abs(dir.x)<.8?across:up).normalize();
    const v=new V().crossVectors(dir,u);
    const loop=(p,radius)=>Array.from({length:n},(_,i)=>{
      const q=TAU*i/n;
      return new V(...p).addScaledVector(u,cos(q)*radius).addScaledVector(v,sin(q)*radius).toArray();
    });
    const l=loop(a,r),h=loop(b,r2);
    this.join(l,h,col); this.cap(l.reverse(),col); this.cap(h,col);
  }
  // A patch in any coordinate plane, with a raised centre ridge.
  ridge(a,b,c,d,h,col){
    this.tri(a,b,h,col); this.tri(b,c,h,col,.91);
    this.tri(c,d,h,col,.79); this.tri(d,a,h,col,1.06);
  }
  geometry(){
    const g=new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.Float32BufferAttribute(this.p,3));
    g.setAttribute('color',new THREE.Float32BufferAttribute(this.c,3));
    g.computeVertexNormals(); g.computeBoundingSphere();
    return g;
  }
}
function piece(parent,key,draw,metal=false){
  if(!library.has(key)){
    const g=new Sculpt(); draw(g); library.set(key,g.geometry());
  }
  const m=new THREE.Mesh(library.get(key),metal?polished:standard);
  m.name=key; m.castShadow=true; m.receiveShadow=true;
  parent.add(m); return m;
}
function group(parent,name,x=0,y=0,z=0){
  const o=new THREE.Group(); o.name=name; o.position.set(x,y,z); parent.add(o); return o;
}
function buckle(g,x,y,z,w,h,tilt=0){
  const pt=(u,v)=>[x+u*cos(tilt)-v*sin(tilt),y+u*sin(tilt)+v*cos(tilt),z];
  const corners=[pt(-w,-h),pt(w,-h),pt(w,h),pt(-w,h)];
  corners.forEach((p,i)=>g.rod(p,corners[(i+1)%4],.33,gold));
  g.rod(pt(0,-h),pt(.15,.6*h),.26,brass);
}

// Local origin is the pivot at the top of the neck; front is -Z.
function head(g,kind,armor){
  const enemy=kind!=='hero', helm=armor==='steel', hood=kind==='archer'&&!helm;
  const beard=enemy?0x39291f:0x503024;
  g.loft([[1.9,3.9,4,0,-4.1],[3.3,5.7,5.9,0,-2.9],[6.1,7.4,7.1,0,-1],[9.7,8,8.8,0,-.4],[12,8.2,9.3,0,.1],[13.7,7.9,8.9,0,.4],[15.6,8.3,9.6,0,.35],[19,8.5,9.5,0,.7],[22.8,7.3,8.1,0,.9],[24.5,4.6,5,0,.7]],skin,16,null,.79);
  if(!helm){
    for(const s of sides){
      g.oval([s*8.05,10.5,.6],[1.27,2.75,1.65],skin);
      g.oval([s*8.9,10.6,.15],[.5,1.73,1],blush,6,3);
      const pt=(x,y,z)=>[s*x,y,z];
      g.ridge(pt(1.1,12.4,-9.1),pt(3.3,13.15,-8.95),pt(5.8,12.5,-7.75),pt(3.3,11.76,-8.85),pt(3.4,12.49,-9.32),0xf0dcc0);
      g.oval(pt(3.18,12.47,-9.21),[.72,.71,.33],0x253131,7,3);
      g.rod(pt(1.3,12.56,-9.2),pt(3.3,13.12,-9.2),.15,beard,.21,4);
      g.rod(pt(3.3,13.12,-9.2),pt(5.9,12.55,-7.88),.21,beard,.07,4);
      g.rod(pt(1.18,13.7,-9.25),pt(4.3,14.59,-8.76),.5,beard,.55,5);
      g.rod(pt(4.3,14.59,-8.76),pt(6.7,13.75,-6.7),.52,beard,.15,5);
      g.tri(pt(2.5,11.25,-9.25),pt(6.65,11.9,-7.28),pt(5.9,9.5,-7.97),0xb97859);
    }
    g.loft([[8.75,1.23,.92,0,-9.68],[9.35,1.89,1.58,0,-10.39],[10.24,1.3,1.7,0,-10.25],[14.56,.79,.82,0,-8.94]],skin,7);
    // Angular jaw, parted moustache and short stubble.
    g.loft([[enemy?-.4:1.17,3,3.5,0,-5.56],[2.75,5.38,5.65,0,-3.98],[5.24,7.45,6.5,0,-2.35],[7.1,7.87,6.55,0,-1.6]],beard,14,([x,y,z],a,j)=>[x,y+(j===3?4*pow(abs(sin(a)),7):0),z],.77);
    for(const s of sides){
      g.rod([s*.22,7.91,-9.65],[s*3.63,6.4,-8.92],.68,beard,.62,6);
      g.rod([s*3.63,6.4,-8.92],[s*4.48,4.26,-8.52],.64,beard,.19,5);
      g.rod([0,6.04,-9.51],[s*2.68,5.96,-9.12],.17,0x623329,.07,4);
      g.rod([s*7.71,13.6,-2.49],[s*7.54,7.91,-2.53],1.2,beard,.41);
    }
  }
  if(helm){
    // Peaked bascinet, folded visor with an actual gap between brow and cheek.
    g.loft([[3.1,10.7,11.4,0,1],[4,10.8,11.5,0,1],[15.4,10.36,12.1],[19.2,10.22,11.7],[23.1,8.8,10,0,.53],[26.6,5.3,6.8,0,1.2],[29.1,1,2,0,2.1]], [brass,iron,steel,steel,light,steel],16,([x,y,z],a,i)=>[x,y+(i<2?max(0,-cos(a))*7:0),z]);
    g.loft([[.1,9.7,10.6,0,.5],[2.63,10.85,12,0,.5],[9.4,11.18,12.3],[10.24,10.86,12.45]], [iron,steel,light],16,([x,y,z],a)=>[x,y,z-3.3*pow(max(0,-cos(a)),7)]);
    g.loft([[10.18,10.83,12.5],[13.6,10.75,12.2]],black,16);
    g.loft([[13.4,11.31,13.5],[14.42,11.22,13.4],[15.19,10.83,12.86]],[light,brass],16,([x,y,z],a)=>[x,y-.94*pow(max(0,-cos(a)),10),z]);
    g.rod([0,13.68,-13.24],[0,9.39,-15.25],.86,steel,.7);
    for(const s of sides){
      g.oval([s*10.54,12.7,-.6],[.94,2.74,2.74],brass);
      g.oval([s*11.32,12.7,-.6],[.68,1.45,1.45],light);
      for(let j=0;j<2;j++)for(let i=0;i<4;i++){
        const a=.24+i*.17+j*.053;
        g.oval([s*10.95*sin(a),5+j*2.4,-12.1*cos(a)-3.29*pow(cos(a),7)],[.56,.63,.6],black,5,2);
      }
    }
    for(let i=0;i<12;i++) g.oval([10.96*sin(i*PI/6),14.57,13*cos(i*PI/6)],[.48,.49,.48],gold,5,3);
    return;
  }
  if(hood){
    g.loft([[-2,14,11.5,0,3],[2,12,12,0,2],[14,10.7,13.8,0,1.5],[21,10,13.9,0,1],[25,7.85,10.8,0,2],[27,3.3,6,0,3]], [wine,0x632126,0x822a26,0x8c3229,0x67242b],16,([x,y,z],a,i)=>[x,y+(i<3?max(0,-cos(a))*3:0),z+(i<3?12*max(0,-cos(a)):0)]);
    for(const s of sides){
      const loop=[[0,21,-13],[s*6,19,-12],[s*8.9,14,-8.5],[s*9,6,-6],[s*10.3,1,-6]];
      loop.slice(1).forEach((p,i)=>g.rod(loop[i],p,.73,scarlet));
    }
    return;
  }
  // A fitted hair cap with a high temple line and a lower, uneven nape.
  const h=enemy?0x302521:hair;
  g.loft([[5,7.9,9.3,0,1.1],[12,9.56,10.7,0,1],[19,9.8,11,0,.78],[22.4,9.1,10.22,0,.62],[24.93,6.77,7.5,-.56,.43],[26.07,3.06,3.8,-1.2,.5]],h,16,([x,y,z],a,i)=>[x,y+(i===0?13*pow((1-cos(a))*.5,1.6):i===1?6*max(0,-cos(a)):0),z]);
  for(let i=0;i<18;i++){
    const a=i*TAU/18, c=cos(a), reach=max(0,-c);
    const y=enemy?6+9*reach:3.4+12.3*reach;
    const tone=[h,0x492d23,h,enemy?h:hairLight,0x40271d][i%5];
    const cut=(t,r,w)=>[24.2-t*(24.2-y+1.55*sin(13*i)),w,w*.88,sin(a+.21*t)*r,cos(a+.21*t)*r*1.12+.73];
    g.loft([cut(1,9.4,.19),cut(.68,9.08,1.81),cut(.35,8.55,2.5),cut(0,5.5,2.47)],tone,6);
    if(c>-.45&&!enemy){
      const lock=(a,y,r,w)=>[y,w,w*.91,sin(a)*r,cos(a)*r*1.13+1];
      g.loft([lock(a+.22,8.9+sin(i*4.4)*2,10.07,.1),lock(a+.17,15,9.83,1.92),lock(a,20.8,8.83,2.2),lock(a-.38,25,4.1,1.3)],i%3?h:hairLight,6);
    }
  }
  if(enemy) g.loft([[14.8,9.8,11.16,0,.6],[15.6,10.14,11.62,0,.6],[18.6,10.29,11.74,0,.6]],[wine,scarlet],16,([x,y,z])=>[x,y+.11*x,z]);
}

const shirt=[[-1,16.5,11.8],[4,17.5,12.8],[6,18.1,13.2],[9,17.25,12.05],[16,17.2,12.16],[24,19.3,13.55,0,-.45],[31,21.05,14.1,0,-.63],[38,22.43,13.1],[42,21.23,11.8],[45,17.7,9.7],[47.2,10,8.3]];
const breast=[[-1,16.9,12.5],[5,17.1,12.7],[10,16.62,12.5],[19,18.6,14],[28,21.3,15.5,0,-.7],[34,22,15.4,0,-.6],[41,21.1,12.54],[45,17.5,10.9],[47.5,11.1,8.64]];
function seamAt(rows,x,y,sign){
  let j=1;
  while(j<rows.length-1&&rows[j][0]<y) j++;
  const a=rows[j-1],b=rows[j], t=clamp((y-a[0])/(b[0]-a[0]));
  const rx=mix(a[1],b[1],t),rz=mix(a[2],b[2],t);
  return mix(a[4]||0,b[4]||0,t)+sign*rz*sqrt(max(.02,1-(x/rx)**2));
}
function straps(g,rows,face,small){
  const s=small?-1:1, w=small?1.46:2.44, offset=small?.6:1.36;
  const point=(t,u,h=.03)=>{
    const x=s*(-15+t*29)+u, y=.2+t*45-u*s*.55;
    return [x,y,seamAt(rows,x,y,face)+face*(offset+h)];
  };
  const strips=[[-w,-w+.39,seam],[-w+.39,w-.39,small?walnut:hide],[w-.39,w,seam]];
  for(let i=0;i<18;i++){
    const a=i/18,b=(i+1)/18;
    for(const [u,v,c] of strips) g.quad(point(a,u),point(a,v),point(b,v),point(b,u),c);
    for(const u of [-w,w]) g.quad(point(a,u),point(a,u,-1.55),point(b,u,-1.55),point(b,u),dark);
    if(i%3===1&&!small){
      for(const u of [-1.44,1.44]) g.rod(point(a,u,.12),point(a+.024,u,.12),.095,flax,.095,3);
    }
  }
  if(!small){
    const t=face>0?.69:.35;
    for(const u of [-2.74,2.74]) g.rod(point(t-.057,u,.75),point(t+.057,u,.75),.41,gold);
    for(const d of [-.057,.057]) g.rod(point(t+d,-2.74,.75),point(t+d,2.74,.75),.41,gold);
    g.rod(point(t-.057,0,.75),point(t+.006,0,.9),.28,brass);
    for(const d of [.125,.19,-.14]) g.oval(point(t+d,0,.15),[.55,.51,.53],gold,6,3);
  }
}
function torso(g,kind,armor){
  const enemy=kind!=='hero', mail=armor==='steel', bare=armor==='none';
  const rows=bare?shirt:breast;
  if(bare){
    g.loft(rows,[shade,linen,0xcdba99,linen,linen,linen,0xe8d9ba,linen,linen,linen],24,([x,y,z],a,j)=>{
      const k=sin(9*a+j*.47)+.62*cos(13*a-j*.32), d=(j<5?.68:.29)*k;
      return [x+d*sin(a),y+k*(j===2||j===3?1.24:.4),z+d*cos(a)];
    });
    for(const face of sides){
      // Tapered crease ridges radiating from each armpit and gathered waist.
      for(const s of sides){
        const pt=(x,y,d=0)=>[x*s,y,seamAt(rows,x*s,y,face)+face*d];
        for(const [x,y,u,v] of [[16,36,7,24],[15,30,10,18],[12,21,15,11],[5,16,8,5],[2,19,2,7],[16,15,10,8],[15,42,5,39]]){
          const m=mix(x,u,.63),n=mix(y,v,.63);
          g.ridge(pt(x,y),pt(m+1.75,n+.6),pt(u,v),pt(m-1.78,n-.6),pt(m,n,1.13),linen);
        }
      }
      straps(g,rows,face,true); straps(g,rows,face,false);
    }
    for(const s of sides){
      g.rod([s*14,45,-6.4],[s*14,45,6.4],s===1?2.38:1.66,hide);
      g.ridge([s*.9,43,-11.1],[s*7,49,-6.9],[s*12,45,-7.7],[s*6,38,-13.7],[s*6,44,-12.7],cream);
      for(let i=0;i<3;i++) g.rod([s*1.94,41-1.91*i,-12.63-i*.64],[-s*1.94,39-1.91*i,-13.27-i*.64],.21,walnut);
    }
  } else if(mail){
    g.loft(rows,[iron,steel,steel,steel,steel,steel,light,steel],16,([x,y,z],a)=>[x,y,z-1.34*pow(max(0,-cos(a)),9)]);
    for(let i=0;i<3;i++){
      const w=17.51+i*.71,d=13.44+i*.66;
      g.loft([[i*4,w+.5,d+.41],[i*4+1.12,w+.6,d+.5],[i*4+5.7,w,d]],[light,steel],16,([x,y,z],a)=>[x,y+max(0,-cos(a))*i*3.15,z]);
    }
    for(const f of sides)for(const s of sides){
      const pt=(x,y)=>[s*x,y,seamAt(rows,x*s,y,f)+f*(f<0?1.51:.23)];
      g.rod(pt(0,15),pt(13,33),.42,light,.6);
      g.rod(pt(13,33),pt(14.2,43),.6,brass,.6);
      for(let i=0;i<3;i++) g.oval(pt(13.76,34+i*3.51),[.7,.7,.7],gold,6,3);
    }
    g.loft([[38,18.41,14.87],[39.5,18,14.67],[43.5,14,12.94],[47,10,10],[50,10,10],[51,10.47,10.47]],[brass,steel,light,iron,light],16,([x,y,z],a,i)=>[x,y+abs(sin(a))*(i<3?4.5:0),z]);
  } else {
    g.loft(rows,[dark,hide,hide,0x79422c,0x81472d,0x81472d,hide,walnut],20);
    for(const f of sides){
      for(const s of sides){
        const pt=(x,y,h=.25)=>[s*x,y,seamAt(rows,s*x,y,f)+f*h];
        for(let i=0;i<3;i++){
          const y=10.3+i*7.7;
          const a=pt(.4,y),b=pt(15,y+4),c=pt(15.5,y+10.9),d=pt(.4,y+7.1);
          g.ridge(a,b,c,d,pt(8,y+6.11,1.51),i===1?hide:0x76422a);
          g.rod(a,pt(8,y+2,.94),.29,seam); g.rod(pt(8,y+2,.94),b,.29,seam);
          g.oval(pt(3.1,y+2.21,.81),[.53,.53,.5],gold,6,3);
        }
        g.rod(pt(13,33),pt(13.29,45),2.21,walnut,2.63,8);
        g.oval(pt(13,36,2.1),[.77,.77,.76],brass,7,3);
      }
      straps(g,rows,f,false);
    }
  }
  g.loft([[43,7.58,7.6],[48,6.2,6.21],[55,6.48,6.4,0,-.73]],skin,12);
  if(!mail) g.loft([[44,10,9.4],[47.61,9.02,8.78],[51,9.62,9.34],[51.68,9.7,9.53]],[bare?shade:walnut,bare?linen:hide,bare?cream:seam],14,([x,y,z],a,i)=>[x,y+(i>1?1.8*cos(a):0),z]);
  if(enemy){
    g.loft([[36.8,19,14.68],[40.3,20,14.19],[44.71,17.29,12.95],[47.5,12.35,10.85],[51.72,11.71,10.43],[54.44,10.87,10.19]], [wine,0x952c29,scarlet,0x902422,scarlet],16,([x,y,z],a,i)=>[x,y+(i<3?4.85:1)*sin(a+.24)+1.09*cos(3*a+i),z]);
    g.oval([12,44,-11.7],[2.46,2.5,1.21],brass);
    g.oval([12,44,-12.5],[1.7,1.7,.78],iron);
  }
}

function waist(g,kind,armor){
  const enemy=kind!=='hero', hard=armor==='steel', s=enemy?scarlet:red;
  g.loft([[-6,15.8,10.62],[-2,17.62,12.5],[4,17.9,13.14],[9,16.5,12.14]],cloth,14);
  const fold=([x,y,z],a,i)=>[x+.69*sin(a*10+i*.42),y-2.76*cos(2*a)-sin(a*8+i)*.81,z+.63*cos(a*9+i*.24)];
  g.loft([[-9,21,15.5],[-7.3,20.9,15.6],[-3,19.35,14.59],[3,19,14],[9,18,13]],
    armor==='none'?[shade,linen,0xcebc99,shade]:[seam,walnut,hide,walnut],24,fold);
  if(hard){
    for(let i=0;i<3;i++){
      const h=i*4.52-8,w=22-i;
      g.loft([[h,w,16-i],[h+.85,w+.43,16.5-i],[h+5.5,w-1.05,15-i]],[light,steel],16,([x,y,z],a)=>[x,y+3.6*cos(a*2),z]);
    }
  }
  g.loft([[.12,20,14.77],[1.86,20.52,15.44],[5.29,19.9,15.05],[10,18.9,14.32],[12,18.46,14.2]],[wine,s,wine,s],20,([x,y,z],a,i)=>[x,y-1.76*sin(a+i*.45)-.56*sin(4*a+i),z]);
  g.loft([[3.95,20.46,15.31],[4.7,20.9,15.75],[10.57,19.95,15.13],[11.34,19.62,14.95]],[seam,walnut,hide],20,([x,y,z])=>[x,y+.084*x,z]);
  buckle(g,0,7.55,-16.24,4.76,3.7,.06);
  g.rod([-4.63,7.5,-16.74],[2.31,7.75,-16.74],.42,gold);
  for(let i=0;i<16;i++){
    const a=TAU*i/16,x=20.01*sin(a),z=15.28*cos(a);
    if(i===8) continue;
    if(i%4===1) g.rod([x*1.044,3+.084*x,z*1.068],[x,12+.084*x,z],1.3,hide,1.15);
    g.oval([x*1.015,7.5+.084*x,z*1.027],[.62,.67,.64],brass,6,3);
  }
  // Two bellows pouches with contrasting flaps and turn buttons.
  for(const [x,y,z,w,h,col] of [[12,3,14,6.5,7.8,hide],[-4,4,16.21,6.03,5.71,walnut]]){
    const bag=(f,r,d,o=0)=>[y+h*f,w*r,d,x,z+o];
    g.loft([bag(-1,.75,2),bag(-.83,.97,3.48),bag(-.2,1,4.42),bag(.54,.92,3.6),bag(.8,.7,2.5)],[walnut,col,hide,walnut],10,null,.56);
    g.loft([bag(-.37,.56,1.13,3.82),bag(-.25,.89,1.39,3.64),bag(.53,1,2,2.64),bag(.85,.86,3.42)],[seam,x>0?russet:hide,col],10,null,.55);
    g.rod([x,y-h*.58,z+4.8],[x,y+h*.62,z+4.5],1.27,walnut,1.11,6);
    g.oval([x,y-h*.31,z+5.82],[1.04,1.08,.62],gold,7,3);
    for(const side of sides)g.rod([x+side*w*.76,y-h*.23,z+4.52],[x+side*w*.82,y+h*.49,z+4.1],.13,flax,.14,4);
  }
  g.oval([-16,1.8,10.45],[4.2,4.25,4.94],s);
}
// Empty scabbard, angled back to keep clear of the advancing thigh.
function scabbard(g){
  const point=(t,dx=0,dz=0)=>[-21.25-.1*t+dx,10-.73*t+dz*.72,-7.3+.68*t+dz*.75];
  g.rod(point(0),point(81),3.24,dark,1.84,9);
  for(const t of [3,13,19,74]) g.rod(point(t),point(t+1.8),3.79-t*.017,t===13?hide:brass,3.79-t*.017,10);
  g.rod(point(79),point(85),2.61,brass,.88,8);
  g.rod(point(-1),point(1.5),3.64,gold,3.64,10);
  g.rod(point(-1.12),point(-1.04),2.92,black,2.96,10);
  g.rod(point(4),[-17,8,-4],1.51,hide);
  g.rod(point(18),[-16,7,9.5],1.64,hide);
}

function tails(g,enemy){
  for(let i=0;i<2;i++){
    const pts=[[0,1,0],[i?2.3:-1.3,-8,4],[i?7:-.5,-18,7],[i?9:2,i?-27:-35,9]];
    const at=(j,u)=>[pts[j][0]+u,pts[j][1]+(j===3?u*.81:0),pts[j][2]+sin(u*2)*.51+(u===0?1.4:0)];
    for(let j=0;j<3;j++){
      for(let k=0;k<4;k++){
        const p=[-3.8,-3.27,0,3.27,3.8];
        g.quad(at(j,p[k]),at(j,p[k+1]),at(j+1,p[k+1]),at(j+1,p[k]),[wine,enemy?scarlet:red,enemy?0x992b24:0x6f1a2a,wine][k]);
      }
    }
  }
}

function thigh(g,armor){
  g.loft([[-44,6.29,6.65],[-40,7.62,7.2],[-37,7.41,7.7,0,-.42],[-34.3,8.18,8.51,0,.26],[-31,7.62,8.96],[-24,8.25,10.27],[-14,9.76,11.23],[-4,10.2,11.5],[4.25,9.51,9.98]],
    [cloth,0x302d2a,0x48423e,0x393635,cloth,0x433d39,cloth,cloth],12,([x,y,z],a,i)=>[x,y+(i>0&&i<5?1.67*sin(a*2+i*.83):0),z]);
  if(armor==='steel'){
    g.loft([[-35,8.62,9.15],[-33,9.15,9.3],[-20,10.2,11.67],[-18,10.21,11.36]],[light,steel,iron]);
    g.loft([[-27,9.71,10.75],[-24.6,9.94,11.19]],walnut);
  }
}
function lowerLeg(g,s,armor){
  const plate=armor==='steel';
  g.oval([0,-.8,0],[7.1,7.66,7.68],cloth,10);
  g.loft([[-44,5.7,6.71],[-40,6.26,7],[-37,5.86,6.8],[-33,6.19,7.1,0,.53],[-25,6.96,7.56,0,1.22],[-17,8.03,8.71,0,1.48],[-6,7.47,7.65],[-4,7.26,7.12]],
    [walnut,dark,hide,plate?steel:walnut,plate?steel:0x553327,plate?steel:walnut,dark],12);
  g.loft([[-14,8.69,9,0,1.6],[-12.64,8.75,9.42,0,1.5],[-7,8.64,8.76,0,.64],[-6,8.62,8.67,0,.64]],[plate?light:hide,plate?iron:0x663d2a,plate?brass:russet],12,([x,y,z],a)=>[x,y+1.62*cos(a-.43),z]);
  for(const y of [-33,-19]){
    const w=y===-33?6.83:8.51;
    g.loft([[y,w,w+.6,0,1],[y+.64,w+.2,w+.8,0,1],[y+3.26,w+.21,w+.83,0,1]],[hide,dark]);
    g.oval([s*w,y+1.56,-.52],[.72,1.09,1.6],brass,6,3);
  }
  g.rod([s*4,-39,4.91],[s*5.24,-14,8.3],.37,plate?light:hide);
  if(plate){
    g.oval([0,-.65,-4.6],[8.18,8.53,5.63],steel,10,5);
    g.oval([s*7.69,-.72,-2.46],[1.86,5.2,5.93],light);
    g.oval([s*9.22,-.72,-2.46],[.92,1.71,1.71],brass,6,3);
    g.rod([0,-11.31,-7.52],[0,-34.42,-7.18],.67,light,.27);
  }
}
function foot(g,armor){
  const round=([x,y,z])=>[x*(z>0?.84:1),y+max(0,-z-14)*.16,z];
  g.loft([[-10,6.4,14.1,0,-5.55],[-8.5,6.93,14.66,0,-5.72],[-7.5,6.81,14.55,0,-5.72],[-5,6.6,14.3,0,-5.71],[-2.46,6.32,13.86,0,-5.51],[1.6,6.06,9,0,-1.61],[5.23,5.63,6.66,0,.26]],[black,dark,walnut,armor==='steel'?steel:0x563427,walnut,dark],12,round,.69);
  g.loft([[-2.75,7,8.71,0,-.69],[.82,6.96,7.87,0,-.31],[2.31,6.77,7.48]],[dark,hide]);
}

function arm(g,s,armor,enemy){
  const bare=armor==='none', plate=armor==='steel';
  const base=bare?linen:enemy?0x702827:0x534338;
  g.loft([[-32,5.41,5.42],[-29,6.68,6.75],[-26.16,7.18,7.24],[-23,7.68,7.52],[-19,6.68,7.69],[-13,7.74,8.18],[-6,8.86,9.21],[.3,9.19,9.51],[5,7.32,8.25],[7.81,3.61,4.71]],
    [base,bare?shade:base,base,base,base,base,base,base,base],14,([x,y,z],a,i)=>{
      const k=sin(i*.47+6*a),f=i<7?1:.3;
      return [x+.65*f*k*sin(a),y+f*(k+.97*sin(3*a+i)),z+.74*f*k*cos(a)];
    });
  if(bare){
    g.loft([[-29.54,7.04,7.22],[-27.71,7.79,7.93],[-24,8.32,8.44],[-22.71,8.1,8.21]],[shade,linen,cream],12,([x,y,z],a)=>[x,y+sin(a*3)+s*sin(a),z]);
    for(let i=0;i<6;i++){
      const a=i*TAU/6;
      g.tri([8.53*sin(a),-21,8.5*cos(a)],[8.34*sin(a+.22),-21,8.52*cos(a+.22)],[8.74*sin(a+.44),-10,8.9*cos(a+.44)],0xc6af8c);
    }
    if(!enemy) return;
  }
  if(!bare){
    for(let i=0;i<3;i++){
      const w=9.39+i*.73,y=-17.9+i*5.6;
      const rows=[[y,w+.33,w+.96],[y+1,w+.37,w+1.13],[y+5.9,w+.28,w+.6]];
      if(i===2)rows.push([5,9.58,10.15],[8.35,6.82,7.7],[9.54,3.61,4.34]);
      g.loft(rows,plate?[light,steel,steel,light,steel]:[seam,hide,0x75412a,russet,hide],12,([x,y,z],a,j)=>[x,y-(j<3?1.7*s*sin(a):0),z]);
      for(let j=-1;j<=1;j++) g.oval([s*w*cos(j*.79),y+1.03,(w+1)*sin(j*.79)],[.58,.56,.56],gold,6,3);
    }
  }
  if(enemy) g.loft([[-24.5,8.1,8.21],[-22,8.5,8.46],[-18.6,8.31,8.53]],[wine,scarlet],12,([x,y,z])=>[x,y+x*.23,z]);
}
function forearm(g,s,armor){
  const plate=armor==='steel', bare=armor==='none';
  g.oval([0,0,0],[6.28,6.23,6.48],plate?iron:bare?skin:walnut,9);
  g.loft([[-29.2,4.33,4.46],[-22,4.6,5],[-14,5.41,5.93],[-8,6.39,6.46],[-3,6.16,6.23],[1,5.68,5.87]],bare?skin:walnut,10);
  g.loft([[-26.3,4.78,5.13],[-25.4,4.83,5.23],[-9.6,6.73,6.94],[-7,6.71,7.01]],plate?[light,steel,light]:[hide,walnut,hide],12,([x,y,z],a,i)=>[x,y+(i>1?sin(a)*s*2:0),z]);
  for(let i=0;i<2;i++){
    const w=5.54+1.39*i,y=-24.77+i*11.23;
    g.loft([[y,w,w+.26],[y+2.26,w+.17,w+.45]],plate?iron:hide,10);
    g.oval([s*w,y+1,-.13],[.78,.76,.82],brass,6,3);
  }
  if(plate){
    g.oval([0,.23,4.8],[7,7.51,5.11],steel,9,4);
    g.oval([s*6.34,0,1.14],[1.91,6.31,6.27],light,8);
  }
}
// Hands, guard and weapon share one pivot at the closed fist. Local +Y is
// the direction of the blade, or the long axis of a bow or shield.
function fist(g,s,armor){
  const plate=armor==='steel', glove=armor==='none'?skin:hide;
  g.oval([s*.98,-.62,.74],[4.79,5.73,4.43],plate?steel:glove,9);
  g.oval([s*1.44,.35,3.04],[3.89,4.56,2.64],plate?iron:armor==='none'?skin:walnut,8);
  for(let j=0;j<4;j++){
    const y=3.31-j*2.16;
    g.rod([s*3.92,y,-1.64],[-s*.21,y,-3.15],1.36,plate?light:glove,j===3?1.01:1.24,6);
    g.rod([-s*.21,y,-3.15],[-s*2.1,y,-1.04],1.26,plate?steel:glove,1.04,5);
  }
  g.rod([-s*2.02,3.54,1.95],[-s*2.94,1.22,-2.61],1.87,plate?steel:glove,1.46);
}

function sword(g){
  g.rod([0,-13,0],[0,8,0],1.9,walnut,1.83,9);
  for(let i=0;i<7;i++) g.rod([0,-11+i*2.3,0],[0,-10.5+i*2.3,0],2.04,hide,2.04,8);
  g.loft([[-17.3,1.65,1.43],[-16.32,3.14,2.87],[-14.26,3.57,3.19],[-11.66,2.31,2.11],[-10.68,2.23,1.99]],[brass,light,steel,gold],9);
  g.rod([0,5.7,0],[0,8.46,0],2.54,brass,3.14,8);
  for(const s of sides){
    g.rod([0,8.6,0],[s*11.55,7.72,0],2.04,steel,1.13,7);
    g.rod([s*11.55,7.72,0],[s*13.54,6.91,0],1.49,gold,1.71,7);
  }
  g.loft([[7.81,3.71,2.17],[10.64,3.93,2.04],[12.34,2.76,1.37]],[gold,brass],8);
  // Slightly hollow-ground steel, with a true tapered fuller and bright edges.
  const rows=[[11,3.27,1.17],[19,3.04,1.06],[68,2.19,.71],[79,1.78,.54],[94,.04,.03]];
  for(const f of sides){
    const part=(i,j)=>{
      const [y,w,d]=rows[i];
      return [[-1,-.79,-.18,0,.18,.79,1][j]*w,y,[0,.61,1,i<3?.49:1,1,.61,0][j]*d*f];
    };
    for(let i=0;i<rows.length-1;i++)for(let j=0;j<6;j++){
      g.quad(part(i,j),part(i,j+1),part(i+1,j+1),part(i+1,j),[edge,light,steel,iron,0xa0b4c2,edge][j]);
    }
  }
}
function axe(g){
  g.rod([0,-16,0],[0,59,0],2.16,0x81492e,1.92,10);
  g.rod([0,-14.24,0],[0,14,0],2.31,walnut,2.26,8);
  for(const y of [-16,13,38,57.5])g.rod([0,y,0],[0,y+2.17,0],2.52,y<14?brass:iron,2.53,8);
  g.loft([[42.6,2.8,3.4],[46,3.42,3.9],[56.5,3.6,4.01],[58.27,3.87,3.89]],[iron,steel,iron],8);
  g.rod([-7.26,51,0],[0,51,0],3.81,iron,3.5,8);
  const cut=[[2,56],[2,47],[7,46],[12,37],[17.7,31],[21.6,41],[21.4,52],[19.14,61],[11,58]];
  for(const s of sides){
    const pt=(i,k=1)=>[mix(9.6,cut[i][0],k),mix(50.21,cut[i][1],k),s*mix(2.89,i>=4&&i<=7?.05:1.66,k)];
    for(let i=0;i<cut.length;i++){
      const j=(i+1)%cut.length;
      g.tri(pt(i,0),pt(i,.83),pt(j,.83),i<4?iron:steel);
      g.quad(pt(i,.83),pt(j,.83),pt(j),pt(i),i>=4&&i<7?edge:steel);
      if(s===1){const a=pt(i),b=pt(j); g.quad(a,b,[b[0],b[1],-b[2]],[a[0],a[1],-a[2]],iron);}
    }
  }
}

// Strapped shield frame in the left forearm bone (elbow.L): the forearm runs
// along the shield's width behind the plate, +X from elbow to wrist, +Y up,
// +Z to the bearer. The same turn aligns the left fist with the shield grip.
const shieldTurn=new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(
  new THREE.Vector3(0,-1,0),
  new THREE.Vector3(.5,0,-9/10).normalize(),
  new THREE.Vector3(9/10,0,.5).normalize()
));
function makeShield(g,enemy){
  const field=enemy?0x752624:blue;
  // Strapped heater, drawn in the grip frame: origin is the handle in the
  // closed left fist, +X toward the rim beside the knuckles, +Y up, +Z back
  // to the bearer. The forearm lies from the wrist at x=0 to the elbow at
  // x=-30.6 along y=z=0, passing under the two leather enarmes.
  const gx=15, gy=1, lift=4;
  // Curved heater: laminate back, painted face, rolled rim and gilt nails.
  const outline=[[0,33],[23,33],[28.5,30],[29,13],[26,-6],[21,-19],[12,-31],[0,-42],[-12,-31],[-21,-19],[-26,-6],[-29,13],[-28.5,30],[-23,33]];
  const pt=(x,y,d=0)=>[x-gx,y-gy,-14+lift+x*x*.007+d];
  const loop=(k,d)=>outline.map(([x,y])=>pt(x*k,y*k,d));
  const front=loop(1,0), back=loop(1,3.2);
  g.join(front,back,iron); g.join(front,loop(.975,-.69),light);
  g.join(loop(.975,-.69),loop(.89,-.4),brass);
  g.join(loop(.89,-.4),loop(.86,0),gold);
  for(let i=0;i<7;i++){
    const k=i*.86/7,l=(i+1)*.86/7;
    g.join(loop(k,0),loop(l,0),field);
    g.join(loop(i/7,3.2),loop((i+1)/7,3.2),walnut);
  }
  for(let i=0;i<outline.length;i++){
    const [x,y]=outline[i];
    g.oval(pt(x*.935,y*.935,-.64),[.87,.87,.68],gold,6,3);
  }
  const paint=(poly,col,z=-.82)=>{
    const points=poly.map(([x,y])=>pt(x,y,z));
    g.cap(points,col);
  };
  for(const s of sides){
    // Heraldic falcon displayed on a blue field.
    for(let i=0;i<4;i++){
      const h=21-i*5.3;
      paint([[s*3,h-7],[s*20,h],[s*17-i,h-6.8],[s*4,h-11]],i%2?flax:cream,-1-i*.07);
    }
    paint([[0,-3],[s*10,-17],[s*4,-16],[0,-22]],cream,-1.1);
    paint([[s*3,23],[s*5,26],[s*7,23],[s*5,20]],gold,-.85);
  }
  paint([[0,-12],[-6,5],[-3,12],[0,16],[5,9],[5,2]],gold,-1.32);
  paint([[-2,9],[-4,16],[-2,20],[3,19],[6,15],[2,14],[3,8]],cream,-1.47);
  paint([[-4,16],[-9,15],[-6,19],[-2,19]],gold,-1.7);
  g.oval(pt(-1.31,17.56,-1.54),[.73,.71,.5],black,6,3);
  // Grip bar across the fist, carried on two short iron posts let into the boards.
  const boards=pt(gx,gy,3.2)[2];
  for(const y of [-6.8,6.8]) g.rod([0,y,-.7],[0,y,boards+.4],1.02,iron,1.3);
  g.rod([0,-8.5,-.7],[0,8.5,-.7],1.76,walnut,1.76,8);
  for(const y of [-7.55,7.55]) g.rod([0,y-1.1,-.7],[0,y+1.1,-.7],2.03,brass,2.03,8);
  for(let i=0;i<5;i++) g.rod([0,-4.4+i*2.2,-.7],[0,-3.6+i*2.2,-.7],1.96,hide,1.96,8);
  // Enarmes: two broad leather straps riveted to the boards, the forearm
  // enters from the elbow side and disappears under them.
  const strap=(x,Rarm,Y0)=>{
    const xp=x+gx, zc=boards+xp*xp*.007, reach=Rarm+1.25, b=reach-zc, t=.74, n=10;
    let prev=null;
    for(let i=0;i<=n;i++){
      const a=-PI/2+PI*i/n, s=sin(a), c=cos(a);
      const iy=Y0*s, iz=zc+b*c, ny=s/Y0, nz=c/b, nl=Math.hypot(ny,nz);
      const oy=iy+t*ny/nl, oz=iz+t*nz/nl;
      const ring=[[x-2.35,iy,iz],[x+2.35,iy,iz],[x+2.35,oy,oz],[x-2.35,oy,oz]];
      if(prev) g.join(prev,ring,i=>[0x4a2b1b,hide,0x86573a,hide][i]);
      prev=ring;
    }
    for(const y of [-Y0+.15,Y0-.15]) g.oval([x,y,zc+.32],[.9,.9,.6],gold,6,3);
    // Buckle plate on the back of the strap.
    g.oval([x,0,reach+t+.14],[.4,2.05,1.35],brass,6,3);
    g.oval([x,0,reach+t+.55],[.26,1.02,.8],gold,6,3);
  };
  strap(-7.7,5.25,7.15);
  strap(-19.8,6.55,8.65);
}

const bowArc=[[0,0],[17,.16],[35,3.5],[56,12.81],[72,22.61],[79,22.23]];
function bow(g){
  for(const s of sides){
    for(let i=0;i<bowArc.length-1;i++){
      const [a,b]=bowArc[i], [c,d]=bowArc[i+1];
      g.rod([0,s*a,b],[0,s*c,d],2.24-i*.35,0x9c653a,1.89-i*.35,8);
      g.rod([0,s*a,b-1.96+i*.34],[0,s*c,d-1.61+i*.34],.43,flax,.37,4);
    }
    g.rod([0,s*71,22.31],[0,s*79,22.23],1.08,iron,.71);
    for(const y of [10,12,35,37])g.rod([0,s*y,y>14?3.83:0],[0,s*(y+.81),y>14?4.4:0],y>14?1.89:2.47,brass);
  }
  g.rod([0,-10,0],[0,10,0],2.42,walnut,2.42,8);
}
function arrow(g){
  g.rod([0,0,0],[0,0,-84],.46,flax,.44);
  g.rod([0,0,-83],[0,0,-89],1.37,iron,.04,4);
  for(const s of sides)g.quad([0,0,-1],[0,s*1.96,-1],[0,s*1.56,-9],[0,0,-12],cream);
}
function quiver(g){
  const pt=y=>[11-y*.1,y,18+y*.072];
  g.rod(pt(-2),pt(40),5.33,walnut,6.58,10);
  for(const y of [-1,31,38])g.rod(pt(y),pt(y+2),5.9+.03*y,y===31?hide:brass,6.1+.03*y,10);
  for(let i=0;i<7;i++){
    const a=i*TAU/7,h=61+4.51*sin(i*4);
    const at=(y,u=0)=>[7+cos(a)*(y*.225-5)+u,y,21+sin(a)*(y*.19-4)];
    g.rod(at(39),at(h),.46,flax,.46,5);
    for(const s of sides)g.quad(at(h-1),at(h-2,s*1.73),at(h-9,s*1.26),at(h-12),cream);
  }
}

// Analytic two-link IK. The end point and the swivel pole are both expressed
// in the hips' frame; hands thus keep their marks even as the shoulders twist.
const ray=new V(), normal=new V(), joint=new V(), delta=new V();
function bend(a,b,end,start,to,pole,L,M){
  ray.subVectors(to,start);
  const d=min(L+M-.04,max(abs(L-M)+.001,ray.length()));
  ray.normalize();
  const u=(L*L+d*d-M*M)/(2*d);
  normal.copy(pole).addScaledVector(ray,-pole.dot(ray)).normalize();
  joint.copy(start).addScaledVector(ray,u).addScaledVector(normal,sqrt(max(0,L*L-u*u)));
  end.position.copy(start).addScaledVector(ray,d);
  a.position.copy(start); b.position.copy(joint);
  a.quaternion.setFromUnitVectors(down,delta.subVectors(joint,start).normalize());
  b.quaternion.setFromUnitVectors(down,delta.subVectors(end.position,joint).normalize());
}

// [time, X Y Z of grip, blade azimuth, blade elevation, chest turn, crouch]
// Key 0.5 is always contact. Arc 2 is a thrust, not another sweeping cut.
const slashes=[
  // Downward diagonal cuts from above the shoulder: upper right to lower left,
  // then upper left to lower right, then the thrust.
  [[.24,46,82,4,1.72,.92,-.58,5],[.5,30,62,-42,-.36,-.44,.34,12],[.72,-12,24,-48,-1.15,-.68,.78,10]],
  [[.25,-12,80,6,-1.9,.9,.62,6],[.5,40,60,-46,.38,-.46,-.3,12],[.72,46,26,-34,.95,-.65,-.55,9]],
  [[.31,40,40,8,-.24,.06,-.72,7],[.5,8,39,-69,-.05,.01,.66,14],[.67,17,35,-57,.02,-.08,.44,11]],
  [[.28,32,91,12,.49,1.99,-.54,8],[.4,23,103,-22,.07,1.14,-.14,1],[.5,10,54,-63,-.07,-.03,.5,14],[.65,4,17,-48,-.26,-.77,.77,22]]
];
// Fencing lunge (after a sprint or a roll): coil on the rear leg, then drive
// forward into a straight thrust with the sword arm fully extended while the
// front knee bends and the rear leg stays straight.
const lunges=[
  [.16,30,10,2,0,.05,-.02,8],
  [.31,12,40,-62,0,.01,.26,14],
  [.44,8.5,44,-78,-.01,0,.5,16.5],
  [.5,8,44,-81,-.02,0,.55,17.5],
  [.62,8,43.5,-80.5,-.02,0,.55,18],
  [.82,24,24,-24,.15,.35,.2,6]
];
// Axe keys add one more value — the roll of the blade around the haft.
// [time, X Y Z of the right hand, haft azimuth, haft elevation, blade roll,
//  chest turn, crouch]. Contact is always at 0.5. Axes never thrust: the light
// series is two horizontal cuts followed by an overhead chop, the heavy is a
// deep overhead slam, and the rush is a diagonal cleave driven by the whole body.
const axeSlashes=[
  [[.24,34,34,-10,1.25,1.15,.15,-.55,3],[.5,0,18,-30,-1,.35,.85,.65,10],[.65,-10,12,-26,-1.45,.1,1,.82,12]],
  [[.24,-8,30,-14,-1.05,1.05,0,.55,3],[.5,34,20,-32,1,.25,1.55,-.65,10],[.64,38,13,-26,1.5,0,1.6,-.8,12]],
  [[.26,22,46,-18,3,1.25,1.57,-.25,2],[.4,20,44,-20,3.02,1.22,1.57,-.2,3],[.5,10,16,-30,0,-.85,1.57,.05,14],[.63,7,6,-24,0,-1.08,1.57,.05,17]]
];
const axeHeavy=[
  [.26,22,50,-14,2.9,1.32,1.57,-.3,0],
  [.4,22,52,-16,2.95,1.35,1.57,-.28,-2],
  [.5,8,10,-27,0,-1,1.57,0,22],
  [.65,5,5,-23,0,-1.12,1.57,.06,23]
];
const axeRush=[
  [.22,32,40,-4,1.1,1.2,.15,-.5,2],
  [.5,0,18,-32,-1.05,.2,.9,.7,10],
  [.66,-12,8,-28,-1.5,-.15,1,.9,13]
];
function swing(keys,p,base){
  let prev=base, a=0;
  for(const row of keys){
    if(p<=row[0]) return blend(prev,row.slice(1),ramp(a,row[0],p));
    a=row[0]; prev=row.slice(1);
  }
  return blend(prev,base,ramp(a,1,p));
}

export function makeHuman(kind='hero'){
  const enemy=kind!=='hero', archer=kind==='archer';
  const root=new THREE.Group(); root.name=kind;
  const rig=group(root,'skeleton'); rig.scale.setScalar(.01);
  const hips=group(rig,'hips'), chest=group(hips,'spine',0,9.1,0), skull=group(chest,'neck',0,54.3,-.72);
  const sash=group(hips,'sash',-15.6,.6,11.1);
  piece(sash,'sash/'+enemy,g=>tails(g,enemy));
  const sheath=piece(hips,'scabbard',scabbard);
  const limbs=sides.map(s=>{
    const side=s>0?'R':'L';
    const bone=name=>group(hips,name+'.'+side);
    return {s,upper:bone('shoulder'),lower:bone('elbow'),hand:bone('hand'),thigh:bone('thigh'),shin:bone('knee'),foot:bone('boot')};
  });
  const left=limbs[0].hand, right=limbs[1].hand, leftArm=limbs[0].lower;
  // The shield is worn on the forearm, not glued to the wrist: it hangs off
  // elbow.L so the straps stay round the arm in every pose.
  const shieldMount=group(leftArm,'shieldMount',0,-30.6,0);
  shieldMount.quaternion.copy(shieldTurn);
  const kit=[],strings=[];
  let outfit,armament,buckler,weaponMesh,shieldMesh,bolt;
  if(archer){
    piece(chest,'quiver',quiver);
    piece(left,'longbow',bow);
    for(const s of sides){
      const string=piece(left,'string',g=>g.rod([0,0,0],[0,1,0],.116,flax,.116,4));
      string.position.set(0,s*79,22.23); strings.push(string);
    }
    bolt=piece(left,'arrow',arrow);
  }
  const flask=piece(left,'flask',g=>{
    g.oval([0,-3,0],[4.82,5.91,4.82],0x813529,9,5);
    g.loft([[-1,4.9,4.9],[1,4.3,4.3],[4,2.1,2.1],[8,2.1,2.1],[9,2.6,2.6]],[gold,hide,walnut,brass]);
  });
  flask.visible=false;

  function equip(armor='none',weapon='sword',shield=false){
    if(armor!==outfit){
      outfit=armor;
      for(const m of kit)m.removeFromParent();
      kit.length=0;
      const plate=armor==='steel';
      const wear=(bone,key,draw,metal=plate)=>kit.push(piece(bone,armor+'/'+key,draw,metal));
      wear(skull,'head/'+kind,g=>head(g,kind,armor));
      wear(chest,'body/'+kind,g=>torso(g,kind,armor));
      wear(hips,'belt/'+enemy,g=>waist(g,kind,armor));
      for(const l of limbs){
        const s=l.s;
        wear(l.thigh,'thigh',g=>thigh(g,armor));
        wear(l.shin,'shin'+s,g=>lowerLeg(g,s,armor));
        wear(l.foot,'boot',g=>foot(g,armor));
        wear(l.upper,'sleeve'+s+enemy,g=>arm(g,s,armor,enemy));
        wear(l.lower,'bracer'+s,g=>forearm(g,s,armor));
        wear(l.hand,'glove'+s,g=>fist(g,s,armor));
      }
    }
    if(archer)return;
    if(armament!==weapon){
      armament=weapon;
      weaponMesh?.removeFromParent();
      weaponMesh=piece(right,weapon,weapon==='axe'?axe:sword,true);
    }
    buckler=!!shield;
    if(buckler&&!shieldMesh)shieldMesh=piece(shieldMount,'shield/'+enemy,g=>makeShield(g,enemy));
    if(shieldMesh) shieldMesh.visible=buckler&&!flask.visible;
  }
  let time=0,phase=0,pace=0,guard=0,ready=0;
  const start=new V(), end=new V(), pole=new V();
  const wristAxis=new V(),inverseGrip=new THREE.Quaternion(),gripQ=new THREE.Quaternion();
  const shaftDir=new V(),axeLeft=new V();
  const shieldFace=new THREE.Quaternion(),shieldRoll=new THREE.Quaternion(),armY=new V(),armZ=new V(),axisX=new V(1,0,0);
  const freePoleR=new V(.6,.3,1), dropPoleL=new V(-.8,.6,1.2), lungePoleL=new V(-1.1,-.35,.3);
  function animate(dt=0,state={}){
    const {speed=0,action='idle',progress=0,block=false,combo=0,lock=null,combat=false}=state;
    const p=clamp(progress), t=max(0,dt);
    time+=t;
    pace=mix(pace,min(abs(speed),8),1-Math.exp(-15*t));
    guard=mix(guard,block?1:0,1-Math.exp(-19*t));
    // Armed posture eases in only while a target is locked; otherwise the
    // sword hand and the shield arm hang low at the sides, elbows soft.
    ready=mix(ready,lock||block||combat?1:0,1-Math.exp(-11*t));
    const active=ramp(0,.19,p)*(1-ramp(.8,1,p));
    const cut=action==='heavy'||action==='light'||action==='lunge', heavy=action==='heavy', lunge=action==='lunge';
    const axe=armament==='axe'&&!archer;
    const lun=lunge?ramp(0,.15,p)*(1-ramp(.74,.95,p)):0;
    const dying=action==='dead', death=dying?ramp(.02,.92,p):0;
    const roll=action==='roll'?ramp(0,.27,p)*(1-ramp(.71,1,p)):0;
    const spin=action==='roll'?ramp(.09,.91,p):0;
    const heal=action==='heal'?ramp(.05,.37,p)*(1-ramp(.67,.99,p)):0;
    const loose=action==='shoot'?ramp(0,.32,p)*(1-ramp(.66,1,p)):0;
    const drawback=action==='shoot'?ramp(.09,.42,p)*(1-ramp(.5,.61,p)):0;
    const stun=action==='hurt'?ramp(0,.21,p)*(1-ramp(.21,1,p)):0;
    const cover=action==='parry'?ramp(0,.26,p)*(1-ramp(.58,1,p)):guard*(1-active);
    const rest=1-max(roll,death);
    const gait=clamp(pace/1.3)*rest*(1-.56*max(cut?active:0,loose,heal,cover));
    const run=ramp(2.1,7.3,pace);
    phase=(phase+t*TAU*(.7+pace*.192)*clamp(pace/.73))%TAU;
    const wave=sin(phase), breath=sin(time*2.46)*rest;
    const bounce=gait*(1-cos(2*phase))*(.86+run*.83);
    const step=gait*wave;
    let lift=0,twist=.1+.23*step-.44*cover-.37*stun;
    let lean=-.062-gait*(.057+.19*run)-.065*cover+.34*stun;
    // Relaxed carry: arms low and slightly bent, blade hanging down-forward.
    const freeGrip=[24+1.2*breath+abs(step)*3, -8+2*gait+abs(step)*2, -6+step*(9+run*9), .46+.03*breath, -.30+.03*breath+run*.12];
    // Guard: blade raised forward on the right, shield covering the left flank.
    const guardGrip=!archer&&armament==='sword'?[30+.6*breath+2*gait,7+6*run+2*abs(step),-24+5*step,.18+.025*breath+.035*step,.55+.03*breath+.08*run+.04*step]:[38+breath*1.22+8*gait, -4+run*16*gait+abs(step)*7, -15+step*(21+run*9), 1.01+.085*breath+.28*step, -.43+.036*breath+.21*run*gait];
    let grip=blend(freeGrip,guardGrip,ready), axeRoll=0, twoHand=0;
    if(axe){
      // The axe is carried head-up at the right shoulder. Without a shield the
      // left hand closes on the haft below the right one; with a shield it stays
      // on the grip and the axe is wielded one-handed.
      const freeAxe=buckler?[27,5,-12,.48,1.08]:[24,18,-14,1.218,.497];
      const guardAxe=buckler?[30,12,-18,.50,.96]:[22,23,-20,1.405,.720];
      grip=blend(freeAxe,guardAxe,ready);
      axeRoll=mix(buckler?1.3:1.5,buckler?1.2:1.65,ready);
    }
    // Strapped shield: free carry at the flank, guard canted a quarter left, the
    // block lifts it square to the enemy, and a strike drops it to the left hip.
    const freeL=[-23-step*2,-9+abs(step)*1.5,-8-step*(5+run*4)];
    const guardL=[step*3,20+abs(step)*2+gait,-30+step*2];
    let lGrip=buckler?blend(freeL,guardL,ready):[-34,-7+abs(step)*(8+9*run),-12-step*(26+run*12)];
    let leftRot=buckler?[.04,.16,-.05]:[-.2,1.19,.14];
    if(cover){
      if(axe){grip=blend(grip,[32,6,-3,1.55,1.15],cover);axeRoll=mix(axeRoll,1.35,cover);}
      else grip=blend(grip,buckler?[34,27,-19,-.12,1.2]:[25,44,-48,-1.13,.58],cover);
      lGrip=blend(lGrip,buckler?[2,38,-38]:[-24,35,-44],cover);
      leftRot=blend(leftRot,buckler?[.03,.09,-.08]:[.025,.11,-.11],cover);
      lift+=7*cover;
    }
    if(cut){
      let a;
      if(axe){
        a=swing(lunge?axeRush:heavy?axeHeavy:axeSlashes[combo%3],p,[...grip,axeRoll,twist,0]);
        grip=a.slice(0,5); axeRoll=a[5]; twist=a[6]; lift+=a[7];
      }else{
        a=swing(lunge?lunges:slashes[heavy?3:combo%3],p,[...grip,twist,0]);
        grip=a.slice(0,5); twist=a[5]; lift+=a[6];
      }
      if(lunge){
        // Fencing lunge: the trunk drives forward over the bent front leg while
        // the shield arm sweeps back as a counterweight.
        lean-=lun*.27;
        lGrip=blend(lGrip,buckler?[-46,18,48]:[-40,10,40],lun);
        leftRot=blend(leftRot,[.16,.72,.22],lun);
      }else{
        lean-=active*(heavy?.34:.17)*ramp(.28,.62,p);
        // Striking from guard drops the shield to the left hip; a strike launched
        // straight from the raised block only lowers it into the fighting stance.
        lGrip=blend(lGrip,buckler?(combat?guardL:[-16,12,-26]):[-36,5,twist*12],active);
        leftRot=blend(leftRot,[.16,.72,.22],active);
      }
    }
    if(archer){
      twist=mix(twist,-.96,loose);
      lean=mix(lean,-.023,loose);
      lGrip=blend([-42,2+abs(step)*8,-19-step*14],[-4,57,-70],loose);
      grip=blend(grip,[3+4*drawback,56,-44+45*drawback+24*ramp(.5,.62,p),.28,.56],loose);
      leftRot=blend([.18,1.17,-.87],[0,.14,.03],loose);
    }
    if(heal){
      lGrip=blend(lGrip,[-2,63,-24],heal);
      leftRot=blend(leftRot,[1.16,0,-.06],heal);
    }
    if(stun){
      grip=blend(grip,[57,16,13,1.57,-.49],stun);
      lGrip=blend(lGrip,[-34,32,-24],stun);
      if(axe) axeRoll=mix(axeRoll,1.5,stun);
      lift+=9*stun;
    }
    const curl=max(roll,death);
    if(roll){
      grip=blend(grip,[35,39,-41,1.57,.01],roll);
      lGrip=blend(lGrip,[-31,46,-47],roll);
      leftRot=blend(leftRot,[0,.22,0],roll);
      if(axe) axeRoll=mix(axeRoll,1.1,roll);
    }
    if(death){
      grip=blend(grip,[66,10,7,1.56,-.45],death);
      lGrip=blend(lGrip,[-68,21,7],death);
      leftRot=blend(leftRot,[0,.12,.15],death);
      if(axe) axeRoll=mix(axeRoll,1.3,death);
    }
    if(axe&&!buckler){
      // The second hand rides the haft 22 cm below the dominant hand. It lets go
      // to drink or fall, but stays closed through the whole swing and roll. On a
      // heavy recoil it slides a little toward the butt so the arm never loses it.
      const ce=cos(grip[4]);
      shaftDir.set(ce*sin(grip[3]),sin(grip[4]),-ce*cos(grip[3]));
      axeLeft.set(grip[0],grip[1],grip[2]).addScaledVector(shaftDir,-(22+8*stun));
      const release=max(heal,death);
      lGrip=blend([axeLeft.x,axeLeft.y,axeLeft.z],lGrip,release);
      twoHand=1-release;
    }
    const height=93.1-(6.8+run*4.8)*gait+bounce-lift+.43*breath;
    hips.position.set(step*2.65,mix(mix(height,61-4*sin(spin*PI),roll),13.9,death),-6.5*lun);
    hips.rotation.set(-TAU*spin+death*PI*.5,.095*step*rest,.023*step*rest+.11*death,'XYZ');
    chest.rotation.set(mix(mix(lean-.013*breath,-.91,roll),.025,death),mix(twist,-.035,curl),.051*step+.15*stun,'YXZ');
    skull.rotation.set(.022*breath-lean*.74-.52*roll+.23*heal-.18*death,-twist*.81+.065*sin(time*1.22)*rest+.53*death,-.022*step-.09*stun);
    sash.rotation.set(-.16-gait*(.31+.49*run)+.14*sin(phase*2)*gait+.04*breath+.74*death,.12*step,-.06+.21*step);
    sheath.rotation.x=death*.81+sin(death*PI)*.26;
    flask.visible=heal>.08;
    if(shieldMesh)shieldMesh.visible=buckler&&!flask.visible;
    for(const l of limbs){
      const s=l.s;
      // Stance and swing halves of the stride: forward travel, heel recovery,
      // toe-off. The knee pole points forward even during the somersault.
      const swingPhase=s*cos(phase), adv=s*wave;
      const heel=gait*pow(max(0,swingPhase),1.56);
      const dz=-s*5.4*(1-gait)-adv*gait*(30+run*12)+s*12*max(cover,cut?active:0);
      start.set(s*9.31,0,0);
      end.set(s*(13.82-3*run*gait+3*cover),10-hips.position.y+heel*(14+run*22),dz);
      if(lun>0){
        // Front (right) foot plants ahead under a bent knee; the rear leg locks
        // straight and pushes the hips forward.
        const drop=hips.position.y-10, back=sqrt(max(0,84.6*84.6-drop*drop));
        delta.set(s*12.5,10-hips.position.y,s===1?-36.5*lun:back*lun);
        end.lerp(delta,lun);
      }
      if(roll) end.lerp(delta.set(s*15,-21,12+s*5),roll);
      if(death) end.lerp(delta.set(s*(19+s*5),-82,s*2+6),death);
      pole.set(s*.155,0,-1);
      bend(l.thigh,l.shin,l.foot,start,end,pole,42,43);
      l.foot.rotation.set(-heel*(.52+.44*run)+.17*adv*gait-.7*roll,-s*(.13+.88*death),-.14*death*s,'YXZ');
      if(lun>0){
        l.foot.rotation.x=mix(l.foot.rotation.x,0,lun);
        l.foot.rotation.y=mix(l.foot.rotation.y,s===-1?.82:-.08,lun);
      }
      start.set(s*22.54,39,0).applyQuaternion(chest.quaternion).add(chest.position);
      end.fromArray(s===1?grip:lGrip);
      pole.set(s*(.79+cover*.46),-.67,.96-death*.95);
      if(s===1&&armament==='sword')pole.x+=.83*(1-max(active,cover));
      if(s===-1&&buckler&&!flask.visible){
        // The loaded left arm keeps its elbow low and out at the flank; the torso
        // swing carries it down to the hip instead of the shield rolling over.
        // Raising the shield (block or guard) always uses the same elbow pole.
        const drop=cut&&!lunge?active:0, armed=max(ready,cover);
        pole.set(mix(-.5,-1.5,armed),mix(.32,-.3,armed),mix(1,.35,armed));
        pole.lerp(dropPoleL,drop);
        if(lun>0)pole.lerp(lungePoleL,lun);
      }else if(s===1) pole.lerp(freePoleR,(1-ready)*(1-cover)*(cut?1-active:1));
      if(archer&&s===1)pole.z+=loose*1.81;
      bend(l.upper,l.lower,l.hand,start,end,pole,31.1,30.6);
    }
    right.rotation.set(grip[4]-PI*.5,-grip[3],0,'YXZ');
    if(!archer&&armament==='sword'){
      // Local +Y runs along the hilt. Project the forearm into its normal plane
      // to align the wrist (+Z), without moving the blade or the fingers apart.
      inverseGrip.copy(right.quaternion).invert();
      wristAxis.subVectors(limbs[1].lower.position,right.position).applyQuaternion(inverseGrip);
      const twist=Math.atan2(wristAxis.x,Math.max(3,wristAxis.z));
      right.rotateY(mix(twist,heavy?1.25:.10,cut?active:0));
    }else if(axe) right.rotateY(axeRoll);
    else right.rotateY(mix(-1.26,heavy?1.15:.14,max(cut?active:0,cover)));
    // A strapped shield turns with the forearm, and the bearer rolls the arm
    // (pronation) so the plate stays upright on the hips; the fist shut on the
    // grip bar simply follows the shield. Without a shield (or while drinking)
    // the free left wrist uses leftRot.
    shieldMount.quaternion.copy(shieldTurn);
    if(buckler&&!flask.visible){
      shieldFace.copy(leftArm.quaternion).multiply(shieldTurn);
      armY.set(0,1,0).applyQuaternion(shieldFace);
      armZ.set(0,0,1).applyQuaternion(shieldFace);
      shieldRoll.setFromAxisAngle(axisX,Math.atan2(armZ.y,armY.y));
      shieldMount.quaternion.multiply(shieldRoll);
      left.quaternion.copy(shieldMount.quaternion);
    }else left.rotation.set(...leftRot,'YXZ');
    if(twoHand>0){gripQ.copy(right.quaternion);left.quaternion.slerp(gripQ,twoHand);}
    if(roll){
      // Ground the rolling body on successive contact points (toe, shoulder,
      // curved back, heel). Done in rig space so root needn't be in a scene.
      let floor=Infinity;
      const support=(bone,x,y,z,radius)=>{
        delta.set(x,y,z).applyQuaternion(bone.quaternion).add(bone.position);
        if(bone===skull)delta.applyQuaternion(chest.quaternion).add(chest.position);
        floor=min(floor,delta.applyQuaternion(hips.quaternion).y-radius);
      };
      support(skull,0,13,0,12);
      support(chest,0,29,0,15);
      support(chest,0,-8,0,17);
      for(const l of limbs){
        support(l.lower,0,0,0,8);
        support(l.shin,0,0,0,8);
        support(l.foot,0,-5,-14,5);
        support(l.foot,0,-4,3,6);
      }
      hips.position.y=-floor+2.7*roll;
    }
    if(archer){
      const draw=mix(22.23,74.12,drawback);
      bolt.visible=action==='shoot'&&p>.075&&p<.5;
      bolt.position.z=draw;
      for(const string of strings){
        delta.set(0,-string.position.y,draw-string.position.z);
        string.scale.y=delta.length();
        string.quaternion.setFromUnitVectors(up,delta.normalize());
      }
    }
  }
  equip(enemy?'leather':'none','sword',false);
  animate(0);
  return {root,equip,animate};
}
