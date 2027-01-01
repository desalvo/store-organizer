(() => {
  const byId = id => document.getElementById(id);
  const review = byId('photo-review');
  const save = byId('label-save');
  const status = byId('photo-status');
  const cover = byId('photo-cover');
  const choice = byId('photo-choice');
  cover.onchange = async () => {
    const value = cover.value;
    choice.hidden = true;
    choice.removeAttribute('src');
    if (!value) return;
    const src = await ProductPhoto.urlFor(photos[Number(value)].cover);
    if (value === cover.value) {
      choice.src = src;
      choice.hidden = false;
    }
  };
  const match = byId('label-match');
  const addBatch = byId('add-label-batch');
  const zoom = byId('label-zoom');
  const frame = byId('zoom-frame');
  const detail = frame.querySelector('img');
  const resize = byId('zoom-size');
  let reading;

  function showPhoto(number) {
    const reader = new FileReader();
    reading = reader;
    byId('zoom-title').textContent = tr('Foto ') + number;
    frame.classList.remove('expanded');
    resize.textContent = tr('Ingrandisci');
    zoom.showModal();
    reader.onload = () => { if (zoom.open && reading === reader) detail.src = reader.result; };
    reader.onerror = () => { if (reading === reader) zoom.close(); };
    reader.readAsDataURL(photos[number - 1].blob);
  }
  byId('zoom-close').onclick = () => zoom.close();
  zoom.onclose = () => {
    reading?.abort();
    reading = null;
    detail.removeAttribute('src');
  };
  resize.onclick = () => {
    const expanded = frame.classList.toggle('expanded');
    resize.textContent = expanded ? tr('Adatta') : tr('Ingrandisci');
    frame.scrollTo(0, 0);
    frame.focus();
  };
  const photos = [];
  let candidates = [];
  let busy = false;

  function lock(value) {
    busy = value;
    document.querySelectorAll('.label-reader button, .label-reader input, .label-reader select, .label-reader textarea')
      .forEach(control => { control.disabled = value; });
    byId('analyze').disabled = value || !photos.length;
    byId('take-photo').disabled = byId('pick-photo').disabled = value || photos.length >= 4;
  }

  function draw() {
    review.hidden = true;
    choice.hidden = true;
    choice.removeAttribute('src');
    const list = byId('photo-list');
    list.replaceChildren();
    byId('photo-count').textContent = photos.length + ' / 4';
    photos.forEach((photo, index) => {
      const figure = document.createElement('figure');
      const caption = document.createElement('figcaption');
      caption.textContent = tr('Foto ') + (index + 1);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'secondary';
      remove.textContent = '×';
      remove.setAttribute('aria-label', tr('Rimuovi foto ') + (index + 1));
      remove.onclick = () => {
        photos.splice(index, 1);
        draw();
        status.textContent = '';
      };
      const rotate = document.createElement('button');
      rotate.type = 'button';
      rotate.className = 'secondary';
      rotate.textContent = '↻';
      rotate.setAttribute('aria-label', tr('Ruota foto ') + (index + 1) + tr(' di 90 gradi'));
      rotate.onclick = async () => {
        if (busy) return;
        lock(true);
        try {
          const rotated = await ProductPhoto.prepare(photo.original, (photo.turns + 1) % 4);
          rotated.cover = photo.cover === photo.blob ? rotated.blob : (await ProductPhoto.prepare(photo.cover, 1)).blob;
          photos[index] = rotated;
          status.textContent = '';
        } catch { status.textContent = tr('Rotazione non riuscita.'); }
        finally { draw(); }
      };
      caption.append(rotate, remove);
      figure.append(photo.preview, caption);
      list.append(figure);
    });
    lock(false);
  }

  for (const id of ['take-photo', 'pick-photo']) {
    byId(id).onchange = async event => {
      const files = Array.from(event.target.files);
      event.target.value = '';
      if (!files.length || busy) return;
      if (files.length + photos.length > 4) {
        status.textContent = tr('Puoi aggiungere fino a quattro foto.');
        return;
      }
      lock(true);
      status.textContent = tr('Preparo le foto…');
      try {
        for (const file of files) {
          const photo = await ProductPhoto.review(file);
          if (photo) photos.push(photo);
        }
        status.textContent = '';
      } catch {
        status.textContent = tr('Foto non leggibile. Prova con un JPEG o PNG più piccolo.');
      } finally { draw(); }
    };
  }

  function existing(message, code) {
    match.textContent = message + ' ';
    if (!code) return;
    const link = document.createElement('a');
    link.href = '/articles/' + encodeURIComponent(code);
    link.textContent = tr('Apri articolo');
    match.append(link);
  }

  function checkCode() {
    const code = save.elements.barcode.value.replace(/[^\p{L}\p{N}]/gu, '');
    const found = candidates.find(row => row.normalized === code && row.existing);
    const conflict = candidates.find(row => row.normalized === code && row.matches);
    addBatch.hidden = !found;
    for (const group of save.querySelectorAll('.code-field,.category-picker')) group.hidden = Boolean(found);
    byId('catalog-code').hidden = Boolean(found);
    byId('catalog-status').textContent = '';
    byId('create-label').hidden = Boolean(found);
    for (const field of ['name', 'brand', 'model', 'category', 'description']) {
      save.elements[field].parentElement.hidden = Boolean(found);
    }
    cover.parentElement.hidden = Boolean(found);
    save.elements.name.required = !found;
    save.elements.quantity.min = found ? '1' : '0';
    if (found) existing(found.existing + tr(' · Giacenza ') + found.quantity +
      tr('. Verrà aggiunto solo un lotto. La scheda non cambia.'), found.target || code);
    else if (conflict) {
      window.showCodeMatches(match, {error:tr('Codice condiviso. Scegli una scheda.'), matches:conflict.matches});
      byId('create-label').hidden = byId('catalog-code').hidden = true;
    } else match.replaceChildren();
    return found || conflict;
  }
  save.elements.barcode.addEventListener('input', checkCode);

  byId('catalog-code').addEventListener('click', async event => {
    const code = save.elements.barcode.value.trim();
    const out = byId('catalog-status');
    if (!/^(?:[0-9]{8}|[0-9]{12,14}|B[A-Z0-9]{9})$/i.test(code)) {
      out.textContent = tr('Serve un GTIN numerico o un ASIN.');
      return;
    }
    const button = event.currentTarget;
    button.disabled = true;
    out.textContent = tr('Ricerca nei cataloghi abilitati…');
    try {
      const response = await fetch('/api/labels/catalog', {method:'POST',
        headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content},
        body:new URLSearchParams({code})});
      const data = await response.json();
      if (code !== save.elements.barcode.value.trim()) return;
      if (!data.article) { out.textContent = data.error || tr('Nessuna corrispondenza.'); return; }
      for (const field of ['name','brand','category','description']) {
        if (!save.elements[field].value.trim() && data.article[field]) save.elements[field].value = data.article[field];
      }
      out.textContent = tr('Fonte · ') + data.source + tr('. Verifica i dati prima del salvataggio.');
    } catch { out.textContent = tr('Cataloghi non raggiungibili.'); }
    finally { button.disabled = false; }
  });

  function show(data) {
    save.reset();
    save.elements.category_id.value = '';
    save.querySelectorAll('.stock-read').forEach(el => el.remove());
    candidates = data.candidates.barcode || [];
    save.querySelectorAll('.suggestion').forEach(button => button.remove());
    cover.replaceChildren(new Option(tr('Nessuna foto'), ''));
    const evidence = byId('label-evidence');
    evidence.replaceChildren();
    for (const item of data.photos) {
      cover.add(new Option(tr('Foto ') + item.number, String(item.number - 1)));
      const compare = document.createElement('button');
      compare.type = 'button';
      compare.className = 'secondary';
      compare.textContent = tr('Confronta foto ') + item.number;
      compare.onclick = () => showPhoto(item.number);
      evidence.append(compare);
      const details = document.createElement('details');
      const title = document.createElement('summary');
      title.textContent = tr('Foto ') + item.number + tr(' · Testo e codici letti');
      const text = document.createElement('pre');
      text.textContent = [...item.codes.map(c => c.format + ' · ' + c.text), item.text].join('\n') || tr('Nessun dato letto');
      details.append(title, text);
      evidence.append(details);
    }
    if (data.vision_status === 'ok') {
      const details = document.createElement('details');
      const title = document.createElement('summary');
      title.textContent = tr('Modello visivo · Confronta i suggerimenti con le foto');
      const text = document.createElement('pre');
      const names = {name: tr('Nome'), brand: tr('Marca'), model: tr('Modello'), barcode: tr('Codice'),
        batch_code: tr('Lotto'), serial_numbers: tr('Seriali'), description: tr('Descrizione')};
      text.textContent = Object.entries(data.vision_proposals)
        .map(([key, value]) => names[key] + ' · ' + value).join('\n');
      details.append(title, text);
      evidence.append(details);
    }
    for (const [field, value] of Object.entries(data.fields)) {
      if (save.elements[field]) save.elements[field].value = value;
    }
    for (const [field, values] of Object.entries(data.candidates)) {
      const input = save.elements[field];
      if (!input) continue;
      for (const entry of values) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'secondary suggestion';
        button.textContent = entry.value + ' · ' + entry.source;
        button.onclick = () => { input.value = entry.value; checkCode(); };
        input.parentElement.append(button);
      }
    }
    const known = checkCode();
    if (!known && byId('catalog-auto').checked && candidates.length === 1) byId('catalog-code').click();
    status.textContent = data.warnings.join(' ') || tr('Lettura completata.');
    review.hidden = false;
    review.scrollIntoView({block: 'nearest'});
  }

  async function submit(path, body) {
    const response = await fetch(path, {method: 'POST', headers: csrfHeaders(), body});
    const result = await response.json().catch(() => ({}));
    if (result.matches) window.showCodeMatches(match, result);
    else if (response.status === 409) existing(result.error, result.barcode);
    if (!response.ok || response.redirected) throw new Error(result.error || tr('Controlla i dati e la sessione, poi riprova.'));
    return result;
  }

  byId('photo-form').onsubmit = async event => {
    event.preventDefault();
    if (busy || !photos.length) return;
    const body = new FormData();
    photos.forEach((p, i) => body.append('photos', p.blob, 'foto-' + i + '.jpg'));
    if (byId('use-vision')?.checked) {
      body.append('vision', '1');
      body.append('vision_revision', byId('use-vision').dataset.revision);
      byId('use-vision').checked = false;
    }
    lock(true);
    status.textContent = body.has('vision')
      ? tr('Lettura locale e analisi visiva in corso. Il modello può richiedere qualche minuto…')
      : tr('Lettura in corso…');
    try { show(await submit('/api/articles/recognize', body)); }
    catch (error) { status.textContent = error.message; }
    finally { lock(false); }
  };
  byId('clear-photos').onclick = () => {
    photos.length = 0;
    save.reset();
    save.elements.category_id.value = '';
    save.querySelectorAll('.stock-read').forEach(el => el.remove());
    byId('photo-form').reset();
    byId('label-evidence').replaceChildren();
    save.querySelectorAll('.suggestion').forEach(button => button.remove());
    match.replaceChildren();
    candidates = [];
    status.textContent = '';
    draw();
  };
  addBatch.onclick = async () => {
    if (busy) return;
    const found = checkCode();
    if (!found?.existing || !save.reportValidity()) return;
    const quantity = save.elements.quantity.value;
    if (!window.confirm(tr('Aggiungere ') + quantity + tr(' unità a ') + found.existing + ' (' + (found.target || found.normalized) +
      tr(')? Giacenza ') + found.quantity + ' → ' + (found.quantity + Number(quantity)))) return;
    const body = new FormData();
    for (const field of ['barcode', 'quantity', 'quantity_date', 'batch_code', 'serial_numbers', 'location_id', 'purchase_url']) {
      body.set(field, save.elements[field].value);
    }
    if (found.target) body.set('barcode', found.target);
    body.set('existing', found.existing);
    body.set('previous', found.quantity);
    body.set('last_batch', found.last_batch);
    lock(true);
    try { location.assign((await submit('/api/articles/from-label/batch', body)).url); }
    catch (error) { existing(error.message, found.target || found.normalized); }
    finally { lock(false); }
  };
  save.onsubmit = async event => {
    event.preventDefault();
    if (busy || checkCode()) return;
    const body = new FormData(save);
    if (cover.value !== '') body.set('image_file', photos[Number(cover.value)].cover, 'article.jpg');
    lock(true);
    try { location.assign((await submit('/api/articles/from-label', body)).url); }
    catch (error) { if (!match.querySelector('a')) match.textContent = error.message; }
    finally { lock(false); }
  };
})();
