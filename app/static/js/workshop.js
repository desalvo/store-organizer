(() => {
  const panel = document.querySelector('.workshop');
  const get = selector => panel.querySelector(selector);
  const review = get('#work-review');
  const token = document.querySelector('meta[name=csrf-token]').content;
  async function post(url,body) {
    const response = await fetch(url,{method:'POST',headers:{'X-CSRFToken':token},body});
    if (!response.headers.get('content-type')?.includes('application/json')) throw Error(tr('Riprova.'));
    const result = await response.json();
    if (!response.ok) throw Error(result.error);
    return result;
  }

  panel.querySelectorAll('[data-pick]').forEach((input,i)=>{
    const holder=input.closest('.picker'),choices=holder.querySelector('.matches'),form=input.form;
    const directory=input.dataset.openContact,contact=input.dataset.pick==='contact';
    const id=holder.querySelector(contact?'[name=contact]':'[data-jump]');
    const more=holder.querySelector('[data-new]'),chosen=holder.querySelector('[data-chosen]');
    let timer,serial=0,index=-1;
    choices.id='suggest-'+i;choices.setAttribute('role','listbox');
    for(const [name,value] of Object.entries({role:'combobox','aria-controls':choices.id,'aria-autocomplete':'list','aria-expanded':'false'}))
      input.setAttribute(name,value);
    function close(){
      serial++;clearTimeout(timer);choices.hidden=true;index=-1;
      input.removeAttribute('aria-activedescendant');input.setAttribute('aria-expanded','false');
    }
    function choose(row){
      close();
      if(directory){location.href=directory+encodeURIComponent(row.key);return;}
      if(input.hasAttribute('data-line')){
        const area=form.elements.lines;
        area.value=(area.value.trim()?area.value.trim()+'\n':'')+row.key+(panel.dataset.name==='invoice'?';1;0;':';1');
        input.value='';area.focus();return;
      }
      if(contact){
        if([...more.querySelectorAll('input,textarea')].some(n=>n.type==='checkbox'?n.checked:n.value)&&
          !confirm(tr('Usare la scheda esistente e scartare i nuovi dati?')))return;
        for(const n of more.querySelectorAll('input,textarea')){if(n.type==='checkbox')n.checked=false;else n.value='';}
        more.open=false;more.hidden=true;
        input.value=row.label;id.value=row.key;chosen.textContent=row.hint;
      }else{
        id.value=row.key;input.value=row.label+' · '+row.key;form.requestSubmit();
      }
    }
    input.oninput=()=>{
      close();input.setCustomValidity('');
      if(id)id.value=contact?'':input.value.trim();
      if(more){more.hidden=false;chosen.textContent='';}
      const q=input.value.trim(),n=serial;
      if(!q)return;
      timer=setTimeout(async()=>{
        const body=new FormData();body.set('kind',input.dataset.pick);body.set('q',q);
        try{
          const {items}=await post(panel.dataset.picker,body);
          if(n!==serial)return;
          choices.replaceChildren();
          for(const [j,row] of items.entries()){
            const button=document.createElement('button');
            button.id=choices.id+'-'+j;button.type='button';button.tabIndex=-1;
            button.setAttribute('role','option');button.setAttribute('aria-selected','false');
            button.textContent=row.label+' · '+row.hint;
            button.onmousedown=e=>e.preventDefault();
            button.onclick=()=>choose(row);
            choices.append(button);
          }
          choices.hidden=!items.length;
          input.setAttribute('aria-expanded',String(!!items.length));
        }catch{if(n===serial){choices.textContent=tr('Riprova.');choices.hidden=false;}}
      },150);
    };
    input.onkeydown=e=>{
      if(e.key==='Escape'){close();return;}
      const buttons=choices.children;
      if(choices.hidden||!buttons.length)return;
      if(e.key==='Enter'&&(index>=0||!contact)){
        e.preventDefault();buttons[Math.max(index,0)].click();return;
      }
      if(!['ArrowDown','ArrowUp'].includes(e.key))return;
      e.preventDefault();
      if(index>=0)buttons[index].setAttribute('aria-selected','false');
      index=index<0?(e.key==='ArrowDown'?0:buttons.length-1):(index+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length;
      buttons[index].setAttribute('aria-selected','true');buttons[index].scrollIntoView({block:'nearest'});
      input.setAttribute('aria-activedescendant',buttons[index].id);
    };
    holder.addEventListener('focusout',e=>{if(!holder.contains(e.relatedTarget))setTimeout(()=>{if(!holder.contains(document.activeElement))close();},150);});
  });
  panel.querySelectorAll('[data-jump]').forEach(s => s.onchange = () => s.form.requestSubmit());
  const fields = get('[data-fields]');
  if (fields) {
    const schema = get('#schema');
    const fill = () => fields.value = Object.entries(JSON.parse(fields.dataset.fields)[schema.value] || {})
      .map(([k,v])=> k+' = '+v).join('\n');
    schema.onchange = fill;
    fill();
  }
  panel.addEventListener('submit', event => {
    const button = event.submitter;
    if (!button?.hasAttribute('data-review')) return;
    event.preventDefault();
    const form = event.target;
    get('#work-action').textContent = button.textContent;
    const detail = get('#work-details');
    detail.replaceChildren();
    function line(text) {
      const row = document.createElement('p');
      row.textContent = text;
      detail.append(row);
    }
    const card = form.closest('.card');
    if (card?.querySelector('h2')) line(card.querySelector('h2').textContent);
    const seen = new Set();
    for (const input of form.querySelectorAll('input,textarea,select')) {
      if (['file','hidden'].includes(input.type) || input.disabled || !input.value ||
          (input.type==='checkbox' && !input.checked)) continue;
      const strip = input.closest('.strip');
      if (strip && !seen.has(strip)) {
        const name = strip.querySelector('strong');
        if (name) line(name.textContent);
        seen.add(strip);
      }
      const label = input.closest('label')?.firstChild?.textContent || '';
      const value = input.tagName==='SELECT' ? input.selectedOptions[0].textContent : input.value;
      line((input.type==='checkbox' ? tr('Seriale') : label.trim())+' · '+
        (input.dataset.expected ? input.dataset.expected+' → ' : '')+value);
    }
    get('[data-cancel]').onclick = () => review.close();
    get('[data-commit]').onclick = () => {
      const confirmed = document.createElement('input');
      confirmed.type='hidden'; confirmed.name='confirm'; confirmed.value='1';
      form.append(confirmed);
      button.removeAttribute('data-review');
      review.close();
      form.requestSubmit(button);
      button.setAttribute('data-review','');
      confirmed.remove();
    };
    review.showModal();
  });
  const count = get('#count-lines');
  if (count) count.querySelectorAll('[data-expected]').forEach(input => {
    const update = () => {
      const delta = Number(input.value)-Number(input.dataset.expected);
      input.closest('.rail').querySelector('output').textContent = input.value==='' ? '—' :
        (delta>0 ? '+' : '')+delta;
    };
    input.oninput = () => {
      // Clearing a line deliberately starts that lot again, including its scans.
      if (input.value==='') input.closest('.strip').querySelectorAll('[data-seen]:disabled').forEach(box=>{
        const label=box.parentElement;
        label.querySelector('input[type=hidden]')?.remove();
        label.lastChild.textContent=label.lastChild.textContent.replace(/ ✓\s*$/,'');
        box.disabled=false;
      });
      update();
    };
    update();
  });
  panel.querySelectorAll('[data-scanner]').forEach(box=>{
    const scan = box.querySelector('[name=scan]');
    const status = box.querySelector('output');

    const read = async file => {
      const body = new FormData();
      if (file) body.set('file',file); else body.set('code',scan.value.trim());
      const place = box.dataset.scanner==='place';
      if (place) body.set('place','1');
      try {
        const {value,owners,specific} = await post(panel.dataset.scan,body);
        if (place) {
          const select=box.closest('form').elements.location;
          select.value=value;
          status.textContent=select.selectedOptions[0].textContent;
        } else if (count) {
          const rows=[...count.querySelectorAll('[data-product]')];
          const same = a=>a.toLowerCase()===value.toLowerCase();
          const exact=rows.filter(r=>JSON.parse(r.dataset.serials).some(same)||same(r.dataset.lot));
          const candidates=specific || exact.length ? exact : rows.filter(r=>owners.includes(r.dataset.product));
          if (candidates.length!==1 || owners.length>1) {
            candidates.forEach(r=>r.classList.add('match'));
            const warning = (candidates.length ? tr('Seleziona il lotto.') : tr('Fuori ubicazione'))+' · '+value;
            if (!candidates.length) count.elements.notes.value+=warning+'\n';
            throw Error(warning);
          }
          const row=candidates[0];
          const input=row.querySelector('input[type=number]');
          const serial=[...row.querySelectorAll('[data-seen]')].find(x=>same(x.value));
          if (serial) {
            if (serial.disabled) throw Error(tr('Seriale già letto.'));
            const tag=document.createElement('input');
            tag.type='hidden'; tag.name=serial.dataset.seen; tag.value=serial.value;
            serial.checked=false; serial.disabled=true;
            serial.parentElement.append(tag,' ✓');
          }
          input.value=Number(input.value)+1;
          input.oninput();
          status.textContent=row.dataset.product+' · '+input.value;
        } else {
          if (owners.length!==1) throw Error(tr('Codice assente o ambiguo. Controlla la scheda articolo.'));
          if (get('[data-jump]').value!==owners[0]) {
            sessionStorage.setItem('work-pick',JSON.stringify([owners[0],value]));
            get('[data-jump]').value=owners[0];
            get('[data-jump]').form.requestSubmit();
          } else selectSerial(value);
        }
        scan.value='';
      } catch(error) { status.textContent=error.message; }
      scan.select();
    };
    function selectSerial(value) {
      const serial=[...panel.querySelectorAll('[name=serial]')].find(x=>x.value.toLowerCase()===value.toLowerCase());
      if (serial) {
        serial.checked=true;
        serial.form.elements.qty.value=serial.form.querySelectorAll(':checked').length;
        serial.scrollIntoView({block:'center'});
      }
      status.textContent=value;
    }
    if (!count && box.dataset.scanner!=='place') {
      const saved=sessionStorage.getItem('work-pick');
      sessionStorage.removeItem('work-pick');
      if (saved && JSON.parse(saved)[0]===get('[data-jump]').value) selectSerial(JSON.parse(saved)[1]);
    }
    scan.onkeydown = e=>{if (e.key==='Enter'||(e.key==='Tab'&&scan.value)) { e.preventDefault();read(); }};
    box.querySelector('button').onclick=()=>read();
    box.querySelectorAll('[type=file]').forEach(i=>i.onchange=()=>{if (i.files[0]) read(i.files[0]);i.value='';});
  });

  const search = get('#work-search');
  if (!search) return;
  const q = search.elements.q, status = get('#voice-status');
  const run = () => search.requestSubmit(search.querySelector('[value=search]'));
  panel.querySelectorAll('[data-place]').forEach(b=>b.onclick=()=>{
    search.elements.location.value=b.dataset.place;
    if (!b.dataset.place) {
      q.value=[...search.querySelectorAll('.chip')].map(e=>e.textContent).join(' ');
    }
    run();
  });
  panel.querySelectorAll('.follow').forEach(b=>b.onclick=()=>{
    search.elements.context.value=b.closest('.answer').dataset.product;
    q.value='';search.elements.location.value='';
    status.textContent=search.elements.context.value;
    q.focus();
  });
  const clear=get('[data-clear]');
  if(clear) clear.onclick=()=>{ search.elements.context.value=''; clear.remove(); };
  panel.querySelectorAll('.speak').forEach(button=>button.onclick=()=>{
    if (!window.speechSynthesis) { status.textContent=tr('Servizio non disponibile. Riprova.');return; }
    const card=button.closest('.answer');
    const text=[...card.querySelectorAll('h2,.units,.spoken')].map(x=>x.textContent.trim()).join('. ');
    const lang=document.documentElement.lang;
    const voice=speechSynthesis.getVoices().find(v=>v.localService && v.lang.startsWith(lang));
    if(!voice) { button.textContent=tr('Voce locale assente'); return; }
    const speech=new SpeechSynthesisUtterance(text);
    speech.voice=voice; speech.lang=voice.lang;
    speechSynthesis.cancel();speechSynthesis.speak(speech);
  });
  const mic = get('.mic');
  if (!mic) return;
  const cancel = get('#stop-voice');
  let recorder,stream,timer,cancelled;
  function stop() {
    clearTimeout(timer);
    if(recorder?.state==='recording') recorder.stop();
    stream?.getTracks().forEach(t=>t.stop());
    mic.setAttribute('aria-pressed','false');
    cancel.hidden=true;
  }
  cancel.onclick=()=>{ cancelled=true;stop();status.textContent=''; };
  window.addEventListener('pagehide',cancel.onclick);
  mic.onclick=async()=>{
    if(recorder?.state==='recording') { stop();return; }
    cancelled=false;
    mic.disabled=true;
    try {
      stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:false,autoGainControl:false,noiseSuppression:false}});
      if(cancelled) { stop();return; }
      const chunks=[];
      recorder=new MediaRecorder(stream);
      recorder.ondataavailable=e=>chunks.push(e.data);
      recorder.onstop=async()=>{
        if (cancelled) return;
        stop();
        mic.disabled=true;
        status.textContent=tr('Trascrizione…');
        const body=new FormData();
        body.set('file',new Blob(chunks,{type:recorder.mimeType}),'voice');
        try {
          const data=await post(panel.dataset.voice,body);
          if (!cancelled) {q.value=data.text;status.textContent='';run();}
        } catch(e) {status.textContent=e.message;}
        finally {mic.disabled=false;}
      };
      recorder.start();
      mic.setAttribute('aria-pressed','true');
      cancel.hidden=false;
      status.textContent=tr('In ascolto. Tocca per terminare.');
      timer=setTimeout(stop,15000);
    } catch {stop();status.textContent=tr('Microfono non disponibile. Puoi digitare la ricerca.');}
    finally {mic.disabled=false;}
  };
})();
