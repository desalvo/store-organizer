(() => {
  const byId = id => document.getElementById(id);
  const {profiles, selected} = JSON.parse(byId('print-data').textContent);
  const form = byId('print-options'), f = form.elements;
  const picker = byId('print-picker'), search = byId('print-search');
  const error = byId('print-error'), image = byId('proof-img');
  const buttons = [...document.querySelectorAll('[data-export]')];
  const queue = new Map(), prefKey = 'store:label:v1';
  const kinds = {article:tr('Articolo'), location:tr('Ubicazione'), batch:tr('Lotto')};
  let current, hits = [], previewTimer, searchTimer, serial = 0, searchId = 0, shareFile;
  let exporting = false;
  function sizePreset() {
    const chosen = profiles[f.printer.value].sizes[f.roll.value];
    if (chosen) [f.width.value, f.height.value] = chosen;
    else f.width.focus();
  }
  function loadPrinter() {
    const p = profiles[f.printer.value];
    f.dpi.replaceChildren(...p.dpi.map(d => new Option(d+' dpi', d)));
    f.roll.replaceChildren(...p.sizes.map(([w,h,label],i) =>
      new Option([w+' × '+h+' mm',label && tr(label)].filter(Boolean).join(' · '), i)),new Option(tr('Personalizzato'), 'custom'));
    [f.width.min,f.width.max] = p.widths;
    f.margin.value = p.margin;
    sizePreset();
    buttons[2].hidden = f.printer.value !== 'zebra';
    const niimbot = ['b3s','niimbot'].includes(f.printer.value);
    byId('guide-title').textContent = niimbot ? tr('Stampa con NIIMBOT') : tr('Prima della stampa');
    const instructions = {
      b3s:tr('Apri il PNG nell’app NIIMBOT e scegli lo stesso rotolo. Mantieni i bordi bianchi e prova una copia via Bluetooth.'),
      zebra:tr('Invia il file ZPL con un programma compatibile, dopo aver verificato risoluzione e calibrazione del supporto.')
    };
    byId('print-hint').textContent = instructions[f.printer.value === 'niimbot' ? 'b3s' : f.printer.value] ||
      tr('Scegli un rotolo compatibile con il modello. Stampa il PDF con il driver al 100%, senza adattamento alla pagina.');
  }
  function matchRoll() {
    const i = profiles[f.printer.value].sizes.findIndex(([w,h]) => w === +f.width.value && h === +f.height.value);
    f.roll.value = i < 0 ? 'custom' : i;
  }
  function restore() {
    let saved;
    try { saved = JSON.parse(localStorage.getItem(prefKey)); } catch {}
    if (saved && Object.hasOwn(profiles, saved.printer)) f.printer.value = saved.printer;
    loadPrinter();
    if (saved?.printer === f.printer.value) {
      for (const key of ['dpi','width','height','margin','symbol']) f[key].value = saved[key];
      if (!f.symbol.value) f.symbol.value = 'qr';
      f.flip.checked = saved.flip === '1';
      matchRoll();
    }
  }
  function entry(row, active, click) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'queue-item';
    button.setAttribute('aria-pressed',active);
    const caption = document.createElement('small');
    caption.textContent = [kinds[row.item.split(':')[0]],row.reference].filter(Boolean).join(' · ');
    button.append((active ? '✓ ' : '') + row.title,caption);
    button.onclick = click;
    return button;
  }
  function refreshQueue() {
    if (!queue.has(current)) current = queue.keys().next().value;
    byId('empty-queue').hidden = !!queue.size;
    const onlyArticles = [...queue.keys()].every(key => key.startsWith('article:'));
    byId('queue-size').textContent = queue.size + (onlyArticles ?
      (queue.size === 1 ? tr(' articolo') : tr(' articoli')) : (queue.size === 1 ? tr(' scheda') : tr(' schede')));
    const container = byId('print-queue');
    container.replaceChildren();
    for (const row of queue.values()) {
      const line = document.createElement('div'), remove = document.createElement('button');
      line.className = 'queue-entry';
      remove.className = 'queue-remove';
      remove.setAttribute('aria-label',tr('Rimuovi ') + row.title);
      remove.textContent = '×';
      remove.onclick = () => { queue.delete(row.item); refreshQueue(); };
      if (row.image_url?.startsWith('/uploads/article-images/')) {
        const zoom = document.createElement('button'), thumb = document.createElement('img');
        zoom.className = 'image-button';
        zoom.type = 'button';
        zoom.dataset.imageSrc = thumb.src = row.image_url;
        zoom.dataset.imageAlt = thumb.alt = row.title;
        zoom.setAttribute('aria-label',tr('Ingrandisci ') + row.title);
        zoom.append(thumb);
        line.append(zoom);
      }
      line.append(entry(row,current === row.item,() => { current = row.item; refreshQueue(); }),remove);
      container.append(line);
    }
    preview();
  }
  function results() {
    byId('pick-info').textContent = queue.size+tr(' di 50 selezionate · ') +
      (hits.length === 25 ? tr('Primi 25 risultati, affina la ricerca.') : hits.length+tr(' risultati'));
    byId('pick-results').replaceChildren(...hits.map(row => {
      const chosen = queue.has(row.item);
      const button = entry(row, chosen, () => {
        if (chosen) queue.delete(row.item);
        else { queue.set(row.item,row); current = row.item; }
        results();
        refreshQueue();
        byId('pick-results').children[hits.indexOf(row)]?.focus({preventScroll:true});
      });
      button.disabled = !chosen && queue.size >= 50;
      return button;
    }));
  }
  function lookup() {
    const version = ++searchId;
    clearTimeout(searchTimer);
    byId('pick-results').replaceChildren();
    byId('pick-info').textContent = tr('Ricerca…');
    searchTimer = setTimeout(async () => {
      try {
        const response = await fetch(search.action + '?' + new URLSearchParams(new FormData(search)));
        if (!response.ok) throw Error();
        const data = await response.json();
        if (version === searchId) { hits = data; results(); }
      } catch {
        if (version === searchId) byId('pick-info').textContent = tr('Ricerca non riuscita. Controlla la sessione.');
      }
    },180);
  }
  byId('pick-label').onclick = () => { picker.showModal(); search.elements.q.focus(); lookup(); };
  search.oninput = lookup;
  search.onsubmit = e => { e.preventDefault(); lookup(); };
  async function generate(format) {
    const data = new FormData(form);
    data.set('format',format);
    if (format === 'preview') { data.set('copies','1'); data.append('item',current); }
    else for (const item of queue.keys()) data.append('item',item);
    const response = await fetch(form.action,{method:'POST',body:data});
    if (response.redirected) throw Error(tr('Sessione scaduta. Accedi di nuovo.'));
    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      throw Error(result.error || tr('Esportazione non riuscita. Controlla la sessione e le misure.'));
    }
    return response;
  }
  function preview() {
    const version = ++serial;
    clearTimeout(previewTimer);
    error.textContent = byId('print-size').textContent = byId('print-value').textContent = '';
    image.hidden = byId('share-label').hidden = true;
    byId('proof-empty').hidden = false;
    byId('proof-empty').textContent = current ? tr('Preparazione…') : tr('Nessuna etichetta selezionata');
    buttons.forEach(b => b.disabled = true);
    const count = queue.size * +f.copies.value;
    const symbol = {qr:'QR',dm:'Data Matrix','128':'Code 128'}[f.symbol.value];
    const mm = f.width.value+' × '+f.height.value+' mm';
    byId('summary-roll').textContent = tr(profiles[f.printer.value].name)+' · '+mm;
    byId('summary-symbol').textContent = symbol+' · '+f.copies.value+(+f.copies.value === 1 ? tr(' copia') : tr(' copie'));
    byId('ruler-width').textContent = f.width.value+' mm';
    byId('ruler-height').textContent = f.height.value+' mm';
    byId('png-label').textContent = count > 1 ? tr('PNG in ZIP') : tr('Scarica PNG');
    byId('print-count').textContent = count === 1 ? tr('1 etichetta') : count + tr(' etichette');
    if (!current) return;
    if (!form.checkValidity() || count > 50) {
      byId('proof-empty').textContent = tr('Controlla i valori');
      error.textContent = count > 50 ? tr('Riduci le copie o la selezione a 50 etichette.') : tr('Verifica misure e copie.');
      return;
    }
    previewTimer = setTimeout(async () => {
      try {
        const result = await (await generate('preview')).json();
        if (version !== serial) return;
        image.src = result.image;
        image.hidden = false;
        byId('proof-empty').hidden = true;
        byId('print-size').textContent = mm+' · PNG '+result.size.join(' × ')+tr(' px · ')+result.png_dpi+tr(' dpi · ')+symbol;
        byId('print-value').textContent = result.payload;
        buttons.forEach(b => b.disabled = exporting);
        const prefs = {};
        for (const key of ['printer','dpi','width','height','margin','symbol','flip']) prefs[key] = new FormData(form).get(key);
        try { localStorage.setItem(prefKey,JSON.stringify(prefs)); } catch {}
        if (count === 1 && navigator.share && navigator.canShare) {
          const bytes = Uint8Array.from(atob(result.image.split(',')[1]), c => c.charCodeAt(0));
          shareFile = new File([bytes],result.filename,{type:'image/png'});
          byId('share-label').hidden = !navigator.canShare({files:[shareFile]});
        }
      } catch (e) {
        if (version === serial) { error.textContent = e.message; byId('proof-empty').textContent = tr('Anteprima non disponibile'); }
      }
    },180);
  }
  byId('less').onclick = () => { f.copies.stepDown(); preview(); };
  byId('more').onclick = () => { f.copies.stepUp(); preview(); };
  form.oninput = e => {
    if (e.target === f.printer) loadPrinter();
    if (e.target === f.roll) sizePreset();
    if ([f.width,f.height].includes(e.target)) matchRoll();
    preview();
  };
  form.onsubmit = e => e.preventDefault();
  byId('share-label').onclick = async () => {
    try { await navigator.share({files:[shareFile]}); }
    catch (e) { if (e.name !== 'AbortError') error.textContent = tr('Condivisione non disponibile. Scarica il PNG.'); }
  };
  for (const button of buttons) button.onclick = async () => {
    if (exporting || !form.reportValidity()) return;
    exporting = true;
    error.textContent = '';
    buttons.forEach(b => b.disabled = true);
    try {
      const response = await generate(button.dataset.export);
      const a = document.createElement('a');
      const file = await response.blob();
      a.download = response.headers.get('Content-Disposition').match(/filename="?([^";]+)/)[1];
      if(window.saveOnDevice)return window.saveOnDevice(file,a.download);
      a.href = URL.createObjectURL(file);
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href),60000);
    } catch (e) { error.textContent = e.message; }
    finally { exporting = false; buttons.forEach(b => b.disabled = image.hidden); }
  };
  restore();
  if (selected) queue.set(selected.item,selected);
  refreshQueue();
})();
