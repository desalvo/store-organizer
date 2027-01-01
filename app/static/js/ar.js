(() => {
  const s=window.spatial, {$,config,make,where,status,api}=s;
  const video=$('feed'), still=$('still'), overlay=$('markers'), manual=$('manual');
  const canvas=document.createElement('canvas'), ctx=canvas.getContext('2d',{willReadFrequently:true});
  let stream, decoder, native, pending, timer, epoch=0, last='', refreshed=0, markers=[], pinned;
  function paint() {
    const nodes=[];
    const occupied=[];
    for(const {place,x,y} of markers) {
      const match=s.hit(place.uid);
      const b=make('button',place.label+' · '+place.units,match?'found':'');
      b.dataset.uid=place.uid;
      const item=place.items.find(i=>s.hit(place.uid,i.code)) || place.items[0];
      if(item)b.append(make('small',item.name));
      b.onclick=()=>{ const el=$('contents').querySelector('[data-uid="'+place.uid+'"]');el?.scrollIntoView({block:'center'}); };
      const w=overlay.clientWidth,h=overlay.clientHeight;
      const left=Math.max(2,Math.min(x*w-74,w-150));
      let top=Math.max(2,Math.min(y*h-58,h-54));
      for(let j=0;j<markers.length;j++){
        if(!occupied.some(([a,b])=>Math.abs(a-left)<150 && Math.abs(b-top)<54))break;
        top=(top+56)%Math.max(1,h-52);
      }
      occupied.push([left,top]);
      b.style.left=left+'px';b.style.top=top+'px';
      const dot=make('i','','point');dot.style.left=x*100+'%';dot.style.top=y*100+'%';
      nodes.push(dot,b);
    }
    overlay.replaceChildren(...nodes);
    if($('capture'))$('capture').hidden=!markers.length;
  }
  window.addEventListener('resize',paint);
  s.highlight=paint;
  function clear(){
    markers=[];last='';refreshed=0;paint();pinned=null;manual.hidden=true;where.value='';s.show([]);
  }
  function stop(){
    ++epoch;clearTimeout(timer);
    stream?.getTracks().forEach(t=>t.stop());stream=null;
    video.srcObject=null;video.hidden=still.hidden=true;
    decoder?.terminate();decoder=null;pending?.([]);pending=null;
    $('start').hidden=false;$('stop').hidden=true;$('target').hidden=false;
    clear();
  }
  s.pick=p=>{
    pinned=p;manual.hidden=false;
    manual.textContent=tr('Selezione manuale')+' · '+p.label+' · '+p.units+
      (p.items.length?' · '+p.items[0].name:'');
    markers=[];paint();
  };
  where.addEventListener('change',()=>{if(!where.value)clear();});
  $('reader').onsubmit=e=>{
    e.preventDefault();const field=e.target.elements.code;
    clear();s.choose(field.value.trim()).catch(s.error);field.select();
  };
  async function decode(){
    if(native) {
      try {
        const result=await native.detect(canvas);
        if(result.length)return result.slice(0,6).map(({rawValue,boundingBox:b})=>({
          code:rawValue,x:(b.x+b.width/2)/canvas.width,y:(b.y+b.height/2)/canvas.height
        }));
      }catch{native=null;}
    }
    if(!decoder)decoder=new Worker(config.worker);
    const image=ctx.getImageData(0,0,canvas.width,canvas.height);
    return new Promise((ok,fail)=>{
      pending=ok;
      decoder.onmessage=e=>{pending=null;ok(e.data);};
      decoder.onerror=()=>{pending=null;fail(Error(tr('Riprova.')));};
      decoder.postMessage(image,[image.data.buffer]);
    });
  }
  async function read(source,id){
    if(id!==epoch)return;
    const live=source===video;
    try {
      const width=source.videoWidth || source.width,height=source.videoHeight || source.height;
      if(width && height) {
        const scale=Math.min(1,(live?900:1800)/Math.max(width,height));
        canvas.width=Math.round(width*scale);canvas.height=Math.round(height*scale);
        ctx.drawImage(source,0,0,canvas.width,canvas.height);
        const codes=(await decode()).filter(p=>p.code && p.code.length<=4096);
        if(id!==epoch)return;
        const key=JSON.stringify(codes.map(m=>m.code));
        if(last!==key || Date.now()-refreshed>4000) {
          const results=codes.length?(await api('resolve',{codes:codes.map(m=>m.code)})).results:[];
          if(id!==epoch)return;
          const seen=new Set();
          markers=[];
          results.forEach((place,i)=>{
            if(place&&!seen.has(place.uid)){markers.push({...codes[i],place});seen.add(place.uid);}
          });
          last=key;refreshed=Date.now();
          if(markers.length){
            pinned=null;manual.hidden=true;where.value=markers.length===1?markers[0].place.uid:'';
            s.show(markers.map(m=>m.place));
          }else if(!pinned){s.show([]);where.value='';}
          status(codes.length>seen.size && results.includes(null)?tr('Codice ubicazione assente o ambiguo. Scansiona l’etichetta della destinazione.'):
            !live&&!markers.length?tr('Nessun QR rilevato.'):'');
        }else{
          markers.forEach(m=>Object.assign(m,codes.find(c=>c.code===m.code)));
        }
        paint();
      }
    } catch(e){if(id===epoch){stop();s.error(e);}return;}
    if(live&&id===epoch)timer=setTimeout(()=>read(source,id),200);
  }
  async function detector(){
    if('BarcodeDetector' in window) {
      try{native=new BarcodeDetector();}catch{native=null;}
    }
  }
  $('start').onclick=async()=>{
    const initial=where.value;
    stop();const id=epoch;
    $('start').hidden=true;$('stop').hidden=false;status('');
    try{
      const feed=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false});
      if(id!==epoch){feed.getTracks().forEach(t=>t.stop());return;}
      stream=feed;video.srcObject=feed;video.hidden=false;$('target').hidden=true;
      await video.play();await detector();
      if(id!==epoch)return;
      if(initial)await s.choose(initial);
      read(video,id);
    }catch{if(id===epoch){stop();status(tr('Fotocamera non disponibile. Usa HTTPS, autorizza la fotocamera o scegli una foto.'));if(initial)s.choose(initial).catch(s.error);}}
  };
  $('stop').onclick=stop;
  window.addEventListener('pagehide',stop);
  document.addEventListener('visibilitychange',()=>{if(document.hidden&&$('start').hidden)stop();});
  $('photo').onchange=async e=>{
    const file=e.target.files[0];if(!file)return;
    stop();const id=epoch;e.target.value='';
    try{
      const image=await createImageBitmap(file);
      if(id!==epoch){image.close();return;}
      const scale=Math.min(1,1800/Math.max(image.width,image.height));
      still.width=Math.round(image.width*scale);still.height=Math.round(image.height*scale);
      still.getContext('2d').drawImage(image,0,0,still.width,still.height);image.close();
      still.hidden=false;$('target').hidden=true;await detector();await read(still,id);
    }catch{if(id===epoch){stop();status(tr('Nessun QR rilevato.'));}}
  };
  if($('capture')) $('capture').onclick=()=>{
    try {
      sessionStorage.setItem('so-shelf',JSON.stringify(markers.map(({place,x,y})=>({uid:place.uid,x,y}))));
      location.assign(config.mapper+'?capture=1');
    }catch{status(tr('Riprova.'));}
  };
  s.init().catch(s.error);
})();
