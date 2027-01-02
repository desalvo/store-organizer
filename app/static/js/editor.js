/* Only installed for administrators. Sensor captures are immutable source data.
   Gestures edit a temporary copy. The server validates a complete draft on drop. */
window.createEditor=({selected,mutate,setPoints,position,place,fields,fill,options,note,scene,revision,restore,legacy,isBusy})=>{
  const {$,labels,api}=window.spatial,{capture,kinds,angle,half,offset,merge,uuid}=window.roomModel;
  const mode=$('mode'),canvas=$('world'),form=$('object-form'),list=$('item'),tool=$('tool'),location=$('drop-uid');
  let converting=null,renaming=null;
  const obj=()=>converting?.entry||selected()?.objects?.find(o=>o.id===list.value);
  const items=Object.entries(kinds).map(([k,v])=>[k,tr(v[0])]);
  const handle=fn=>async e=>{try{await fn(e);}catch(err){note(err.message);}};
  const clamp=(v,l,h)=>Math.max(l,Math.min(v,h));
  const result=(o,key)=>({id:o.levels?key:o.id||o.uid||key,type:o.uid?'anchors':o.levels?'shelves':'objects'});
  let focus=null,pending=null,retry=null,previousRoom=null;
  options(tool,items,'shelf');
  options(form.elements.kind,items,'storage');
  options(location,[...labels].filter(([key])=>key));
  location.onchange=()=>$('drop-pin').disabled=!location.value;
  location.onchange();
  const levelBox=$('shelf-levels');
  form.elements.kind.onchange=()=>{
    levelBox.hidden=form.elements.kind.value!=='shelf';
    form.elements.levels.disabled=levelBox.hidden;
  };
  function showObject(o){
    focus=o?result(o):null;
    const k=o?.kind||'storage';
    options(form.elements.kind,Object.hasOwn(kinds,k)?items:[...items,[k,k]],k);
    fill(form,{name:tr('Mobile'),...o,kind:k,angle:(o?.yaw||0)*180/Math.PI,color:o?.color||kinds[k]?.[4]||'#bd9368'});
    form.elements.kind.onchange();
    $('rename-object').disabled=$('delete-object').disabled=!o||!!converting;
    $('sensor').textContent=[o?.source,o?.category,o?.confidence,o?.texture?'▧ '+tr('Foto'):null].filter(Boolean).join(' · ');
    scene.draw();
  }
  list.onchange=()=>{converting=null;showObject(obj());};
  $('convert-shelf').onclick=()=>{
    const index=Number($('rack').value),item=selected()?.shelves[index];
    if(!item||isBusy())return;
    list.value='';
    converting={index,entry:window.roomModel.center(item)};
    showObject(converting.entry);
    $('objects').open=true;form.elements.kind.focus();
    $('objects').scrollIntoView({block:'center'});
  };
  const dialog=$('rename-dialog'),rename=$('rename-form');
  $('rename-object').onclick=()=>{
    renaming=obj();
    if(!renaming||isBusy())return;
    rename.elements.title.value=renaming.name;
    dialog.showModal();rename.elements.title.select();
  };
  $('cancel-rename').onclick=()=>dialog.close();
  rename.onsubmit=e=>{
    e.preventDefault();
    const name=rename.elements.title.value.trim();
    if(!name||isBusy()||renaming!==obj())return;
    dialog.close();
    if(name===renaming.name)return;
    mutate((_,r)=>{
      const item=r.objects.find(o=>o.id===renaming.id);
      item.name=name;item.renamed=true;
    });
  };
  function select(o,index){
    converting=null;
    if(o.uid){
      position(o.uid);$('points').open=true;location.value=o.uid;
    }else if(o.levels){
      $('rack').value=String(index);$('rack').onchange();$('racks').open=true;
    }else{
      list.value=o.id;showObject(o);$('objects').open=true;
    }
    focus=result(o,index);scene.draw();
  }
  function refresh(r){
    converting=null;
    if(r?.id!==previousRoom){focus=null;previousRoom=r?.id;}
    $('objects').hidden=!r;
    $('scan-merge').disabled=!r||!$('scan-list').value;
    const all=r?.objects||[];
    options(list,[['',tr('Nuovo elemento')],...all.map((o,i)=>[o.id,(i+1)+' · '+o.name])],
      all.some(o=>o.id===focus?.id)?focus.id:'');
    const before=focus;
    showObject(obj());
    if(before?.type==='shelves'&&r?.shelves[before.id])select(r.shelves[before.id],before.id);
    scene.draw();
  }
  form.onsubmit=handle(async e=>{
    e.preventDefault();
    const o=obj(),v=fields(form),r=selected(),from=converting;
    const entry={...o,...v,id:o?.id||uuid(),manual:true,yaw:angle(v.angle*Math.PI/180)};
    delete entry.angle;
    if($('clear-photo').checked)delete entry.texture;
    const file=$('texture').files[0];
    if(file){
      if(file.size>24*1024*1024||!file.type.match(/^image\/(png|jpeg|webp)$/))throw Error(tr('Riprova.'));
      const img=await createImageBitmap(file);
      try{entry.texture=window.surfaceRGB(img,0,0,img.width,img.height);}finally{img.close();}
      if(selected()!==r)return;
    }
    if(obj()!==o||from!==converting||isBusy())return;
    const levels=entry.levels;delete entry.levels;
    mutate((_,room)=>{
      const all=room.objects||=[];
      if(entry.kind==='shelf'){
        const i=from?.index??room.shelves.length;
        if(o&&!from)room.objects=all.filter(t=>t.id!==o.id);
        room.shelves[i]=window.roomModel.rack(entry,levels);
        focus={type:'shelves',id:i};
      }else{
        if(from)room.shelves.splice(from.index,1);
        if(o&&!from)all[all.findIndex(t=>t.id===o.id)]=entry;else all.push(entry);
        focus=result(entry);
      }
    });
  });
  $('delete-object').onclick=()=>{
    if(!obj())return;
    focus=null;mutate((_,r)=>{r.objects=r.objects.filter(t=>t.id!==list.value);});
  };
  function fit(o,r){
    const [a,b]=half(o);
    o.x=clamp(o.x,a,r.width-a);o.z=clamp(o.z,b,r.depth-b);
    return o;
  }
  function add(x,z,pin){
    const r=selected();
    if(!r)return;
    if(pin){
      if(location.value)setPoints([{uid:location.value,x,z,y:Math.min(1,r.height)}]);
      return;
    }
    const kind=tool.value,[label,w,d,h,color]=kinds[kind];
    const o=fit({id:uuid(),kind,name:tr(label),width:Math.min(w,r.width),depth:Math.min(d,r.depth),
      height:Math.min(h,r.height),x,z,y:kind==='window'?Math.min(.9,Math.max(0,r.height-h)):0,yaw:0,color,manual:true},r);
    if(kind==='shelf'&&r.width>=.05&&r.depth>=.05){
      focus={type:'shelves',id:r.shelves.length};
      mutate((_,room)=>{room.shelves.push(window.roomModel.rack(o,4));});
    }else{
      focus=result(o);mutate((_,room)=>{(room.objects||=[]).push(o);});
    }
  }
  for(const id of ['drop-item','drop-pin']){
    const b=$(id);
    let dropped=false;
    b.onpointerdown=e=>{dropped=false;b.setPointerCapture(e.pointerId);};
    b.onpointerup=e=>{
      if(!b.hasPointerCapture(e.pointerId))return;
      const coords=scene.point(e);
      if(coords){dropped=true;add(...coords,id==='drop-pin');}
    };
    b.onclick=e=>{
      const r=selected(),rect=b.getBoundingClientRect();
      if(r&&(!e.detail||!dropped&&(e.clientY>=rect.top&&e.clientY<=rect.bottom)))add(r.width/2,r.depth/2,id==='drop-pin');
    };
  }
  function begin(x,z,metres,pin){
    const r=selected();
    if(!r||isBusy())return;
    let found;
    if(pin)found=r.anchors.find(o=>o.uid===pin.uid);
    const candidates=[...r.shelves.map((o,i)=>({o,i})),...(r.objects||[]).map((o,i)=>({o,i}))];
    let best=Infinity,index,resize=false;
    for(const {o,i} of candidates){
      if(found?.uid)break;
      const box=normal(o),[u,v]=offset(box,o.width/2,o.depth/2);
      const grip=focus?.type===result(o,i).type&&focus.id===result(o,i).id&&Math.hypot(u-x,v-z)<metres*16;
      const [dx,dz]=offset({x:0,z:0,yaw:-box.yaw},x-box.x,z-box.z);
      const area=o.width*o.depth;
      if(grip||(Math.abs(dx)<o.width/2+6*metres&&Math.abs(dz)<o.depth/2+6*metres&&area<best)){
        found=o;index=i;best=area;resize=grip;
        if(grip)break;
      }
    }
    if(!found)return;
    const key=result(found,index),box=normal(found),[ax,az]=offset(box,-box.width/2,-box.depth/2);
    const original={...found};
    let temp;
    function move(u,v){
      if(found.uid)temp={...found,x:u,z:v};
      else{
        const o={...box,manual:true};
        if(resize){
          const [w,d]=offset({x:0,z:0,yaw:-o.yaw},u-ax,v-az);
          o.width=clamp(w,.05,r.width);o.depth=clamp(d,.05,r.depth);
          [o.x,o.z]=offset({...o,x:ax,z:az},o.width/2,o.depth/2);
        }else{o.x+=u-x;o.z+=v-z;}
        fit(o,r);
        temp=found.levels?{...original,x:o.x-o.width/2,z:o.z-o.depth/2,width:o.width,depth:o.depth}:o;
      }
      focus=key;preview={found,temp};scene.draw();
    }
    function finish(cancel,tap){
      preview=null;scene.draw();
      if(cancel||r!==selected())return;
      if(tap||!temp){select(found,index);if(found.uid)window.spatial.choose(found.uid).catch(window.spatial.error);return;}
      if(found.uid){setPoints([temp]);return;}
      mutate((_,room)=>{room[key.type][index]=temp;});
    }
    return {move,finish};
  }
  let preview=null;
  const normal=o=>o.levels?window.roomModel.center(o):o;
  scene.enable({begin,edit:o=>{
    select(o,o.levels?selected().shelves.indexOf(o):undefined);
    $(o.levels?'racks':'objects').scrollIntoView({block:'center'});
  },display:o=>preview?.found===o?preview.temp:o,
    grip:(o,i)=>focus?.type===result(o,i).type&&focus.id===result(o,i).id});

  const scanList=$('scan-list'),past=$('past');
  async function scans(id){
    const data=await api('scans');
    options(scanList,data.scans.map(m=>[m.id,m.source+' · '+new Date(m.time).toLocaleString()+' · '+m.count]),id);
    $('scan-remove').disabled=$('scan-new').disabled=!scanList.value;
    $('scan-merge').disabled=!scanList.value||!selected();
  }
  async function versions(){
    const data=await api('history');
    $('history-limit').textContent=data.limit;
    options(past,data.versions.map(v=>[v.revision,'v'+v.revision+' · '+new Date(v.time).toLocaleString()+' · '+v.rooms]));
    for(const id of ['peek','rollback','clear-history'])$(id).disabled=!past.value;
  }
  $('peek').onclick=handle(async()=>{
    const old=(await api('history/'+past.value)).plan;
    mutate(next=>{next.rooms=old.rooms;return old.rooms[0]?.id;});
  });
  $('rollback').onclick=handle(async()=>{
    if(!past.value||isBusy()||!confirm(tr('Ripristinare questa versione e sostituire la bozza?')+' v'+past.value))return;
    await restore('history/'+past.value+'/restore');
    await versions();
  });
  $('clear-history').onclick=handle(async()=>{
    if(isBusy()||!confirm(tr('Eliminare tutte le versioni precedenti del magazzino? La mappa attiva resta invariata.')))return;
    await api('history/reset',{revision:revision(),confirm:true});await versions();
  });
  $('scan-remove').onclick=handle(async()=>{
    if(!confirm(tr('Elimina rilievo')+'?'))return;
    if(pending?.key===scanList.value)pending=null;
    await api('scans/'+scanList.value+'/remove',{confirm:true});await scans();
  });
  function prepare(scan,key){
    const dims=[scan.width,scan.depth,scan.height];
    if(legacy(dims,scan.objects.length>0))pending={scan,key};
  }
  $('scan-new').onclick=handle(async()=>{
    const key=scanList.value;prepare((await api('scans/'+key)).scan,key);
  });
  $('scan-merge').onclick=handle(async()=>{
    const key=scanList.value,r=selected(),{scan}=await api('scans/'+key);
    const values=['turn','shiftX','shiftZ'].map(k=>$('scans').querySelector('[name='+k+']').valueAsNumber);
    if(!r||r!==selected()||!values.every(Number.isFinite))return;
    pending=null;mutate((_,room)=>{merge(room,scan,key,...values);});
  });
  $('device-room').onclick=e=>{
    if(!confirm(tr('Archiviare la geometria rilevata nel magazzino?')))e.preventDefault();
  };
  window.storeRoom=async raw=>{
    if(Array.isArray(raw)&&(!raw.every(n=>Number.isFinite(n)&&n>=.1&&n<=1000)||raw.length!==3))return;
    const scan=capture(raw);
    try{
      const data=await api('scans',{scan,confirm:true});
      retry=null;$('scan-retry').hidden=true;
      await scans(data.meta.id);$('scans').open=true;
      note(tr('Rilievi salvati')+' · '+data.meta.count);
      if(!selected()&&!isBusy())prepare(data.scan,data.meta.id);
      else $('scans').scrollIntoView({block:'center'});
    }catch(err){
      retry=scan;$('scans').open=true;$('scan-retry').hidden=false;
      note(tr('Rilievo non salvato. Riprova prima di uscire.')+' '+err.message);
    }
  };
  $('scan-retry').onclick=()=>window.storeRoom(retry);
  handle(async()=>{await Promise.all([scans(),versions()]);})();
  return {refresh,versions,clear:()=>{pending=null;},apply:r=>{
    if(pending)r.objects=pending.scan.objects.map(o=>({...o,scan:pending.key}));
  }};
};
window.surfaceRGB=(img,x,y,w,h)=>{
  const c=document.createElement('canvas');c.width=c.height=80;
  const g=c.getContext('2d');g.drawImage(img,x,y,w,h,0,0,80,80);
  const pixels=g.getImageData(0,0,80,80).data;
  let str='';
  for(let i=0;i<pixels.length;i+=4)str+=String.fromCharCode(pixels[i],pixels[i+1],pixels[i+2]);
  return btoa(str);
};
