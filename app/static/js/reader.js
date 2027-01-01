(() => {
  const form = document.getElementById('reader');
  const code = form.elements.code;
  const mode = form.elements.mode;
  const tab = document.getElementById('reader-tab');
  const status = document.getElementById('reader-result');
  const help = document.getElementById('reader-hint');
  const submit = form.querySelector('button[type=submit]');
  const csrf = document.querySelector('meta[name=csrf-token]').content;
  tab.checked = localStorage.getItem('reader-tab') === '1';
  function ready() { code.focus(); code.select(); }
  tab.onchange = () => { localStorage.setItem('reader-tab', tab.checked ? '1' : '0'); ready(); };
  const isShop = () => mode.selectedOptions[0].hasAttribute('data-market');
  let wasShop = isShop();
  mode.onchange = () => {
    if (mode.value !== 'dispatch' && window.leaveDispatch && !window.leaveDispatch()) {
      mode.value = 'dispatch';
      return;
    }
    if (!wasShop || !isShop()) code.value = '';
    wasShop = isShop();
    status.textContent = '';
    help.textContent = mode.value === 'dispatch'
      ? tr('Scansiona i prodotti e scegli i lotti. Nessuno scarico fino alla conferma.')
      : isShop()
      ? tr('Inserisci un PN o un codice a barre. Solo il catalogo scelto riceve il codice. Per un PN verifica il prodotto e conferma l’importazione.')
      : mode.value === 'intake'
      ? tr('Se il codice è nuovo, vengono interrogati i provider attivi. Una scheda trovata viene salvata automaticamente.')
      : tr('Consultazione locale. I QR di lotti e ubicazioni sono riconosciuti automaticamente.');
    ready();
  };
  code.addEventListener('keydown', e => {
    if (e.key === 'Tab' && !e.shiftKey && tab.checked && code.value.trim()) {
      e.preventDefault();
      form.requestSubmit();
    }
  });
  code.addEventListener('input', () => { status.textContent = ''; });
  if(navigator.userAgent.includes('StoreOrganizerMobile/1')){
    document.getElementById('device-scan').hidden=false;
    window.storeScan=value=>{
      if(submit.disabled||typeof value!=='string'||value.length>4096||!value.trim())return;
      code.value=value;
      status.textContent='';
      if(['local','place','batch'].includes(mode.value))form.requestSubmit();
      else ready(); // Explicit submission before dispatch or external lookups.
    };
  }
  function review(result) {
    const title = document.createElement('strong');
    title.textContent = mode.selectedOptions[0].textContent.trim() + ' · ' + code.value.trim();
    const message = document.createElement('p');
    message.textContent = result.error;
    status.replaceChildren(title, message);
    function link(url, label) {
      const a = document.createElement('a');
      a.href = url;
      a.textContent = label;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      return a;
    }
    function action(text, run) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'secondary';
      button.textContent = text;
      button.onclick = run;
      return button;
    }
    for (const product of result.products) {
      const row = document.createElement('p');
      row.className = 'actions-row';
      row.append(link(product.url,product.name+' ↗'),
        action(tr('Conferma e importa'), () => read(null,product.url,true,product.proof)));
      status.append(row);
    }
    const search = document.createElement('p');
    search.append(link(result.market_url,tr('Apri ricerca nel catalogo')+' ↗'));
    status.append(search);
    if (result.public) {
      const label = document.createElement('label');
      label.textContent = tr('Incolla il link di condivisione del prodotto');
      const input = document.createElement('input');
      input.type = 'text';
      input.maxLength = 4096;
      label.append(input);
      const load = () => input.value.trim() ? read(null,input.value.trim()) : input.focus();
      input.onkeydown = event => {
        if (event.key === 'Enter') { event.preventDefault(); load(); }
      };
      status.append(label,action(tr('Verifica scheda'),load));
    }
    status.append(' ',link(form.dataset.new,tr('Nuovo articolo')));
  }
  async function read(file, productLink='', confirmed=false, proof='') {
    if (submit.disabled) return;
    if (!file && !code.value.trim()) return ready();
    const data = new FormData(form);
    if (productLink) data.set('product_link',productLink);
    if (proof) data.set('api_proof', proof);
    if (confirmed) data.set('confirm_product',code.value.trim());
    const dispatchPanel = document.getElementById('dispatch');
    if (dispatchPanel) dispatchPanel.inert = true;
    submit.disabled = true;
    mode.disabled = code.readOnly = true;
    status.textContent = tr('Lettura in corso…');
    try {
      if (file) data.set('photo', await window.scanPhoto(file), 'code.jpg');
      const response = await fetch(form.action,{method:'POST', headers:{'X-CSRFToken':csrf},body:data});
      const result = await response.json();
      if (result.choices) {
        code.value = '';
        status.textContent = tr('Seleziona un codice, poi premi Leggi codice.');
        for (const value of result.choices) {
          const item = document.createElement('button');
          item.className = 'reader-choice';
          item.type = 'button';
          item.textContent = value;
          item.onclick = () => { code.value = value; ready(); };
          status.append(item);
        }
        if (result.choices.length === 1) {
          code.value = result.choices[0];
          if (!result.review && mode.value !== 'intake') {
            submit.disabled = mode.disabled = code.readOnly = false;
            queueMicrotask(() => read(null));
            return;
          }
          status.textContent = tr('Verifica il codice, poi premi Leggi codice.');
        }
      } else if (result.market_url) {
        review(result);
      } else if (result.dispatch) {
        window.pickDispatch(status,result.dispatch);
      } else if (result.matches) {
        window.showCodeMatches(status, result);
      } else if (result.target) {
        location.assign(result.target);
      } else if (result.found || result.manual_required) {
        sessionStorage.setItem('storeOrganizerLookupResult',JSON.stringify({payload:result,ok:response.ok}));
        location.assign(form.dataset.new);
      } else {
        status.textContent = result.error || tr('Codice non riconosciuto.');
        if (result.search) {
          const link = document.createElement('a');
          link.href = result.search;
          link.textContent = tr('Cerca anche tra lotti e seriali');
          status.append(' ',link);
        }
      }
    } catch {
      status.textContent = tr('Lettura non riuscita. Controlla immagine, sessione e connessione.');
    } finally {
      if (dispatchPanel) dispatchPanel.inert = false;
      submit.disabled = mode.disabled = code.readOnly = false;
      if (isShop() && status.textContent) {
        // Keep the first result visible on small screens without reopening the keyboard.
        if (document.activeElement === code) code.blur();
        requestAnimationFrame(() => {
          const box = status.getBoundingClientRect();
          const height = window.visualViewport?.height || innerHeight;
          if (box.top < 0 || box.top + Math.min(box.height, 180) > height) {
            status.scrollIntoView({block:'start'});
          }
        });
      } else if (!file || code.value) ready();
    }
  }
  form.onsubmit = e => { e.preventDefault(); read(null); };
  for (const field of form.querySelectorAll('input[type=file]')) {
    field.onchange = () => { if (field.files.length) read(field.files[0]); field.value = ''; };
  }
  if (mode.value === 'dispatch') {
    mode.onchange();
    if (form.dataset.item) { code.value=form.dataset.item;read(null); }
  }
  window.addEventListener('pageshow', () => { if (!status.textContent) ready(); });
})();
