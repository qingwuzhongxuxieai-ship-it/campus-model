/* Campus Model · click once to look around. No protocol, permissions or cursor-state assumptions.
 * Pointer lock is attempted only from a user gesture. A normal relative-motion path works
 * on file:// and in embedded browsers that do not grant lock. Left-drag remains optional. */
export function bindLook(canvas, {turn, canStart=()=>true, changed=()=>{}, start=()=>{}, hotkey='KeyG'}){
  let active=false, armed=null, requested=false, hadLock=false, last=null, ignoreUntil=0, stopClick=false
  const doc=canvas.ownerDocument,win=doc.defaultView
  const locked=()=>doc.pointerLockElement===canvas
  const aborter=new AbortController()
  const listen=(el,ev,handler,capture=false)=>el.addEventListener(ev,handler,{capture,signal:aborter.signal})
  const blocked=()=>doc.hidden || !!doc.querySelector('dialog[open]') || canvas.getClientRects().length===0 || !canStart()
  function flag(){
    const state=!active?'idle':locked()?'locked':'free'
    canvas.dataset.look=state
    canvas.style.cursor=active?(locked()?'none':'crosshair'):''
    changed(state)
  }
  function end(){
    armed=null;last=null;requested=false
    const was=active;active=false;hadLock=false
    if(locked())try{doc.exitPointerLock()}catch{}
    if(was)flag()
  }
  function fallback(){requested=false;if(active)flag()}
  function begin(e){
    if(active||blocked())return
    start();active=true;hadLock=false;last=e&&Number.isFinite(e.clientX)?[e.clientX,e.clientY]:null
    flag()
    // Leave the cursor available if a support check fails. Do not retry after Escape.
    if(!canvas.requestPointerLock||doc.pointerLockElement)return
    requested=true
    try{
       const p=canvas.requestPointerLock()
       if(p&&typeof p.catch==='function')p.catch(fallback)
    }catch{fallback()}
  }
  function toggle(e){if(active)end();else begin(e)}
  listen(doc,'pointerlockchange',()=>{
    if(locked()){
      if(!active||!requested){if(!active)end();return}
      hadLock=true;requested=false;last=null;flag()
    }else if(hadLock){ignoreUntil=performance.now()+240;end()}
  })
  listen(doc,'pointerlockerror',fallback)
  listen(doc,'pointerdown',e=>{
    if(e.target!==canvas){if(active&&!locked()&&!e.target.closest?.('#free'))end();return}
    if(e.pointerType!=='mouse'){if(active)end();return}
    if(active){
      stopClick=true;end()
      e.stopImmediatePropagation();e.preventDefault();return
    }
    stopClick=false
    if(e.button===0&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey&&!blocked()){
      armed={id:e.pointerId,x:e.clientX,y:e.clientY}
    }
  },true)
  listen(doc,'pointermove',e=>{
    if(armed&&armed.id===e.pointerId&&Math.hypot(e.clientX-armed.x,e.clientY-armed.y)>4)armed=null
  },true)
  listen(doc,'pointerup',e=>{
    if(e.pointerType!=='mouse')return
    if(stopClick){stopClick=false;e.stopImmediatePropagation();armed=null;return}
    const a=armed;armed=null
    if(a&&e.button===0&&e.pointerId===a.id&&e.target===canvas&&Math.hypot(e.clientX-a.x,e.clientY-a.y)<=4&&!blocked()){
      // Other handlers still receive pointerup (an orbit, pick or gesture may need cleanup).
      begin(e)
    }
  },true)
  listen(doc,'mousemove',e=>{
    if(!active)return
    if(blocked()){end();return}
    let dx=e.movementX,dy=e.movementY
    if(!locked()){
      if(e.target!==canvas){last=null;return}
      if(last){dx=e.clientX-last[0];dy=e.clientY-last[1]}
      else if(!Number.isFinite(dx)||!Number.isFinite(dy))dx=dy=0
      last=[e.clientX,e.clientY]
    }
    if(!Number.isFinite(dx)||!Number.isFinite(dy)||(!dx&&!dy))return
    // Reject only impossible cursor-warp spikes; retain small motions, no press timer.
    if(Math.abs(dx)>Math.max(2048,win.innerWidth*1.6)||Math.abs(dy)>Math.max(2048,win.innerHeight*1.6))return
    turn(dx,dy)
  },true)
  listen(win,'keydown',e=>{
    if(e.code==='Escape'&&(active||performance.now()<ignoreUntil)){
      e.preventDefault();e.stopImmediatePropagation();end();return
    }
    if(e.code===hotkey&&!e.repeat&&!e.altKey&&!e.ctrlKey&&!e.metaKey&&
       !e.target?.isContentEditable&&!/^(INPUT|SELECT|TEXTAREA)$/.test(e.target?.tagName||'')&&!blocked()){
      e.preventDefault();e.stopImmediatePropagation();toggle()
    }
  },true)
  listen(win,'blur',end)
  listen(win,'pagehide',end)
  listen(doc,'visibilitychange',()=>{if(doc.hidden)end()})
  listen(canvas,'pointercancel',()=>{armed=null;stopClick=false})
  listen(canvas,'contextmenu',e=>{if(active)e.preventDefault()})
  canvas.dataset.look='idle'
  return {end,begin,toggle,get active(){return active},destroy(){end();aborter.abort()}}
}

// In a turntable, move the eye to the right/up, not the model to the right/up.
// Position and heading use Three.js Y-up. XZ azimuth is measured from +Z.
export function orbitBy(camera,controls,dx,dy,gain=.0034){
  const pos=camera.position, t=controls.target, x=pos.x-t.x, y=pos.y-t.y, z=pos.z-t.z
  const r=Math.max(1e-6,Math.hypot(x,y,z)),a=Math.atan2(x,z)+dx*gain
  const p=Math.max(Math.max(.004,controls.minPolarAngle),Math.min(Math.min(Math.PI-.004,controls.maxPolarAngle),Math.acos(Math.max(-1,Math.min(1,y/r)))+dy*gain))
  pos.set(t.x+r*Math.sin(p)*Math.sin(a),t.y+r*Math.cos(p),t.z+r*Math.sin(p)*Math.cos(a));controls.update()
  return [a,Math.PI/2-p]
}

// World-space heading increases to the right. Screen Y grows down, pitch grows up.
export function angles(yaw,pitch,dx,dy,gain=.0027,limit=1.48){
  return [yaw+dx*gain,Math.max(-limit,Math.min(limit,pitch-dy*gain))]
}
