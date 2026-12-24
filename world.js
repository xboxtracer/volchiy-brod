import * as THREE from 'three';

export const bounds={left:-415,right:415,top:-3800,bottom:300};
const {sin,cos,abs,max,min,pow,floor,sqrt,PI}=Math, tau=PI*2;
const clamp=(n,l=0,h=1)=>max(l,min(h,n));
function smooth(n){n=clamp(n);return n*n*(3-2*n);}
export function random(seed){return ()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};}
function bend(z){return 34*sin(z*.009)-15*sin(z*.017);}
export function river(z){return -13.5-3.35*sin(z*.081)+bend(z);}
export function width(z){return 8.45+sin(z*.049)*.8+.5*cos(z*.2);}
export function road(z){return .4-1.85*sin(z*.19)-1.55*sin(z*.081)+bend(z)+smooth((-z-65)/90)*(13+13*sin(.027*z));}
export function edge(x,z){return abs(x-river(z))-width(z);}
export const campZ=-184;
export const campX=road(campZ)+3;
export const boxes=[{x:road(-14)-1.5,z:-14,item:'leather'},{x:campX+5,z:campZ-6,item:'steel'},{x:road(-98)+13,z:-98,item:'axe'}];
export const fires=[{x:road(-35)+3.5,z:-35},{x:road(-142)-3.4,z:-142},{x:campX,z:campZ}];
for(let i=1;i<=10;i++){
  let z=-218-336*i;fires.push({x:road(z)+4,z});boxes.push({x:road(z+15)-2,z:z+15,item:'cache'});
}
export const sign={x:road(-7)+2.05,z:-7};
function campDist(x,z){return Math.hypot(x-campX,z-campZ);}
function hills(x,z){return (1.08+sin(x*.11+z*.07)*.37+sin(x*.159-z*.115)*.27+cos(z*.21)*.17)*min(13,abs(x-road(z))*.125);}
const campH=1.18;
export function ground(x,z){
  const d=edge(x,z), p=abs(x-road(z));
  let y=.15+.85*smooth(d/4)+.23*sin(z*.138)*smooth(d/4)+.085*sin(x*.77+z*.65)*smooth(p/3)+.055*sin(x*1.65-z*1.21)+.025*sin(z*2.91+x*1.14)+.14*cos(z*.36+x*.3)*smooth(p/3);
  if(d<0)y-=1.06*smooth(-d/2.7)+.11;
  if(d>3)y+=hills(x,z)*smooth((p-2)/13)*smooth((d-3)/10)+smooth((p-42)/85)*(5+4*sin(x*.06+z*.019)+3*cos(z*.051));
  if(abs(z-campZ)<26)y+=(campH-y)*smooth((25-campDist(x,z))/9);
  return y;
}
export const floorY=(x,z)=>max(ground(x,z),-.65);
export function region(x,z){if(campDist(x,z)<32)return 'Разбойничий стан';if(z<-3000)return 'Северная гряда';if(z<-1900)return 'Седая пуща';if(z<-800)return 'Долина охотников';if(z<-228)return 'Дальний тракт';if(z<-112)return 'Дозорная тропа';if(z<-78)return 'Медвежий лог';if(z<-43)return 'Волчья чаща';if(z>85)return 'Южная заводь';return 'Волчий брод';}
function color(hex,f=1){return new THREE.Color(hex).multiplyScalar(f);}
function tex(size,fn,wrap=false){const c=document.createElement('canvas');c.width=c.height=size;fn(c.getContext('2d',{willReadFrequently:true}),size);let t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;if(wrap)t.wrapS=t.wrapT=THREE.RepeatWrapping;return t;}
function surface(){return tex(512,(c,N)=>{
  let r=random(987);c.fillStyle='#bcb6a4';c.fillRect(0,0,N,N);
  for(let n of [8,16,32,64,128,256,512]){
    let b=document.createElement('canvas');b.width=b.height=n;let k=b.getContext('2d',{willReadFrequently:true});
    let img=k.createImageData(n,n);for(let i=0;i<n*n*4;i+=4){let v=r()*245;img.data.set([v,v,v,255],i);}k.putImageData(img,0,0);c.globalAlpha=n<32?.2:.26;c.drawImage(b,0,0,N,N);
  }
  for(let i=0;i<14500;i++){
    let x=r()*N,y=r()*N,a=r()*PI,d=1+pow(r(),5)*6;
    c.globalAlpha=.19+r()*.4;c.fillStyle=r()<.55?'#372e24':'#fffde9';c.beginPath();c.ellipse(x,y,d,d*(.1+r()*.53),a,0,tau);c.fill();
  }
},true);}
function foliage(pine){return tex(512,(c,N)=>{
  let r=random(pine?567:321);
  function limb(x,y,a,len,level){
    let x1=x+cos(a)*len,y1=y+sin(a)*len;
    c.strokeStyle=level>1?'#66564a':'#a39f75';c.lineWidth=1+level*1.2;c.beginPath();c.moveTo(x,y);c.lineTo(x1,y1);c.stroke();
    if(level>0){for(let j=-1;j<=1;j++)limb(x1,y1,a+j*(.4+r()*.6)+r()*.36-.18,len*(.54+r()*.32),level-1);}
    if(level<=1){let radius=pine?16:33;
      for(let i=0;i<(pine?47:36);i++){
        let u=r()*tau,l=radius*sqrt(r()),xx=x1+l*cos(u),yy=y1+l*sin(u),v=129+floor(r()*126);
        c.fillStyle=`rgb(${v},${v},${v*.94})`;c.beginPath();c.ellipse(xx,yy,pine?12:7+r()*9,pine?2.7:4+r()*5,pine?a+u*.28-1.14:u,0,tau);c.fill();
      }
    }
  }
  if(pine){for(let i=0;i<13;i++){let y=485-i*34;for(let s of [-1,1])limb(256,y,-PI/2+s*.97,30+(480-y)*-.055+r()*27,3);}limb(256,125,-PI/2,39,3);}
  else for(let j=0;j<9;j++)limb(256,256,j*tau/9,52+r()*33,3);
});}
// Static triangle builders: vegetation batches use vertex colours, not one draw per blade.
class Geo{
  constructor(){this.p=[];this.c=[];this.uv=[];this.i=[];}
  v(x,y,z,c,u=0,v=0){this.p.push(x,y,z);this.c.push(c.r,c.g,c.b);this.uv.push(u,v);return this.p.length/3-1;}
  q(a,b,c,d){this.i.push(a,b,d,b,c,d);}
  build(){let g=new THREE.BufferGeometry();for(const [name,arr,n]of [['position',this.p,3],['color',this.c,3],['uv',this.uv,2]])g.setAttribute(name,new THREE.Float32BufferAttribute(arr,n));g.setIndex(this.i);g.computeVertexNormals();return g;}
  branch(start,end,r1,r2,n,r,birch=false){
    const axis=end.clone().sub(start).normalize(),side=new THREE.Vector3(.36,.46,.72).cross(axis).normalize(),cross=axis.clone().cross(side),a=this.p.length/3;
    for(let i=0;i<n;i++){
      let off=side.clone().multiplyScalar(cos(tau*i/n)).addScaledVector(cross,sin(tau*i/n)),p=start.clone().addScaledVector(off,r1),q=end.clone().addScaledVector(off,r2);
      const c=color(birch?'#c8bda4':r()<.4?'#604133':'#483629',.6+r()*.65);
      this.v(p.x,p.y,p.z,c);this.v(q.x,q.y,q.z,c.clone().multiplyScalar(1.2));let j=a+i*2,k=a+((i+1)%n)*2;this.q(j,k,k+1,j+1);
    }
  }
  spray(p,a,w,l,h,c){
    let x=cos(a)*w*.5,z=sin(a)*w*.5,dx=-sin(a)*l,dz=cos(a)*l,c1=c.clone().multiplyScalar(1.32);
    this.q(this.v(p.x-x,p.y,p.z-z,c,0,0),this.v(p.x+x,p.y,p.z+z,c,1,0),this.v(p.x+x+dx,p.y+h,p.z+z+dz,c1,1,1),this.v(p.x-x+dx,p.y+h,p.z-z+dz,c1,0,1));
  }
}
const V=(x=0,y=0,z=0)=>new THREE.Vector3(x,y,z);
function tree(type,far=false){
  const r=random(123435+type*121),pine=type<=1,birch=type===4,b=new Geo(),f=new Geo(),ht=pine?13:birch?9:8;
  const palette=['#38613f','#385c43','#8a9b37','#bb7827','#bdab45','#6d913b'];
  const bark=(p,q,w,w2,n)=>b.branch(p,q,w,w2,n,r,birch);
  let trunk=V(0,-.3,0),w=pine?.32:birch?.22:.44,drift=(r()-.5)*1.7;
  if(!far)for(let i=0;i<7;i++){let a=i*.91;bark(V(0,.62,0),V(cos(a)*w*3,-.08,sin(a)*w*3),.21,.065,5);}
  for(let i=1;i<=5;i++){
    let p=V(drift*i/5+.11*sin(i),ht*i/5,cos(i)*.12);bark(trunk,p,w*(1.2-i*.195),w*(1-i*.195),far?5:9);trunk=p;
  }
  if(pine){
    for(let i=0;i<(far?18:51);i++){
      let t=i/(far?18:51),y=ht*(.22+t*.75),a=i*2.4,len=(1-t*.77)*(2.6+r()*1.75),p=V(drift*y/ht,y,0),drop=(.3-t)*-1-r()*.7;
      if(!far)bark(p,p.clone().add(V(-sin(a)*len*.66,drop*.65,cos(a)*len*.66)),.072*(1-t*.75),.014,4);
      let c=color(palette[type],(.73+r()*.46)*(1+t*.55));
      f.spray(p,a,len*(far?1.7:.94),len,drop,c);
      if(!far)f.spray(p.clone().add(V(-sin(a)*len*.18,-.22,cos(a)*len*.18)),a-.26,len*.86,len*.81,drop+.58,c);
    }
    for(let i=0;i<3;i++)f.spray(V(drift,ht-1.6,0),i*PI/3,1.72,0,2.6,color('#598054'));
  }else{
    for(let i=0;i<(far?10:21);i++){
      let a=i*2.4, t=i/(far?10:21),l=(1-t*.75)*(birch?2.2:4.4)*(.75+r()*.48),h=(.51+.52*t)*ht+r()*.7,mid=V(cos(a)*l*.56+drift*.5,h-1.22,sin(a)*l*.56),end=V(cos(a)*l+drift*t,h,sin(a)*l);
      if(!far){bark(V(drift*.45,h*.62,0),mid,.16*(1-t*.73),.083,6);bark(mid,end,.087,.023,5);}
      let size=(birch?2.4:3.45)*(far?1.58:1)*(.76+r()*.45);
      for(let j=0;j<(far?3:8);j++){
        let angle=a+j*2.4,tilt=r()*2.2-1.1,dh=sin(tilt)*size,dl=cos(tilt)*size;
        let p=end.clone().add(V(sin(angle)*dl*.5+(r()-.5)*1.55,-dh*.5+r()-.5,-cos(angle)*dl*.5+(r()-.5)*1.55));
        f.spray(p,angle,size,dl,dh,color(palette[type],(.7+r()*.7)*(.75+t*.61)));
      }
    }
  }
  return [b.build(),f.build()];
}
function rock(seed){let g=new THREE.DodecahedronGeometry(1,seed===2?1:0),p=g.attributes.position,c=[],r=random(seed+120);for(let i=0;i<p.count;i++){
  let x=p.getX(i),y=p.getY(i),z=p.getZ(i),u=1+.13*sin(29*x+y*91+14*z);p.setXYZ(i,x*u,y*u,z*u);
  let col=color(y>.57&&seed!==1?'#7c7e49':seed===0?'#797972':'#797268',.74+y*.21+r()*.4);c.push(col.r,col.g,col.b);
}g.setAttribute('color',new THREE.Float32BufferAttribute(c,3));g.computeVertexNormals();return g;}
function forestTile(tx,tz){
  let r=random((tx*73856093)^(tz*19349663)^33952),list=[];
  for(let i=0;i<89;i++){
    let x=tx*24+r()*24,z=tz*24+r()*24,d=edge(x,z),p=abs(x-road(z)),D=campDist(x,z),h=ground(x,z),t=r(),s=.58+r()*.9,a=r()*tau;
    if(i<18){
      if(p<3.7||d<1.28||D<17||abs(x)<7&&z>-19&&z<7||fires.some(f=>abs(f.z-z)<4&&abs(f.x-x)<4)||boxes.some(b=>abs(b.z-z)<3&&abs(b.x-x)<3))continue;
      if(d<6&&t<.7)continue;
      let type=t<.51?floor(t*3.9):2+floor((t-.51)*8.12);
      list.push({x,z,y:h,s,a,type,w:s*(type==4?.21:type<2?.31:.42)});
    }else{
      let k=abs(d)<2.2?1.1:r()<.05&&p>7?2.4:.24;
      if(D<15||p<2&&k>.5||d<-2&&r()<.86)continue;
      let radius=(.2+r()**2)*k*(p<2?.33:1);
      list.push({x,z,y:h-.05,s:radius,a,type:6+floor(t*3),w:radius>.5?radius*.8:0});
    }
  }
  if(tx===0&&tz===0)for(const [x,z,s,type,a]of [[4.7,-3.1,1.23,3,2.4],[-3.85,-6,.85,0,1.56],[5.5,-15,1.17,5,0],[-6.2,-1.4,1.24,8,2],[-4.9,-3.5,.8,6,2],[3.6,-1.8,.9,8,1],[6.2,-5,1.12,0,2],[-3.9,-.5,.56,8,1],[-7,-11,1.08,7,1]])list.push({x,z,y:ground(x,z),s,type,a,w:type<6?.37*s:.72*s});
  return list;
}
function* carpet(tx,tz,mat,fast){
  let g=new Geo(),r=random((tx*2846311)^(tz*17349663)^45218),palette=['#739036','#939535','#698039','#617e32','#a6ac47','#567635','#949442'];
  for(let i=0;i<(fast?240:660);i++){
    if(i&&i%64===0)yield;
    let x=(tx+r())*8,z=(tz+r())*8,d=edge(x,z),p=abs(x-road(z)),D=campDist(x,z),path=p+sin(2.8*z+x)*.2+sin(z*1.5-x*3.4)*.19;
    if(d<-.58||path<1.48&&r()>.014||D<13&&r()<.95)continue;
    let h=ground(x,z)-.044,k=clamp(path-1.15,.18,1)*(D<14?.41:1),a=r()*tau;
    let w=(.1+r()**2*.34)*k*(.82+.32*sin(x*.93+z*1.74)+.22*sin(z*.8)),reed=d<.6;
    if(reed)w*=2.3;
    let col=color(palette[floor(r()*palette.length)],.68+r()*.57),top=col.clone().multiplyScalar(1.81),bot=col.clone().multiplyScalar(.41);
    if(i<(fast?6:18)&&!reed&&p>2.35){
      for(let j=0;j<7;j++){
        let ang=a+j*2.4,u=sin(ang),v=cos(ang),l=.3+r()*.49;
        let base=g.v(x,h,z,bot),left=g.v(x+(u*.4-v*.16)*l,h+l*.47,z+(v*.4+u*.16)*l,col),rib=g.v(x+u*l*.5,h+l*.58,z+v*l*.5,top),right=g.v(x+(u*.4+v*.16)*l,h+l*.45,z+(v*.4-u*.16)*l,col),tip=g.v(x+u*l,h+l*(.25+r()*.7),z+v*l,top);g.i.push(base,left,rib,rib,left,tip,base,rib,right,right,rib,tip);
      }
    }else for(let j=0;j<3;j++){
      let dx=sin(a),dz=cos(a),l=w*(.65+r()*.65),b=.023+l*.054,u=x+dx*.099,v=z+dz*.099;
      const k1=g.v(u-dz*b,h,v+dx*b,bot),k2=g.v(u+dz*b,h,v-dx*b,bot),k3=g.v(u+dx*w*.51+.054,h+l,v+dz*w*.51,top);g.i.push(k1,k2,k3);a+=1.85;
    }
    if(!reed&&r()<.08&&p>1.9){
      let c=color(r()<.6?'#ffe799':r()<.6?'#e3cedb':'#ae90c1',1.32),l=w+.09;
      for(let j=0;j<3;j++){let xx=x+r()*.17,zz=z+r()*.19,H=h+l+r()*.14,U=.034;
        let b=g.v(xx-.013,h,zz,col),t=g.v(xx+.01,h,zz,col),m=g.v(xx,H,zz,top);g.i.push(b,t,m);
        for(let k=0;k<3;k++){let A=k*2.094;g.i.push(m,g.v(xx+sin(A)*U,H+.034,zz+cos(A)*U,c),g.v(xx+sin(A+1.6)*U,H+.015,zz+cos(A+1.6)*U,c));}
      }
    }
  }
  const geo=g.build();geo.deleteAttribute('uv');
  const grass=new THREE.Mesh(geo,mat);grass.receiveShadow=true;return grass;
}
function* patch(tx,tz,mat){
  const g=new Geo(),N=24,L=24;
  for(let j=0;j<=N;j++)for(let i=0;i<=N;i++){
    if(j&&j%3===0&&!i)yield;
    let x=(tx+i/N)*L,z=(tz+j/N)*L,h=ground(x,z),d=edge(x,z),p=abs(x-road(z)),f=sin(x*3+z*1.54)*.5+cos(z*4.7+x*2.6)*.3+.2*sin(x*51.7+z*16.3),du=p+f*.46;
    let grass=color('#84933e').lerp(color('#5e722d'),.52+.28*sin(x*1.12+z*.63)+.2*cos(z*1.11-x*.55)),dirt=color('#bd955d').lerp(color('#e2c185'),.45+.3*sin(p*6)+.25*sin(z+x*1.65));
    const shade=1+f*.17+.1*cos(z*1.22+x*.7);
    let c=grass.lerp(dirt,max(1-smooth((du-1.18)/.95),1-smooth((campDist(x,z)+f-10)/4),1-smooth((d+f*.5-.13)/1.02))).multiplyScalar(2.97*shade);
    if(d<.18)c.lerp(color('#386863'),smooth((.18-d)/1.38));
    let n=g.v(x,h,z,c,x/5,z/5);if(i&&j)g.q(n-N-2,n-1,n,n-N-1);
  }
  let mesh=new THREE.Mesh(g.build(),mat);mesh.receiveShadow=true;return mesh;
}
function makeWater(scene,noise){
  let material=new THREE.ShaderMaterial({uniforms:{T:{value:0},noise:{value:noise},fogCol:{value:scene.fog.color}},vertexShader:`varying vec3 P; varying float D; void main(){P=position;D=uv.x;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:`uniform sampler2D noise; uniform float T; uniform vec3 fogCol;varying vec3 P; varying float D;
  void main(){vec2 uv=P.xz;vec3 toEye=normalize(cameraPosition-P);float f=pow(1.-max(toEye.y,0.),3.);
  vec2 w1=texture2D(noise,uv*vec2(.033,.146)+vec2(.003,T*.044)).rg;
  float w2=texture2D(noise,uv*vec2(.067,.31)+vec2(.03,-T*.081)).r;
  float b=(w1.r+w2)*.5;float dist=length(P-cameraPosition);
  float bank=1.-smoothstep(.61,1.,abs(D));vec3 water=mix(vec3(.27,.37,.26),vec3(.029,.216,.216),bank);
  float refl=sin((uv.x+uv.y*.19)*1.04+b*5.)*.36+cos(uv.x*3.43+b*5.)*.16+.58;
  vec3 sky=mix(vec3(.11,.23,.2),vec3(.67,.89,.94),smoothstep(.12,.96,refl));
  vec3 col=mix(water,sky,clamp(f*1.4+b*.35,.08,.91));
  col+=vec3(.51,.64,.59)*(smoothstep(.31,.49,b)*.53+smoothstep(.39,.52,w2)*.43);
  col+=vec3(1.,.93,.67)*smoothstep(.39,.507,b)*1.72;col=mix(col,fogCol,smoothstep(24.,145.,dist));gl_FragColor=vec4(col,1.);
  #include <colorspace_fragment>
  }`});
  const g=new Geo(),white=color('white');for(let i=-4200;i<=580;i++)for(let j of [-1,1]){let n=g.v(river(i)+j*(width(i)+.9),.045,i,white,j,0);if(j===1&&n>1)g.q(n-3,n-1,n,n-2);}let m=new THREE.Mesh(g.build(),material);m.name='river';scene.add(m);return material;
}
function skyline(scene,noise){
  const group=new THREE.Group();scene.add(group);
  const sky=new THREE.Mesh(new THREE.SphereGeometry(480,50,26),new THREE.ShaderMaterial({side:THREE.BackSide,depthWrite:false,uniforms:{noise:{value:noise}},vertexShader:'varying vec3 dir;void main(){dir=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:`uniform sampler2D noise;varying vec3 dir;void main(){vec3 v=normalize(dir);float h=clamp(v.y,0.,1.);float s=max(dot(v,normalize(vec3(-.54,.65,-.72))),0.);
  vec3 sky=mix(vec3(.88,.861,.68),vec3(.125,.41,.71),smoothstep(.01,.56,h));vec2 uv=v.xz/(h+.1);
  float n=texture2D(noise,uv*.057).r+.4*texture2D(noise,uv*.119).r;
  sky=mix(sky,vec3(1.,.97,.9),smoothstep(.305,.49,n)*.67);sky+=vec3(1.,.73,.32)*(.32*pow(s,9.)+1.9*pow(s,240.));gl_FragColor=vec4(sky,1.);
  #include <colorspace_fragment>
  }`}));sky.renderOrder=-100;group.add(sky);
  const geo=new Geo();let r=random(956);
  for(let layer=0;layer<2;layer++)for(let j=0;j<12;j++)for(let i=0;i<=314;i++){
    let a=i/314*tau,rad=185+14*j-layer*56+r()*11,t=j/11,h=min(1,t*2.05),ridge=sin(a*6.96+layer)*.12+.21*sin(a*3.05+layer*1.6)+.055*sin(a*26)+.038*sin(a*48)+.03*cos(a*71);
    let y=-13+(layer===0?75:44)*(1+ridge)*t+r()*5;
    let c=color(layer?'#809798':'#8e9da2').lerp(color('#f5ebce'),smooth((y-63)/21)).multiplyScalar(.85+r()*.21);c.lerp(color('#ede5c4'),1.0-h*.83);
    let n=geo.v(sin(a)*rad,y,cos(a)*rad,c);if(i&&j)geo.q(n-316,n-1,n,n-315);
  }
  let m=new THREE.Mesh(geo.build(),new THREE.MeshBasicMaterial({side:THREE.DoubleSide,vertexColors:true,fog:false}));group.add(m);return group;
}
export function makeWorld(scene,fast=false){
  scene.fog=new THREE.FogExp2('#d7d8ba',fast?.030:.020);
  const sun=new THREE.DirectionalLight('#ffe3ae',2.32);sun.position.set(-24,32,-23);sun.castShadow=true;sun.shadow.mapSize.set(1024,1024);
  const shadowCam=sun.shadow.camera;Object.assign(shadowCam,{left:-22,right:22,bottom:-22,top:22,near:.5,far:100});shadowCam.updateProjectionMatrix();sun.shadow.normalBias=.022;sun.shadow.bias=-.00023;sun.shadow.radius=1.5;
  const fill=new THREE.HemisphereLight('#e2efff','#dfc297',1.64),rim=new THREE.DirectionalLight('#fff3d8',.59);rim.position.set(3,7,3);scene.add(sun,sun.target,fill,rim);
  const map=surface(),sky=skyline(scene,map),water=makeWater(scene,map),branch=foliage(true),leaves=foliage(false);
  const terrainMat=new THREE.MeshLambertMaterial({vertexColors:true,map}),bark=new THREE.MeshLambertMaterial({vertexColors:true}),blades=new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide});
  function leafMaterial(map){return new THREE.MeshLambertMaterial({map,alphaTest:.46,vertexColors:true,side:THREE.DoubleSide,emissive:'#1c1c0b'});}
  const pine=leafMaterial(branch),leaf=leafMaterial(leaves);
  function inst(geo,mat,count,cast){let m=new THREE.InstancedMesh(geo,mat,count);m.count=0;m.castShadow=cast;m.receiveShadow=cast;m.frustumCulled=false;scene.add(m);return m;}
  const models=[];
  for(let i=0;i<6;i++)for(let far=0;far<2;far++){
    let [b,f]=tree(i,far);models.push([inst(b,bark,800,!far),inst(f,i<2?pine:leaf,800,!far)]);
  }
  for(let i=0;i<3;i++)models.push([inst(rock(i),bark,3700,true)]);
  const forest=new Map(),land=new Map(),grass=new Map(),tr=new THREE.Object3D();
  const solid=[],instances=[],jobs=[],clock=()=>typeof performance==='undefined'?Date.now():performance.now();
  let oldX,oldZ,oldCamX=Infinity,oldCamZ=Infinity,oldYaw=Infinity,oldFov=0,activeJob;
  // Keep a spare ring around the active tiles. Oscillating across a boundary
  // reuses the same geometry instead of freeing and rebuilding it every step.
  function schedule(x,z,L,R,cache,make,boot,near){
    const X=Math.round(x/L),Z=Math.round(z/L);
    for(const [key,v] of cache){
      const range=max(abs(v.x+.5-X),abs(v.z+.5-Z));
      if(range>R+1){scene.remove(v.m);v.m.geometry.dispose();cache.delete(key);}else v.m.visible=range<R;
    }
    for(let i=X-R;i<X+R;i++)for(let j=Z-R;j<Z+R;j++){
      const key=i+':'+j;if(cache.has(key))continue;
      const range=max(abs(i+.5-X),abs(j+.5-Z));
      const job={cache,key,x:i,z:j,make,priority:range*L+(L===8?12:0)};
      if(boot&&range<near)finish(job);else jobs.push(job);
    }
  }
  function attach(job,m){m.name=job.cache===land?'ground':'grass';m.matrixAutoUpdate=false;m.updateMatrix();m.geometry.computeBoundingSphere();scene.add(m);job.cache.set(job.key,{m,x:job.x,z:job.z});}
  function finish(job){const gen=job.make(job.x,job.z);let part;do{part=gen.next();}while(!part.done);attach(job,part.value);}
  const landGen=(i,j)=>patch(i,j,terrainMat),grassGen=(i,j)=>carpet(i,j,blades,fast);
  function stream(budget=2.2){
    const end=clock()+budget;
    do{
      if(!activeJob){if(!jobs.length)return;activeJob=jobs.pop();activeJob.gen=activeJob.make(activeJob.x,activeJob.z);}
      const part=activeJob.gen.next();if(part.done){attach(activeJob,part.value);activeJob=null;}
    }while(clock()<end);
  }
  function terrain(x,z,boot){
    const prev=activeJob;jobs.length=0;activeJob=null;
    schedule(x,z,24,fast?3:4,land,landGen,boot,2);
    schedule(x,z,8,fast?2:3,grass,grassGen,boot,1);
    if(prev){const i=jobs.findIndex(j=>j.cache===prev.cache&&j.key===prev.key);if(i>=0){jobs.splice(i,1);activeJob=prev;}}
    jobs.sort((a,b)=>b.priority-a.priority);
  }
  function trees(x,z){
    const X=Math.round(x/24),Z=Math.round(z/24),R=fast?3:4;
    for(const [key,v]of forest)if(abs(v.x+.5-X)>R+1||abs(v.z+.5-Z)>R+1)forest.delete(key);
    solid.length=0;instances.length=0;
    for(let i=X-R;i<X+R;i++)for(let j=Z-R;j<Z+R;j++){
      const key=i+':'+j;let tile=forest.get(key);
      if(!tile){tile={x:i,z:j,list:forestTile(i,j)};forest.set(key,tile);}
      for(const obj of tile.list){
        const {x:u,z:v,y,s,a,type,w}=obj,dx=u-x,dz=v-z,d2=dx*dx+dz*dz,stone=type>=6;
        if(w&&d2<60*60){obj.h=stone?s*.78:4;solid.push(obj);}
        if(d2>(fast?58*58:87*87)||stone&&(d2>(fast?22*22:37*37)||s<.22&&d2>14*14))continue;
        if(!obj.matrix){tr.position.set(u,y,v);tr.rotation.set(stone?.32*a:0,a,0);tr.scale.set(s,stone?s*.71:s,s);tr.updateMatrix();obj.matrix=tr.matrix.clone();obj.h=stone?s*.78:4;}
        obj.model=stone?type+6:type*2+(d2>(fast?15*15:26*26)?1:0);obj.radius=stone?s:5.6*s;instances.push(obj);
      }
    }
    oldCamX=Infinity;
  }
  function cull(camera){
    const x=camera.position.x,z=camera.position.z,axis=camera.matrixWorld.elements;
    const yaw=Math.atan2(axis[8],axis[10]),fov=camera.aspect* Math.tan(camera.fov*PI/360);
    if(abs(x-oldCamX)+abs(z-oldCamZ)<1.2&&abs(yaw-oldYaw)<.075&&abs(oldFov-fov)<.01)return;
    oldCamX=x;oldCamZ=z;oldYaw=yaw;oldFov=fov;
    const sx=sin(yaw),cz=cos(yaw),spread=fov*1.23+.19;
    for(const group of models)for(const m of group)m.count=0;
    for(const obj of instances){
      const dx=obj.x-x,dz=obj.z-z,forward=-dx*sx-dz*cz,pad=obj.radius+2.7;
      if((forward < -pad||abs(dx*cz-dz*sx)>max(0,forward)*spread+pad)&& (fast||dx*dx+dz*dz>225))continue;
      for(const m of models[obj.model])if(m.count<m.instanceMatrix.count)m.setMatrixAt(m.count++,obj.matrix);
    }
    for(const group of models)for(const m of group){m.visible=!!m.count;if(m.count){m.instanceMatrix.clearUpdateRanges();m.instanceMatrix.addUpdateRange(0,m.count*16);m.instanceMatrix.needsUpdate=true;}}
  }
  let r=random(1814),motes=[];for(let i=0;i<850;i++)motes.push(r()*50-25,r()*12-2,r()*50-25);
  let motesGeo=new THREE.BufferGeometry();motesGeo.setAttribute('position',new THREE.Float32BufferAttribute(motes,3));let dust=new THREE.Points(motesGeo,new THREE.PointsMaterial({color:'#fff4ae',size:.035,transparent:true,opacity:.78,depthWrite:false}));scene.add(dust);
  function update(x,z,t){
    const X=Math.round(x/8),Z=Math.round(z/8),y=floorY(x,z);water.uniforms.T.value=t;
    sky.position.set(x,y,z);dust.position.set(X*8+sin(t*.39),y+.55*sin(t),Z*8+cos(t*.36));
    if(X===oldX&&Z===oldZ)return;
    const boot=oldX===undefined||abs(X-oldX)>3||abs(Z-oldZ)>3;
    oldX=X;oldZ=Z;
    sun.position.set(X*8-24,y+32,Z*8-23);sun.target.position.set(X*8,y,Z*8);
    terrain(x,z,boot);trees(x,z);
  }
  function quality(value){
    if(fast===value)return;fast=value;scene.fog.density=fast?.030:.020;
    for(const {m} of grass.values()){scene.remove(m);m.geometry.dispose();}
    grass.clear();activeJob=null;oldX=undefined;
  }
  return {update,solid,instances,sun,cull,quality,stream,pending:()=>jobs.length+Number(!!activeJob)};
}
