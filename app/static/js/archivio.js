(() => {
  const search = document.querySelector('.catalog-search #query');
  if (search && 'ResizeObserver' in window) {
    const full = search.placeholder;
    const compact = search.getAttribute('aria-label');
    const short = search.form.querySelector('button[type=submit]').getAttribute('aria-label');
    search.title = full;
    new ResizeObserver(([entry]) => {
      const width = entry.contentRect.width;
      search.placeholder = width < 190 ? short : width < 300 ? compact : full;
    }).observe(search);
  }

  const sidebar = document.querySelector('#sidebar');
  const menu = document.querySelector('#nav-toggle');
  function toggle(open) {
    menu.setAttribute('aria-expanded', String(open));
    sidebar.classList.toggle('is-open', open);
  }
  menu?.addEventListener('click', () => toggle(!sidebar.classList.contains('is-open')));
  document.addEventListener('click', event => {
    const target = event.target;
    if (sidebar && !sidebar.contains(target) && !menu.contains(target)) toggle(false);
    const trigger = target.closest('[data-open]');
    if (trigger) document.getElementById(trigger.dataset.open).showModal();
    if (target.closest('[data-dismiss]')) target.closest('dialog').close();
    if (target.matches('dialog.sheet')) {
      const rect = target.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right ||
          event.clientY < rect.top || event.clientY > rect.bottom) target.close();
    }
  });
  document.addEventListener('keydown', event => {
    if (document.querySelector('dialog[open]')) return;
    if (event.key === 'Escape' && sidebar?.classList.contains('is-open')) {
      toggle(false);
      menu.focus();
    }
    const query = document.getElementById('query');
    if (query && event.key === '/' && !event.target.matches('input,textarea,select,[contenteditable]')) {
      event.preventDefault();
      query.focus();
    }
  });
  document.getElementById('scan')?.addEventListener('close', () => {
    const consent = document.getElementById('use-vision');
    if (consent) consent.checked = false;
  });
  const filters = document.getElementById('filter-panel');
  filters?.querySelector('.qty-filter').addEventListener('input', event => {
    const threshold = event.target.value;
    const visible = [...document.querySelectorAll('.stock-item')].filter(item =>
      threshold === '' || Number(item.dataset.qty) > Number(threshold));
    document.getElementById('filter-preview').textContent =
      visible.length + tr(' articoli corrispondenti su questa pagina');
  });
  filters?.addEventListener('close', () => {
    filters.querySelectorAll('input').forEach(field => { field.value = field.defaultValue; });
    filters.querySelector('.qty-filter').dispatchEvent(new Event('input'));
  });
  document.querySelectorAll('.stock-photo img').forEach(img => {
    const failed = () => { img.hidden = true; };
    img.addEventListener('error', failed);
    if (img.complete && !img.naturalWidth) failed();
  });
})();


(() => {
  const fold = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase(document.documentElement.lang).trim();
  const producer = document.getElementById('producer-search');
  if (producer) {
    const rows = [...document.querySelectorAll('tr[data-producer]')];
    const search = () => {
      const term = fold(producer.value);
      let shown = 0;
      for (const row of rows) {
        row.hidden = !fold(row.dataset.producer).includes(term);
        if (!row.hidden) shown++;
      }
      document.getElementById('producer-count').textContent = shown ?
        shown + tr(' produttori · Seleziona Vedi articoli per filtrare il magazzino.') : tr('Nessun produttore trovato.');
    };
    producer.addEventListener('input', search);
    producer.addEventListener('keydown', event => {
      const visible = rows.filter(row => !row.hidden);
      if (event.key === 'Enter' && visible.length === 1) visible[0].querySelector('.producer-link').click();
    });
    search();
  }
  document.querySelectorAll('[data-stock-form]').forEach(form => form.addEventListener('input', () => {
    const total = [...form.querySelectorAll('[type=number]')].reduce((n, input) => n + Number(input.value), 0);
    form.querySelector('output').value = String(total);
  }));

  const data = document.getElementById('category-data');
  if (!data) return;
  const nodes = JSON.parse(data.textContent).sort((a,b) => a.name.localeCompare(b.name, document.documentElement.lang, {numeric:true}));
  const index = new Map(nodes.map(n => [n.id, n]));
  const children = new Map();
  for (const n of nodes) {
    n.term = fold(n.path);
    n.label = fold(n.name);
    const parent = index.has(n.parent) ? n.parent : '';
    if (!children.has(parent)) children.set(parent, []);
    children.get(parent).push(n);
  }
  for (const panel of document.querySelectorAll('[data-category-nav]')) {
    const input = panel.querySelector('input');
    const tree = panel.querySelector('.category-tree');
    const hits = panel.querySelector('.category-hits');
    const status = panel.querySelector('[role=status]');
    const all = panel.querySelector('.category-all');
    const active = panel.dataset.selected;
    const parents = new Set();
    let node = index.get(active);
    while (node?.parent && !parents.has(node.parent)) {
      parents.add(node.parent);
      node = index.get(node.parent);
    }
    function link(n, full) {
      const a = document.createElement('a');
      const target = new URL(all.href);
      target.searchParams.set('category', n.id);
      a.href = target.href;
      a.textContent = full ? n.path : n.name;
      a.title = n.path;
      const count = document.createElement('small');
      count.textContent = n.count;
      a.append(count);
      if (active === n.id) a.setAttribute('aria-current','true');
      return a;
    }
    function build(parent, container) {
      for (const n of children.get(parent) || []) {
        const row = document.createElement('div');
        row.className = 'category-node';
        row.append(link(n, false));
        container.append(row);
        if (!children.has(n.id)) continue;
        const toggle = document.createElement('button');
        toggle.type = 'button';
        toggle.textContent = '›';
        const branch = document.createElement('div');
        branch.className = 'category-branch';
        const expand = open => {
          toggle.setAttribute('aria-expanded', String(open));
          toggle.setAttribute('aria-label', (open ? tr('Chiudi ') : tr('Espandi ')) + n.name);
          if (open && !branch.childElementCount) build(n.id, branch);
          branch.hidden = !open;
        };
        toggle.addEventListener('click', () => expand(branch.hidden));
        row.prepend(toggle);
        container.append(branch);
        expand(parents.has(n.id));
      }
    }
    build('', tree);
    const search = () => {
      const term = fold(input.value);
      tree.hidden = all.hidden = Boolean(term);
      hits.hidden = !term;
      hits.replaceChildren();
      status.textContent = '';
      if (!term) return;
      const parts = term.split(/\s+/);
      const results = nodes.filter(n => parts.every(part => n.term.includes(part)));
      const rank = n => n.label === term ? 0 : n.label.startsWith(term) ? 1 : n.label.includes(term) ? 2 : 3;
      results.sort((a,b) => rank(a) - rank(b));
      status.textContent = results.length ? (results.length > 12 ? tr('Prime 12 su ') : tr('Risultati · ')) + results.length :
        tr('Nessuna categoria trovata');
      for (const n of results.slice(0,12)) hits.append(link(n,true));
    };
    input.addEventListener('input', search);
    panel.addEventListener('keydown', event => {
      if (!input.value) return;
      const links = [...hits.querySelectorAll('a')];
      const pos = links.indexOf(event.target);
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        input.value = '';
        search();
        input.focus();
      } else if (event.key === 'Enter' && event.target === input && links.length) {
        event.preventDefault();
        links[0].click();
      } else if (['ArrowDown', 'ArrowUp'].includes(event.key) && links.length) {
        event.preventDefault();
        const next = pos + (event.key === 'ArrowDown' ? 1 : -1);
        (links[next] || input).focus();
      }
    });
  }
})();

document.addEventListener('click', event => {
  if (event.target.closest('[data-print]')) window.print();
});
document.addEventListener('submit', event => {
  if (event.defaultPrevented) return;
  let message = event.submitter?.dataset.ask;
  if (!message && event.target.matches('[data-stock-form], .inline-batch-quantity-form, #edit-batch form, .dispatch-form')) {
    const decreases = Array.from(event.target.querySelectorAll('input[type=number]'))
      .filter(field => Number(field.value) < Number(field.defaultValue));
    if (decreases.length) message = tr('Confermi lo scarico delle unità indicate?') + '\n' +
      decreases.map(field => field.defaultValue + ' → ' + field.value).join('\n');
  }
  if (message && !window.confirm(message)) event.preventDefault();
});

// Preserve labels when narrow lists reflow into cards. Use the same headings as the table.
(() => {
  for (const table of document.querySelectorAll('.table-wrap table')) {
    const titles = Array.from(table.tHead?.rows[0]?.cells || [], th => th.textContent.trim());
    for (const body of table.tBodies) for (const row of body.rows) {
      for (const cell of row.cells) {
        if (cell.colSpan === 1 && titles[cell.cellIndex]) cell.dataset.heading = titles[cell.cellIndex];
      }
    }
  }
  const actions = document.querySelectorAll('.icon-action[data-tip]');
  if (!actions.length) return;
  const tip = document.createElement('div');
  tip.id = 'list-tip';
  tip.setAttribute('role','tooltip');
  tip.hidden = true;
  document.body.append(tip);
  let timer, held, active;
  function hide() {
    clearTimeout(timer);
    active?.removeAttribute('aria-describedby');
    active = null;
    tip.hidden = true;
  }
  function show(button) {
    hide();
    active = button;
    tip.textContent = button.dataset.tip;
    tip.hidden = false;
    button.setAttribute('aria-describedby',tip.id);
    const rect = button.getBoundingClientRect();
    const x = rect.left + (rect.width - tip.offsetWidth) / 2;
    tip.style.left = Math.max(6, Math.min(innerWidth - tip.offsetWidth - 6, x)) + 'px';
    const y = rect.top - tip.offsetHeight - 8;
    tip.style.top = (y >= 6 ? y : rect.bottom + 8) + 'px';
  }
  for (const button of actions) {
    button.addEventListener('focus', () => show(button));
    button.addEventListener('blur',hide);
    button.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') show(button); });
    button.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') hide(); });
    button.addEventListener('contextmenu', e => { if (held === button) e.preventDefault(); });
    button.addEventListener('pointerdown', e => {
      held = null;
      if (e.pointerType !== 'touch') return;
      timer = setTimeout(() => { held = button; show(button); },450);
    });
    button.addEventListener('click', e => {
      if (held === button && e.detail) {
        e.preventDefault();
        e.stopImmediatePropagation();
        held = null;
      }
    },true);
  }
  document.addEventListener('pointerdown',hide,true);
  document.addEventListener('pointerup',() => clearTimeout(timer),true);
  document.addEventListener('pointercancel',hide,true);
  document.addEventListener('keydown',e => { if (e.key === 'Escape') hide(); });
  document.addEventListener('scroll',hide,true);
  window.addEventListener('resize',hide);
})();

(() => {
  const panel = document.querySelector('#featured');
  const list = document.querySelector('#inventory-list');
  if (!list) return;
  for (const bar of document.querySelectorAll('.meter progress')) bar.style.flexGrow = bar.value;
  const wide = matchMedia('(min-width:1200px)');
  function select(button) {
    list.querySelector('.selected')?.classList.remove('selected');
    button.closest('.stock-item').classList.add('selected');
    list.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
    button.setAttribute('aria-pressed','true');
    const template = document.getElementById('preview-' + button.dataset.stock);
    panel.replaceChildren(template.content.cloneNode(true));
  }
  if (panel) select(list.querySelector('.choose-item'));
  list.addEventListener('click', event => {
    const row = event.target.closest('.stock-item');
    if (!row || event.target.closest('.image-button,.stock-open,.bulk-choice')) return;
    const button = row.querySelector('.choose-item');
    if (panel && wide.matches && !row.classList.contains('selected')) select(button);
    else document.getElementById(button.dataset.stock).showModal();
  });
  document.getElementById('category-picker').addEventListener('close', () => {
    if (document.getElementById('filter-panel').open) document.getElementById('filter-panel').close();
  });
})();

(() => {
  const modal = document.getElementById('image-modal');
  if (!modal) return;
  const img = document.getElementById('image-modal-img');
  const viewport = document.getElementById('picture-view');
  const more = document.getElementById('picture-plus');
  const less = document.getElementById('picture-minus');
  let scale = 1;
  function zoom(value, x = viewport.clientWidth/2, y = viewport.clientHeight/2) {
    const next = Math.min(5, Math.max(1,value));
    const ratio = next / scale;
    const left = (viewport.scrollLeft + x)*ratio - x;
    const top = (viewport.scrollTop + y)*ratio - y;
    scale = next;
    img.style.width = img.style.height = scale*100 + '%';
    img.classList.toggle('magnified',scale > 1);
    less.disabled = scale === 1;
    more.disabled = scale === 5;
    viewport.scrollTo(left,top);
  }
  more.onclick = () => zoom(scale+1);
  less.onclick = () => zoom(scale-1);
  document.getElementById('picture-fit').onclick = () => zoom(1);
  img.onclick = event => {
    const box = viewport.getBoundingClientRect();
    zoom(scale > 1 ? 1 : 2,event.clientX-box.left,event.clientY-box.top);
  };
  document.addEventListener('click', event => {
    const trigger = event.target.closest('[data-image-src]');
    if (!trigger) return;
    const source = trigger.querySelector('img');
    img.src = trigger.dataset.imageSrc;
    img.alt = trigger.dataset.imageAlt || source?.alt || tr('Foto prodotto');
    document.getElementById('picture-title').textContent = img.alt;
    modal.showModal();
    zoom(1);
  });
  modal.addEventListener('close', () => { if (!modal.open) img.removeAttribute('src'); });
  modal.addEventListener('click', event => { if (event.target === modal) modal.close(); });
  document.addEventListener('error', event => {
    if (event.target.matches?.('.stock-photo img')) event.target.hidden = true;
  }, true);
})();

// Android WebView cannot download a blob URL through DownloadManager.
// The host only accepts writes to a document explicitly chosen in the system dialog.
if(window.StoreDocument && navigator.userAgent.includes('StoreOrganizerMobile/1')){
  let exporting=false;
  window.saveOnDevice=(blob,name)=>{
    if(exporting)return;
    exporting=true;
    let offset=0;
    const channel=window.StoreDocument;
    channel.onmessage=async e=>{
      if(e.data==='next'){
        try{
          const bytes=new Uint8Array(await blob.slice(offset,offset+65536).arrayBuffer());
          let text='';
          for(let i=0;i<bytes.length;i+=8192)text+=String.fromCharCode(...bytes.subarray(i,i+8192));
          offset+=bytes.length;
          channel.postMessage('data:'+btoa(text));
        }catch{channel.postMessage('error');}
      }else{
        exporting=false;
        channel.onmessage=null;
        if(e.data==='error')alert(tr('Riprova.'));
      }
    };
    channel.postMessage('save:'+blob.size+':'+name.slice(0,180));
  };
}
