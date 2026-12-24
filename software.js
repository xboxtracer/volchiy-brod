// CPU rasterizer for machines where the browser cannot keep a WebGL context.
// Shares the Three.js camera, transforms, animated meshes and collision world.
import * as THREE from 'three';
import {random} from './world.js';

export function softwareRenderer(canvas,getGame){
  const ctx=canvas.getContext('2d',{alpha:false,willReadFrequently:true});
  if(!ctx)throw Error('Браузер не разрешил рисование на Canvas 2D');
  const info={render:{calls:0,triangles:0}},matrix=new THREE.Matrix4(),view=new THREE.Matrix4();
  const frustum=new THREE.Frustum(),proj=new THREE.Matrix4(),v=new THREE.Vector3(),local=new THREE.Matrix4();
  const {min,max,sqrt,cos,sin,abs,floor}=Math;
  let w,h,cx,cy,focal,ratio,image,pixels,depth,grain,frameTime,cam;
  const fogR=205,fogG=213,fogB=191;
  const linear=new Uint8Array(4097);
  for(let i=0;i<linear.length;i++){let x=i/4096;linear[i]=255*(x<.003131?12.92*x:1.055*x**(1/2.4)-.055);}
  const srgb=x=>linear[min(4096,max(0,x*4096|0))];
  const rgb=(r,g,b)=>(0xff000000|(b<<16)|(g<<8)|r)>>>0;
  function setDrawingBufferSize(width,height,scale){
    ratio=min(scale,sqrt(465000/(width*height)));w=canvas.width=max(2,floor(width*ratio));h=canvas.height=max(2,floor(height*ratio));
    cx=w/2;cy=h/2;image=ctx.createImageData(w,h);pixels=new Uint32Array(image.data.buffer);depth=new Float32Array(w*h);
    grain=new Int8Array(w*h);const rnd=random(19);for(let i=0;i<grain.length;i++)grain[i]=(rnd()-.5)*21;
  }
  function background(){
    depth.fill(0);const horiz=cy+cam.matrixWorld.elements[9]*focal/Math.max(.35,Math.hypot(cam.matrixWorld.elements[8],cam.matrixWorld.elements[10]));
    for(let y=0;y<h;y++){
      const a=min(1,max(0,(horiz-y)/(h*.62))),k=min(1,max(0,(y-horiz)/h*4));
      const c=rgb(205-a*95-k*93,213-a*42-k*91,191+a*20-k*125);pixels.fill(c,y*w,(y+1)*w);
    }
  }
  // Reciprocal-depth span interpolation. No per-pixel object allocation or path drawing.
  function triangle(ax,ay,az,bx,by,bz,dx,dy,dz,color,kind){
    if(ay>by){let t=ax;ax=bx;bx=t;t=ay;ay=by;by=t;t=az;az=bz;bz=t;}
    if(by>dy){let t=bx;bx=dx;dx=t;t=by;by=dy;dy=t;t=bz;bz=dz;dz=t;}
    if(ay>by){let t=ax;ax=bx;bx=t;t=ay;ay=by;by=t;t=az;az=bz;bz=t;}
    const lo=max(0,Math.ceil(ay-.5)),hi=min(h,Math.ceil(dy-.5));
    if(lo>=hi||max(ax,bx,dx)<0||min(ax,bx,dx)>=w)return;
    const inv=1/(dy-ay),slope=(dx-ax)*inv,ds=(dz-az)*inv;
    const denom=bx-ax-slope*(by-ay);if(abs(denom)<.00001)return;
    const dzdx=(bz-az-ds*(by-ay))/denom;
    info.render.triangles++;
    const cut=min(hi,max(lo,Math.ceil(by-.5)));
    for(let half=0;half<2;half++){
      const first=half?cut:lo,last=half?hi:cut;if(first>=last)continue;
      const xA=half?bx:ax,yA=half?by:ay,other=half?(dx-bx)/(dy-by):(bx-ax)/(by-ay);
      for(let y=first;y<last;y++){
        const x0=ax+(y+.5-ay)*slope,x1=xA+(y+.5-yA)*other;
        const left=max(0,Math.ceil(min(x0,x1)-.5)),right=min(w,Math.ceil(max(x0,x1)-.5));
        let z=az+(y+.5-ay)*ds+dzdx*(left+.5-x0),i=y*w+left,end=y*w+right;
        if(!kind){for(;i<end;i++,z+=dzdx)if(z>depth[i]){depth[i]=z;pixels[i]=color;}}
        else{
          const rip=kind===2?sin(y*2.27+frameTime*2)*11:0;
          for(;i<end;i++,z+=dzdx)if(z>depth[i]){
            depth[i]=z;let n=grain[i];if(kind===2)n=(rip+grain[((i>>3)+y*391)%grain.length]*1.5)|0;
            pixels[i]=(color+n*65793)>>>0;
          }
        }
      }
    }
  }
  // Camera-space near clipping avoids holes when the camera is close to a hill.
  const clipped=new Float64Array(18),raw=new Float64Array(9);
  const near=.095;
  function clip(ax,ay,az,bx,by,bz,dx,dy,dz,c,kind){
    raw[0]=ax;raw[1]=ay;raw[2]=az;raw[3]=bx;raw[4]=by;raw[5]=bz;raw[6]=dx;raw[7]=dy;raw[8]=dz;
    let count=0;
    for(let i=0,j=6;i<9;j=i,i+=3){
      const p=raw[i+2],q=raw[j+2];
      if((p>=near)!==(q>=near)){
        const t=(near-q)/(p-q);
        clipped[count++]=cx+(raw[j]+t*(raw[i]-raw[j]))*focal/near;
        clipped[count++]=cy-(raw[j+1]+t*(raw[i+1]-raw[j+1]))*focal/near;clipped[count++]=1/near;
      }
      if(p>=near){clipped[count++]=cx+raw[i]*focal/p;clipped[count++]=cy-raw[i+1]*focal/p;clipped[count++]=1/p;}
    }
    for(let j=3;j+5<count;j+=3)triangle(clipped[0],clipped[1],clipped[2],clipped[j],clipped[j+1],clipped[j+2],clipped[j+3],clipped[j+4],clipped[j+5],c,kind);
  }
  const geoCache=new WeakMap();
  let vs=new Float32Array(65536*3),screen=new Float32Array(65536*3),flags=new Uint8Array(65536);
  const light=new THREE.Vector3(-.54,.79,-.33).normalize();
  function mesh(geometry,model,kind=0,skin=null,first=0,limit=Infinity){
    const attr=geometry.attributes,position=attr.position,p=position.array,idx=geometry.index?.array,colors=attr.color?.array;
    const total=min(idx?idx.length:position.count,limit);if(!total||first>=total)return;
    let meta=geoCache.get(geometry);
    if(!meta){meta={normals:attr.normal?.array};geoCache.set(geometry,meta);}
    if(position.count>flags.length){flags=new Uint8Array(position.count);vs=new Float32Array(p.length);screen=new Float32Array(p.length);}
    const normals=meta.normals;
    matrix.multiplyMatrices(view,model);const m=matrix.elements,me=model.elements,scale=1/(Math.hypot(me[0],me[1],me[2])||1);
    const lx=(me[0]*light.x+me[1]*light.y+me[2]*light.z)*scale,ly=(me[4]*light.x+me[5]*light.y+me[6]*light.z)*scale,lz=(me[8]*light.x+me[9]*light.y+me[10]*light.z)*scale;
    const start=kind===2?max(0,(first/3|0)-2):0,stop=kind===2?min(position.count,(total/3|0)+3):position.count;
    if(skin)skin.skeleton.update();
    let all=31;
    for(let i=start;i<stop;i++){
      const j=i*3;let x=p[j],y=p[j+1],z=p[j+2];
      if(skin){v.set(x,y,z);skin.applyBoneTransform(i,v);x=v.x;y=v.y;z=v.z;}
      const X=m[0]*x+m[4]*y+m[8]*z+m[12],Y=m[1]*x+m[5]*y+m[9]*z+m[13],Z=-(m[2]*x+m[6]*y+m[10]*z+m[14]);
      vs[j]=X;vs[j+1]=Y;vs[j+2]=Z;
      const fx=X*focal,fy=Y*focal,dx=cx*Z,dy=cy*Z;
      const f=(Z<near?1:0)|(fx< -dx?2:0)|(fx>dx?4:0)|(fy< -dy?8:0)|(fy>dy?16:0);
      flags[i]=f;all&=f;
      if(Z>=near){const inv=1/Z;screen[j]=cx+fx*inv;screen[j+1]=cy-fy*inv;screen[j+2]=inv;}
    }
    if(all)return;info.render.calls++;
    for(let i=first;i<total;i+=3){
      const ia=idx?idx[i]:i,ib=idx?idx[i+1]:i+1,ic=idx?idx[i+2]:i+2;
      if(flags[ia]&flags[ib]&flags[ic])continue;
      const a=ia*3,b=ib*3,d=ic*3;
      const dep=(vs[a+2]+vs[b+2]+vs[d+2])/3;if(dep>65)continue;
      const clippedNear=(flags[ia]|flags[ib]|flags[ic])&1;
      if(!clippedNear&&abs((screen[b]-screen[a])*(screen[d+1]-screen[a+1])-(screen[b+1]-screen[a+1])*(screen[d]-screen[a]))<.17)continue;
      let fog=min(1,max(0,(dep-6)/53));fog=fog*fog*(3-2*fog);
      let R,G,B;
      if(kind===2){const k=min(1,dep*.043);R=61+73*k;G=129+53*k;B=129+54*k;}
      else if(!colors){R=206;G=160;B=86;}
      else{
        const nl=normals?normals[a]*lx+normals[a+1]*ly+normals[a+2]*lz:.56;
        const lighting=kind===1?.30+.09*nl:kind===3?1.13:.65+.76*max(0,nl);
        const factor=lighting/3;
        R=srgb((colors[a]+colors[b]+colors[d])*factor*1.05);
        G=srgb((colors[a+1]+colors[b+1]+colors[d+1])*factor);
        B=srgb((colors[a+2]+colors[b+2]+colors[d+2])*factor*.91);
      }
      const color=rgb((R+(fogR-R)*fog)|0,(G+(fogG-G)*fog)|0,(B+(fogB-B)*fog)|0);
      const texture=kind===1||kind===2?kind:0;
      if(clippedNear)clip(vs[a],vs[a+1],vs[a+2],vs[b],vs[b+1],vs[b+2],vs[d],vs[d+1],vs[d+2],color,texture);
      else triangle(screen[a],screen[a+1],screen[a+2],screen[b],screen[b+1],screen[b+2],screen[d],screen[d+1],screen[d+2],color,texture);
    }
  }
  // The same seeded tree locations and rock extents as the WebGL level. Broad
  // solid crowns replace alpha-tested leaves, which are expensive on the CPU.
  function tree(type){
    const r=random(589+type*333),verts=[],col=[];
    const palette=[0x3a6847,0x416b42,0x91a740,0xbe782b,0xbdb247,0x709035];
    function triangle3(a,b,d,c){verts.push(...a,...b,...d);for(let i=0;i<3;i++)col.push(c.r,c.g,c.b);}
    function cone(x,y,z,base,top,len,n,tint,rough){
      const c=new THREE.Color(tint),bottom=[],peak=[];
      for(let i=0;i<n;i++){const a=i*2*Math.PI/n,j=1+(r()-.5)*rough;
        bottom.push([x+base*j*sin(a),y+rough*(r()-.5),z+base*j*cos(a)]);peak.push([x+top*sin(a),y+len,z+top*cos(a)]);}
      for(let i=0;i<n;i++){const j=(i+1)%n,k=c.clone().multiplyScalar(.75+.54*r());triangle3(bottom[i],bottom[j],peak[i],k);if(top)triangle3(peak[i],bottom[j],peak[j],k);}
    }
    const pine=type<2,leaf=palette[type];cone(0,-.35,0,type===4?.25:.4,.11,pine?11:8,7,type===4?0xcfc4a3:0x51392a,.09);
    if(pine)for(let i=0;i<6;i++)cone(0,2.28+i*1.56,0,3.04-i*.37,0,3.68,10,leaf,.61);
    else for(let i=0;i<8;i++){
      const a=i*2.4,k=type===4?.57:1,x=cos(a)*(2.2-i*.19)*k,z=sin(a)*(2.2-i*.19)*k,y=4.65+i*.51,w=(1.85+r()*.72)*k;
      cone(x,y,z,w,0,2.43,7,leaf,.45);cone(x,y,z,w,0,-1.22,7,leaf,.45);
    }
    const geom=new THREE.BufferGeometry();geom.setAttribute('position',new THREE.Float32BufferAttribute(verts,3));geom.setAttribute('color',new THREE.Float32BufferAttribute(col,3));geom.computeVertexNormals();return geom;
  }
  const crowns=Array.from({length:6},(_,i)=>tree(i));
  const rock=new THREE.DodecahedronGeometry(1,0),rockColors=[];
  for(let i=0;i<rock.attributes.position.count;i++)rockColors.push(.21,.20,.15);rock.setAttribute('color',new THREE.Float32BufferAttribute(rockColors,3));
  const tmpSphere=new THREE.Sphere(),shadowCenter=new THREE.Vector3();
  function shadow(x,y,z,r){
    shadowCenter.set(x,y+.07,z).applyMatrix4(view);const d=-shadowCenter.z;if(d<=.15||d>24)return;
    const u=cx+shadowCenter.x*focal/d,v=cy-shadowCenter.y*focal/d,rx=r*focal/d,ry=max(1,rx*min(.85,abs(cam.position.y-y)/d));
    for(let j=max(0,floor(v-ry));j<=min(h-1,v+ry);j++)for(let i=max(0,floor(u-rx));i<=min(w-1,u+rx);i++){
      const a=1-((i-u)/rx)**2-((j-v)/ry)**2,at=j*w+i;if(a<=0||depth[at]===0||abs(1/depth[at]-d)>r+.36)continue;
      const k=1-.49*a,c=pixels[at];pixels[at]=rgb((c&255)*k,(c>>8&255)*k,(c>>16&255)*k);
    }
  }
  function render(scene,camera){
    const g=getGame();frameTime=g.time;cam=camera;camera.updateMatrixWorld();scene.updateMatrixWorld();
    view.copy(camera.matrixWorldInverse);proj.multiplyMatrices(camera.projectionMatrix,view);frustum.setFromProjectionMatrix(proj);focal=cy*camera.projectionMatrix.elements[5];
    info.render.calls=info.render.triangles=0;background();
    const drawObject=o=>{
      if(!o.isMesh||o.isInstancedMesh||o.material.isShaderMaterial||o.material.fog===false||o.name==='ground'||o.name==='grass')return;
      if(!o.isSkinnedMesh&&!frustum.intersectsObject(o))return;
      mesh(o.geometry,o.matrixWorld,o.material.isMeshBasicMaterial?3:0,o.isSkinnedMesh?o:null);
    };
    for(const o of scene.children){
      if(!o.visible||!o.isMesh||o.isInstancedMesh)continue;
      if(o.name==='river'){
        const at=Math.floor(camera.position.z)+4200;mesh(o.geometry,o.matrixWorld,2,null,max(0,at-72)*6,(at+72)*6);
      }else if(o.name==='ground'&&frustum.intersectsObject(o))mesh(o.geometry,o.matrixWorld,1);
    }
    shadow(g.p.x,g.p.y,g.p.z,.69);
    for(const e of g.enemies)if(e.root.visible)shadow(e.pos.x,e.pos.y,e.pos.z,e.w*1.78);
    for(const obj of g.world.instances){
      const stone=obj.type>=6;
      tmpSphere.center.set(obj.x,obj.y+(stone?0:5*obj.s),obj.z);tmpSphere.radius=(stone?1.3:8)*obj.s;
      if(!frustum.intersectsSphere(tmpSphere))continue;
      if(stone&&obj.s<.12)continue;
      mesh(stone?rock:crowns[obj.type],obj.matrix);
    }
    for(const o of scene.children)if(o.visible&&o.name==='grass'&&frustum.intersectsObject(o)&&o.geometry.boundingSphere.center.distanceToSquared(g.p)<150)mesh(o.geometry,o.matrixWorld);
    for(const o of scene.children){if(!o.visible||o.isInstancedMesh||o.isLight||o.name==='ground'||o.name==='grass')continue;
      if(o.isGroup&&o!==g.player.root&&o.position.distanceToSquared(g.p)>40*40)continue;o.traverseVisible(drawObject);
    }
    ctx.putImageData(image,0,0);
  }
  return {render,setDrawingBufferSize,getPixelRatio:()=>ratio,info,shadowMap:{enabled:false},software:true};
}
