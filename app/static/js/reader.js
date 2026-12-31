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
  mode.onchange = () => {
    help.textContent = mode.value === 'intake'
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
  async function photo(file) {
    const source = await createImageBitmap(file);
    try {
      const canvas = document.createElement('canvas');
      const scale = Math.min(1,2400/Math.max(source.width,source.height));
      canvas.width = source.width*scale;
      canvas.height = source.height*scale;
      canvas.getContext('2d').drawImage(source,0,0,canvas.width,canvas.height);
      return await new Promise(resolve => canvas.toBlob(resolve,'image/jpeg',.92));
    } finally { source.close(); }
  }
  async function read(file) {
    if (submit.disabled) return;
    if (!file && !code.value.trim()) return ready();
    const data = new FormData(form);
    submit.disabled = true;
    mode.disabled = code.readOnly = true;
    status.textContent = tr('Lettura in corso…');
    try {
      if (file) data.set('photo', await photo(file), 'code.jpg');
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
          if (mode.value !== 'intake') {
            submit.disabled = mode.disabled = code.readOnly = false;
            queueMicrotask(() => read(null));
            return;
          }
          status.textContent = tr('Verifica il codice, poi premi Leggi codice.');
        }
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
      submit.disabled = mode.disabled = code.readOnly = false;
      if (!file || code.value) ready();
    }
  }
  form.onsubmit = e => { e.preventDefault(); read(null); };
  for (const field of form.querySelectorAll('input[type=file]')) {
    field.onchange = () => { if (field.files.length) read(field.files[0]); field.value = ''; };
  }
  window.addEventListener('pageshow', ready);
})();
