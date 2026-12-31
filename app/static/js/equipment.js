(() => {
  const get = id => document.getElementById(id);
  const status = get('equipment-status');
  if (!status) return;
  const brand = () => get('device-brand')?.value.trim() || '';
  const mpn = () => get('device-mpn')?.value.trim() || '';
  function fill(data) {
    const target = get('result');
    if (!target.querySelector('#manual-article-form')) {
      renderManualArticleForm({name:data.name,error:tr('Verifica i dati proposti e salva la scheda.')},target);
    }
    const form = target.querySelector('form');
    if (data.shared_url) {
      form.querySelector('.shared-product')?.remove();
      const panel = document.createElement('section');
      panel.className = 'shared-product';
      const heading = document.createElement('h3');
      heading.textContent = tr('Dati della pagina condivisa');
      panel.append(heading);
      const source = document.createElement('a');
      source.href = data.shared_url;
      source.rel = 'noopener noreferrer';
      source.target = '_blank';
      source.textContent = tr('Controlla la fonte ↗');
      panel.append(source);
      for (const [key,value] of Object.entries({shared_url:data.shared_url,final_url:data.final_url,observed:data.observed,
                                               shared_ids:JSON.stringify(data.ids),shared_offer:JSON.stringify(data.offer)})) {
        const input = document.createElement('input');
        input.type = 'hidden';
        input.name = key;
        input.value = value;
        panel.append(input);
      }
      for (const [key,v] of Object.entries({...data.ids,...data.offer})) {
        const line = document.createElement('p');
        line.textContent = key + ' · ' + v;
        panel.append(line);
      }
      for (const photo of data.photos) {
        const label = document.createElement('label');
        const image = new Image();
        image.src = photo.preview;
        image.alt = tr('Foto da copiare');
        image.width = 120;
        const include = document.createElement('input');
        include.type = 'checkbox';
        include.checked = true;
        include.name = 'shared_image';
        include.value = photo.url;
        label.append(include,image);
        panel.append(label);
      }
      form.prepend(panel);
    }
    for (const [k,v] of Object.entries(data)) {
      const field = form.elements.namedItem(k);
      if (field && v && (!field.value.trim() || field.value === 'Senza categoria' || (k==='provenance' && field.value===tr('Inserimento manuale')) || (k==='currency' && !form.dataset.prefilled))) field.value = v;
    }
    form.dataset.prefilled = '1';
    status.textContent = tr('Dati proposti nella scheda. I campi già compilati sono stati conservati.');
    form.scrollIntoView({block:'start'});
  }
  const shared = get('amazon-share');
  const read = get('read-share');
  async function loadShared() {
    const link = shared.value.trim();
    if (!link || read.disabled) return;
    read.disabled = true;
    status.textContent = tr('Lettura della scheda pubblica…');
    try {
      const response = await fetch('/api/product-link',{method:'POST',headers:csrfHeaders(),body:new URLSearchParams({link})});
      const data = await response.json();
      if (shared.value.trim() !== link) return;
      if (data.existing) { window.location.assign(data.existing); return; }
      if (!data.article) {
        if (data.asin) get('barcode').value = data.asin;
        status.textContent = data.error || tr('Scheda non disponibile.');
        return;
      }
      const previous = get('result').querySelector('[name=barcode]')?.value.trim();
      const old = get('result').querySelector('[name=shared_url]')?.value;
      if ((previous && previous !== data.article.barcode) || (old && old !== data.article.shared_url)) {
        if (!window.confirm(tr('Sostituire la bozza aperta con il prodotto condiviso?'))) return;
        get('result').replaceChildren();
      }
      fill(data.article);
    } catch { status.textContent = tr('Lettura non riuscita. Puoi incollare il testo della scheda.'); }
    finally { read.disabled = false; }
  }
  read.addEventListener('click',loadShared);
  shared.addEventListener('input',event => { if (event.inputType === 'insertFromPaste') loadShared(); });
  get('amazon-search')?.addEventListener('click', event => {
    const query = [brand(),mpn()].filter(Boolean).join(' ') || get('barcode').value.trim();
    const id = query.match(/^(B[A-Z0-9]{9})$|\/(?:dp|gp\/product)\/([A-Z0-9]{10})/i);
    event.currentTarget.href = 'https://www.amazon.it/' + (id ? 'dp/'+(id[1] || id[2]) : 's?k='+encodeURIComponent(query));
  });
  get('icecat-search')?.addEventListener('click', async event => {
    const button = event.currentTarget;
    button.disabled = true;
    status.textContent = tr('Verifica della combinazione marca e codice…');
    try {
      const response = await fetch('/api/equipment',{method:'POST',headers:csrfHeaders(),
        body:new URLSearchParams({brand:brand(),mpn:mpn()})});
      const data = await response.json();
      if (response.ok) fill(data.article);
      else status.textContent = data.error || tr('Nessuna corrispondenza.');
    } catch { status.textContent = tr('Servizio non disponibile.'); }
    finally { button.disabled = false; }
  });
  get('parse-product').addEventListener('click', () => {
    const lines = get('product-text').value.replace(/[\u200e\u200f\u202a-\u202e]/g,'').split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
    if (!lines.length) { status.textContent = tr('Incolla prima il testo della scheda.'); return; }
    const data = {};
    const extra = [];
    const keys = {marca:'brand',produttore:'brand',brand:'brand',manufacturer:'brand',marchio:'brand',
      asin:'asin',ean:'gtin',upc:'gtin',gtin:'gtin',isbn:'gtin',modello:'model',model:'model',mpn:'model',
      'numero modello articolo':'model','numero modello':'model','nome modello':'model','part number':'model',
      'codice articolo':'model','item model number':'model',titolo:'name', 'nome prodotto':'name',categoria:'category'};
    for (let i=0;i<lines.length;i++) {
      const parts = lines[i].match(/^([^:\t]{1,34})[:\t]+\s*(.+)$/);
      const key = keys[(parts ? parts[1] : lines[i]).trim().toLowerCase()];
      if (typeof key==='string') {
        const value = parts ? parts[2] : lines[++i];
        if (value) data[key] ||= value;
      } else if (!data.name && i===0 && !parts) data.name = lines[i];
      else if (parts && extra.length<18) extra.push(lines[i]);
    }
    const asin = data.asin?.match(/^[a-z0-9]{10}$/i)?.[0]?.toUpperCase();
    const number = data.gtin?.replace(/[- ]/g,'');
    const gtin = /^(?:\d{8}|\d{12,14})$/.test(number) ? number : '';
    fill({name:data.name, brand:data.brand || brand(),category:data.category,
          barcode:gtin || asin || data.model || mpn(),description:[data.model,asin && 'ASIN '+asin,...extra].filter(Boolean).join('\n')});
  });
})();
