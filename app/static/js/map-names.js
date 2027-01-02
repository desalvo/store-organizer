/* Only presentation state. Selections are scoped to this open map. */
window.mapNames=redraw=>{
  const {$,labels}=window.spatial, panel=$('name-options'), mode=$('name-mode');
  const list=$('name-rows'),query=$('find-name'),picked=new Set();
  const key=(room,type,id)=>JSON.stringify([room.id,type,id]);
  let rooms=[];
  function show(id,automatic){
    switch(mode.value){
      case 'none':return false;
      case 'all':return true;
      case 'locations':return id.startsWith('loc:');
      case 'custom':return picked.has(id);
      default:return automatic;
    }
  }
  function render(){
    list.replaceChildren();
    const term=query.value.toLocaleLowerCase().trim(),frag=document.createDocumentFragment();
    for(const r of rooms){
      let heading;
      const add=(id,label)=>{
        if(term&&!label.toLocaleLowerCase().includes(term))return;
        if(!heading){
          heading=document.createElement('h3');
          heading.textContent=r.floor+' · '+r.name;
          frag.append(heading);
        }
        const row=document.createElement('label'),box=document.createElement('input');
        box.type='checkbox';box.value=id;box.checked=picked.has(id);
        row.append(box,label);frag.append(row);
      };
      if(rooms.length>1)add(key(r,'room'),r.name);
      for(const a of r.anchors)add('loc:'+a.uid,tr('Ubicazione')+' · '+(labels.get(a.uid)||'?'));
      r.shelves.forEach((s,i)=>add(key(r,'rack',s.id??i),tr('Scaffale')+' '+(i+1)+' · '+s.name));
      (r.objects||[]).forEach((o,i)=>add(key(r,'obj',o.id),(i+1)+' · '+o.name));
    }
    list.append(frag);
  }
  function filter(){
    $('name-picker').hidden=mode.value!=='custom';
    if(mode.value==='custom')render();
  }
  function mark(box,value){
    box.checked=value;
    if(value)picked.add(box.value);else picked.delete(box.value);
  }
  list.onchange=e=>{mark(e.target,e.target.checked);redraw();};
  for(const name of ['mark-names','unmark-names']){
    $(name).onclick=()=>{for(const box of list.querySelectorAll('input'))mark(box,name==='mark-names');redraw();};
  }
  mode.onchange=()=>{filter();redraw();};
  query.oninput=render;
  $('show-names').onclick=()=>{query.value='';filter();panel.showModal();};
  $('close-names').onclick=()=>panel.close();
  return {show,key,update:items=>{rooms=items;}};
};
