(async () => {
  const s=window.spatial, {$,make,labels,api,where}=s;
  const admin=!!$('save-map'), roomForm=$('room-form'), shelfForm=$('shelf-form'), pointForm=$('anchor-form');
  const rooms=$('room'), mode=$('mode'), rack=$('rack'), pin=$('pin');
  const note=t=>{(admin?$('edit-status'):$('spatial-status')).textContent=t;};
  const link=uid=>s.choose(uid).catch(s.error);
  const scene=window.createScene(link,place,id=>{mode.value='plan';render(id);scene.reset();});
  const round=v=>Math.round(v*1000)/1000;
  let editor,point;
  let {plan,revision}=await api('map'), history=[], busy=false, fresh=false, captured=[];
  const selected=()=>plan.rooms.find(r=>r.id===rooms.value);
  const owner=uid=>plan.rooms.find(r=>r.anchors.some(a=>a.uid===uid));
  function options(select,entries,value){
    select.replaceChildren(...entries.map(([key,title])=>new Option(title,key)));
    if(value!=null)select.value=String(value);
  }
  function fill(form,obj){
    form.reset();
    for(const el of form.elements)if(el.name)el.value=obj[el.name==='title'?'name':el.name]??el.defaultValue;
  }
  function fields(form){
    const object={};
    for(const el of form.elements)if(el.name)object[el.name==='title'?'name':el.name]=
      el.type==='number'?el.valueAsNumber:el.value.trim();
    return object;
  }
  function position(uid){
    if(!admin)return;
    const a=owner(uid)?.anchors.find(p=>p.uid===uid);
    fill(pointForm,a||{});
    pin.value=uid;$('unlink').disabled=!a;
    if(a&&owner(uid)!==selected()){
      const r=owner(uid); note([r.building,r.floor,r.name].join(' / '));
    }
  }
  function place(x,z){
    const r=selected();
    if(!admin||!r||x<0||x>r.width||z<0||z>r.depth)return;
    point=[round(x),round(z)];
    $('points').open=true;
    $('points').scrollIntoView({block:'center'});
    pointForm.elements.x.value=round(x);pointForm.elements.z.value=round(z);
    note(tr('Applica alla bozza')+' · X '+round(x)+' / Z '+round(z));
  }
  function describe(r){return [r.building,r.floor,r.name].join(' / ');}
  function render(id){
    const r=plan.rooms.find(x=>x.id===id)||plan.rooms[0];
    const building=plan.rooms.filter(x=>x.building===r?.building);
    const floor=building.filter(x=>x.floor===r.floor);
    options($('building'),[...new Set(plan.rooms.map(x=>x.building))].map(k=>[k,k]),r?.building);
    options($('floor'),[...new Map(building.sort((a,b)=>a.elevation-b.elevation)
      .map(x=>[x.floor,x.floor+' · '+x.elevation+' m']))],r?.floor);
    options(rooms,floor.map(o=>[o.id,o.name]),r?.id);
    scene.update(r,plan.rooms);
    $('pins').replaceChildren();
    for(const a of r?.anchors||[]){
      const button=make('button',labels.get(a.uid)+' · '+a.y+' m',s.hit(a.uid)?'found':'secondary');
      button.onclick=()=>link(a.uid);$('pins').append(button);
    }
    if(!admin)return;
    fresh=!r;
    fill(roomForm,r||{});
    $('rooms').open=!r;
    $('delete-room').disabled=!r;
    $('racks').hidden=$('points').hidden=!r;
    $('revision').textContent='v'+revision+(history.length?' · '+tr('Bozza'):'');
    $('undo').disabled=$('save-map').disabled=!history.length;
    const shelves=(r?.shelves||[]).map((o,i)=>[i,o.name]);
    options(rack,[[-1,tr('Nuovo scaffale')],...shelves],-1);
    options($('front'),shelves,0);
    $('capture-qr').hidden=!captured.length||!r;
    if(captured.length) {$('capture-qr').open=true;estimates();}
    rack.onchange();
    point=null;position(where.value);editor?.refresh(r);
  }
  s.pick=p=>{
    const r=owner(p.uid);
    if(r)render(r.id);
    else s.status(tr('Ubicazione non posizionata.'));
    position(p.uid);
    scene.draw();
  };
  s.highlight=m=>{
    const r=Object.keys(m).map(owner).find(Boolean);
    render(r?.id||rooms.value);
  };
  rooms.onchange=()=>render(rooms.value);
  $('building').onchange=e=>render(plan.rooms.find(r=>r.building===e.target.value)?.id);
  $('floor').onchange=e=>render(plan.rooms.find(r=>r.building===$('building').value&&r.floor===e.target.value)?.id);
  function download(blob,name){
    if(window.saveOnDevice)return window.saveOnDevice(blob,name);
    const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  $('export').onclick=()=>download(new Blob([JSON.stringify(plan)],{type:'application/json'}),'store-organizer.json');
  function estimates(){
    const sh=selected()?.shelves[Number($('front').value)];
    $('estimate').disabled=!sh;$('estimates').replaceChildren();
    if(!sh)return [];
    return captured.map(m=>{
      const [x,z]=window.roomModel.offset(window.roomModel.center(sh),(m.x-.5)*sh.width,sh.depth/2);
      const a={uid:m.uid,x:round(x),y:round((sh.y||0)+(1-m.y)*sh.height),z:round(z)};
      $('estimates').append(make('p',labels.get(a.uid)+' · XYZ '+[a.x,a.y,a.z].join(' / ')+' m'));
      return a;
    });
  }
  async function draft(next,id){
    if(busy)return;
    busy=true;document.querySelector(".sp-editor").inert=true;
    try{
      const data=await api('preview',{plan:next});
      history.push([plan,rooms.value]);
      if(history.length>15)history.splice(1,1);
      plan=data.plan;
      note(tr('Bozza')+' · '+tr('Salva mappa'));render(id);
    }catch(e){note(e.message+' '+tr('Controlla quote, misure e posizioni.'));}finally{busy=false;document.querySelector(".sp-editor").inert=false;}
  }
  function mutate(fn){
    const next=structuredClone(plan);
    const r=next.rooms.find(x=>x.id===rooms.value);
    const id=fn(next,r);
    if(id!==false) draft(next,id||r?.id);
  }
  function setPoints(points){
    if(!points.length)return;
    const moved=points.filter(a=>owner(a.uid)&&owner(a.uid)!==selected());
    if(moved.length&&!confirm(tr('Spostare i punti sulla mappa?')+'\n'+moved.map(a=>labels.get(a.uid)).join('\n')))return;
    mutate((next,r)=>{
      for(const row of next.rooms)row.anchors=row.anchors.filter(a=>!points.some(m=>m.uid===a.uid));
      r.anchors.push(...points);
    });
  }
  if(admin){
    if(new URLSearchParams(location.search).has('capture')){
      try{
        const data=JSON.parse(sessionStorage.getItem('so-shelf')||'[]');
        captured=data.filter(p=>labels.has(p.uid)&&p.x>=0&&p.x<=1&&p.y>=0&&p.y<=1);
        sessionStorage.removeItem('so-shelf');
      }catch{captured=[];}
    }
    pin.append(...Array.from(where.options,o=>o.cloneNode(true)));
    pin.onchange=()=>{
      position(pin.value);
      if(point)[pointForm.elements.x.value,pointForm.elements.z.value]=point;
    };
    $('new-room').onclick=()=>{
      editor?.clear();const r=selected();fresh=true;
      fill(roomForm,r?{building:r.building,floor:r.floor,elevation:r.elevation,x:r.x+r.width,z:r.z}:{});
      roomForm.elements.title.focus();note(tr('Nuova stanza'));
      $('delete-room').disabled=true;
    };
    const legacy=(dims,precise=false)=>{
      if(busy||!Array.isArray(dims)||dims.length!==3||dims.some(v=>!Number.isFinite(v)||v<.1||v>1000))return;
      if(!confirm(tr('Usare queste misure per una nuova stanza?')+' '+dims.map(round).join(' × ')+' m'))return;
      $('rooms').open=true;$('new-room').click();
      ['width','depth','height'].forEach((key,i)=>{roomForm.elements[key].value=precise?dims[i]:round(dims[i]);});
      roomForm.scrollIntoView({block:'center'});
      note(tr('Controlla quote, misure e posizioni.'));
      return true;
    };
    async function restore(path){
      if(busy)return;
      busy=true;document.querySelector('.sp-editor').inert=true;
      try{
        ({plan,revision}=await api(path,{confirm:true,revision}));
        history=[];render(rooms.value);editor.versions().catch(s.error);note(tr('Salvato.'));
      }finally{busy=false;document.querySelector('.sp-editor').inert=false;}
    }
    editor=window.createEditor({selected,mutate,setPoints,position,place,fields,fill,options,note,scene,
      revision:()=>revision,restore,legacy,isBusy:()=>busy});
    $('device-room').hidden=!navigator.userAgent.includes('StoreOrganizerMobile/1');
    $('device-material').hidden=!navigator.userAgent.includes('StoreOrganizerMaterials/1');
    function adjust(){
      const {building,floor}=fields(roomForm);
      const existing=plan.rooms.find(r=>r.building===building&&r.floor===floor);
      if(existing)roomForm.elements.elevation.value=existing.elevation;
    }
    roomForm.elements.building.onchange=roomForm.elements.floor.onchange=adjust;
    roomForm.onsubmit=e=>{
      e.preventDefault();
      mutate((next,r)=>{
        const data=fields(roomForm);
        if(fresh){
          r={id:'r'+Array.from(crypto.getRandomValues(new Uint32Array(3))).join('-'),shelves:[],anchors:[]};
          editor.apply(r);next.rooms.push(r);
        }
        const others=next.rooms.filter(x=>x!==r&&x.building===data.building&&x.floor===data.floor);
        if(others.some(x=>x.elevation!==data.elevation)){
          if(!confirm(tr('Cambiare la quota di tutto il piano?')))return false;
          others.forEach(x=>x.elevation=data.elevation);
        }
        Object.assign(r,data);return r.id;
      });
    };
    $('delete-room').onclick=()=>{
      if(confirm(tr('Elimina stanza')+' · '+describe(selected())+'?'))
        mutate((next,r)=>{next.rooms=next.rooms.filter(x=>x!==r);});
    };
    rack.onchange=()=>{
      const i=+rack.value;
      const sh=selected()?.shelves[i];
      fill(shelfForm,{...sh,angle:(sh?.yaw||0)*180/Math.PI});rack.value=i;
      $('convert-shelf').disabled=i<0;
      $('delete-shelf').disabled=i<0;
    };
    shelfForm.onsubmit=e=>{
      e.preventDefault();
      mutate((_,r)=>{
        const i=+rack.value;
        const v=fields(shelfForm),sh=r.shelves[i];
        v.yaw=window.roomModel.angle(v.angle*Math.PI/180);delete v.angle;
        r.shelves[i<0?r.shelves.length:i]={...sh,...v,id:sh?.id||window.roomModel.uuid(),manual:true};
      });
    };
    $('delete-shelf').onclick=()=>mutate((_,r)=>{r.shelves.splice(+rack.value,1);});
    pointForm.onsubmit=e=>{e.preventDefault();setPoints([{uid:pin.value,...fields(pointForm)}]);};
    $('unlink').onclick=()=>mutate(next=>{
      for(const r of next.rooms)r.anchors=r.anchors.filter(a=>a.uid!==pin.value);
    });
    $('front').onchange=estimates;
    $('estimate').onclick=()=>setPoints(estimates());
    $('undo').onclick=()=>{
      if(!history.length||busy)return;
      const [old,id]=history.pop();plan=old;note('');render(id);
    };
    $('save-map').onclick=async()=>{
      if(busy||!history.length||!confirm(tr('Salvare la mappa condivisa?')+' · '+plan.rooms.length+' · v'+revision))return;
      busy=true;document.querySelector(".sp-editor").inert=true;
      try{
        ({plan,revision}=await api('map',{plan,revision,confirm:true,supportsObjects:true},'PUT'));
        history=[];render(rooms.value);editor.versions().catch(s.error);note(tr('Salvato.'));
      }catch(e){note(e.message);}finally{busy=false;document.querySelector(".sp-editor").inert=false;}
    };
    window.addEventListener('beforeunload',event=>{
      if(history.length){event.preventDefault();event.returnValue=true;}
    });
    const replace=next=>{if(!plan.rooms.length||confirm(tr('Sostituire la bozza corrente?')))draft(next);};
    $('import').onchange=async e=>{
      const file=e.target.files[0];if(!file)return;
      try{
        if(file.size>524288)throw Error();
        replace(JSON.parse(await file.text()));
      }catch{note(tr('Verifica i campi e la selezione.'));}
      e.target.value='';
    };
    if($('grid'))$('grid').onclick=async()=>{
      try{replace((await api('worker/grid',{})).plan);}catch(e){note(e.message);}
    };
    if($('glb'))$('glb').onclick=async()=>{
      try{download(await api('worker/glb',{plan}),'store-organizer.glb');}catch(e){note(e.message);}
    };
  }
  render();
  await s.init();
})().catch(window.spatial.error);
