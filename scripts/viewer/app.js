const T=Campus3D,$=id=>document.getElementById(id),canvas=$('stage')
const cfg=JSON.parse($('catalog').textContent)
$('catalog').remove()
const all=sel=>Array.from(document.querySelectorAll(sel))
const set=(id,txt)=>$(id).textContent=String(txt)
const clamp=T.MathUtils.clamp
const V=(...a)=>new T.Vector3(...a)
const touch=matchMedia('(pointer:coarse)').matches
function pressed(group,id){
   for(const b of all('[data-'+group+']'))b.setAttribute('aria-pressed',String(b.dataset[group]===id))
}
let messageTimer
function say(s){
   set('toast',s);$('toast').hidden=false
   clearTimeout(messageTimer);messageTimer=setTimeout(()=>$('toast').hidden=true,2400)
}
function fold(on){
   $('inspector').hidden=on;$('expand').hidden=!on
   document.body.classList.toggle('compact',on)
}
function environment(){
   // A restrained overcast horizon with a treeline for low-angle reflections.
   // It is a reflection probe only: it does not insert scenery in the campus.
   const m=document.createElement('canvas');m.width=1024;m.height=512
   const g=m.getContext('2d'),sky=g.createLinearGradient(0,0,0,512)
   for(const [at,c] of [[0,'#7c9bb4'],[.34,'#bdd2e0'],[.49,'#f5f2e8'],[.505,'#8d9184'],[.76,'#99988b'],[1,'#858779']])sky.addColorStop(at,c)
   g.fillStyle=sky;g.fillRect(0,0,m.width,m.height)
   let seed=335
   function rand(){seed=(seed*16807)%2147483647;return seed/2147483647}
   for(let i=0;i<105;i++){
     const x=rand()*1024,y=224+rand()*26
     g.fillStyle='rgba(56,76,72,'+(.3+rand()*.35)+')';g.fillRect(x,y,8+rand()*22,260-y)
   }
   for(let i=0;i<380;i++){
     g.fillStyle='rgba(41,69,53,'+(.32+rand()*.37)+')';g.beginPath()
     g.arc(rand()*1024,232+rand()*19,2+rand()*12,0,2*Math.PI);g.fill()
   }
   const tex=new T.CanvasTexture(m);tex.mapping=T.EquirectangularReflectionMapping;tex.colorSpace=T.SRGBColorSpace
   return tex
}
async function open(){
  const catalog=new Map(cfg.items.map(r=>[r.id,r]))
  if(!catalog.size)throw Error('台账未包含建筑')
  const source=$('binary')
  const raw=atob(source.textContent)
  source.remove()
  const packed=new Uint8Array(raw.length)
  for(let i=0;i<raw.length;i++)packed[i]=raw.charCodeAt(i)
  const bytes=await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  if(bytes.byteLength!==cfg.size)throw Error('模型长度异常')
  const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true,powerPreference:'high-performance'})
  renderer.setClearColor(0xdde5df,0)
  renderer.setPixelRatio(Math.min(devicePixelRatio||1,touch?1.4:1.8))
  renderer.outputColorSpace=T.SRGBColorSpace
  renderer.toneMapping=T.AgXToneMapping
  renderer.toneMappingExposure=1.08
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap
  renderer.shadowMap.autoUpdate=false
  const world=new T.Scene(),camera=new T.PerspectiveCamera(50,1,.08,7500)
  const ctl=new T.OrbitControls(camera,canvas)
  ctl.enableDamping=false;ctl.rotateSpeed=-.74;ctl.minDistance=1.7;ctl.maxPolarAngle=Math.PI*.495;ctl.minPolarAngle=.016
  ctl.zoomToCursor=true;ctl.screenSpacePanning=true
  const sky=environment();world.environment=sky;world.environmentIntensity=1.05
  const hemi=new T.HemisphereLight(0xe4f0ff,0xe7ddcd,1.46)
  const sun=new T.DirectionalLight(0xfff2da,2.72)
  world.add(hemi,sun,sun.target)
  sun.castShadow=true;const sz=Math.min(touch?1536:3072,renderer.capabilities.maxTextureSize)
  sun.shadow.mapSize.set(sz,sz);sun.shadow.bias=-.00017;sun.shadow.normalBias=.016;sun.shadow.radius=1.35
  const base=new T.Mesh(new T.PlaneGeometry(25000,25000),new T.MeshStandardMaterial({color:0xc3c9c3,roughness:.94}))
  base.rotation.x=-Math.PI/2;base.receiveShadow=true;world.add(base)
  set('loadDetail','建立材质与楼栋索引…')
  const model=(await new T.GLTFLoader().parseAsync(bytes,'')).scene
  world.add(model);model.updateMatrixWorld(true)
  const bodies=new Map(),groups=new Map(),site=[],materials=new Set()
  const wear={value:1}
  // Ambient occlusion is the standard GLB fallback. G/B also carry localized oxide/polish.
  const ext=Math.min(8,renderer.capabilities.getMaxAnisotropy())
  model.traverse(o=>{
     if(o.userData.id&&catalog.has(o.userData.id))bodies.set(o.userData.id,o)
     if(!o.isMesh)return
     o.geometry.computeBoundingBox();o.receiveShadow=true;o.castShadow=true

     let v=o,key=null,tag=''
     while(v&&v!==model){
       if(v.userData.part)tag=v.userData.part
       key ||= v.userData.building||v.userData.id
       v=v.parent
     }
     if(key){
       if(!groups.has(key))groups.set(key,[])
       groups.get(key).push({mesh:o,tag,key})
     }else{site.push(o);o.castShadow=false}
     const mat=o.material
     if(materials.has(mat))return
     materials.add(mat)
     for(const t of [mat.map,mat.roughnessMap,mat.normalMap,mat.aoMap])if(t)t.anisotropy=ext
     if(mat.aoMap){
        mat.aoMapIntensity=.32
        mat.onBeforeCompile=sh=>{
           sh.uniforms.cmWear=wear
           sh.fragmentShader='uniform float cmWear;\n'+sh.fragmentShader.replace('#include <map_fragment>','#include <map_fragment>\n#ifdef USE_AOMAP\nvec3 cmMask=texture2D(aoMap,vAoMapUv).rgb;\ndiffuseColor.rgb*=mix(vec3(1.),vec3(max(.18,cmMask.r))*mix(vec3(1.),vec3(.79,.61,.44),cmMask.g)*mix(vec3(1.),vec3(1.26,1.23,1.18),cmMask.b),cmWear);\n#endif')
             .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\n#ifdef USE_AOMAP\nroughnessFactor=clamp(roughnessFactor+cmWear*((1.-cmMask.r)*.125-cmMask.b*.125),.04,1.);\n#endif')
        }
        mat.customProgramCacheKey=()=> 'cm-wear-v3'
     }
     if(mat.userData?.surface==='glass')mat.envMapIntensity=.84
  })
  if(bodies.size!==catalog.size||groups.size!==catalog.size)throw Error('模型和建筑表编号不一致')
  const [x0,y0,x1,y1]=cfg.bounds,span=Math.max(30,x1-x0,y1-y0,...cfg.items.map(d=>d.h+Math.abs(d.z)))
  camera.far=Math.max(6000,span*15);ctl.maxDistance=span*6
  const floor=Math.min(0,...cfg.items.map(d=>d.z))
  const bounds=new T.Box3().setFromObject(model)
  const buildingBox={}
  for(const [k,rows] of groups){
    const box=new T.Box3()
    for(const {mesh} of rows)box.union(mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld))
    buildingBox[k]=box
  }
  const map=$('map'),g=map.getContext('2d'),mw=map.width,mh=map.height
  const factor=Math.min((mw-28)/(x1-x0||1),(mh-24)/(y1-y0||1))
  function mapPoint(x,y){return [mw/2+(x-(x1+x0)/2)*factor,mh/2-(y-(y1+y0)/2)*factor]}
  const lat=cfg.items.map(b=>({...b,co:Math.cos(b.angle*Math.PI/180),si:Math.sin(b.angle*Math.PI/180)}))
  const pickDefault=cfg.items.filter(b=>b.kind==='教学楼'&&b.parts['窗玻璃']).sort((a,b)=>b.w*b.h-a.w*a.h)[0]
       ||cfg.items.find(b=>b.parts['窗玻璃'])||cfg.items[0]
  let current=pickDefault.id,mode='orbit',shot='whole',yaw=0,pitch=0,face='',sensitivity=1,raf=0,dirty=true
  let lastTick=0,pointer=null,stick=[0,0],footY=0,zoomRadius=1
  const keys=new Set(),stairs=new Set(['楼层平台','折返平台','楼梯踏步','楼梯立柱','楼梯扶手'])
  const eyeMode=()=>mode==='walk'
  function projectMap(){
    g.clearRect(0,0,mw,mh)
    if(cfg.outline?.length){
        g.fillStyle='#d4e3d7';g.beginPath();cfg.outline.forEach(([x,y],i)=>i?g.lineTo(...mapPoint(x,y)):g.moveTo(...mapPoint(x,y)));g.closePath();g.fill()
    }
    g.strokeStyle='#f9faf4';g.lineCap='round'
    for(const [x,y,a,b,v] of cfg.paths||[]){
       g.lineWidth=Math.max(1,v*factor);g.beginPath();g.moveTo(...mapPoint(x,y));g.lineTo(...mapPoint(a,b));g.stroke()
    }
    for(const b of lat){
       const [x,y]=mapPoint(b.x,b.y)
       g.save();g.translate(x,y);g.rotate(-b.angle*Math.PI/180)
       g.fillStyle=b.id===current?'#b45618':Object.keys(b.parts).length?'#39796d':'#8ba8a0'
       g.fillRect(-b.w*factor/2,-b.d*factor/2,b.w*factor,b.d*factor)
       g.restore()
    }
    if(eyeMode()){
       let [x,y]=mapPoint(camera.position.x,-camera.position.z);g.save();g.translate(x,y);g.rotate(yaw)
       g.fillStyle='#0a4258';g.strokeStyle='#fafffa';g.lineWidth=2;g.beginPath()
       g.moveTo(0,-14);g.lineTo(8,8);g.lineTo(0,4);g.lineTo(-8,8);g.closePath();g.fill();g.stroke();g.restore()
    }
  }
  const rel=(b,x,z)=>{let u=x-b.x,v=-z-b.y;return [b.co*u+b.si*v,-b.si*u+b.co*v]}
  function valid(x,z){
      if(x<x0-span*.12||x>x1+span*.12||-z<y0-span*.12||-z>y1+span*.12)return false
      return !lat.some(b=>{let [u,v]=rel(b,x,z);return Math.abs(u)<b.w*.5+.4&&Math.abs(v)<b.d*.5+.4})
  }
  function spot(b){
    const spots=['南','北','东','西'].sort((a,z)=>Number(b.doors.includes(z))-Number(b.doors.includes(a)))
    for(const f of spots){
      const [ex,ez]={南:[0,1],北:[0,-1],东:[1,0],西:[-1,0]}[f]
      const angle=b.angle*Math.PI/180,co=Math.cos(angle),si=Math.sin(angle)
      const X=ex*co+ez*si,Z=-ex*si+ez*co
      for(const room of [10,6,4.3,15,3.3,1.6]){
        const dist=(ex?b.w:b.d)*.5+room
        const x=b.x+X*dist,z=-b.y+Z*dist
        if(valid(x,z))return [x,z]
      }
    }
    for(let i=1;i<1200;i++){
        const r=Math.sqrt(i)*span/29,x=b.x+r*Math.cos(i*2.4),z=-b.y+r*Math.sin(i*2.4)
        if(valid(x,z))return [x,z]
    }
    return [x0-1,-y0+1]
  }
  function orient(){
    camera.rotation.set(pitch,-yaw,0,'YXZ')
    canvas.dataset.heading=String(yaw);canvas.dataset.pitch=String(pitch)
  }
  function barrier(dx,dz){
    const p=camera.position,n=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.22))
    for(let i=0;i<n;i++){
       if(valid(p.x+dx/n,p.z))p.x+=dx/n
       if(valid(p.x,p.z+dz/n))p.z+=dz/n
    }
  }
  function showShadow(target,radius){
    const dist=radius*2+80
    sun.target.position.copy(target);sun.position.copy(target).addScaledVector(V(-.62,.681,.424).normalize(),dist)
    Object.assign(sun.shadow.camera,{left:-radius,right:radius,top:radius,bottom:-radius,near:.2,far:dist*2.6})
    sun.shadow.normalBias=radius>150?.145:radius>35?.025:.009
    sun.shadow.camera.updateProjectionMatrix()
    renderer.shadowMap.needsUpdate=true
  }
  function tick(now){
    raf=0
    const elapsed=Math.min(.065,Math.max(0,(now-lastTick)/1000));lastTick=now
    if(eyeMode()&&!$('manual').open){
       const down=(a,b)=>Number(keys.has(a)||keys.has(b))
       const f=down('KeyW','ArrowUp')-down('KeyS','ArrowDown')-stick[1]
       const s=down('KeyD','ArrowRight')-down('KeyA','ArrowLeft')+stick[0]
       if(f||s){
           const k=elapsed*(down('ShiftLeft','ShiftRight')?10.5:3.85)/Math.max(1,Math.hypot(f,s))
           barrier(k*(f*Math.sin(yaw)+s*Math.cos(yaw)),k*(-f*Math.cos(yaw)+s*Math.sin(yaw)))
           if(camera.position.distanceTo(sun.target.position)>35)showShadow(camera.position,64)
           dirty=true;raf=requestAnimationFrame(tick)
       }
    }
    if(!dirty)return
    dirty=false
    if(!eyeMode()){
       const dir=camera.getWorldDirection(V())
       canvas.dataset.heading=String(Math.atan2(-dir.x,-dir.z));canvas.dataset.pitch=String(-Math.asin(dir.y))
    }
    canvas.dataset.x=String(camera.position.x);canvas.dataset.z=String(camera.position.z)
    if(!$('inspector').hidden)projectMap()
    renderer.render(world,camera)
  }
  function paint(){
    dirty=true
    if(!raf)raf=requestAnimationFrame(tick)
  }
  ctl.addEventListener('change',paint)
  function state(st){
    const on=st!=='idle'
    $('free').setAttribute('aria-pressed',String(on))
    $('reticle').hidden=!on
    set('freeLabel',on?'释放鼠标':'自由视角')
    set('status',on?(eyeMode()?'WASD 移动 · 鼠标转头 · Esc 释放':'自由环看 · 再点一下或按 Esc 释放'):
        touch?(eyeMode()?'左侧摇杆移动 · 单指转头':'单指环看 · 双指缩放'):
        eyeMode()?'单击后松手转头 · WASD 移动 · Shift 加速':'单击后松手环看 · 滚轮缩放 · Esc 退出')
  }
  function rotate(dx,dy){
      if(eyeMode()){[yaw,pitch]=angles(yaw,pitch,dx,dy,.00275*sensitivity,1.49);orient()}
      else orbitBy(camera,ctl,dx,dy,.0031*sensitivity)
      paint()
  }
  const look=bindLook(canvas,{turn:rotate,changed:state,start:()=>{pointer=null}})
  function resetInput(){keys.clear();stick=[0,0];pointer=null;$('stick').firstElementChild.style.transform=''}
  function viewport(){
     const w=innerWidth,h=innerHeight
     const panel=!$('inspector').hidden&&innerWidth>=760
     const x0=panel?$('inspector').getBoundingClientRect().right+22:22
     const x1=w-22
     const y0=$('modes').getBoundingClientRect().bottom+25
     const y1=Math.max(y0+60,$('tour').getBoundingClientRect().top-25)
     const cx=(x0+x1)*.5,cy=(y0+y1)*.5
     if(eyeMode())camera.clearViewOffset()
     else camera.setViewOffset(w,h,w*.5-cx,h*.5-cy,w,h)
     $('reticle').style.left=(eyeMode()?w/2:cx)+'px'
     $('reticle').style.top=(eyeMode()?h/2:cy)+'px'
     camera.updateProjectionMatrix()
     return {w,h,x0,x1,y0,y1,cx,cy,safeW:Math.max(60,x1-x0),safeH:Math.max(60,y1-y0)}
  }
  function distanceForFit(box,ray,target,frame,scale){
     // Analytically satisfy all eight perspective projection inequalities; leave room
     // for the inspector, navigator and touch controls rather than occluding the model.
     const right=V().crossVectors(V(0,1,0),ray).normalize()
     const up=V().crossVectors(ray,right).normalize()
     const v=Math.tan(camera.fov*Math.PI/360),ex=v*frame.safeW/frame.h,ey=v*frame.safeH/frame.h
     let fit=1
     for(let i=0;i<8;i++){
       const a=V(i&1?box.max.x:box.min.x,i&2?box.max.y:box.min.y,i&4?box.max.z:box.min.z).sub(target)
       fit=Math.max(fit,a.dot(ray)+scale*Math.max(Math.abs(a.dot(right))/ex,Math.abs(a.dot(up))/ey))
     }
     return fit
  }
  function setPose(b,pos){
    const frameRect=viewport()
    resetInput()
    if(eyeMode()){
       const [x,z]=pos||spot(b)
       footY=b.z+1.68
       camera.position.set(x,footY,z)
       yaw=Math.atan2(b.x-x,b.y+z);pitch=.046
       orient();showShadow(camera.position,64)
       return
    }
    let normal=V(-.55,.37,1)
    let target=V(b.x,b.z+b.h*.51,-b.y)
    const direction=face||b.doors.charAt(0)
    const dir={南:V(0,0,1),北:V(0,0,-1),西:V(-1,0,0),东:V(1,0,0)}[direction]||V(0,0,1)
    const frontSide=!!dir.z
    dir.applyAxisAngle(V(0,1,0),b.angle*Math.PI/180)
    const tangent=V(dir.z,0,-dir.x)
    const extent=frontSide?b.w:b.d,thick=frontSide?b.d:b.w
    let spanX=Math.hypot(b.w,b.d)+3,spanY=b.h+thick*.42+5,margin=thick*.32
    let radius=Math.max(b.w,b.d,b.h)*.8+12
    normal=dir.clone().addScaledVector(tangent,-.45).add(V(0,.395,0))
    if(mode==='campus'){
       bounds.getCenter(target);normal=V(-1.4,1.7,.69)
       const size=bounds.getSize(V())
       spanX=size.z+size.x*.51;spanY=size.x*.77+size.z*.34+size.y+5;radius=span*.82
       margin=span*.16
    }else if(shot==='side'){
       normal=tangent.clone().multiplyScalar(-1).addScaledVector(dir,.22).add(V(0,.21,0))
       target.addScaledVector(tangent,-extent/2)
       spanX=thick+6;spanY=b.h+5;radius=Math.max(thick,b.h)*.95+5; margin=1
    }else if(shot==='entrance'||shot==='wall'){
       const wall=shot==='wall'
       target.addScaledVector(dir,thick*.5+(wall?.05:1.15))
       if(wall)target.addScaledVector(tangent,-extent*.205)
       target.y=b.z+(wall?b.h*.56:Math.min(2.65,b.h*.4))
       normal=dir.clone().addScaledVector(tangent,wall?-.43:-.22).add(V(0,wall?.17:.075,0))
       spanX=wall?Math.min(17,extent):b.parts['弧面玻璃']&&frontSide?19:13
       spanY=wall?Math.min(11,b.h+1):6.8;radius=32; margin=1
    }else if(shot==='roof'){
       target.y=b.z+b.h;normal=dir.clone().multiplyScalar(.74).addScaledVector(tangent,.22).add(V(0,1.65,0))
       spanX=extent+thick*.28+3;spanY=thick+extent*.28+4; margin=thick*.25
    }else if(shot==='stairs'){
       const box=new T.Box3()
       for(const item of groups.get(b.id))if(stairs.has(item.tag))box.union(item.mesh.geometry.boundingBox.clone().applyMatrix4(item.mesh.matrixWorld))
       if(!box.isEmpty())box.getCenter(target)
       const s=box.getSize(V());spanX=8;spanY=s.y+4;normal=V(1,.34,.69);radius=b.h+6;margin=1
    }
    const frame=Math.max(spanX*frameRect.h/frameRect.safeW,spanY*frameRect.h/frameRect.safeH)
    normal.normalize()
    zoomRadius=frame*.502/Math.tan(camera.fov*Math.PI/360)+margin
    if(mode==='campus'||shot==='whole'||shot==='roof'){
       const box=mode==='campus'?bounds:buildingBox[b.id]
       box.getCenter(target)
       zoomRadius=distanceForFit(box,normal,target,frameRect,mode==='campus'?1.025:1.04)
    }else if(shot==='stairs'){
       zoomRadius=frame*.49/Math.tan(camera.fov*Math.PI/360)
    }else if(shot==='side'){
       zoomRadius=frame*.456/Math.tan(camera.fov*Math.PI/360)+1
    }else if(shot==='wall'){
       zoomRadius=frame*.391/Math.tan(camera.fov*Math.PI/360)+1
    }
    ctl.target.copy(target);camera.position.copy(target).addScaledVector(normal,zoomRadius)
    ctl.update();showShadow(target,radius)
  }
  function update(nextMode=mode,nextShot=shot,pos=null){
    look.end();mode=nextMode;shot=nextShot
    if(eyeMode()&&innerWidth<1180)fold(true)
    const b=catalog.get(current)
    if(shot==='stairs'&&!b.parts['楼梯踏步'])shot='whole'
    document.body.classList.toggle('walking',eyeMode())
    $('views').hidden=mode!=='orbit';$('stick').hidden=!(touch&&eyeMode())
    $('building').value=b.id
    pressed('mode',mode);pressed('shot',shot)
    for(const btn of all('[data-shot]')){
       btn.disabled=(btn.dataset.shot==='stairs'&&!b.parts['楼梯踏步'])||
          (btn.dataset.shot==='entrance'&&!b.parts['门扇'])||
          (btn.dataset.shot==='wall'&&!b.parts['窗玻璃'])||
          (btn.dataset.shot==='roof'&&!b.parts['平屋面'])
    }
    const only=mode==='orbit'&&shot==='stairs'
    for(const o of site)o.visible=mode!=='orbit'
    // Material visibility affects every instance that shares a material. Use layers
    // for per-node isolation instead, so hiding the shell never hides its stairs.
    for(const [key,rows] of groups){
        for(const {mesh,tag} of rows){
            const visible=mode!=='orbit'||(current===key&&(!only||stairs.has(tag)))
            mesh.layers.set(visible?0:1)
        }
    }
    base.visible=!only;base.position.y=mode==='orbit'?b.z-.04:floor-1
    world.fog=eyeMode()?new T.FogExp2(0xd1deda,.00145):new T.FogExp2(0xd6deda,mode==='campus'?.00014:.00057)
    ctl.enabled=!eyeMode()
    camera.fov=eyeMode()?67:mode==='campus'?31:shot==='whole'?24:35
    camera.near=eyeMode()?.065:mode==='campus'?Math.max(.25,span*.001):.09
    camera.updateProjectionMatrix()
    state('idle');setPose(b,pos)
    set('modeTag',mode==='walk'?'步行位置':mode==='campus'?'校园总图':'建筑位置')
    set('mapHint',eyeMode()?'点空地移动，点楼号切换至门外':'点平面图切换建筑')
    set('name',mode==='campus'?cfg.items.length+' 组建筑':b.name)
    set('metrics',mode==='campus'?cfg.roads+' 段道路 · '+cfg.materials+' 种节点材质\n'+cfg.overlays+' 处独立旧化表面':
       b.id+'  ·  '+(b.kind==='体量'?'基础体量':b.kind)+'  ·  '+(b.levels==='待核'?'层数待核':b.levels+' 层')+'\n'+
       [b.w,b.d,b.h].map(n=>+n.toFixed(2)).join(' × ')+' m')
    canvas.dataset.mode=mode;canvas.dataset.shot=shot;canvas.dataset.building=b.id
    projectMap();paint()
  }
  for(const b of cfg.items){
    const o=document.createElement('option');o.value=b.id;o.textContent=b.id+'　'+b.name;$('building').appendChild(o)
  }
  function select(v){
      current=v;face=''
      update(eyeMode()?'walk':'orbit','whole')
      if(innerWidth<760)fold(true)
  }
  $('building').onchange=e=>select(e.target.value)
  map.addEventListener('click',e=>{
     const rect=map.getBoundingClientRect()
     const x=((e.clientX-rect.left)*mw/rect.width-mw/2)/factor+(x1+x0)/2
     const y=-((e.clientY-rect.top)*mh/rect.height-mh/2)/factor+(y1+y0)/2
     if(eyeMode()&&valid(x,-y)){update('walk','whole',[x,-y]);if(innerWidth<760)fold(true);return}
     const distance=b=>{const [u,v]=rel(b,x,-y);return Math.hypot(Math.max(0,Math.abs(u)-b.w*.5),Math.max(0,Math.abs(v)-b.d*.5))}
     const picked=lat.reduce((a,b)=>distance(a)<distance(b)?a:b)
     select(picked.id)
  })
  for(const b of all('[data-mode]'))b.onclick=()=>{face='';update(b.dataset.mode,'whole')}
  for(const b of all('[data-shot]'))b.onclick=()=>{
      const doors=catalog.get(current).doors
      if(b.dataset.shot==='entrance'&&shot==='entrance'&&doors.length>1){
         face=doors[(doors.indexOf(face||doors[0])+1)%doors.length];say('局部'+face+'入口')
      }else face=''
      update('orbit',b.dataset.shot)
      if(shot==='entrance'&&doors.length>1)say('局部'+(face||doors[0])+'入口 · 再点“入口”换方向')
  }
  function zoom(f){
    if(eyeMode()){camera.fov=clamp(camera.fov/f,29,90);camera.updateProjectionMatrix()}
    else{
       const rel=camera.position.clone().sub(ctl.target)
       camera.position.copy(ctl.target).add(rel.setLength(clamp(rel.length()/f,ctl.minDistance,ctl.maxDistance)));ctl.update()
    }
    paint()
  }
  canvas.addEventListener('wheel',e=>{if(eyeMode()){e.preventDefault();zoom(Math.exp(-e.deltaY*.001))}},{passive:false})
  canvas.addEventListener('pointerdown',e=>{
    if(eyeMode()&&e.button===0&&!look.active){pointer=[e.pointerId,e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId)}
  })
  canvas.addEventListener('pointermove',e=>{
    if(!pointer||e.pointerId!==pointer[0]||!eyeMode()||look.active)return
    const k=e.pointerType==='touch'?1.55:1
    rotate((e.clientX-pointer[1])*k,(e.clientY-pointer[2])*k)
    pointer=[e.pointerId,e.clientX,e.clientY]
  })
  for(const event of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(event,()=>pointer=null)
  $('patina').onchange=()=>{
      wear.value=$('patina').checked?1:0
      for(const m of materials)if(m.aoMap)m.aoMapIntensity=.32*wear.value
      paint()
  }
  $('speed').oninput=e=>{sensitivity=Number(e.target.value);ctl.rotateSpeed=-.74*sensitivity;set('speedVal',+sensitivity.toFixed(2)+'×')}
  function panel(on){
     fold(on);projectMap()
     if(innerWidth>760&&!eyeMode())setPose(catalog.get(current))
     paint()
  }
  $('expand').onclick=()=>panel(false);$('fold').onclick=()=>panel(true)
  $('free').onclick=e=>{if(touch)say('在画面上单指划转');else look.toggle(e)}
  $('plus').onclick=()=>zoom(1.24);$('minus').onclick=()=>zoom(1/1.24)
  $('home').onclick=()=>{face='';update(mode,mode==='orbit'?shot:'whole')}
  $('help').onclick=()=>{look.end();resetInput();$('manual').showModal()}
  $('full').onclick=async()=>{try{document.fullscreenElement?await document.exitFullscreen():await document.documentElement.requestFullscreen()}catch{say('当前窗口未启用全屏')}}
  const joystick=$('stick')
  function steer(e){
     const r=joystick.getBoundingClientRect(),x=e.clientX-r.left-r.width*.5,y=e.clientY-r.top-r.height*.5
     const d=Math.max(29,Math.hypot(x,y));stick=[x/d,y/d]
     joystick.firstElementChild.style.transform='translate('+stick[0]*27+'px,'+stick[1]*27+'px)'
     paint()
  }
  joystick.onpointerdown=e=>{joystick.setPointerCapture(e.pointerId);steer(e)}
  joystick.onpointermove=e=>{if(joystick.hasPointerCapture(e.pointerId))steer(e)}
  joystick.onpointerup=joystick.onpointercancel=joystick.onlostpointercapture=resetInput
  addEventListener('keydown',e=>{
    if($('manual').open||e.altKey||e.ctrlKey||e.metaKey||/SELECT|INPUT|TEXTAREA/.test(e.target.tagName))return
    if(eyeMode()&&['KeyW','KeyS','KeyD','KeyA','ArrowUp','ArrowLeft','ArrowDown','ArrowRight','ShiftLeft','ShiftRight'].includes(e.code)){
       e.preventDefault();keys.add(e.code);paint()
    }
    if(e.repeat)return
    const cmd={KeyH:()=> $('help').click(),KeyR:()=> $('home').click(),Digit1:()=>update('campus','whole'),Digit2:()=>update('orbit','whole'),Digit3:()=>update('walk','whole'),KeyM:()=>panel(!$('inspector').hidden),Equal:()=>zoom(1.2),Minus:()=>zoom(1/1.2)}
    if(cmd[e.code]){e.preventDefault();cmd[e.code]()}
  })
  addEventListener('keyup',e=>keys.delete(e.code));addEventListener('blur',resetInput)
  document.addEventListener('visibilitychange',()=>{if(document.hidden)resetInput()})
  function resize(){
    camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix()
    renderer.setSize(innerWidth,innerHeight,false)
    if(innerWidth<1000||innerHeight<640)fold(true)
    if(canvas.dataset.ready==='yes'){if(!eyeMode())setPose(catalog.get(current));else viewport()}
    paint()
  }
  addEventListener('resize',resize)
  set('wearTxt',cfg.age.toFixed(2)+'×')
  set('about',(cfg.profile==='local'?'本机 V5 原纹理':'轻量通用纹理')+' · '+cfg.items.length+' 组主体。实时 PBR 视图的反光和粗糙度是近似效果，材质与磨损以 Blender 母版为准。')
  set('profile',cfg.profile==='local'?'V5 · PBR':'PBR')
  fold(innerWidth<1100||innerHeight<675)
  resize()
  update()
  // Only request frames while the camera, light or material is changing.
  canvas.dataset.ready='yes';$('loader').hidden=true;paint()
}
open().catch(e=>{
  console.error(e);set('loadTitle','三维视图载入失败')
  set('loadDetail','请用启用了 WebGL 2 的 Edge 或 Chrome 打开。'+String(e.message||e).slice(0,155))
  $('bar').hidden=true
})
