const form = document.querySelector('#lookup-form');
const input = document.querySelector('#barcode');
const result = document.querySelector('#result');
const reload = document.querySelector('#reload');
const inventreeForm = document.querySelector('#inventree-form');
const importResult = document.querySelector('#import-result');
const csrfMeta = document.querySelector('meta[name="csrf-token"]');
const googleNameForm = document.querySelector('#google-name-form');
const googleNameInput = document.querySelector('#google-name');
const googleNameResult = document.querySelector('#google-name-result');

function csrfHeaders(extra = {}) {
  const token = csrfMeta ? csrfMeta.getAttribute('content') : '';
  return token ? {...extra, 'X-CSRFToken': token} : extra;
}

function showResult(payload, ok) {
  if (!ok || !payload.found) {
    result.className = 'result error';
    const attempts = (payload.lookups || []).map(x => {
      const link = x.raw_payload && x.raw_payload.search_url ? ` <a href="${escapeHtml(x.raw_payload.search_url)}" target="_blank" rel="noopener">${escapeHtml(tr("apri ricerca"))}</a>` : '';
      return `${escapeHtml(x.source)}: ${escapeHtml(x.error || tr('non trovato'))}${link}`;
    }).join('<br>');
    result.innerHTML = `${escapeHtml(tr("Articolo non trovato per codice:"))} <code>${escapeHtml(payload.code || input.value)}</code>${attempts ? `<p class="muted">${attempts}</p>` : ''}`;
    if (payload.manual_required) {
      const code = payload.code || (input ? input.value : '');
      renderManualArticleForm({
        ...payload,
        parsed: payload.parsed || {type: 'barcode', value: code, raw: code},
        query: code,
        error: payload.error || tr('La ricerca via web non ha trovato un articolo registrabile. Compila manualmente i dati del nuovo articolo.')
      }, result);
    }
    return;
  }
  const a = payload.article;
  const img = a.image_url ? `<button type="button" class="image-button" data-image-src="${escapeHtml(a.image_url)}"><img class="product-image" src="${escapeHtml(a.image_url)}" alt="${escapeHtml(a.name)}"></button>` : '';
  const brandImg = a.brand_image_url ? `<img class="brand-thumb" src="${escapeHtml(a.brand_image_url)}" alt="${escapeHtml(a.brand)}">` : '';
  const attempts = (payload.lookups || []).map(x => `<span class="badge ${x.found ? 'ok' : ''}">${escapeHtml(x.source)}${x.found ? '' : tr(': non trovato')}</span>`).join('');
  const persisted = payload.persisted ? '<span class="badge ok">salvato nel DB locale</span>' : '<span class="badge">già nel DB locale</span>';
  result.className = 'result';
  result.innerHTML = `
    <div class="article-layout">
      ${img}
      <div>
        <h3 class="article-name">${escapeHtml(a.name)}</h3>
        <div class="muted">${escapeHtml(tr("Fonte:"))} <strong>${escapeHtml(payload.source || '-')}</strong> ${escapeHtml(tr("· Codice:"))} <code>${escapeHtml(a.product_code || a.barcode)}</code></div>
        <span class="badge">${escapeHtml(tr("Produttore:"))} ${escapeHtml(a.brand || tr('non indicata'))} ${brandImg}</span>
        <span class="badge">${escapeHtml(tr("Provenienza:"))} ${escapeHtml(a.provenance || '-')}</span>
        <span class="badge">${escapeHtml(tr("Categoria:"))} ${escapeHtml(a.categories?.[0]?.path || a.category || '-')}</span>
        <span class="badge">${escapeHtml(tr("Quantità:"))} ${escapeHtml(a.quantity ?? 0)}</span>
        <span class="badge">${escapeHtml(a.price || '-')} ${escapeHtml(a.currency || '')}</span>
        ${persisted}
        <p>${escapeHtml(a.description || tr('Nessuna descrizione disponibile.'))}</p>
        <div>${attempts}</div>
      </div>
    </div>`;
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>'"]/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[ch]));
}

function rememberScroll() {
  sessionStorage.setItem('storeOrganizerScrollY', String(window.scrollY || 0));
}

function rememberOpenCategoryFrom(element) {
  const group = element ? element.closest('details.category-group') : null;
  if (group && group.id) sessionStorage.setItem('storeOrganizerOpenCategoryId', group.id);
}


function renderProviderSearchLinks(context) {
  const links = Array.isArray(context.search_links) ? context.search_links : [];
  if (links.length) {
    const items = links.map(item => {
      const label = escapeHtml(item.source || item.plugin || tr('Provider'));
      const url = escapeHtml(item.search_url || '');
      return url ? `<li><a href="${url}" target="_blank" rel="noopener">${label}</a></li>` : '';
    }).filter(Boolean).join('');
    return items ? `<div class="provider-search-links"><strong>${escapeHtml(tr("Link di verifica provider"))}</strong><ul>${items}</ul></div>` : '';
  }
  const google = context.google || context;
  return google.search_url ? `<a class="button secondary" href="${escapeHtml(google.search_url)}" target="_blank" rel="noopener">${escapeHtml(tr("Apri ricerca web"))}</a>` : '';
}

function renderGoogleNameResult(payload) {
  if (!googleNameResult) return;
  if (payload.found) {
    googleNameResult.className = 'result';
    const a = payload.article || {};
    const providerLinks = renderProviderSearchLinks(payload);
    googleNameResult.innerHTML = `
      <strong>${escapeHtml(tr("Articolo trovato e disponibile nel database"))}</strong>
      <p><a href="/articles/${encodeURIComponent(a.barcode || '')}">${escapeHtml(a.name || a.barcode || tr('Dettaglio articolo'))}</a></p>
      <p class="muted">${escapeHtml(tr("Fonte:"))} ${escapeHtml(payload.source || '-')} ${escapeHtml(tr("· Codice:"))} <code>${escapeHtml(a.product_code || a.barcode || '')}</code></p>
      ${providerLinks}`;
    return;
  }
  const google = payload.google || payload;
  const link = renderProviderSearchLinks(payload);
  googleNameResult.className = payload.manual_required ? 'result error' : 'result';
  googleNameResult.innerHTML = `
    <strong>${escapeHtml(payload.error || tr('Ricerca Google pronta'))}</strong>
    ${google.query ? `<p class="muted">${escapeHtml(tr("Query:"))} <code>${escapeHtml(google.query)}</code></p>` : ''}
    ${link}`;
}

function renderManualArticleForm(context, targetElement = googleNameResult) {
  if (!targetElement) return;
  const parsed = context.parsed || {};
  const google = context.google || {};
  const initialBarcode = (['barcode','asin'].includes(parsed.type) || (parsed.type === 'qr_text' && /^[a-z0-9._/-]{1,128}$/i.test(parsed.value))) ? (parsed.value || '') : '';
  const initialName = context.name || (initialBarcode ? '' : context.query || '');
  const providerLinks = renderProviderSearchLinks(context);
  targetElement.className = 'result error';
  targetElement.innerHTML = `
    <strong>${escapeHtml(tr("Nuova scheda articolo"))}</strong>
    <p class="muted">${escapeHtml(context.error || tr('Non è stato possibile registrare automaticamente l’articolo. Verifica i dati in rete e completa la scheda.'))}</p>
    ${google.query ? `<p class="muted">${escapeHtml(tr("Query web proposta:"))} <code>${escapeHtml(google.query)}</code></p>` : ''}
    ${providerLinks}
    <form id="manual-article-form" class="manual-article-form" enctype="multipart/form-data">
      <div data-conflicts role="alert"></div>
      <section class="manual-section">
        <h3>${escapeHtml(tr("Dati articolo"))}</h3>
        <div class="manual-form-grid">
          <label>${escapeHtml(tr("Codice / SKU"))}
            <input name="barcode" required value="${escapeHtml(initialBarcode)}" placeholder="${escapeHtml(tr("EAN, GTIN, UPC o codice interno"))}">
          </label>
          <label>${escapeHtml(tr("Nome articolo"))}
            <input name="name" required value="${escapeHtml(initialName)}" placeholder="${escapeHtml(tr("Nome articolo"))}">
          </label>
          <span data-codes-slot></span>
          <label>${escapeHtml(tr("Provenienza"))}
            <input name="provenance" value="${escapeHtml(tr('Inserimento manuale'))}">
          </label>
          <label>${escapeHtml(tr("Immagine prodotto URL"))}
            <input name="image_url" placeholder="https://...">
          </label>
          <div data-photo-picker></div>
          <label>${escapeHtml(tr("Quantità"))}
            <input name="quantity" type="number" min="0" value="0">
          </label>
          <div data-place-slot></div>
          <div data-purchase-slot></div>
          <label>${escapeHtml(tr("Tag del lotto"))}<input name="batch_code"></label>
          <label>${escapeHtml(tr("Seriali del lotto, uno per riga"))}<textarea name="serial_numbers" rows="2"></textarea></label>
          <label>${escapeHtml(tr("Data quantità"))}
            <input name="quantity_date" type="date">
          </label>
          <label>${escapeHtml(tr("Prezzo unitario di acquisto"))}
            <input name="purchase_unit_price" inputmode="decimal" placeholder="es. 19.90">
          </label>
          <label>${escapeHtml(tr("Prezzo"))}
            <input name="price" placeholder="es. 19.90">
          </label>
          <label>${escapeHtml(tr("Valuta"))}
            <input name="currency" value="EUR">
          </label>
        </div>
        <label>${escapeHtml(tr("Descrizione"))}
          <textarea name="description" rows="3" placeholder="${escapeHtml(tr("Descrizione, specifiche o note"))}"></textarea>
        </label>
      </section>
      <section class="manual-section brand-manual-section">
        <h3>${escapeHtml(tr("Dati produttore"))}</h3>
        <p class="muted">${escapeHtml(tr("Inserisci il nome del produttore: l’app genera prima una ricerca Google di supporto. Se non trovi dati utili, completa manualmente i campi disponibili."))}</p>
        <div class="manual-form-grid">
          <label>${escapeHtml(tr("Produttore"))}
            <input name="brand" id="manual-brand-name" placeholder="${escapeHtml(tr("Nome produttore"))}">
          </label>
          <label>${escapeHtml(tr("Sito / URL produttore"))}
            <input name="brand_url" id="manual-brand-url" placeholder="https://...">
          </label>
          <label>${escapeHtml(tr("Logo / immagine produttore URL"))}
            <input name="brand_image_url" id="manual-brand-logo-url" placeholder="https://...">
          </label>
        </div>
        <button type="button" id="manual-brand-search" class="button secondary">${escapeHtml(tr("Cerca produttore su Google"))}</button>
        <div id="manual-brand-google-result" class="muted manual-brand-result"></div>
      </section>
      <div class="actions-row">
        <button type="submit">${escapeHtml(tr("Salva nuovo articolo"))}</button>
      </div>
    </form>`;

  const manualForm = targetElement.querySelector('#manual-article-form');
  const purchase = document.getElementById('manual-purchase-url');
  if (purchase) manualForm.querySelector('[data-purchase-slot]')?.replaceWith(purchase.content.cloneNode(true));
  const picker = document.getElementById('manual-place');
  if (picker) manualForm.querySelector('[data-place-slot]').append(picker.content.cloneNode(true));
  manualForm.querySelector('[data-codes-slot]').replaceWith(document.getElementById('manual-codes').content.cloneNode(true));
  window.mountStockInputs(manualForm);
  window.mountSerialInputs(manualForm);
  window.ProductPhoto?.mount(manualForm);
  const brandButton = targetElement.querySelector('#manual-brand-search');
  const brandInput = targetElement.querySelector('#manual-brand-name');
  const brandResult = targetElement.querySelector('#manual-brand-google-result');
  const brandUrlInput = targetElement.querySelector('#manual-brand-url');
  const brandLogoInput = targetElement.querySelector('#manual-brand-logo-url');
  const confirmBrandCandidate = async (candidate) => {
    const brand = (brandInput.value || '').trim();
    if (!brand || !candidate.url) return;
    brandResult.textContent = tr('Conferma produttore in corso...');
    const response = await fetch('/api/brands/confirm', {
      method: 'POST',
      headers: csrfHeaders({'Content-Type': 'application/json'}),
      body: JSON.stringify({name: brand, website_url: candidate.url, source_url: candidate.url, logo_url: candidate.logo_url || ''})
    });
    const payload = await response.json().catch(() => ({status: 'error', error: tr('Risposta non valida')}));
    if (!response.ok || payload.status !== 'ok') {
      brandResult.textContent = payload.error || tr('Conferma produttore non riuscita.');
      return;
    }
    const saved = payload.brand || {};
    if (brandUrlInput) brandUrlInput.value = saved.website_url || candidate.url || '';
    if (brandLogoInput) brandLogoInput.value = saved.logo_url || candidate.logo_url || '';
    brandResult.innerHTML = `${escapeHtml(tr("Produttore confermato:"))} <strong>${escapeHtml(saved.name || brand)}</strong>${saved.website_url ? ` · <a href="${escapeHtml(saved.website_url)}" target="_blank" rel="noopener">${escapeHtml(tr("sito"))}</a>` : ''}`;
  };
  const runBrandSearch = async () => {
    const brand = (brandInput.value || '').trim();
    if (!brand) {
      brandResult.textContent = tr('Inserisci prima il nome del produttore.');
      return;
    }
    brandResult.textContent = tr('Ricerca Google dei dati produttore in corso...');
    const response = await fetch(`/api/brands/assist?q=${encodeURIComponent(brand)}`);
    const payload = await response.json().catch(() => ({status: 'error', error: tr('Risposta non valida')}));
    if (!response.ok || payload.status !== 'ok') {
      brandResult.textContent = payload.error || tr('Ricerca produttore non disponibile.');
      return;
    }
    if (payload.brand) {
      if (brandUrlInput) brandUrlInput.value = payload.brand.website_url || '';
      if (brandLogoInput) brandLogoInput.value = payload.brand.logo_url || '';
      brandResult.innerHTML = `${escapeHtml(tr("Produttore già registrato:"))} <strong>${escapeHtml(payload.brand.name)}</strong>`;
      return;
    }
    const googleLink = payload.google && payload.google.search_url ? `<p><a href="${escapeHtml(payload.google.search_url)}" target="_blank" rel="noopener">${escapeHtml(tr("Apri ricerca Google completa"))}</a></p>` : '';
    if (!payload.candidates || !payload.candidates.length) {
      brandResult.innerHTML = `${tr("Nessun risultato automatico disponibile. Completa manualmente sito e logo produttore.")}${googleLink}`;
      return;
    }
    brandResult.innerHTML = `<p>${escapeHtml(tr("Scegli il link da usare per registrare il produttore oppure completa manualmente."))}</p>${googleLink}`;
    payload.candidates.forEach(candidate => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'secondary compact brand-candidate-button';
      button.textContent = `${tr("Usa")} ${candidate.title || candidate.url}`;
      button.addEventListener('click', () => confirmBrandCandidate(candidate));
      const line = document.createElement('div');
      line.className = 'brand-candidate-row';
      line.appendChild(button);
      const link = document.createElement('a');
      link.href = candidate.url;
      link.target = '_blank';
      link.rel = 'noopener';
      link.textContent = candidate.url;
      line.appendChild(link);
      brandResult.appendChild(line);
    });
  };
  if (brandButton) brandButton.addEventListener('click', runBrandSearch);
  if (brandInput) brandInput.addEventListener('change', runBrandSearch);
  manualForm.addEventListener('submit', async event => {
    event.preventDefault();
    const formData = new FormData(manualForm);
    if (formData.get('provenance') === tr('Inserimento manuale')) formData.set('provenance', 'Inserimento manuale');
    const response = await fetch('/api/articles/manual', {
      method: 'POST',
      headers: csrfHeaders(),
      body: formData
    });
    const data = await response.json().catch(() => ({status: 'error', error: tr('Risposta non valida')}));
    if (!response.ok || data.status !== 'ok') {
      if (data.matches) { window.showCodeMatches(manualForm.querySelector('[data-conflicts]'), data); return; }
      alert(data.error || tr('Inserimento manuale non riuscito'));
      return;
    }
    sessionStorage.setItem('storeOrganizerLookupResult', JSON.stringify({
      ok: true,
      payload: {found: true, source: tr('Inserimento manuale'), article: data.article, persisted: true, lookups: []}
    }));
    rememberScroll();
    location.reload();
  });
}

function scrollToFirstInventoryResult() {
  const first = document.querySelector('.stock-item');
  const target = first || document.querySelector('#inventory-list');
  if (target) target.scrollIntoView({behavior: 'smooth', block: 'start'});
}

function restoreScrollAndResults() {
  const openCategoryId = sessionStorage.getItem('storeOrganizerOpenCategoryId');
  if (openCategoryId) {
    sessionStorage.removeItem('storeOrganizerOpenCategoryId');
    const group = document.getElementById(openCategoryId);
    if (group && group.tagName.toLowerCase() === 'details') {
      group.open = true;
      const panel = group.parentElement.closest('details');
      if (panel) panel.open = true;
    }
  }
  const scrollY = sessionStorage.getItem('storeOrganizerScrollY');
  if (scrollY !== null) {
    sessionStorage.removeItem('storeOrganizerScrollY');
    requestAnimationFrame(() => window.scrollTo(0, Number(scrollY) || 0));
  }
  const lookupStored = sessionStorage.getItem('storeOrganizerLookupResult');
  if (lookupStored && result) {
    sessionStorage.removeItem('storeOrganizerLookupResult');
    const stored = JSON.parse(lookupStored);
    showResult(stored.payload, stored.ok);
  }
  const googleStored = sessionStorage.getItem('storeOrganizerGoogleNameResult');
  if (googleStored && googleNameResult) {
    sessionStorage.removeItem('storeOrganizerGoogleNameResult');
    const payload = JSON.parse(googleStored);
    renderGoogleNameResult(payload);
  }
  const manualStored = sessionStorage.getItem('storeOrganizerManualArticlePrompt');
  if (manualStored && googleNameResult) {
    sessionStorage.removeItem('storeOrganizerManualArticlePrompt');
    renderManualArticleForm(JSON.parse(manualStored));
  }
  if (sessionStorage.getItem('storeOrganizerScrollFirstResult')) {
    sessionStorage.removeItem('storeOrganizerScrollFirstResult');
    requestAnimationFrame(scrollToFirstInventoryResult);
  }
}

restoreScrollAndResults();

window.addEventListener('submit', event => {
  const formEl = event.target;
  if (event.defaultPrevented || !formEl.matches('.preserve-scroll-form')) return;
  if (formEl.classList.contains('advanced-search')) {
    sessionStorage.setItem('storeOrganizerScrollFirstResult', '1');
  } else if (formEl.classList.contains('preserve-open-category')) {
    rememberOpenCategoryFrom(formEl);
  }
});
document.querySelectorAll('.preserve-scroll-link').forEach(link => {
  link.addEventListener('click', rememberScroll);
});

if (form) {
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const code = input.value.trim();
    if (!code) return;
    result.className = 'result empty';
    result.textContent = tr('Ricerca in corso nel database locale, servizi pubblici e provider configurati...');
    const response = await fetch('/api/product-code', {method:'POST', headers:csrfHeaders(), body:new URLSearchParams({code})});
    const payload = await response.json().catch(() => ({ found: false, code }));
    if (payload.target) return location.assign(payload.target);
    if (payload.matches) return window.showCodeMatches(result, payload);
    if (payload.error && !payload.manual_required) {
      result.textContent = payload.error;
      return;
    }
    sessionStorage.setItem('storeOrganizerLookupResult', JSON.stringify({payload, ok: response.ok}));
    rememberScroll();
    location.reload();
  });
}

if (googleNameForm) {
  googleNameForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const name = googleNameInput.value.trim();
    if (!name) return;
    googleNameResult.className = 'result empty';
    googleNameResult.textContent = tr('Ricerca Google e verifica EAN/GTIN in corso...');
    const response = await fetch(`/api/google/name-lookup?q=${encodeURIComponent(name)}`, {method: "POST", headers: csrfHeaders()});
    const payload = await response.json().catch(() => ({found: false, error: tr('Risposta non valida')}));
    if (!response.ok) {
      googleNameResult.className = 'result error';
      googleNameResult.textContent = payload.error || tr('Ricerca Google non disponibile.');
      return;
    }
    if (payload.found) {
      sessionStorage.setItem('storeOrganizerGoogleNameResult', JSON.stringify(payload));
    } else if (payload.manual_required) {
      sessionStorage.setItem('storeOrganizerManualArticlePrompt', JSON.stringify({...payload, name}));
    } else {
      sessionStorage.setItem('storeOrganizerGoogleNameResult', JSON.stringify(payload));
    }
    rememberScroll();
    location.reload();
  });
}

if (reload) {
  reload.addEventListener('click', async () => {
    await fetch('/api/reload', { method: 'POST', headers: csrfHeaders() });
    rememberScroll();
    location.reload();
  });
}

if (inventreeForm) {
  const confirmImport = document.querySelector('#import-confirm');
  const scope = document.querySelector('#import-scope');
  const mode = document.querySelector('#import-mode');
  scope.addEventListener('change', () => {
    const basic = scope.value === 'catalog';
    document.querySelector('#import-options').hidden = basic;
    mode.querySelector('[value=fill]').disabled = basic;
    mode.value = basic ? 'new' : 'fill';
    invalidate();
  });
  let revision = '';
  const invalidate = () => { revision = ''; confirmImport.hidden = true; };
  inventreeForm.addEventListener('input', () => {
    invalidate();
    importResult.textContent = tr('Premi Mostra anteprima per verificare la selezione.');
  });
  inventreeForm.addEventListener('submit', async event => {
    event.preventDefault();
    const commit = event.submitter === confirmImport && revision;
    const body = new FormData(inventreeForm);
    body.set('stock', document.querySelector('#copy-stock').checked ? '1' : '0');
    body.set('photos', document.querySelector('#copy-photos').checked ? '1' : '0');
    if (commit) body.set('revision', revision);
    else body.set('preview', '1');
    invalidate();
    importResult.className = 'result empty';
    importResult.textContent = commit ? tr('Importazione in corso…') : tr('Lettura delle parti in corso…');
    Array.from(inventreeForm.elements).forEach(el => { el.disabled = true; });
    try {
      const response = await fetch('/api/import/inventree', { method: 'POST', body, headers: csrfHeaders() });
      const data = await response.json();
      if (!response.ok || data.status !== 'ok') throw new Error(data.error || tr('Import fallito'));
      importResult.className = 'result';
      importResult.textContent = (commit ? tr('Importazione completata. ') : tr('Anteprima. ')) +
        tr('Nuovi ') + data.created + tr(' · Aggiornati ') + data.updated + tr(' · Senza codice ') + data.skipped +
        tr(' · Mantenuti ') + data.preserved + tr(' · Pagine ') + data.pages;
      if (data.batches !== undefined) {
        const note = message => {
          const line = document.createElement('p');
          line.textContent = message;
          importResult.append(line);
        };
        note(data.units + tr(' unità · ') + data.batches + tr(' lotti · ') + data.locations + tr(' lotti con ubicazione'));
        note(data.location_count + tr(' ubicazioni in origine · ') + data.producer_count + tr(' produttori · ') +
          (commit ? data.logos_copied + tr(' loghi copiati') : data.logos + tr(' loghi da copiare')));
        if (data.logo_failures?.length) note(tr('Loghi non copiati per ') + data.logo_failures.slice(0, 15).join(', '));
        note(data.manufacturers + tr(' schede con produttore · ') + data.suppliers + tr(' con fornitore · ') +
          (commit ? data.copied + tr(' foto copiate') : data.photos + tr(' foto da copiare')));
        if (data.renamed) note(data.renamed + (commit ? tr(' codici sostituiti.') : tr(' codici da sostituire.')));
        if (data.fallback) note(data.fallback + tr(' articoli senza codice prodotto. Uso INV seguito dal numero parte.'));
        if (data.protected) note(tr('Giacenze locali preservate su ') + data.protected + tr(' articoli.'));
        if (data.fractional) note(tr('Quantità frazionarie o fuori limite su ') + data.fractional +
          tr(' articoli. Valori originali nella scheda InvenTree, esclusi dal carico.'));
        data.warnings.forEach(note);
        if (data.photo_failures?.length) note(tr('Foto non copiate per ') + data.photo_failures.length +
          tr(' articoli. Verifica accesso ai media e formato. Primi codici · ') + data.photo_failures.slice(0, 15).join(', '));
      }
      if (commit) inventreeForm.querySelector('#inventree-token').value = '';
      else if (data.sample.length || data.producer_count || data.location_count) {
        const list = document.createElement('ul');
        data.sample.forEach(item => {
          const line = document.createElement('li');
          line.textContent = (item.update ? tr('Aggiorna') : tr('Crea')) + ' · ' + item.code + ' (' + item.code_source + ')' +
            (item.renamed ? tr(' · sostituzione codice') : '') + ' · ' +
            (item.update && item.previous !== item.name ? item.previous + ' → ' : '') + item.name;
          if (item.brand) line.textContent += ' · ' + item.brand;
          if (item.quantity) line.textContent += ' · +' + item.quantity;
          if (item.stock_preserved) line.textContent += tr(' · senza carico');
          if (item.location) line.textContent += ' · ' + item.location;
          list.append(line);
        });
        importResult.append(list);
        revision = data.revision;
        confirmImport.hidden = false;
      }
    } catch (error) {
      importResult.className = 'result error';
      importResult.textContent = error.message;
    } finally { Array.from(inventreeForm.elements).forEach(el => { el.disabled = false; }); }
  });
}

async function saveQuantity(barcode) {
  const quantityInput = Array.from(document.querySelectorAll('.qty-input')).find(el => el.dataset.barcode === barcode);
  const dateInput = Array.from(document.querySelectorAll('.qty-date-input')).find(el => el.dataset.barcode === barcode);
  if (!quantityInput) return;
  const quantity = quantityInput.value || 0;
  const quantity_date = dateInput ? dateInput.value : '';
  quantityInput.disabled = true;
  if (dateInput) dateInput.disabled = true;
  await fetch(`/api/articles/${encodeURIComponent(barcode)}/quantity`, {
    method: 'POST',
    headers: csrfHeaders({'Content-Type': 'application/json'}),
    body: JSON.stringify({quantity, quantity_date})
  });
  quantityInput.disabled = false;
  if (dateInput) dateInput.disabled = false;
}

document.querySelectorAll('.qty-input').forEach(inputEl => {
  inputEl.addEventListener('change', async () => saveQuantity(inputEl.dataset.barcode));
});

document.querySelectorAll('.qty-date-input').forEach(inputEl => {
  inputEl.addEventListener('change', async () => saveQuantity(inputEl.dataset.barcode));
});

function availableCategories() {
  const fromChips = Array.from(document.querySelectorAll('.category-chip')).map(chip => ({
    id: chip.dataset.categoryId,
    name: chip.dataset.path || chip.dataset.name || ''
  }));
  const fromOptions = Array.from(document.querySelectorAll('#category-options option')).map(option => ({
    id: option.dataset.categoryId || '',
    name: option.value || ''
  })).filter(item => item.id && item.name);
  const merged = [...fromChips, ...fromOptions];
  return merged.filter((item, index) => merged.findIndex(other => other.id === item.id) === index);
}

function findCategoryIdByName(name) {
  const normalized = String(name || '').trim().toLowerCase();
  if (!normalized) return '';
  const categories = availableCategories();
  const exact = categories.filter(cat => cat.name.toLowerCase() === normalized);
  return exact.length === 1 ? exact[0].id : '';
}

async function saveArticleCategories(barcode, ids, sourceElement = null) {
  const response = await fetch(`/api/articles/${encodeURIComponent(barcode)}/categories`, {
    method: 'POST',
    headers: csrfHeaders({'Content-Type': 'application/json'}),
    body: JSON.stringify({category_ids: ids})
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({error: tr('Aggiornamento categorie non riuscito')}));
    alert(payload.error || tr('Aggiornamento categorie non riuscito'));
    return false;
  }
  rememberOpenCategoryFrom(sourceElement);
  rememberScroll();
  location.reload();
  return true;
}

document.querySelectorAll('.category-chip[draggable="true"]').forEach(chip => {
  chip.addEventListener('dragstart', event => {
    event.dataTransfer.setData('text/plain', chip.dataset.categoryId);
    event.dataTransfer.effectAllowed = 'copy';
  });
});

document.querySelectorAll('.category-dropzone').forEach(zone => {
  zone.addEventListener('dragover', event => {
    event.preventDefault();
    zone.classList.add('drag-over');
  });
  zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone.addEventListener('drop', async event => {
    event.preventDefault();
    zone.classList.remove('drag-over');
    const id = event.dataTransfer.getData('text/plain');
    const ids = (zone.dataset.categoryIds || '').split(',').filter(Boolean);
    if (id && !ids.includes(id)) ids.push(id);
    await saveArticleCategories(zone.dataset.barcode, ids, zone);
  });
});

document.querySelectorAll('.article-category-search').forEach(inputEl => {
  const addSelectedCategory = async () => {
    const id = findCategoryIdByName(inputEl.value);
    if (!id) return;
    const zone = inputEl.closest('.category-dropzone');
    const ids = (zone.dataset.categoryIds || '').split(',').filter(Boolean);
    if (!ids.includes(id)) ids.push(id);
    inputEl.value = '';
    await saveArticleCategories(zone.dataset.barcode, ids, zone);
  };
  inputEl.addEventListener('change', addSelectedCategory);
  inputEl.addEventListener('keydown', async event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      await addSelectedCategory();
    }
  });
});

document.querySelectorAll('.remove-category').forEach(button => {
  button.addEventListener('click', async event => {
    const pill = event.currentTarget.closest('.category-pill');
    const zone = event.currentTarget.closest('.category-dropzone');
    const removeId = pill.dataset.categoryId;
    const ids = (zone.dataset.categoryIds || '').split(',').filter(Boolean).filter(id => id !== removeId);
    if (ids.length < 1) {
      alert(tr('Ogni articolo deve conservare almeno una categoria. Aggiungi prima un’altra categoria e poi rimuovi questa.'));
      return;
    }
    await saveArticleCategories(zone.dataset.barcode, ids, zone);
  });
});

document.querySelectorAll('.delete-article').forEach(button => {
  button.addEventListener('click', async () => {
    const barcode = button.dataset.barcode;
    if (!confirm(`${tr("Eliminare l'articolo")} ${barcode}${tr("? I lotti vuoti saranno rimossi. I documenti resteranno in archivio. L'operazione non è reversibile.")}`)) return;
    const response = await fetch(`/api/articles/${encodeURIComponent(barcode)}`,
      { method: 'DELETE', headers: csrfHeaders({'X-Confirm-Delete': encodeURIComponent(barcode)}) });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({error: tr('Eliminazione non riuscita')}));
      alert(payload.error || tr('Eliminazione non riuscita'));
      return;
    }
    if (button.dataset.return) location.assign(button.dataset.return);
    else { rememberScroll(); location.reload(); }
  });
});

const categoryForm = document.querySelector('#category-form');
const categoryReset = document.querySelector('#category-reset');
if (categoryForm) {
  categoryForm.addEventListener('submit', async event => {
    event.preventDefault();
    const formData = new FormData(categoryForm);
    const payload = Object.fromEntries(formData.entries());
    const response = await fetch('/api/categories', {
      method: 'POST',
      headers: csrfHeaders({'Content-Type': 'application/json'}),
      body: JSON.stringify(payload)
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({error: tr('Salvataggio categoria non riuscito')}));
      alert(data.error || tr('Salvataggio categoria non riuscito'));
      return;
    }
    rememberScroll();
    location.reload();
  });
}
if (categoryReset) {
  categoryReset.addEventListener('click', () => {
    document.querySelector('#category-id').value = '';
    document.querySelector('#category-name').value = '';
    document.querySelector('#category-description').value = '';
    document.querySelector('#category-color').value = '';
    const parent = document.querySelector('#category-parent-id'); if (parent) parent.value = '';
    document.querySelector('#category-name').focus();
  });
}

document.querySelectorAll('.edit-category').forEach(button => {
  button.addEventListener('click', () => {
    const chip = button.closest('.category-chip');
    document.querySelector('#category-id').value = chip.dataset.categoryId || '';
    document.querySelector('#category-name').value = chip.dataset.name || '';
    document.querySelector('#category-description').value = chip.dataset.description || '';
    document.querySelector('#category-color').value = chip.dataset.color || '';
    const parent = document.querySelector('#category-parent-id'); if (parent) parent.value = chip.dataset.parentId || '';
    document.querySelector('#category-name').focus();
  });
});

document.querySelectorAll('.delete-category').forEach(button => {
  button.addEventListener('click', async () => {
    const chip = button.closest('.category-chip');
    const childCount = Number(chip.dataset.childCount || '0');
    const articleCount = Number(chip.dataset.articleCount || '0');
    const message = `${tr("Eliminare la categoria")} ${chip.dataset.path || chip.dataset.name}?\n\n` +
      `${tr("Verranno eliminate anche")} ${childCount} ${tr("sottocategorie. Le associazioni degli articoli (")}${articleCount}${tr(") saranno rimosse; gli articoli senza altre categorie verranno spostati in “Senza categoria”.")}`;
    if (!confirm(message)) return;
    const response = await fetch(`/api/categories/${encodeURIComponent(chip.dataset.categoryId)}`, { method: 'DELETE', headers: csrfHeaders() });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      alert(payload.error || tr('La categoria non può essere eliminata.'));
      return;
    }
    rememberScroll();
    location.reload();
  });
});


function applyInstantQuantityFilter() {
  const inputEl = document.querySelector('.qty-filter');
  if (!inputEl) return;
  const raw = inputEl.value;
  const min = raw === '' ? null : Number(raw);
  document.querySelectorAll('details.category-group').forEach(group => {
    let visibleRows = 0;
    group.querySelectorAll('.article-row-card').forEach(row => {
      const qty = Number(row.dataset.quantityTotal || '0');
      const show = min === null || Number.isNaN(min) || qty > min;
      row.style.display = show ? '' : 'none';
      if (show) visibleRows += 1;
    });
    group.style.display = visibleRows > 0 ? '' : 'none';
  });
}
const instantQtyFilter = document.querySelector('.qty-filter');
if (instantQtyFilter) {
  instantQtyFilter.addEventListener('input', applyInstantQuantityFilter);
}


const classificationSearch = document.querySelector('#classification-search');
if (classificationSearch) {
  classificationSearch.addEventListener('input', () => {
    const q = classificationSearch.value.trim().toLowerCase();
    const nodes = Array.from(document.querySelectorAll('.classification-node'));
    nodes.forEach(node => {
      node.classList.remove('search-match');
      node.style.display = q ? 'none' : '';
      if (!q) node.open = false;
    });
    if (!q) return;
    nodes.forEach(node => {
      const text = node.dataset.searchText || '';
      if (!text.includes(q)) return;
      node.classList.add('search-match');
      node.style.display = '';
      node.open = true;
      let parent = node.parentElement ? node.parentElement.closest('.classification-node') : null;
      while (parent) {
        parent.style.display = '';
        parent.open = true;
        parent = parent.parentElement ? parent.parentElement.closest('.classification-node') : null;
      }
    });
  });
}

// Inline event handlers are blocked by the application's Content Security Policy.
document.addEventListener('submit', event => {
  const prompt = event.target.dataset.confirm;
  if (prompt && !window.confirm(prompt)) {
    event.preventDefault();
    event.stopPropagation();
  }
}, true);
