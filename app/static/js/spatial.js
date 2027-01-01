/* Shared, read-only inventory explorer. Write operations live only in Mapper. */
window.spatial = (() => {
  const $ = id => document.getElementById(id);
  const config = $('spatial').dataset, where = $('where'), search = $('work-search');
  const labels = new Map(Array.from(where.options, o => [o.value, o.text]));
  const status = text => { $('spatial-status').textContent = text; };
  const error = e => status(e.message || tr('Riprova.'));
  const make = (tag, text, cls='') => {
    const n = document.createElement(tag); n.textContent = text; n.className = cls; return n;
  };
  function link(label, url) {
    const a=make('a',label+' ↗'); a.href=url; return a;
  }
  async function api(endpoint, data, method=data?'POST':'GET') {
    const r=await fetch(new URL(endpoint, new URL(config.api,location.href)), {
      method, headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content,
        'Content-Type':'application/json'}, body:data?JSON.stringify(data):undefined
    });
    const kind=r.headers.get('Content-Type') || '';
    if (r.ok && kind.includes('model/gltf-binary')) return r.blob();
    if (!kind.includes('application/json')) throw Error(tr('Riprova.'));
    const value=await r.json();
    if (!r.ok) throw Error(value.error || tr('Riprova.'));
    return value;
  }
  let matches={}, selected=[], query=0, serial=0;
  function show(places) {
    selected=places;
    const root=$('contents'); root.replaceChildren();
    for(const place of places) {
      const card=make('section','','card'), head=make('div','','rail');
      card.dataset.uid=place.uid;
      head.append(link(place.label,place.url),make('strong',place.units+' '+tr('pz')));
      for(const [module,title] of [['mapper','3D Mapper'],['ar',tr('Magazzino AR')],['count',tr('Inventario guidato')]]) {
        if(config[module] && !location.pathname.endsWith('/'+module))
          head.append(link(title,config[module]+(module==='count'?'?place=':'?ref=')+encodeURIComponent(place.uid)));
      }
      card.append(head);
      if(!place.items.length) card.append(make('p',tr('Nessuna giacenza')));
      for(const item of place.items) {
        const row=make('div','','sp-item');
        if(matches[place.uid]?.includes(item.code)) row.classList.add('match');
        if(item.image) {const img=make('img','');img.alt='';img.src=item.image;row.append(img);}
        const info=make('div','');
        info.append(link(item.name,item.url),make('small',item.code+' · '+tr('Lotti')+' '+
          item.batches.map(b=>(b.code || '#'+b.id)+' × '+b.units).join(' · ')));
        row.append(info,make('strong',String(item.units)));card.append(row);
      }
      root.append(card);
    }
  }
  async function choose(code) {
    const id=++serial;
    if(!code) {show([]);return;}
    const {results:[p]}=await api('resolve',{codes:[code]});
    if(id!==serial)return;
    if(!p) {show([]);status(tr('Codice ubicazione assente o ambiguo. Scansiona l’etichetta della destinazione.'));return;}
    where.value=p.uid;
    status('');show([p]);s.pick(p);
  }
  const pick=()=>choose(where.value).catch(error);
  where.onchange=pick; $('open-place').onclick=pick;
  async function find() {
    const id=++query, q=search.elements.q.value.trim();
    const res=q?(await api('find',{q})).matches:{};
    if(id!==query)return;
    matches=res;
    const output=$('results');output.replaceChildren();
    if(q&&!Object.keys(res).length)output.append(make('span',tr('Nessuna giacenza')));
    for(const uid of Object.keys(res)) {
      const b=make('button',labels.get(uid),'secondary');
      b.onclick=()=>choose(uid).catch(error);output.append(b);
    }
    show(selected);s.highlight(res);
  }
  search.onsubmit=e=>{e.preventDefault();find().catch(error);};
  search.elements.q.oninput=e=>{if(!e.target.value)find().catch(error);};
  const s={$,make,config,where,labels,api,status,error,show,choose,pick:()=>{},highlight:()=>{},
    hit:(uid,code)=>code?matches[uid]?.includes(code):!!matches[uid], async init(){
      if(search.elements.q.value) await find();
      if(config.ref) await choose(config.ref);
    }};
  return s;
})();
