// Local document only. Never import scripts, cookies, user data or a live URL into the demo.
const $ = s => document.querySelector(s);
const all = s => [...document.querySelectorAll(s)];
const put = (s, v) => all(s).forEach((el, i) => { el.textContent = v[i]; });
const languages = Object.keys(packs);
let locale, system, base, pack, view, lots, site, query, category, minimum, grid;
function native(action, value = '') {
  location.href = 'storelocal://' + action + '?v=' + encodeURIComponent(value);
}

window.boot = function(config) {
  base = config.server || '';
  locale = languages.includes(config.language) ? config.language : 'auto';
  system = languages.includes(config.system) ? config.system : 'en';
  welcome();
};

function translate() {
  const language = locale === 'auto' ? system : locale;
  document.documentElement.lang = language;
  pack = packs[language];
}

function valid(input) {
  if (!/^https:\/\/[^/?#\\@\s%]+\/?$/i.test(input)) return false;
  try { const u = new URL(input); return !!u.hostname && u.port !== '0'; }
  catch { return false; }
}

function welcome(address = base) {
  translate();
  document.body.className = 'guest';
  document.body.innerHTML = pack.views.welcome;
  view = 'welcome';
  lots = null;
  $('#locale').value = locale;
  $('#return').hidden = !base;
  $('#target').value = address;
  $('#target').oninput = () => {
    const value = $('#target').value.trim();
    $('#connect').disabled = !valid(value);
    $('#invalid').hidden = !value || value === 'https://' || valid(value);
  };
  $('#target').oninput();
  for (const id of ['demo','about']) {
    const button = $('#' + id);
    button.setAttribute('aria-label', pack.t[id === 'demo' ? 'demo' : 'about_title']);
  }
  scrollTo(0,0);
}

function reset() {
  lots = pack.lots.map(lot => ({...lot}));
  site = 0;
  grid = false;
  query = category = minimum = '';
  show('catalog');
}
const state = lot => !lot.qty ? 'empty' : lot.qty <= 3 ? 'low' : 'ok';
const current = () => lots.filter(lot => lot.site === site);
const total = rows => rows.reduce((a,b) => a+b.qty, 0);
function status(el, lot) {
  const s = state(lot);
  el.classList.remove('ok','low','empty');
  el.classList.add(s);
  el.textContent = pack.t[{ok:'Disponibile',low:'Scorta bassa',empty:'Esaurito'}[s]];
}

function preview(lot) {
  const panel = $('#featured');
  panel.replaceChildren();
  panel.hidden = !lot;
  if (!lot) return;
  const i = lots.indexOf(lot);
  panel.append($('#preview-stock-'+(i+1)).content.cloneNode(true));
  panel.querySelector('.stock-balance b').textContent = lot.qty;
  const bar = panel.querySelector('.distribution progress');
  if (bar) {
    bar.max = lot.qty || 1;
    bar.value = lot.qty;
    bar.parentElement.lastChild.textContent = lot.qty;
  }
  all('.stock-line').forEach((row,n)=>row.classList.toggle('selected',n===i));
}
function filter() {
  const term = query.trim().toLowerCase();
  const shown = [];
  all('.stock-line').forEach((row,i) => {
    const lot = lots[i];
    row.hidden = lot.site !== site || category && lot.cat !== category ||
      minimum !== '' && lot.qty <= Number(minimum) ||
      ![lot.id, lot.name, lot.code, lot.place, lot.cat].some(v=>v.toLowerCase().includes(term));
    if (!row.hidden) shown.push(lot);
  });
  preview(shown[0]);
  const units = total(shown);
  const counts = ['ok','low','empty'].map(s=>shown.filter(lot=>state(lot)===s).length);
  put('.stock-metrics strong', [shown.length, units, counts[1], counts[2]]);
  all('.meter progress').forEach((p,i)=>{ p.max=shown.length || 1; p.value=counts[i]; });
  $('#sample-empty').hidden = !!shown.length;
  $('.stock-footer').firstChild.textContent = pack.t.demo_stock + ' · ' + units;
}

function catalog() {
  const list = $('#inventory-list');
  if (grid) list.className = 'stock-grid';
  $('.stock-head').hidden = grid;
  $('.stock-footer').hidden = grid;
  const empty = document.createElement('p');
  empty.id = 'sample-empty';
  empty.textContent = pack.t.demo_empty;
  list.after(empty);
  $('#query').value = query;
  $('.qty-filter').value = minimum;
  $('#query').oninput = e => { query=e.target.value; filter(); };
  const nav = $('#category-picker .category-tree');
  for (const lot of current()) {
    const link = document.createElement('a');
    link.className = 'category-all';
    link.textContent = lot.cat;
    link.href = '#index?category='+encodeURIComponent(lot.cat);
    nav.append(link);
  }
  $('#category-picker input').oninput = e => {
    for (const link of nav.children) link.hidden = !link.textContent.toLowerCase().includes(e.target.value.toLowerCase());
  };
  if (category) $('.catalog-tools [data-open="category-picker"] span').textContent = category;
  all('.stock-line').forEach((row,i) => {
    const lot = lots[i];
    row.dataset.qty = lot.qty;
    row.querySelector('.choose-item b').textContent = lot.qty;
    status(row.querySelector('.availability'), lot);
    const dialog = $('#stock-'+(i+1));
    const input = dialog.querySelector('input[type=number]');
    input.value = lot.qty;
    input.max = 999;
    input.oninput = () => { dialog.querySelector('output').value = input.value; };
    input.oninput();
    const summary = dialog.querySelector('.stock-summary strong');
    summary.textContent = summary.textContent.replace(/\d+/, lot.qty);
    const stepper = document.createElement('span');
    stepper.className = 'sample-stepper';
    input.before(stepper);
    for (const step of [-1,1]) {
      const button = document.createElement('button');
      button.type='button';
      button.textContent=step < 0 ? '−' : '+';
      button.setAttribute('aria-label', (step < 0 ? pack.t.demo_remove : pack.t.demo_add)+' '+lot.id);
      button.onclick = () => { input.stepUp(step); input.oninput(); };
      stepper.append(button);
      if (step < 0) stepper.append(input);
    }
  });
  filter();
}

function reports() {
  const rows = current(), units = total(rows);
  const counts = ['ok','low','empty'].map(s=>rows.filter(lot=>state(lot)===s).length);
  const [ok,low,empty] = counts;
  put('.ov-kpis strong', [rows.length, units, low, empty]);
  put('.ov-key b', counts);
  put('.report-kpi strong', [rows.length,units,rows.length,empty,low,0]);
  put('.stock-bar[href*="stock="] strong', counts);
  all('.stock-bar[href*="stock="] progress').forEach((el,i)=>{el.value=counts[i];});
  const sorted = rows.slice().sort((a,b)=>b.qty-a.qty);
  all('.stock-bar[href*="place="],.ov-bar').forEach((row,i)=>{
    const lot = sorted[i];
    row.querySelector('span').textContent = lot.place;
    row.querySelector('b,strong').textContent = lot.qty;
    row.querySelector('progress').max = units || 1;
    row.querySelector('progress').value = lot.qty;
    row.href = '#warehouse?place='+lot.place;
  });
  all('.warehouse tbody tr').forEach((row,i)=>{
    const lot = lots[i];
    row.hidden = lot.site !== site;
    row.querySelector('.qty-total').textContent = lot.qty;
    const label=row.querySelector('.lot-line b');
    label.textContent = label.textContent.replace(/\d+/,lot.qty);
    status(row.querySelector('.stock-state'),lot);
  });
  const hint = $('.report-grid h3 + .hint');
  if (hint) hint.textContent = hint.textContent.replace(/\b16\b/,units);
  const ring = $('.ov-ring');
  if (ring) {
    ring.style.setProperty('--green', 100*ok/rows.length+'%');
    ring.style.setProperty('--amber', 100*(ok+low)/rows.length+'%');
    if (low+empty) $('.ov-panel:last-child p').textContent =
      rows.filter(lot=>state(lot)!=='ok').map(lot=>lot.name+' · '+lot.qty).join(' / ');
  }
}

function show(name) {
  view = name;
  const setup = document.createElement('template');
  setup.innerHTML = pack.views.welcome;
  document.body.className='signed demo-mode';
  document.body.innerHTML = pack.views.chrome + setup.content.querySelector('#controls').innerHTML + pack.views[name];
  $('#sidebar').prepend(setup.content.querySelector('.locale'));
  $('#locale').value=locale;
  $('#site').value=site;
  $('.depot-phone').textContent=$('#site').selectedOptions[0].textContent;
  for (const link of all('.phone-tabs a,#sidebar a')) {
    if (link.hash==='#'+(view==='catalog'?'index':view)) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
  if (view==='catalog') catalog(); else reports();
  scrollTo(0,0);
}

document.addEventListener('change', e => {
  if (e.target.id==='site') {
    site=Number(e.target.value);
    category='';
    show(view);
  } else if (e.target.id==='locale') {
    locale=e.target.value;
    native('language',locale);
    translate();
    if (view==='welcome') welcome($('#target').value);
    else {
      lots=pack.lots.map((lot,i)=>({...lot,qty:lots[i].qty}));
      category='';
      show(view);
    }
  }
});

document.addEventListener('submit', e => {
  e.preventDefault();
  if (e.target.id==='setup') {
    const address=$('#target').value.trim();
    if (valid(address)) native('connect',address);
  } else if (e.target.id==='search') {
    minimum=$('.qty-filter').value;
    $('#filter-panel').close();
    $('#query').blur();
    filter();
  } else if (e.target.matches('.quick-quantity')) {
    const i=Number(e.target.closest('dialog').id.slice(6))-1;
    const value=Number(e.target.elements.quantity.value);
    if (Number.isInteger(value) && value>=0 && value<=999 && lots[i].site===site) {
      lots[i].qty=value;
      show('catalog');
    }
  }
});

function menu(open) {
  $('#sidebar').classList.toggle('is-open',open);
  $('#nav-toggle').setAttribute('aria-expanded',open);
}
function remoteOnly() {
  $('#sample-message')?.remove();
  const msg=document.createElement('div');
  msg.id='sample-message';
  msg.setAttribute('role','status');
  msg.textContent=pack.t.serverOnly;
  document.body.append(msg);
  setTimeout(()=>msg.remove(),3200);
}
function detail(i) {
  if (!lots[i] || lots[i].site!==site) return;
  if (view!=='catalog') show('catalog');
  $('#stock-'+(i+1)).showModal();
}
document.addEventListener('click', e => {
  const el=e.target.closest('a,button');
  if (!el || (el.type==='submit' && el.form)) return;
  e.preventDefault();
  if (el.id==='about' || el.hash==='#docs_index') return native('about');
  if (el.id==='return') return native('close');
  if (el.id==='demo' || el.id==='reset') return reset();
  if (el.id==='exit') return welcome();
  if (view==='welcome' || el.closest('.sample-stepper')) return;
  if (el.id==='nav-toggle' || el.matches('.avatar')) return menu(!$('#sidebar').classList.contains('is-open'));
  menu(false);
  if (el.hasAttribute('data-dismiss')) return el.closest('dialog').close();
  if (el.dataset.stock) preview(lots[all('.choose-item').indexOf(el)]);
  const id=el.dataset.open || el.dataset.stock;
  if (id && document.getElementById(id)?.tagName==='DIALOG') {
    $('dialog[open]')?.close();
    return document.getElementById(id).showModal();
  }
  if (el.closest('.stock-line')) return detail(all('.stock-line').indexOf(el.closest('.stock-line')));
  const [dest,part]=(el.hash || '').slice(1).split('?');
  const args=new URLSearchParams(part);
  if (part?.endsWith('#transfer')) return remoteOnly();
  if (dest==='article_detail') return detail(lots.findIndex(l=>l.id===args.get('barcode')));
  if (dest==='batch_detail') return detail(Number(args.get('batch_id'))-1);
  if (dest==='index') {
    if (el.matches('#filter-panel > a')) minimum=category=query='';
    if (args.has('view')) grid=args.get('view')==='grid';
    if (args.has('category')) category=args.get('category');
    return show('catalog');
  }
  if (dest==='overview') return show(dest);
  if (dest==='warehouse') {
    show(dest);
    if (part) {
      all('.warehouse tbody tr').forEach((row,i)=>{
        if (args.has('place') && lots[i].place!==args.get('place') ||
            args.has('stock') && state(lots[i])!==args.get('stock')) row.hidden=true;
      });
      $('.warehouse .table-wrap').scrollIntoView();
    }
    return;
  }
  remoteOnly();
});
window.localBack = function() {
  if ($('dialog[open]')) $('dialog[open]').close();
  else if ($('#sidebar.is-open')) menu(false);
  else if (view==='welcome') native('close');
  else if (view!=='catalog') show('catalog');
  else welcome();
};
