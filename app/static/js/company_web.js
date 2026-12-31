(() => {
  const box = document.querySelector('.company-web');
  if (!box) return;
  const form = box.closest('form');
  const status = box.querySelector('[role=status]');
  const choices = box.querySelector('.web-results');
  const proposal = box.querySelector('.web-proposal');
  const input = k => form.elements.namedItem(k);
  let current;
  async function request(params) {
    status.textContent = tr('Ricerca in corso…');
    proposal.hidden = true;
    box.querySelectorAll('button').forEach(button => button.disabled = true);
    try {
      const response = await fetch(box.dataset.webUrl, {method:'POST',
        headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content},
        body:new URLSearchParams(params)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || tr('Ricerca non disponibile'));
      return result;
    } catch (e) {
      status.textContent = e.message;
    } finally { box.querySelectorAll('button').forEach(button => button.disabled = false); }
  }
  async function read(url) {
    if (!url) { status.textContent = tr('Inserisci un URL ufficiale.'); return; }
    const result = await request({url});
    if (!result) return;
    current = result.data;
    const dl = proposal.querySelector('dl');
    dl.replaceChildren();
    for (const [k,v] of Object.entries(current)) {
      if (!input(k)) continue;
      const title = document.createElement('dt');
      title.textContent = input(k).closest('label')?.firstChild.textContent.trim() || k;
      const value = document.createElement('dd');
      value.textContent = v;
      dl.append(title, value);
    }
    const img = proposal.querySelector('img');
    img.hidden = !result.preview;
    if (result.preview) img.src = result.preview;
    status.textContent = tr('Verifica la fonte e i dati trovati. I campi già compilati restano invariati.');
    proposal.hidden = false;
  }
  for (const button of box.querySelectorAll('[data-search-company]')) {
    button.addEventListener('click', async () => {
      choices.replaceChildren();
      const name = input('name').value.trim();
      if (!name) { status.textContent = tr('Prima inserisci il nome del produttore.'); return; }
      const result = await request({name, provider:button.dataset.searchCompany});
      if (!result) return;
      status.textContent = result.candidates.length ? tr('Seleziona il sito da consultare.') :
        tr('Nessun sito trovato. Prova un’altra ricerca o inserisci direttamente l’URL.');
      for (const row of result.candidates) {
        const choice = document.createElement('button');
        choice.type = 'button';
        choice.className = 'secondary';
        choice.textContent = [row.title,row.description,row.url].filter(Boolean).join(' · ');
        choice.addEventListener('click', () => read(row.url));
        choices.append(choice);
      }
    });
  }
  box.querySelector('[data-read-company]').addEventListener('click', () => read(input('website_url').value.trim()));
  box.querySelector('[data-fill-company]').addEventListener('click', () => {
    let count = 0;
    for (const [k,v] of Object.entries(current)) {
      const field = input(k);
      if (!field || field.type === 'hidden' || field.value.trim() || (k === 'logo_url' && input('logo_file').files.length)) continue;
      field.value = v;
      count++;
    }
    status.textContent = tr('Campi compilati · ') + count + tr('. Controlla la scheda e salva.');
    proposal.hidden = true;
  });
})();
