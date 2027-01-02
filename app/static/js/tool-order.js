/* One handle serves touch, mouse and keyboard. Only persist completed drops. */
(()=>{
  const grid=document.querySelector('.tool-grid'), status=document.getElementById('order-status');
  const reset=document.getElementById('default-order');
  const tiles=()=>Array.from(grid.children), ids=()=>tiles().map(t=>t.dataset.tool);
  let drag, busy=false, frame;
  async function save(before,focus) {
    const order=ids(),previous=before.map(t=>t.dataset.tool);
    if(order.every((id,i)=>previous[i]===id))return;
    busy=reset.disabled=true;
    grid.setAttribute('aria-busy','true');status.textContent='…';
    try{
      const response=await fetch(grid.dataset.orderUrl,{method:'POST',
        headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content,'Content-Type':'application/json'},
        body:JSON.stringify({order,previous})});
      if(!response.ok||JSON.stringify((await response.json()).order)!==JSON.stringify(order))throw Error();
      status.textContent=status.dataset.ok;
    }catch{
      grid.replaceChildren(...before);status.textContent=status.dataset.error;
    }finally{
      busy=reset.disabled=false;grid.removeAttribute('aria-busy');
      focus?.focus({preventScroll:true});
    }
  }
  reset.onclick=()=>{
    if(busy||drag)return;
    const before=tiles();
    grid.replaceChildren(...tiles().sort((a,b)=>a.dataset.default-b.dataset.default));
    save(before);
  };
  grid.onkeydown=e=>{
    if(e.key==='Escape'&&drag){finish(true);return;}
    const handle=e.target.closest('.tool-grip');
    if(!handle||busy||drag)return;
    const tile=handle.parentElement, before=tiles(), i=before.indexOf(tile);
    const columns=before.filter(t=>t.offsetTop===before[0].offsetTop).length;
    const move={ArrowLeft:-1,ArrowRight:1,ArrowUp:-columns,ArrowDown:columns,Home:-i,End:before.length-i-1}[e.key];
    if(!Number.isInteger(move))return;
    e.preventDefault();
    const j=Math.min(before.length-1,Math.max(0,i+move));
    if(i===j)return;
    before[j][i<j?'after':'before'](tile);
    handle.focus({preventScroll:true});tile.scrollIntoView({block:'nearest'});
    save(before,handle);
  };
  grid.onpointerdown=e=>{
    const handle=e.target.closest('.tool-grip');
    if(!handle||drag||busy||!e.isPrimary||e.button!==0)return;
    e.preventDefault();
    const tile=handle.parentElement,b=tile.getBoundingClientRect();
    grid.setPointerCapture(e.pointerId);
    handle.focus({preventScroll:true});
    drag={tile,handle,id:e.pointerId,before:tiles(),x:e.clientX,y:e.clientY,
      left:e.clientX-b.left,top:e.clientY-b.top,width:b.width};
    status.textContent='';
  };
  function position(){
    const d=drag;
    d.copy.style.transform='translate3d('+(d.x-d.left)+'px,'+(d.y-d.top)+'px,0)';
    const target=document.elementFromPoint(d.x,d.y)?.closest('.tool-tile');
    if(target&&target!==d.tile&&target.parentElement===grid){
      const list=tiles();
      target[list.indexOf(target)<list.indexOf(d.tile)?'before':'after'](d.tile);
    }
  }
  function scroll(){
    if(!drag?.copy)return;
    const delta=drag.y<62?-12:drag.y>innerHeight-62?12:0;
    if(delta){window.scrollBy(0,delta);position();}
    frame=requestAnimationFrame(scroll);
  }
  grid.onpointermove=e=>{
    if(!drag||drag.id!==e.pointerId)return;
    if(!drag.copy){
      if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<5)return;
      const copy=drag.copy=drag.tile.cloneNode(true);
      copy.classList.add('tool-ghost');copy.inert=true;copy.style.width=drag.width+'px';
      document.body.append(copy);drag.tile.classList.add('tool-slot');
      frame=requestAnimationFrame(scroll);
    }
    drag.x=e.clientX;drag.y=e.clientY;position();
  };
  function finish(cancel){
    const d=drag;drag=null;cancelAnimationFrame(frame);
    d.copy?.remove();d.tile.classList.remove('tool-slot');
    if(grid.hasPointerCapture(d.id))grid.releasePointerCapture(d.id);
    if(cancel){grid.replaceChildren(...d.before);d.handle.focus({preventScroll:true});}
    else save(d.before,d.handle);
  }
  grid.onlostpointercapture=grid.onpointercancel=grid.onpointerup=e=>{
    if(drag?.id===e.pointerId)finish(e.type!=='pointerup');
  };
  window.addEventListener('blur',()=>{if(drag)finish(true);});
})();
