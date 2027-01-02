/* Metric scene, orthographic plan and orbit, clipped first-person perspective. */
window.createScene = (select, place, enter) => {
  const {$,labels,hit,where}=window.spatial;
  const canvas=$('world'), ctx=canvas.getContext('2d'), mode=$('mode');
  const clamp=(n,lo,hi)=>Math.max(lo,Math.min(n,hi));
  let room, floor=[], building=[], yaw, pitch, zoom, eye, pins=[], regions=[], drag, fromScreen;
  let editor,metres,grips=[],worker,frame=0,pendingRay,refine,painting=false;
  const studio=$('studio'),expand=$('expand'),model=window.roomModel;
  const names=window.mapNames(draw), pan=$('pan-view'), pointers=new Map();
  let shiftX=0,shiftY=0,pinch,rayLabels,targets=[];
  const immersive=()=>studio.classList.contains('immersive');
  const perspective=()=>['walk','ray'].includes(mode.value);
  const native=navigator.userAgent.includes('StoreOrganizerMobile/1');
  function fullscreen(value){
    studio.classList.toggle('immersive',value);
    expand.textContent=value?'✕ '+tr('Esci'):tr('Schermo intero')+' ⛶';
    expand.href='storeorganizer://'+(value?'collapse':'expand');
    if(!value&&document.fullscreenElement===studio)document.exitFullscreen().catch(()=>{});
    canvas.focus({preventScroll:true});draw();
  }
  window.exitMapper=()=>fullscreen(false);
  expand.onclick=e=>{
    const value=!studio.classList.contains('immersive');
    if(!native){
      e.preventDefault();
      if(value)studio.requestFullscreen?.().catch(()=>{});
      fullscreen(value);
    }else setTimeout(()=>fullscreen(value),0);
  };
  document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement)fullscreen(false);});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&immersive()&&!studio.querySelector('dialog[open]'))expand.click();});
  function sendRay(){
    if(!pendingRay||painting)return;
    if(!worker){
      worker=new Worker(studio.dataset.ray);
      worker.onmessage=({data})=>{
        painting=false;
        if(data.frame===frame){
          const c=document.createElement('canvas');c.width=data.w;c.height=data.h;
          c.getContext('2d').putImageData(new ImageData(data.rgba,data.w,data.h),0,0);
          ctx.drawImage(c,0,0,canvas.clientWidth,canvas.clientHeight);
          canvas.dataset.render=String(data.w);rayLabels?.();
        }
        sendRay();
      };
      worker.onerror=()=>{worker.terminate();worker=null;painting=false;mode.value='walk';reset();window.spatial.status(tr('Riprova.'));};
    }
    painting=true;worker.postMessage(pendingRay);pendingRay=null;
  }
  function trace(W,H){
    const enqueue=max=>{
      const scale=Math.min(1.5,max/Math.max(W,H));
      pendingRay={frame,room,eye:[...eye],yaw,pitch,zoom,w:Math.max(1,Math.round(W*scale)),h:Math.max(1,Math.round(H*scale))};
      sendRay();
    };
    enqueue(220);refine=setTimeout(()=>enqueue(1100),240);
  }
  let stock, heat=false, visible=[];
  const units=uid=>stock?.get(uid)??0;
  const heatButton=$('heat');
  heatButton.onclick=()=>{
    heat=!heat;heatButton.setAttribute('aria-pressed',String(heat));draw();
  };
  window.spatial.api('locations').then(({locations})=>{
    stock=new Map(locations.map(p=>[p.uid,p.units]));
    heatButton.disabled=false;draw();
  }).catch(window.spatial.error);
  window.startModelViewer($('xr'),()=>visible);
  function reset(){
    shiftX=shiftY=0;
    for(const b of studio.querySelectorAll('[data-walk]'))b.hidden=!perspective();
    pan.setAttribute('aria-pressed','false');
    yaw=['walk','ray'].includes(mode.value)?0:.64;
    pitch=mode.value==='ray'?-.12:mode.value==='building'?.32:.53;zoom=1;
    eye=room?[room.width/2,Math.min(room.height*.7,1.55),room.depth*.92]:[0,0,0];
    draw();
  }
  function draw(){
    const W=canvas.clientWidth,H=canvas.clientHeight, ratio=Math.min(2,window.devicePixelRatio || 1);
    frame++;clearTimeout(refine);pendingRay=null;grips=[];
    if(mode.value!=='ray'||!room||canvas.width!==Math.floor(W*ratio)||canvas.height!==Math.floor(H*ratio)){
      canvas.width=W*ratio;canvas.height=H*ratio;
    }
    delete canvas.dataset.render;
    ctx.setTransform(ratio,0,0,ratio,0,0);
    if($('tools'))$('tools').hidden=!room||mode.value!=='plan'||!editor;
    pins=[];regions=[];targets=[];rayLabels=null;fromScreen=null;
    const stack=mode.value==='building', multi=mode.value==='floor'||stack, plan=mode.value==='floor'||mode.value==='plan', walk=mode.value==='walk';
    $('caption').textContent=room?[room.building,room.floor, stack?tr('Edificio 3D'):multi?tr('Intero piano'):room.name].join(' / '):tr('Nessuna stanza');
    $('scale').textContent=room?[room.width,room.depth,room.height].join(' × ')+' m':'';
    const rooms=visible=room?(stack?building:multi?floor:[room]):[];
    names.update(rooms);
    $('xr').disabled=!room;
    $('metrics').replaceChildren();$('legend').hidden=!heat||!room;
    if(!room)return;
    const counts=rooms.flatMap(r=>r.anchors.map(p=>units(p.uid)));
    const peak=Math.max(0,...counts);
    function metric(name,value){
      const cell=document.createElement('span');
      cell.append(name+' ',window.spatial.make('strong',value));$('metrics').append(cell);
    }
    const format=n=>Number(n.toFixed(2)).toLocaleString(document.documentElement.lang);
    const volume=o=>o.width*o.depth*o.height;
    const total=(a,f)=>a.reduce((n,r)=>n+f(r),0);
    metric(tr('Superficie'),format(total(rooms,r=>r.width*r.depth))+' m²');
    metric(tr('Volume lordo'),format(total(rooms,volume))+' m³');
    metric(tr('Scaffali'),format(total(rooms,r=>total(r.shelves,volume)))+' m³');
    if(stock)metric(tr('Unità mappate'),format(total(counts,x=>x)));
    if(heat)$('legend').textContent=tr('Grigio per zero. Dal verde al rosso fino al massimo visibile.')+' '+peak+' '+tr('pz');
    const ray=mode.value==='ray';
    const bottom=Math.min(...rooms.map(r=>r.elevation));
    const height=Math.max(...rooms.map(r=>r.elevation+r.height))-bottom;
    let offset=0, level=0;
    const x0=Math.min(...rooms.map(r=>r.x)),z0=Math.min(...rooms.map(r=>r.z));
    const w=Math.max(...rooms.map(r=>r.x+r.width))-x0,d=Math.max(...rooms.map(r=>r.z+r.depth))-z0;
    const sn=Math.sin(yaw),cs=Math.cos(yaw),sp=Math.sin(pitch),cp=Math.cos(pitch);
    const wide=plan?w:Math.abs(cs)*w+Math.abs(sn)*d;
    const tall=plan?d:(Math.abs(sn)*w+Math.abs(cs)*d)*sp+height*cp;
    const scale=.8*zoom*Math.min(W/wide,(H-36)/tall);
    metres=1/scale;const faces=[],tags=[];
    function space([x,y,z]){
      if(ray){
        x-=eye[0];y-=eye[1];z-=eye[2];
        const away=x*sn-z*cs;
        return [x*cs+z*sn,away*sp-y*cp,away*cp+y*sp];
      }
      if(walk){
        x-=eye[0];y-=eye[1];z-=eye[2];
        return [x*cs+z*sn,-y,x*sn-z*cs];
      }
      x-=w/2;z-=d/2;y+=offset-height/2;
      if(plan)return [x,z,-y];
      const depth=z*cs-x*sn;
      return [x*cs+z*sn,depth*sp-y*cp,-depth*cp-y*sp];
    }
    function project([x,y,z]){
      const k=ray?Math.max(H*.7,W*.48)*zoom/z:walk?.76*W*zoom/z:scale;
      return [W/2+shiftX+k*x,H/2+(ray?0:12)+shiftY+k*y];
    }
    if(!multi&&plan)fromScreen=(x,y)=>[(x-W/2-shiftX)/scale+w/2,(y-H/2-12-shiftY)/scale+d/2];
    function face(points,fill,line='#7ba89a',layer=0) {
      if(ray)return;
      let vs=points.map(space);
      if(walk){
        const cut=[];
        for(let i=0;i<vs.length;i++){
          const a=vs[i],b=vs[(i+1)%vs.length];
          if(a[2]>=.04)cut.push(a);
          if((a[2]>=.04)!==(b[2]>=.04)){
            const t=(.04-a[2])/(b[2]-a[2]);
            cut.push(a.map((v,j)=>v+(b[j]-v)*t));
          }
        }
        vs=cut;
      }
      if(vs.length<3)return;
      faces.push({depth:vs.reduce((sum,p)=>sum+p[2],0)/vs.length,layer:layer+level*10,points:vs.map(project),fill,line});
    }
    function tag(point,label,uid,r,id,auto=true,item=null){
      const p=space(point);
      if((walk||ray)&&p[2]<.04)return;
      const [x,y]=project(p);
      if(x<0||y<0||x>W||y>H)return;
      tags.push({x,y,label,uid,r,id,auto,item});
    }
    const rect=(x,y,z,w,d)=>[[x,y,z],[x+w,y,z],[x+w,y,z+d],[x,y,z+d]];
    for(const r of rooms){
      offset=r.elevation-bottom;
      level=rooms.findIndex(o=>o.floor===r.floor);
      const a=r.x-x0,b=r.z-z0, rw=r.width,rd=r.depth;
      const base=rect(a,0,b,rw,rd),high=rect(a,r.height,b,rw,rd);
      face(base,stack&&r.floor!==room.floor?'#b8d3c772':r===room?'#dce8dd':'#b8d3c7','#91b3a5',-3);
      if(multi){
        const [x,y]=project(space(base[0]));
        if(!stack)regions.push({x,y,w:rw*scale,h:rd*scale,r});
        tag([a+rw/2,0,b+rd/2],stack?r.floor+' · '+r.name:r.name,null,r,names.key(r,'room'));
      }
      if(!plan&&!stack&&!r.objects?.some(o=>o.kind==='wall'&&o.source==='RoomPlan')) {
        const far=[cs>0,sn>0,cs<=0,sn<=0];
        for(let i=0;i<4;i++)if(walk||far[i]){
          const j=(i+1)%4;
          face([base[i],base[j],high[j],high[i]],i%2?'#aacaba':'#c3dace','#779b8f',-4);
        }
      }
      const step=Math.max(1,Math.ceil(Math.max(rw,rd)/24));
      for(let x=step;x<rw;x+=step)face(rect(a+x,0,b,.012,rd),'#bdd3c8',null,-2);
      for(let z=step;z<rd;z+=step)face(rect(a,0,b+z,rw,.012),'#bdd3c8',null,-2);
      function grip(o,i,x,z){
        if(plan&&!multi&&editor?.grip(o,i))grips.push(project(space([a+x,0,b+z])));
      }
      for(const [i,raw] of (r.objects||[]).entries()){
        const o=editor?.display(raw)||raw;
        const frame=['wall','surface'].includes(o.kind);
        const horizontal=o.category?.startsWith('HORIZONTAL');
        const fill=o.color||model.kinds[o.kind]?.[4]||'#b38a61';
        const slab=h=>[[-1,-1],[1,-1],[1,1],[-1,1]].map(([u,v])=>{
          const [x,z]=model.offset(o,u*o.width/2,v*o.depth/2);
          return [a+x,h,b+z];
        });
        const low=slab(o.y),top=slab(o.y+o.height);
        const layer=frame?-1:0;
        if(!plan){
          for(let k=0;k<4;k++){
            const j=(k+1)%4;
            face([low[k],low[j],top[j],top[k]],fill+(frame?'52':k%2?'f0':'ca'),'#3d564d85',layer);
          }
        }
        face(top,fill+(horizontal?'31':'ef'),'#24483e',layer);
        tag([a+o.x,o.y+(ray?.65:1)*o.height,b+o.z],o.name,null,r,names.key(r,'obj',o.id),
          !multi&&(!frame||plan&&r.objects.length<10)&&r.objects.length<45,raw);
        grip(raw,i,...model.offset(o,o.width/2,o.depth/2));
      }
      for(const [i,raw] of r.shelves.entries()){
        const sh=editor?.display(raw)||raw;
        const center=model.center(sh),y=center.y;
        grip(raw,i,...model.offset(center,sh.width/2,sh.depth/2));
        const slab=h=>[[-1,-1],[1,-1],[1,1],[-1,1]].map(([u,v])=>{
          const [x,z]=model.offset(center,u*sh.width/2,v*sh.depth/2);
          return [x+a,y+h,z+b];
        });
        if(plan)face(slab(sh.height),sh.color||'#548577','#225444');
        else {
          const low=slab(0),upper=slab(sh.height);
          for(const [i,j] of [[1,2],[3,0]])face([low[i],low[j],upper[j],upper[i]],'#346659','#164137');
          for(let t=0;t<=sh.levels;t++)face(slab(sh.height*t/sh.levels),'#619487','#1a5449');
        }
        tag([a+center.x,y+sh.height*(ray?.65:1),b+center.z],sh.name,null,r,names.key(r,'rack',sh.id??i),!multi,raw);
      }
      for(const raw of r.anchors){
        const m=editor?.display(raw)||raw;
        tag([a+m.x,m.y,b+m.z],labels.get(m.uid)||'?',m.uid,r,'loc:'+m.uid);
      }
    }
    if(ray){
      rayLabels=paintNames;
      if(W&&H)trace(W,H);
      return;
    }
    faces.sort((a,b)=>a.layer-b.layer || b.depth-a.depth);
    for(const f of faces) {
      ctx.beginPath();
      f.points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
      ctx.fillStyle=f.fill;ctx.fill();
      if(f.line){ctx.strokeStyle=f.line;ctx.stroke();}
    }
    paintNames();
    function paintNames(){
    pins=[];targets=[];
    ctx.font='bold 12px sans-serif';ctx.textAlign='center';
    tags.sort((a,b)=>Number(!!a.uid)-Number(!!b.uid)||Number(hit(a.uid))-Number(hit(b.uid)));
    for(const t of tags) {
      const {x,y,label,uid}=t;
      if(uid&&(!ray||names.show(t.id,false))){
        pins.push(t);
        const focus=where.value===uid||hit(uid);
        const pct=units(uid)/Math.max(1,peak);
        ctx.beginPath();ctx.arc(x,y,heat?7+Math.sqrt(pct)*9:focus?10:7,0,Math.PI*2);
        ctx.fillStyle=heat?(pct?'hsl('+Math.round(140*(1-pct))+',75%,40%)':'#787d81'):focus?'#ffbf57':'#075c4b';ctx.fill();
        if(heat){
          ctx.fillStyle='white';ctx.fillText(String(units(uid)),x,y+4,12+Math.sqrt(pct)*14);
          if(focus){ctx.lineWidth=7;ctx.strokeStyle='#ffbf57';ctx.stroke();}
        }
        ctx.lineWidth=2;ctx.strokeStyle='white';ctx.stroke();
        t.auto=focus||(!multi&&tags.length<=25);
      }
      if(!names.show(t.id,!ray&&t.auto))continue;
      const span=Math.min(W*.48,ctx.measureText(label).width+14);
      const left=clamp(x-span/2,1,W-span), top=clamp(y-(uid?35:10),0,H-21);
      if(t.item&&t.r===room)targets.push({left,top,span,item:t.item});
      ctx.fillStyle='#0c332de6';ctx.fillRect(left,top,span,20);
      ctx.fillStyle='#fff9eb';ctx.fillText(label,left+span/2,top+14,span-8);
    }
    }
    for(const [x,y] of grips){
      ctx.fillStyle='#ffbc4c';ctx.fillRect(x-9,y-9,18,18);
      ctx.strokeStyle='#12382f';ctx.lineWidth=2;ctx.strokeRect(x-9,y-9,18,18);
    }
  }
  // Camera position and optical zoom are independent. Clamping motion alone
  // would otherwise push the eye inside the back wall when zooming out.
  function moveEye(dx,dy,forward=0){
    if(!room)return;
    const c=Math.cos(yaw),s=Math.sin(yaw);
    const safe=(n,limit)=>clamp(n,Math.min(.12,limit/4),limit-Math.min(.12,limit/4));
    eye=[safe(eye[0]+c*dx+s*forward,room.width),safe(eye[1]+dy,room.height),
         safe(eye[2]+s*dx-c*forward,room.depth)];
  }
  function translate(dx,dy){
    if(perspective()){
      const metres=room?Math.min(room.width,room.depth,6)/Math.max(1,canvas.clientWidth*zoom):0;
      moveEye(-dx*metres,dy*metres);
    }else{shiftX+=dx;shiftY+=dy;}
  }
  function magnify(factor,x=canvas.clientWidth/2,y=canvas.clientHeight/2+12){
    const next=clamp(zoom*factor,.38,6);
    if(!perspective()){
      const u=x-canvas.clientWidth/2,v=y-canvas.clientHeight/2-12;
      shiftX=u-(u-shiftX)*next/zoom;shiftY=v-(v-shiftY)*next/zoom;
    }
    zoom=next;
  }
  function step(turn,forward){
    if(perspective()){
      yaw+=turn*.28;moveEye(0,0,forward*.3);
    }else{
      if(turn&&!['orbit','building'].includes(mode.value)){mode.value='orbit';reset();}
      yaw+=turn*.32;magnify(Math.pow(1.2,forward));
    }
    draw();
  }
  function point(e,inside=true){
    if(!fromScreen||!room)return;
    const rect=canvas.getBoundingClientRect();
    const [x,z]=fromScreen(e.clientX-rect.left,e.clientY-rect.top);
    if(inside&&(x<0||x>room.width||z<0||z>room.depth))return;
    return [clamp(x,0,room.width),clamp(z,0,room.depth)];
  }
  function pair(){
    const [a,b]=pointers.values();
    return {x:(a.x+b.x)/2,y:(a.y+b.y)/2,d:Math.max(4,Math.hypot(a.x-b.x,a.y-b.y))};
  }
  canvas.onpointerdown=e=>{
    if(e.button>1||pointers.size>=2)return;
    canvas.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pointers.size===2){
      drag?.action?.finish(true);drag=null;pinch=pair();return;
    }
    const pin=pins.findLast(t=>Math.hypot(e.offsetX-t.x,e.offsetY-t.y)<16);
    const translateOnly=pan.getAttribute('aria-pressed')==='true'||e.shiftKey||e.button===1;
    const action=editor&&fromScreen&&!immersive()&&!translateOnly?editor.begin(...point(e,false),metres,pin):null;
    drag={x:e.clientX,y:e.clientY,yaw,pitch,moved:false,action,id:e.pointerId,
      pan:translateOnly||mode.value==='plan'||mode.value==='floor',translateOnly};
  };
  canvas.onpointermove=e=>{
    if(!pointers.has(e.pointerId))return;
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pinch&&pointers.size===2){
      const next=pair(),rect=canvas.getBoundingClientRect();
      magnify(next.d/pinch.d,pinch.x-rect.left,pinch.y-rect.top);
      translate(next.x-pinch.x,next.y-pinch.y);pinch=next;draw();return;
    }
    if(!drag||drag.id!==e.pointerId)return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(Math.hypot(dx,dy)>5)drag.moved=true;
    if(!drag.moved)return;
    if(drag.action&&fromScreen){drag.action.move(...point(e,false));return;}
    if(drag.pan){
      translate(dx,dy);drag.x=e.clientX;drag.y=e.clientY;
    }else{
      yaw=drag.yaw+dx*.012;
      pitch=clamp(drag.pitch+dy*.01,mode.value==='ray'?-1.45:.07,1.5);
    }
    draw();
  };
  canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=e=>{
    if(!pointers.delete(e.pointerId))return;
    if(pinch){pinch=null;return;}
    if(!drag||drag.id!==e.pointerId)return;
    const {action,moved,translateOnly}=drag;drag=null;
    if(action){action.finish(e.type!=='pointerup',!moved);return;}
    if(moved||e.type!=='pointerup')return;
    const x=e.offsetX,y=e.offsetY;
    const pin=pins.findLast(t=>Math.hypot(x-t.x,y-t.y)<16);
    if(pin){select(pin.uid);return;}
    if(translateOnly)return;
    const target=regions.find(t=>x>=t.x&&x<t.x+t.w&&y>=t.y&&y<t.y+t.h);
    if(target){enter(target.r.id);return;}
    const label=targets.findLast(t=>x>=t.left&&x<=t.left+t.span&&y>=t.top&&y<=t.top+20);
    if(label&&editor&&!immersive()){editor.edit(label.item);return;}
    if(fromScreen&&!immersive())place(...fromScreen(x,y));
  };
  canvas.addEventListener('wheel',e=>{
    if(!room||e.ctrlKey||e.metaKey)return;
    e.preventDefault();magnify(Math.exp(clamp(-e.deltaY*.002,-.5,.5)),e.offsetX,e.offsetY);draw();
  },{passive:false});
  pan.onclick=()=>pan.setAttribute('aria-pressed',String(pan.getAttribute('aria-pressed')!=='true'));
  const nudge=(x,y)=>{translate(48*x,48*y);draw();};
  for(const b of studio.querySelectorAll('[data-pan]'))b.onclick=()=>nudge(...b.dataset.pan.split(',').map(Number));
  canvas.onkeydown=e=>{
    const i=['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].indexOf(
      ({a:'ArrowLeft',d:'ArrowRight',w:'ArrowUp',s:'ArrowDown'})[e.key]||e.key);
    if(i<0)return;
    e.preventDefault();
    if(e.shiftKey||pan.getAttribute('aria-pressed')==='true'||['plan','floor'].includes(mode.value)){
      nudge([-1,1,0,0][i],[0,0,-1,1][i]);return;
    }
    step([-1,1,0,0][i],[0,0,1,-1][i]);
  };
  studio.querySelectorAll('[data-step],[data-walk]').forEach(b=>b.onclick=()=>step(+b.dataset.step||0,+b.dataset.walk||0));
  studio.querySelectorAll('[data-move]').forEach(b=>b.onclick=()=>{magnify(Math.pow(1.2,+b.dataset.move));draw();});
  mode.onchange=reset;$('reset-view').onclick=reset;
  new ResizeObserver(draw).observe(canvas);
  return {draw,reset,point,enable(controller){editor=controller;},update(r,all){
    const changed=r?.id!==room?.id;
    room=r;floor=r?all.filter(p=>p.floor===r.floor&&p.building===r.building):[];
    building=r?all.filter(p=>p.building===r.building).sort((a,b)=>a.elevation-b.elevation):[];
    if(changed)reset();else draw();
  }};
};
